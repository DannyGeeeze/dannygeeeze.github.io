#!/usr/bin/env python3
"""Resolve every local href/src/srcset/data-full in the built HTML against the files on
disk, and confirm each collection renders the number of photos it claims.

Exits non-zero if anything is missing, so it can gate a deploy.

Run:  python3 tools/check_links.py
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

REFS = re.compile(
    r'(?:href|src|data-full)="([^"]+)"|srcset="([^"]+)"'
)


def local_targets(markup):
    """Every same-origin path a browser would request from this page."""
    for direct, srcset in REFS.findall(markup):
        candidates = [direct] if direct else [
            part.strip().split(" ")[0] for part in srcset.split(",") if part.strip()
        ]
        for ref in candidates:
            if not ref or ref.startswith(("http://", "https://", "mailto:", "#", "data:")):
                continue
            yield ref


def main():
    pages = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in (".git", "tools")]
        pages += [os.path.join(dirpath, f) for f in filenames if f.endswith(".html")]

    missing = []
    checked = 0
    for page in sorted(pages):
        markup = open(page).read()
        for ref in local_targets(markup):
            path = os.path.normpath(os.path.join(os.path.dirname(page), ref.split("#")[0]))
            if os.path.isdir(path):
                path = os.path.join(path, "index.html")
            checked += 1
            if not os.path.exists(path):
                missing.append((os.path.relpath(page, ROOT), ref))

    data = json.load(open(os.path.join(ROOT, "data", "photos.json")))
    counts = []
    for c in data["collections"]:
        page = os.path.join(ROOT, "photos", c["slug"], "index.html")
        rendered = open(page).read().count('class="shot"')
        if rendered != len(c["photos"]):
            counts.append((c["slug"], len(c["photos"]), rendered))

    total = sum(len(c["photos"]) for c in data["collections"])
    print(f"{len(pages)} pages, {checked} local references, {total} photos", file=sys.stderr)

    for page, ref in missing:
        print(f"MISSING  {page} -> {ref}", file=sys.stderr)
    for slug, want, got in counts:
        print(f"COUNT    {slug}: expected {want} frames, rendered {got}", file=sys.stderr)

    if missing or counts:
        return 1
    print("all references resolve", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
