# PotenFYR-Studios/.github

Org-wide profile, defaults and automation for [PotenFYR Studios](https://github.com/PotenFYR-Studios). The public profile itself lives in [`profile/README.md`](profile/README.md).

## What lives here

| Path | Purpose |
|:---|:---|
| `profile/README.md` | The org profile page; sections between `POTENFYR:START/END` markers are regenerated |
| `SECURITY.md`, `CONTRIBUTING.md`, `.github/ISSUE_TEMPLATE/`, `.github/PULL_REQUEST_TEMPLATE.md` | Defaults GitHub applies to every repo that has no file of its own |
| `licenses/` | Templates for the public-repo license pair: `LICENSE` (Apache-2.0) + `COMMONS-CLAUSE` |
| `workflow-templates/` | Workflows offered under **Actions → New workflow** in every org repo |

## Automation

| Workflow | Schedule | What it does |
|:---|:---|:---|
| [`update-profile-readme.yml`](.github/workflows/update-profile-readme.yml) | hourly, on push, `repository_dispatch` | Refreshes stats, repo table, cards, language mix and star history in the profile |
| [`snake.yml`](.github/workflows/snake.yml) | daily | Publishes the contribution snake to the `output` branch; every org README embeds it from there |
| [`org-health.yml`](.github/workflows/org-health.yml) | weekly (Mon) | Audits every public repo (license pair, README header/footer, broken badges, wrong-repo links) and lists open issues/PRs in one "🩺 Org health report" issue |

## Scripts

| Script | Use |
|:---|:---|
| `scripts/update_profile_readme.py` | Profile generator used by the hourly workflow |
| `scripts/org_health.py` | `GITHUB_TOKEN=… python scripts/org_health.py` prints the audit; `--issue` updates the report issue; `--json` for tooling |
| `scripts/apply_license.py <repo-dir>` | Writes the standard `LICENSE` + `COMMONS-CLAUSE` into a checkout; `--check` reports drift only |
| `scripts/sync-repos.sh [dir]` | Clones missing org repos and fast-forwards clean ones; never touches repos with local changes, unpushed commits or a non-default branch |

## New public repo checklist

1. `python scripts/apply_license.py ../<repo> --software "<Name>"`
2. Copy the header/footer from any org README (banner, badges, footer wave).
3. Add the **Dependabot auto-merge** workflow from Actions → New workflow.
4. Add the repo's docs to [docs](https://github.com/PotenFYR-Studios/docs) under `content/<slug>/`.
5. Run `scripts/org_health.py` and fix whatever it reports.
