#!/usr/bin/env python3
"""Build data/photos.json — the single source of truth for the Photos section.

Every photo published on danielgoldbergphoto.com is matched back to its original in
Daniel's local Photography folder using a perceptual signature. Photos shot after the
local folder was last synced have no original; those fall back to the Adobe Portfolio
CDN and are marked source="cdn".

Run:  python3 tools/build_data.py
"""

import json
import os
import re
import sys

import numpy as np
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "tools", "_cache")
PHOTOGRAPHY = "/Users/danielgoldberg/Desktop/Desktop - Daniel’s MacBook Ai r/Photography"

# A match this close is the same photograph. Anything above it is a photo that only
# exists on the live site — the next-best distances we see are 6.0 and up, so the gap
# is wide and this threshold is not delicate.
SAME_PHOTO = 3.0
# Candidates within this much of the best are indistinguishable duplicates of one
# another, so we get to pick which copy to use.
TIE = 0.15
# Widest we ever render a collection cover (3:4 tile at 2x on a large display).
COVER_W = 1200

# slug on the live site -> (url slug here, display title, year, local folders to prefer
# when the same photo is duplicated across folders)
COLLECTIONS = [
    ("marthas-vineyard-1", "marthas-vineyard", "Martha's Vineyard, MA", 2026, ["MV"]),
    ("paris",              "paris",            "Paris, France",         2025, ["Paris"]),
    ("costa-rica",         "costa-rica",       "Costa Rica",            2026, ["Costa Rica"]),
    ("delray-beach-fl",    "delray-beach",     "Delray Beach, FL",      2026, []),
    ("greater-boston",     "boston",           "Boston, MA",            2024, ["Greater Boston", "Random"]),
    ("boca-raton",         "boca-raton",       "Boca Raton, FL",        2025, []),
    ("wellesley",          "wellesley",        "Wellesley, MA",         2024, ["Wellesley", "Random"]),
    ("new-york-city",      "new-york-city",    "New York City, NY",     2024, ["NYC"]),
    ("stowe",              "stowe",            "Stowe, VT",             2025, ["Stowe, VT"]),
    ("berlin",             "berlin",           "Berlin, Germany",       2023, ["Berlin"]),
    ("detroit",            "detroit",          "Detroit, MI",           2024, ["Michigan"]),
    ("london",             "london",           "London, England",       2023, ["London"]),
]

# Read off the live DOM rather than inferred from HTML source order — the source order
# is off by one against the rendered grid, which would put Paris's cover on Martha's
# Vineyard.
COVER_GUIDS = {
    "marthas-vineyard-1": "825e8e67-fa3a-46ae-bbde-4785b367859a",
    "paris":              "52e9b74c-390b-48bf-9f8a-7ca360bd2a79",
    "costa-rica":         "94f1ae30-c726-4a90-9653-30e1bd7a90bf",
    "delray-beach-fl":    "db29adec-3d5d-405c-af71-b1b16a963ead",
    "greater-boston":     "0144219b-08db-4d7e-9a6a-d861e6f2ddda",
    "boca-raton":         "464ea790-fa2d-4b89-b0b0-cd8daec706ba",
    "wellesley":          "4781123b-820d-4270-ac47-e87a0e996975",
    "new-york-city":      "3921547b-1093-4397-bbf0-0f29506e4460",
    "stowe":              "02dded97-efe3-4400-8d2c-097dad4832d3",
    "berlin":             "fe64f5eb-89d3-4892-804e-d022b9ea43a2",
    "detroit":            "11dbb48c-8a42-4013-8aa6-bba3cf81cb09",
    "london":             "7d8a64cc-6046-4c43-8f2a-ebedd0af05f2",
}


def signature(path):
    """A 16x16 contrast-normalised luminance grid. Robust to resize, re-encode and
    modest changes in exposure, which is exactly how the published exports differ from
    the originals."""
    try:
        im = Image.open(path)
        try:
            im.draft("L", (64, 64))  # JPEG-only fast path; skipped for PNG
        except Exception:
            pass
        im = ImageOps.exif_transpose(im).convert("L").resize((16, 16), Image.BILINEAR)
        a = np.asarray(im, dtype=np.float32)
        return ((a - a.mean()) / (a.std() + 1e-6)).ravel()
    except Exception:
        return None


