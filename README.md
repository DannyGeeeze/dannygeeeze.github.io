# danielgoldberg.com

A static personal site — no framework, no build step to serve it. The committed HTML,
CSS, JS and images are the whole site; drop the folder on any host and it works.

## Editing

**Site config** — canonical URL, contact address, GitHub profile — lives in
`data/site.json`. Nothing is hardcoded in the build scripts.

**The home page** is a bare menu: no masthead, no footer, just the name and the list of
destinations. It is built from `tools/templates/home.html` with `bare=True`, which
blanks the shared chrome in `tools/templates/_masthead.html` and `_footer.html`.

**Page copy** lives in `tools/templates/*.html` as plain HTML fragments. Edit one, then:

```bash
python3 tools/build_pages.py
```

**Adding a project** — append to `data/projects.json` and rebuild pages:

```json
[{ "name": "Thing", "blurb": "What it does.", "url": "https://…", "repo": "https://github.com/…", "year": 2026 }]
```

**Adding or reordering photos** — edit `data/photos.json`, then:

```bash
python3 tools/build_images.py && python3 tools/build_pages.py
```

## Checking your work

```bash
python3 tools/check_links.py
```

Resolves every local `href`, `src`, `srcset` and `data-full` in the built HTML against
the files on disk, and confirms each gallery renders as many frames as `photos.json`
claims. Exits non-zero on a miss, so it can gate a deploy.

To preview locally:

```bash
python3 -m http.server 8412
```

## How the photos got here

`tools/build_data.py` scrapes the collection structure off the live Adobe Portfolio site
and matches every published photo back to its original in the Photography folder using a
perceptual signature (a contrast-normalised 16×16 luminance grid — robust to resizing,
re-encoding and modest exposure differences). 88 of 111 frames matched an original.

The remaining 23 postdate the local folder and exist only on Adobe's CDN, capped at
1920px; `tools/fetch_cdn.py` pulls those plus the 12 collection covers into
`tools/_cdn/`. **If you ever take the Portfolio site down, re-export those 23 from
Lightroom** — the built copies in `img/` keep working, but they can't be regenerated at
higher quality. They are:

- Delray Beach 5 of 6 · Paris 10 of 19 · Wellesley 4 of 23 · Boston 3 of 17 · Boca Raton 1 of 2

`tools/build_images.py` then writes two WebP tiers per photo — 900px for the galleries,
1600px for the lightbox — stripping EXIF so location data doesn't ship.

## Layout notes

Galleries use **justified rows in pure CSS**, no layout JavaScript. Each frame carries
its aspect ratio in a `--a` custom property, baked in at build time, and gets both a
`flex-grow` and a `flex-basis` proportional to it. Widths in a row then come out
proportional to their aspect ratios, which makes every height in the row identical.
`--row-h` tunes how tall rows land; `.rows::after` soaks up the slack so the final row
doesn't stretch.

## Deploying

Hosted on GitHub Pages from the `dannygeeeze.github.io` repo, which serves at
<https://dannygeeeze.github.io>. Pages publishes the repo root of `main` — there is no
CI step, so pushing is deploying. `.nojekyll` stops Pages from running the content
through Jekyll.

If you add a custom domain later, update `site` in `data/site.json` (it drives
canonical URLs, the sitemap and link previews), rerun `python3 tools/build_pages.py`,
and add a `CNAME` file at the repo root.

Optional: the photo site's typeface is Adobe Fonts **Colby**, which an Adobe Portfolio
subscription licenses. Add the Adobe Fonts `<link>` to `tools/templates/base.html` and
put `colby,` in front of `Figtree` in `assets/css/site.css` to use the real thing.
