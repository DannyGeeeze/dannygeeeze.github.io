#!/usr/bin/env python3
"""Turn originals into the two web tiers the site serves, and record the dimensions
data/photos.json needs to lay out galleries without a measuring pass.

Sources are whatever build_data.py resolved: a file in Daniel's Photography folder, or
a cached download in tools/_cdn/.

Output is WebP only, EXIF-stripped. A parallel JPEG fallback more than doubled the
repo for browsers that have not existed since 2020, and with photographs this detailed
the full tier was averaging a megabyte apiece.

Run:  python3 tools/build_images.py [--force]
"""

import concurrent.futures
import json
import os
import sys

from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = None
# Register every format plugin up front. Pillow otherwise imports them lazily on the
# first open, which races across forked workers and surfaces as a spurious
# UnidentifiedImageError on a perfectly good JPEG.
Image.init()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHOTOGRAPHY = "/Users/danielgoldberg/Desktop/Desktop - Daniel’s MacBook Ai r/Photography"
CDN = os.path.join(ROOT, "tools", "_cdn")

# Tier widths, and the quality each is worth. Grid images never render wider than
# ~450 CSS px, so they can afford to be lean; the lightbox is the one that has to hold
# up full-screen.
GRID_W, GRID_Q = 900, 74
FULL_W, FULL_Q = 1600, 78
COVER_W, COVER_SM, COVER_Q = 1200, 600, 78
# (collection slug, photo index) used for the social link-preview card.
OG_FRAME = ("paris", 1)


def load(path):
    """Open, apply EXIF rotation, drop to RGB. Several originals are portrait only by
    virtue of their orientation tag."""
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        bg = Image.new("RGB", im.size, (255, 255, 255))
        im = im.convert("RGBA")
        bg.paste(im, mask=im.split()[-1])
        return bg
    return im.convert("RGB")


def emit(im, dest_stem, width, quality, force):
    """Write <stem>.webp at `width`, never upscaling. Returns the size written."""
    w, h = im.size
    if width < w:
        h = max(1, round(h * width / w))
        w = width
    out = im.resize((w, h), Image.LANCZOS) if (w, h) != im.size else im

    webp = dest_stem + ".webp"
    os.makedirs(os.path.dirname(dest_stem), exist_ok=True)
    if force or not os.path.exists(webp):
        # No exif= argument, so GPS coordinates and camera serials do not ship.
        out.save(webp, "WEBP", quality=quality, method=6)
    return w, h


def build_photo(args):
    slug, photo, force = args
    if photo["source"] == "local":
        src = os.path.join(PHOTOGRAPHY, photo["original"])
    else:
        ext = photo["url"].split("?")[0].rsplit(".", 1)[1].lower()
        src = os.path.join(CDN, slug, f"{photo['n']:02d}.{ext}")
    im = load(src)
    stem = os.path.join(ROOT, "img", "photos", slug, f"{photo['n']:02d}")
    gw, gh = emit(im, f"{stem}-w{GRID_W}", GRID_W, GRID_Q, force)
    fw, fh = emit(im, f"{stem}-w{FULL_W}", FULL_W, FULL_Q, force)
    return slug, photo["n"], {"w": fw, "h": fh, "grid_w": gw, "grid_h": gh,
                              "aspect": round(fw / fh, 4)}


def build_cover(args):
    slug, url, force = args
    ext = url.split("?")[0].rsplit(".", 1)[1].lower()
    im = load(os.path.join(CDN, "covers", f"{slug}.{ext}"))
    stem = os.path.join(ROOT, "img", "covers", slug)
    emit(im, f"{stem}-w{COVER_SM}", COVER_SM, COVER_Q, force)
    w, h = emit(im, f"{stem}-w{COVER_W}", COVER_W, COVER_Q, force)
    return slug, {"w": w, "h": h}


def build_og(data, force):
    """The link-preview card every page points at: one frame, cropped to 1200x630."""
    dest = os.path.join(ROOT, "img", "og.jpg")
    if os.path.exists(dest) and not force:
        return
    c = next(c for c in data["collections"] if c["slug"] == OG_FRAME[0])
    p = next(p for p in c["photos"] if p["n"] == OG_FRAME[1])
    src = (os.path.join(PHOTOGRAPHY, p["original"]) if p["source"] == "local"
           else os.path.join(CDN, c["slug"], "%02d.%s"
                             % (p["n"], p["url"].split("?")[0].rsplit(".", 1)[1].lower())))
    im = ImageOps.fit(load(src), (1200, 630), Image.LANCZOS, centering=(0.5, 0.4))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    im.save(dest, "JPEG", quality=82, optimize=True, progressive=True)


def main():
    force = "--force" in sys.argv
    path = os.path.join(ROOT, "data", "photos.json")
    data = json.load(open(path))

    photo_jobs = [(c["slug"], p, force) for c in data["collections"] for p in c["photos"]]
    cover_jobs = [(c["slug"], c["cover_url"], force) for c in data["collections"] if c["cover_url"]]

    dims, cover_dims = {}, {}
    with concurrent.futures.ProcessPoolExecutor() as ex:
        for slug, n, d in ex.map(build_photo, photo_jobs):
            dims[(slug, n)] = d
        for slug, d in ex.map(build_cover, cover_jobs):
            cover_dims[slug] = d

    for c in data["collections"]:
        c["cover"] = cover_dims.get(c["slug"])
        for p in c["photos"]:
            p.update(dims[(c["slug"], p["n"])])
    with open(path, "w") as f:
        json.dump(data, f, indent=1)

    build_og(data, force)

    n = len(photo_jobs)
    total = sum(os.path.getsize(os.path.join(dp, f))
                for dp, _, fs in os.walk(os.path.join(ROOT, "img")) for f in fs)
    print(f"{n} photos + {len(cover_jobs)} covers -> img/  ({total / 1e6:.1f} MB)", file=sys.stderr)


if __name__ == "__main__":
    main()
