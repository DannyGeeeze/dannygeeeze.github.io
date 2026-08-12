#!/usr/bin/env python3
"""Download the assets that only exist on Adobe Portfolio: the 12 collection covers,
and the photos shot after the local Photography folder was last synced.

Everything lands in tools/_cdn/ and is cached — re-running only fetches what's missing.

Run:  python3 tools/fetch_cdn.py
"""

import concurrent.futures
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(ROOT, "tools", "_cdn")
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}


def fetch(job):
    url, path = job
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path, os.path.getsize(path), True
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        data = r.read()
    with open(path, "wb") as f:
        f.write(data)
    return path, len(data), False


def main():
    data = json.load(open(os.path.join(ROOT, "data", "photos.json")))
    jobs = []
    for c in data["collections"]:
        if c["cover_url"]:
            ext = c["cover_url"].split("?")[0].rsplit(".", 1)[1].lower()
            jobs.append((c["cover_url"], os.path.join(DEST, "covers", f"{c['slug']}.{ext}")))
        for p in c["photos"]:
            if p["source"] == "cdn":
                ext = p["url"].split("?")[0].rsplit(".", 1)[1].lower()
                jobs.append((p["url"], os.path.join(DEST, c["slug"], f"{p['n']:02d}.{ext}")))

    total = cached = 0
    errors = []
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        futures = {ex.submit(fetch, j): j for j in jobs}
        for fut in concurrent.futures.as_completed(futures):
            try:
                path, size, was_cached = fut.result()
                total += size
                cached += was_cached
            except Exception as e:
                errors.append((futures[fut][0], e))

    print(f"{len(jobs)} assets ({cached} already cached), {total / 1e6:.1f} MB in {DEST}",
          file=sys.stderr)
    for url, e in errors:
        print(f"FAILED {url}: {e}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