def local_signatures():
    """Signatures for every image in the Photography folder, cached to disk."""
    cache = os.path.join(CACHE, "local_sigs.npz")
    if os.path.exists(cache):
        z = np.load(cache, allow_pickle=True)
        return list(z["names"]), z["sigs"]
    names, sigs = [], []
    for root, _, files in os.walk(PHOTOGRAPHY):
        for f in sorted(files):
            if not f.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            p = os.path.join(root, f)
            s = signature(p)
            if s is not None:
                names.append(os.path.relpath(p, PHOTOGRAPHY))
                sigs.append(s)
    sigs = np.array(sigs)
    np.savez_compressed(cache, names=np.array(names, dtype=object), sigs=sigs)
    return names, sigs


def pick(candidates, names, prefer_folders):
    """Among tied duplicates, prefer a copy in the collection's own folder, then any
    copy outside 'Upstairs Wall Mural' (a print-selection folder that re-duplicates
    photos already filed under their location)."""
    best = candidates[0]
    tied = [i for i in candidates if i[0] <= best[0] + TIE]
    for dist, idx in tied:
        if any(names[idx].startswith(f + os.sep) for f in prefer_folders):
            return dist, idx
    for dist, idx in tied:
        if not names[idx].startswith("Upstairs Wall Mural" + os.sep):
            return dist, idx
    return best


def cover_url(guid, html):
    """Covers are separately-uploaded 3:4 crops, not derivatives of any gallery photo.
    Adobe offers each at a handful of widths. We render covers at 1200px, so take the
    smallest variant that still clears that — a few covers were uploaded small enough
    that nothing does, in which case take the largest there is."""
    variants = re.findall(r"(%s_[a-z]+_[0-9x]*?(\d+)\.(\w+)\?h=\w+)" % guid, html)
    if not variants:
        return None
    variants.sort(key=lambda v: int(v[1]))
    best = next((v for v in variants if int(v[1]) >= COVER_W), variants[-1])
    return "https://cdn.myportfolio.com/520de6ab-dff3-475c-b481-daa1156e1d1f/" + best[0]


def main():
    names, L = local_signatures()
    print(f"local originals indexed: {len(names)}", file=sys.stderr)
    work_html = open(os.path.join(CACHE, "pages", "work.html")).read().replace("&amp;", "&")

    manifest = json.load(open(os.path.join(CACHE, "manifest.json")))
    collections = []
    n_local = n_cdn = 0

    for live_slug, slug, title, year, prefer in COLLECTIONS:
        page = open(os.path.join(CACHE, "pages", f"{live_slug}.html")).read().replace("&amp;", "&")
        photos = []
        for i, item in enumerate(manifest[live_slug]):
            s = signature(os.path.join(CACHE, "thumbs", item["file"]))
            d = np.linalg.norm(L - s, axis=1)
            order = np.argsort(d)[:6]
            dist, idx = pick([(float(d[j]), int(j)) for j in order], names, prefer)

            entry = {"n": i, "guid": item["guid"]}
            if dist <= SAME_PHOTO:
                entry["source"] = "local"
                entry["original"] = names[idx]
                entry["match_distance"] = round(dist, 2)
                n_local += 1
            else:
                # Highest resolution the CDN offers for these assets is 1920px.
                widths = sorted({int(w) for w in re.findall(item["guid"] + r"_rw_(\d+)\.", page)})
                ext = re.findall(item["guid"] + r"_rw_%d\.(\w+)\?" % widths[-1], page)[0]
                h = re.findall(item["guid"] + r"_rw_%d\.%s\?h=(\w+)" % (widths[-1], ext), page)[0]
                entry["source"] = "cdn"
                entry["url"] = (
                    f"https://cdn.myportfolio.com/520de6ab-dff3-475c-b481-daa1156e1d1f/"
                    f"{item['guid']}_rw_{widths[-1]}.{ext}?h={h}"
                )
                n_cdn += 1
            photos.append(entry)

        collections.append({
            "slug": slug,
            "live_slug": live_slug,
            "title": title,
            "year": year,
            "cover_guid": COVER_GUIDS[live_slug],
            "cover_url": cover_url(COVER_GUIDS[live_slug], page + work_html),
            "photos": photos,
        })
        print(f"  {slug:18s} {len(photos):3d} photos  "
              f"({sum(1 for p in photos if p['source'] == 'cdn')} from CDN)", file=sys.stderr)

    out = {"collections": collections}
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    with open(os.path.join(ROOT, "data", "photos.json"), "w") as f:
        json.dump(out, f, indent=1)
    total = sum(len(c["photos"]) for c in collections)
    print(f"\n{total} photos across {len(collections)} collections — "
          f"{n_local} from local originals, {n_cdn} from CDN", file=sys.stderr)
    missing = [c["slug"] for c in collections if not c["cover_url"]]
    if missing:
        print(f"WARNING: no 1280px cover URL for {missing}", file=sys.stderr)


if __name__ == "__main__":
    main()
