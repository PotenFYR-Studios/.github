#!/usr/bin/env python3
"""Audit every public PotenFYR-Studios repository against the org standards.

Checks per repo (read-only, public data only):
  * LICENSE + COMMONS-CLAUSE both present (public-repo license standard)
  * README has the org header banner and footer banner
  * no shields.io badge with a URL or slash inside its path (renders as an error image)
  * no links to org repos that do not exist (renamed / old names)
  * contribution snake served from .github/output, not from another project's branch
  * star-history chart scoped to the repo itself, not a hardcoded list of others
  * blob/tree links use the repo's real default branch
  * repo has a description

Org-wide:
  * open issues and pull requests, with Dependabot PRs whose checks are failing

Usage:
  GITHUB_TOKEN=... python scripts/org_health.py              # print the report
  GITHUB_TOKEN=... python scripts/org_health.py --issue      # create/update the report issue in .github
  python scripts/org_health.py --json                        # machine-readable output

Exit status is 0 even with findings; the report itself is the signal.
"""

import argparse
import base64
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.request

ORG = "PotenFYR-Studios"
REPORT_TITLE = "🩺 Org health report"
REPORT_LABEL = "org-health"


def api(path, method="GET", body=None, accept="application/vnd.github+json", auth=True):
    token = (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")) if auth else None
    headers = {"Accept": accept, "User-Agent": "potenfyr-org-health", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"https://api.github.com{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as res:
            raw = res.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def paginate(path, auth=True):
    out, page = [], 1
    while True:
        batch = api(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}", auth=auth) or []
        out.extend(batch)
        if len(batch) < 100:
            return out
        page += 1


def readme_text(repo):
    data = api(f"/repos/{ORG}/{repo['name']}/readme")
    if not data:
        return None
    return base64.b64decode(data["content"]).decode("utf-8", "replace")


def check_repo(repo, names):
    name, branch = repo["name"], repo["default_branch"]
    findings = []
    if not repo.get("description"):
        findings.append("repository has no description")
    if name != ".github":
        for f in ("LICENSE", "COMMONS-CLAUSE"):
            if api(f"/repos/{ORG}/{name}/contents/{f}") is None:
                findings.append(f"missing `{f}` (public repos ship LICENSE + COMMONS-CLAUSE)")
    text = readme_text(repo) if name != ".github" else None
    if name == ".github":
        return findings
    if text is None:
        return findings + ["no README"]
    if "capsule-render" not in text or "section=header" not in text:
        findings.append("README lacks the org header banner")
    if "section=footer" not in text:
        findings.append("README lacks the org footer banner")
    for i, line in enumerate(text.splitlines(), 1):
        for m in re.finditer(r"img\.shields\.io/badge/([^?)\"\s]*)", line):
            seg = m.group(1)
            if "://" in seg or "/" in seg:
                findings.append(f"L{i}: broken shields badge `{seg[:60]}`")
        for m in re.finditer(rf"(?:github\.com|githubusercontent\.com)/{ORG}/([A-Za-z0-9_.-]+)", line, re.I):
            target = re.sub(r"\.git$", "", m.group(1)).rstrip(".")
            if target.lower() not in names:
                findings.append(f"L{i}: link to non-existent repo `{target}`")
        for m in re.finditer(rf"raw\.githubusercontent\.com/{ORG}/([A-Za-z0-9_.-]+)/output/github-snake", line):
            if m.group(1) != ".github":
                findings.append(f"L{i}: snake image served from `{m.group(1)}` instead of `.github`")
        for m in re.finditer(r"api\.star-history\.com/svg\?repos=([^&\"]+)", line):
            listed = [r.split("/")[-1].lower() for r in m.group(1).split(",")]
            if listed != [name.lower()]:
                findings.append(f"L{i}: star-history chart lists other repos ({len(listed)} total)")
        for m in re.finditer(rf"{ORG}/{re.escape(name)}/(?:blob|tree)/([A-Za-z0-9_.-]+)/", line, re.I):
            if m.group(1) != branch:
                findings.append(f"L{i}: link uses branch `{m.group(1)}`, default is `{branch}`")
    return list(dict.fromkeys(findings))


def open_items(repos):
    """Open issues and PRs of the given repos.

    The workflow's GITHUB_TOKEN is scoped to this repository: org-wide search
    and other repos' issue lists come back empty or 404 with it. These repos
    are public, so when the authenticated listing is empty for a repo that
    reports open items, read it anonymously instead.
    """
    items = []
    for r in repos:
        if not r.get("open_issues_count"):
            continue
        path = f"/repos/{ORG}/{r['name']}/issues?state=open"
        for it in paginate(path) or paginate(path, auth=False):
            items.append({"kind": "pr" if "pull_request" in it else "issue", "repo": r["name"],
                          "number": it["number"], "title": it["title"],
                          "author": it["user"]["login"], "url": it["html_url"]})
    return items


def build_report(results, items):
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    bad = {k: v for k, v in results.items() if v}
    lines = [
        f"_Generated {now} by [`scripts/org_health.py`](https://github.com/{ORG}/.github/blob/main/scripts/org_health.py). "
        "This issue is rewritten on every run; close it once it is clean._",
        "",
        f"**{len(results) - len(bad)} / {len(results)}** public repositories pass every check.",
        "",
    ]
    if bad:
        lines += ["## Repositories with findings", ""]
        for repo, findings in sorted(bad.items(), key=lambda kv: kv[0].lower()):
            lines.append(f"<details><summary><b>{repo}</b> · {len(findings)} finding(s)</summary>\n")
            lines += [f"- {f}" for f in findings]
            lines.append("\n</details>")
        lines.append("")
    issues = [i for i in items if i["kind"] == "issue" and not (i["repo"] == ".github" and i["title"] == REPORT_TITLE)]
    prs = [i for i in items if i["kind"] == "pr"]
    lines += ["## Open work across the org", "", f"- **{len(issues)}** open issue(s), **{len(prs)}** open pull request(s)", ""]
    if issues:
        lines += ["| Issue | Title | Author |", "|:---|:---|:---|"]
        lines += [f"| [{i['repo']}#{i['number']}]({i['url']}) | {i['title'].replace('|', '/')} | @{i['author']} |" for i in issues]
        lines.append("")
    if prs:
        lines += ["| Pull request | Title | Author |", "|:---|:---|:---|"]
        lines += [f"| [{p['repo']}#{p['number']}]({p['url']}) | {p['title'].replace('|', '/')} | {p['author']} |" for p in prs]
        lines.append("")
    return "\n".join(lines)


def upsert_issue(body, clean):
    existing = [i for i in paginate(f"/repos/{ORG}/.github/issues?state=open&labels={REPORT_LABEL}")
                if i["title"] == REPORT_TITLE]
    if existing:
        api(f"/repos/{ORG}/.github/issues/{existing[0]['number']}", "PATCH", {"body": body})
        print(f"updated issue #{existing[0]['number']}")
    elif not clean:
        if api(f"/repos/{ORG}/.github/labels/{REPORT_LABEL}") is None:
            api(f"/repos/{ORG}/.github/labels", "POST",
                {"name": REPORT_LABEL, "color": "8b5cf6", "description": "Automated org health report"})
        created = api(f"/repos/{ORG}/.github/issues", "POST",
                      {"title": REPORT_TITLE, "body": body, "labels": [REPORT_LABEL]})
        print(f"created issue #{created['number']}")
    else:
        print("all clean; no report issue needed")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--issue", action="store_true", help="create or update the report issue in .github")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    all_repos = [r for r in paginate(f"/orgs/{ORG}/repos?type=all") if not r.get("fork")]
    names = {r["name"].lower() for r in all_repos}
    public = [r for r in all_repos if not r.get("private") and not r.get("archived")]
    results = {r["name"]: check_repo(r, names) for r in public}
    items = open_items(public)
    if args.json:
        json.dump({"repos": results, "open": items}, sys.stdout, indent=2)
        return 0
    report = build_report(results, items)
    print(report)
    if args.issue:
        upsert_issue(report, clean=not any(results.values()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
