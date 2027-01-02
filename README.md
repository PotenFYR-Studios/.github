<p align="center"><img src="docs/assets/logo.png" width="88" height="88" alt=".github logo"></p>

# PotenFYR-Studios/.github

Org-wide profile, defaults and automation for [PotenFYR Studios](https://github.com/PotenFYR-Studios). The public profile itself lives in [`profile/README.md`](profile/README.md).

<!-- walkthrough -->
## Visual walkthrough

A local rendering of the organization profile shows the public directory and its generated project cards.

[![Project directory followed by project cards](docs/assets/walkthrough.gif)](https://github.com/PotenFYR-Studios)

[1. Project directory](docs/assets/preview.png) · [2. Project cards](docs/assets/detail.png) · [Open profile](https://github.com/PotenFYR-Studios)
<!-- /walkthrough -->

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
| [`update-profile-readme.yml`](.github/workflows/update-profile-readme.yml) | every 15 minutes, on push, `repository_dispatch` | Refreshes stats, repo table, cards, language mix and star history in the profile |
| [`snake.yml`](.github/workflows/snake.yml) | daily | Publishes the contribution snake to the `output` branch; every org README embeds it from there |
| [`org-health.yml`](.github/workflows/org-health.yml) | weekly (Mon) | Audits every public repo (license pair, README header/footer, broken badges, wrong-repo links) and lists open issues/PRs in one "🩺 Org health report" issue |

## Scripts

| Script | Use |
|:---|:---|
| `scripts/update_profile_readme.py` | Profile generator used by the scheduled workflow |
| `scripts/org_health.py` | `GITHUB_TOKEN=… python scripts/org_health.py` prints the audit; `--issue` updates the report issue; `--json` for tooling |
| `scripts/apply_license.py <repo-dir>` | Writes the standard `LICENSE` + `COMMONS-CLAUSE` into a checkout; `--check` reports drift only |
| `scripts/sync-repos.sh [dir]` | Clones missing org repos and fast-forwards clean ones; never touches repos with local changes, unpushed commits or a non-default branch |

## Public project listing

The scheduled profile job runs `python scripts/update_profile_readme.py`. It discovers repositories anonymously and uses the Actions token for individual language requests. It reads GitHub metadata and accepts only records with both `private=false` and `visibility=public`. Forks and the profile repository are excluded. Archived projects keep their badge. Templates take precedence, then the first matching rule in `TYPES` uses the name, topics and description. Unmatched projects appear under Other. No project list needs editing.

Pages contain up to 100 entries. Above 50 projects the language panel reports primary-language counts to limit requests. An empty catalog, API error or rate limit stops generation before writes. The next scheduled run retries. Run `python -B -m unittest discover -s tests -v` offline.

Highlights feature the highest-ranked active repository of each type, ordered within each type by stars and then push date. The checked-in fallback links to the public directory until a verified refresh can populate the dashboard. The generator checks organization references against the public listing before writing and removes obsolete generated cards. A failed refresh leaves the previous snapshot in place.

Before making a public project private, review its links, generated assets and public history. Refreshing cannot retract previously published data.

### Optional private inventory

Keep a separate scheduled job in a restricted repository with a reader group authorized for every listed project. Use an approved metadata-only identity scoped to selected repositories. Paginate there, classify in memory and write only to the restricted inventory. Use generic status logs, disable artifact uploads and shared caches, and send nothing to public workflows, dashboards or external badge services. Keep separate inventories for different audiences.

## New public repo checklist

1. `python scripts/apply_license.py ../<repo> --software "<Name>"`
2. Copy the header/footer from any org README (banner, badges, footer wave).
3. Add the **Dependabot auto-merge** workflow from Actions → New workflow.
4. Add `docs/docs.json` for guides, `docs/github.json` for profile copy and `docs/website.json` for website cards. Include walkthroughs under `docs/assets/`. The public hub serves the validated feed at [catalog.json](https://docs.potenfyr.in/catalog.json).
5. Run `scripts/org_health.py` and fix whatever it reports.
