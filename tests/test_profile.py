import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from scripts import update_profile_readme as profile


def repo(name="example", **fields):
    return dict(dict(name=name, private=False, visibility="public", fork=False,
                     html_url=f"https://github.com/{profile.ORG}/{name}",
                     stargazers_count=1, forks_count=0, open_issues_count=0,
                     pushed_at=None), **fields)


class ProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.readme = self.root / "README.md"
        self.template = "intro\n" + "".join(
            f"<!-- POTENFYR:START:{key} -->\n<!-- POTENFYR:END:{key} -->\n"
            for key in "stats repos cards languages history meta highlights".split()
        ) + "footer"
        self.readme.write_text(self.template)
        self.cards = self.root / "cards"
        self.cards.mkdir()
        (self.cards / "custom.svg").write_text("keep")
        self.enterContext(patch.multiple(profile, README=self.readme, CARDS_DIR=self.cards))
        self.api = self.enterContext(patch.object(profile, "api"))
        self.enterContext(patch.object(profile, "load_catalog", return_value=[]))
        self.log = io.StringIO()
        self.enterContext(redirect_stdout(self.log))
        self.enterContext(redirect_stderr(self.log))

    def snapshot(self):
        return {p.name: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_public_only(self):
        hidden = repo("canary", private=True, description="secret-text",
                      language="secret-lang", stargazers_count=98765, source="secret-source")
        missing = repo("missing")
        del missing["private"]
        rows = [hidden, missing, repo("internal", visibility="internal"),
                repo("unknown", visibility=None), repo("forked", fork=True),
                repo(".github"), repo("minecraft-eggs", archived=True, description="<a>|b")]
        self.api.side_effect = [rows, [], {"Python": 10}] * 2
        profile.main()
        before = self.snapshot()
        profile.main()
        self.assertEqual(before, self.snapshot())
        self.assertEqual(set(before), {"README.md", "minecraft-eggs.svg", "languages.svg", "custom.svg"})
        self.assertEqual(before["custom.svg"], b"keep")
        self.assertIn(b"archived` | Hosting eggs | &lt;a&gt;/b", before["README.md"])
        self.assertTrue(before["README.md"].startswith(b"intro"))
        self.assertTrue(before["README.md"].endswith(b"footer"))
        output = str((before, self.log.getvalue(), self.api.call_args_list))
        for marker in ("canary", "secret-", "98765", "internal", "missing", "unknown", "forked"):
            self.assertNotIn(marker, output)

    def test_channel_isolation(self):
        project = repo("sample")
        profile.apply_catalog([project], [{"repo": project["html_url"], "slug": "sample",
            "website": {"summary": "Site only"}, "github": {"summary": "Profile only"},
            "cover": "https://invalid.example", "pages": 2}])
        self.assertEqual(project["description"], "Profile only")
        self.assertNotIn("preview", project)
        self.assertIn("/repo/sample/", profile.build_repos([project]))

    def test_branch_cards(self):
        project = repo("sample")
        profile.apply_catalog([project], [{"repo": project["html_url"], "slug": "sample",
            "versions": [{"name": "release/v2", "slug": "sample--ref-123456789abc",
                          "github": {"summary": "Stable | v2"}, "website": {"summary": "Web only"}},
                         {"name": "bad", "slug": "other--ref-123456789abc"}]}])
        table = profile.build_repos([project])
        self.assertIn("[release/v2](https://docs.potenfyr.in/repo/sample--ref-123456789abc/)", table)
        self.assertIn("Stable / v2", table)
        self.assertNotIn("Web only", table)
        self.assertNotIn("other--ref-", table)

    def test_compact_catalog(self):
        rows = profile.build_repos([repo(language="Rust", description="Ship | safely")])
        self.assertIn("Ship / safely | Rust | 1 |", rows)
        self.assertNotIn("img.shields.io", rows)
        self.assertIn("No starred", profile.build_history([]))

    def test_large_catalog(self):
        self.api.side_effect = [[repo(str(i)) for i in range(100)], [repo("last", language="Go"), repo(".github")], []]
        profile.main()
        self.assertIn("type=public", self.api.call_args_list[0].args[0])
        self.assertIn("page=2", self.api.call_args_list[1].args[0])
        self.assertIn("Primary languages by repository count\n\nGo (1) · Unspecified (100)\n",
                      self.readme.read_text("utf8"))
        self.assertTrue((self.cards / "last.svg").exists())

    def test_failed_fetch_preserves_snapshot(self):
        before = self.snapshot()
        for responses in ([[]], [{"message": "canary"}], [[repo("a")] * 100, TimeoutError()],
                          [[repo()], [], {}], [[repo(), repo(".github")], [], HTTPError("canary", 429, "canary", {}, None)]):
            self.api.side_effect = responses
            with self.assertRaises(SystemExit) as error:
                profile.main()
            self.assertNotIn("canary", str(error.exception) + self.log.getvalue())
            self.assertEqual(before, self.snapshot())

    def seed_highlights(self):
        base = f"https://github.com/{profile.ORG}"
        self.readme.write_text(
            f"- **[retired]({base}/retired)**: confidential detail\n"
            f"- **[keep]({base}/KEEP)** · **[retired]({base}/retired)**: other detail\n"
            "- [unrelated](https://example.invalid/)\n" + self.template, encoding="utf8")
        self.api.side_effect = [[repo(".github"), repo("keep"), repo("retired")], [], {}, {}]
        profile.main()
        self.assertTrue((self.cards / "retired.svg").exists())
        self.api.reset_mock()

    def test_absent_renamed_and_private(self):
        cases = {"absent": [], "renamed": [repo("replacement")],
                 "private": [repo("retired", private=True, visibility="private")]}
        for case, extra in cases.items():
            with self.subTest(case=case):
                self.seed_highlights()
                self.api.side_effect = [[repo(".github"), repo("keep"), *extra], [], {}, {}]
                profile.main()
                snapshot = self.snapshot()
                output = str((snapshot, self.log.getvalue(), self.api.call_args_list))
                for marker in ("retired", "confidential detail", "other detail"):
                    self.assertNotIn(marker, output)
                self.assertIn(b"/KEEP)**\n- [unrelated]", snapshot["README.md"])
                self.assertEqual("replacement.svg" in snapshot, case == "renamed")

    def test_unresolved_reference_blocks_writes(self):
        self.seed_highlights()
        before = self.snapshot()
        self.api.side_effect = [[repo(".github"), repo("keep", description=f"{profile.ORG}/retired")], [], {}]
        with self.assertRaises(SystemExit):
            profile.main()
        self.assertEqual(before, self.snapshot())
        self.assertNotIn("retired", self.log.getvalue())

    def test_checked_in_layout_refresh_and_revocation(self):
        layout = Path(profile.__file__).resolve().parents[1] / "profile" / "README.md"
        self.readme.write_bytes(layout.read_bytes())
        # A fresh checkout may have no tracked cards yet.
        (self.cards / "custom.svg").unlink()
        self.cards.rmdir()
        self.api.side_effect = [
            [repo(".github"), repo("first", topics=["sdk"], stargazers_count=5),
             repo("second", topics=["sdk"]), repo("old", archived=True)], [], {}, {}, {},
            [repo(".github"), repo("first", private=True, visibility="private"),
             repo("second", topics=["sdk"])], [], {},
        ]
        profile.main()
        highlights = profile.section_pattern("highlights").search(self.readme.read_text("utf8")).group()
        self.assertIn("[first]", highlights)
        self.assertNotIn("[second]", highlights)
        self.assertNotIn("[old]", highlights)
        profile.main()
        text = self.readme.read_text("utf8")
        self.assertIn("[second]", profile.section_pattern("highlights").search(text).group())
        self.assertFalse(profile.unverified(text, {".github", "second"}))
        self.assertFalse((self.cards / "first.svg").exists())
        self.assertFalse((self.cards / "old.svg").exists())

    def test_bad_markers_leave_previous_snapshot_intact(self):
        self.seed_highlights()
        self.readme.write_bytes(self.readme.read_bytes() + b"<!-- POTENFYR:END:highlights -->")
        before = self.snapshot()
        self.api.side_effect = [[repo(".github"), repo("keep")], [], {}]
        with self.assertRaises(SystemExit):
            profile.main()
        self.assertEqual(before, self.snapshot())

    def test_foreign_owner_and_duplicate_identity_block_refresh(self):
        before = self.snapshot()
        for other in (repo("foreign", html_url="https://example.invalid/foreign"), repo("KEEP")):
            self.api.side_effect = [[repo(".github"), repo("keep"), other]]
            with self.assertRaises(SystemExit):
                profile.main()
            self.assertEqual(self.api.call_count, 1)
            self.api.reset_mock()
            self.assertEqual(before, self.snapshot())

    def test_stale_generated_asset_without_readme_link(self):
        orphan = self.cards / "orphan.svg"
        orphan.write_text(profile.generate_card_svg(repo("orphan")), encoding="utf8")
        self.api.side_effect = [[repo(".github"), repo("keep")], [], {}]
        profile.main()
        self.assertFalse(orphan.exists())
        self.assertEqual((self.cards / "custom.svg").read_bytes(), b"keep")

    def test_failed_cleanup_restores_changed_cards(self):
        self.seed_highlights()
        before = self.snapshot()
        self.api.side_effect = [[repo(".github"), repo("keep", description="changed")], [], {"Go": 10}]
        unlink = Path.unlink

        def fail_cleanup(path, *args, **kwargs):
            if path == self.cards / "retired.svg":
                raise OSError("retired")
            return unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail_cleanup):
            with self.assertRaises(SystemExit) as error:
                profile.main()
        self.assertEqual(before, self.snapshot())
        self.assertNotIn("retired", str(error.exception) + self.log.getvalue())
        self.assertEqual(set(self.root.iterdir()), {self.cards, self.readme})

    def test_write_failure_rolls_back_cards_and_readme(self):
        self.seed_highlights()
        before = self.snapshot()
        self.api.side_effect = [[repo(".github"), repo("keep"), repo("replacement")], [], {}, {}]
        replace = os.replace

        def fail_readme(source, target):
            if target == self.readme:
                raise OSError("retired")
            replace(source, target)

        with patch.object(profile.os, "replace", side_effect=fail_readme) as mocked:
            with self.assertRaises(SystemExit):
                profile.main()
            self.assertTrue(any(call.args[1] == self.readme for call in mocked.call_args_list))
        self.assertEqual(before, self.snapshot())
        self.assertNotIn("retired", self.log.getvalue())

    def test_types(self):
        for fields, expected in [({"topics": ["sdk", "bot"]}, "Library / SDK"),
                                 ({"description": "Spigot plugin"}, "Minecraft"),
                                 ({"is_template": True}, "Template"), ({}, "Other")]:
            self.assertEqual(profile.project_type(repo(**fields)), expected)
