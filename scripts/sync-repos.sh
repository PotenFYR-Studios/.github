#!/usr/bin/env bash
# Clone or update every PotenFYR-Studios repository into one folder, safely.
#
#   scripts/sync-repos.sh [target-dir]        (default: parent of this repo)
#
# Rules:
#   * missing repo            -> cloned
#   * clean, behind upstream  -> fast-forward pull
#   * uncommitted changes     -> skipped (reported), never touched
#   * unpushed local commits  -> skipped (reported), never touched
#   * not on default branch   -> skipped (reported)
# Requires: git, gh (authenticated: gh auth login).
set -euo pipefail

ORG="PotenFYR-Studios"
TARGET="${1:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$TARGET"

cloned=() pulled=() current=() skipped=()

while IFS=$'\t' read -r name branch; do
  # A repo may already be checked out under another folder name (matched by remote URL).
  dir="$name"
  if [ ! -d "$dir" ]; then
    for d in */ .*/; do
      d="${d%/}"; [ -d "$d/.git" ] || continue
      url=$(git -C "$d" remote get-url origin 2>/dev/null || true)
      if [[ "${url,,}" =~ /${ORG,,}/${name,,}(\.git)?$ ]]; then dir="$d"; break; fi
    done
  fi

  if [ ! -d "$dir" ]; then
    gh repo clone "$ORG/$name" "$dir" -- -q && cloned+=("$name")
    continue
  fi

  git -C "$dir" fetch -q --prune origin || { skipped+=("$name (fetch failed)"); continue; }
  if [ -n "$(git -C "$dir" status --porcelain)" ]; then
    skipped+=("$name (uncommitted changes)"); continue
  fi
  cur=$(git -C "$dir" branch --show-current)
  if [ "$cur" != "$branch" ]; then
    skipped+=("$name (on branch '$cur', default is '$branch')"); continue
  fi
  ahead=$(git -C "$dir" rev-list --count "origin/$branch..HEAD")
  behind=$(git -C "$dir" rev-list --count "HEAD..origin/$branch")
  if [ "$ahead" -gt 0 ]; then
    skipped+=("$name ($ahead unpushed commit(s))"); continue
  fi
  if [ "$behind" -gt 0 ]; then
    git -C "$dir" pull -q --ff-only && pulled+=("$name (+$behind)")
  else
    current+=("$name")
  fi
done < <(gh repo list "$ORG" --limit 500 --json name,defaultBranchRef \
          --jq '.[] | [.name, .defaultBranchRef.name] | @tsv')

print() { local title=$1; shift; [ $# -gt 0 ] && printf '%s (%d):\n' "$title" $# && printf '  - %s\n' "$@"; return 0; }
print "Cloned" "${cloned[@]}"
print "Pulled" "${pulled[@]}"
print "Skipped, needs your attention" "${skipped[@]}"
echo "Already up to date: ${#current[@]}"
