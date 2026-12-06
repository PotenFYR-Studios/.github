#!/usr/bin/env python3
"""Apply the PotenFYR public-repo license standard to a repository checkout.

Every public PotenFYR-Studios repository carries two files:

  LICENSE          the unmodified Apache License 2.0 text (copyright filled in)
  COMMONS-CLAUSE   the Commons Clause v1.0 condition that applies on top of it

Usage:
  python scripts/apply_license.py <repo-dir> [--software "Display Name"] [--check]

--software defaults to the "Software:" line of an existing combined LICENSE,
falling back to the directory name. --check only reports drift and exits 1
when either file is missing or differs from the templates.
"""

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(HERE, "..", "licenses")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def detect_software(repo):
    lic = os.path.join(repo, "LICENSE")
    for candidate in (os.path.join(repo, "COMMONS-CLAUSE"), lic):
        if os.path.exists(candidate):
            m = re.search(r"^\s*Software:\s*(.+?)\s*$", read(candidate), re.M)
            if m:
                return m.group(1)
    return os.path.basename(os.path.abspath(repo))


def expected(repo, software):
    apache = read(os.path.join(TEMPLATES, "APACHE-2.0.txt"))
    clause = read(os.path.join(TEMPLATES, "COMMONS-CLAUSE.txt")).replace("{software}", software)
    return {"LICENSE": apache, "COMMONS-CLAUSE": clause}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo")
    ap.add_argument("--software")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    software = args.software or detect_software(args.repo)
    drift = []
    for name, body in expected(args.repo, software).items():
        path = os.path.join(args.repo, name)
        current = read(path) if os.path.exists(path) else None
        if current == body:
            continue
        drift.append(name)
        if not args.check:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(body)

    verb = "drift" if args.check else "wrote"
    print(f"{args.repo}: software={software!r} {verb}={drift or 'none'}")
    return 1 if (args.check and drift) else 0


if __name__ == "__main__":
    sys.exit(main())
