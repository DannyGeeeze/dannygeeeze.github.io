#!/usr/bin/env python3
"""Render every page of the site from tools/templates/ plus data/photos.json.

The output is plain static HTML — nothing here is needed to *serve* the site, only to
regenerate it after photos or copy change. Page text lives in the templates so it can
be edited as HTML rather than as Python strings.

Run:  python3 tools/build_pages.py
"""

import datetime
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = os.path.join(ROOT, "tools", "templates")

# Site config lives in data/site.json — canonical origin, contact address, GitHub
# profile — so none of it is hardcoded here. Edit that file, not this one.
_CFG = json.load(open(os.path.join(ROOT, "data", "site.json")))
SITE = _CFG["site"].rstrip("/")
EMAIL = _CFG["email"]
GITHUB = _CFG["github"]

GRID_W, FULL_W = 900, 1600


def tpl(name):
    with open(os.path.join(TPL, name)) as f:
        return f.read()


def fill(text, **subs):
    for k, v in subs.items():
        text = text.replace("{{%s}}" % k, str(v))
    return text


def write(rel_path, markup):
    path = os.path.join(ROOT, rel_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(markup)
    return rel_path


def page(out_rel, *, title, description, content, current="", main_class="",
         scripts="", bare=False):
    """Wrap page content in the shared shell. `out_rel` drives both the canonical URL
    and the ../ depth, so pages work over file:// and under any subdirectory."""
    depth = out_rel.count("/")
    root = "../" * depth
    url = SITE + "/" + out_rel.replace("index.html", "")

    nav = {k: "" for k in ("nav_photos", "nav_projects", "nav_resume", "nav_contact")}
    if current:
        nav["nav_" + current] = ' aria-current="page"'

    # content and scripts are substituted into the shell *after* its own {{root}} has
    # already been consumed, so resolve their tokens up front.
    # A bare page carries its own navigation, so the shared chrome is left out.
    head = "" if bare else fill(tpl("_masthead.html"), root=root, **nav)
    foot = "" if bare else fill(tpl("_footer.html"), root=root, email=EMAIL,
                                year=datetime.date.today().year)

    markup = fill(
        tpl("base.html"),
        title=title, description=description, canonical=url, site=SITE,
        root=root, masthead=head, footer=foot,
        content=fill(content, root=root, email=EMAIL),
        scripts=fill(scripts, root=root),
        main_class=main_class, email=EMAIL,
        year=datetime.date.today().year, **nav,
    )
    return write(out_rel, markup)


def alt_text(collection, photo):
    """Screen-reader text. There are no per-frame captions to draw on, so name the
    place and the position rather than inventing a description of the image."""
    return html.escape("%s — photograph %d of %d"
                       % (collection["title"], photo["n"] + 1, len(collection["photos"])))


def build_home(data):
    """Just a way in: a name and the places you can go. No masthead, no footer —
    the list is the navigation."""
    return page(
        "index.html",
        title="Daniel Goldberg",
        description="Photographer. Cities, light, and the people moving through them.",
        content=tpl("home.html"),
        main_class="menu-shell",
        bare=True,
    )


def build_photos_index(data):
    covers = []
    for c in data["collections"]:
        covers.append(
            '  <li class="cover"><figure style="margin:0">\n'
            '    <a href="{{root}}photos/%s/">\n'
            '      <img src="{{root}}img/covers/%s-w600.webp"\n'
            '           srcset="{{root}}img/covers/%s-w600.webp 600w, {{root}}img/covers/%s-w1200.webp 1200w"\n'
            '           sizes="(min-width: 64rem) 17rem, (min-width: 40rem) 45vw, 90vw"\n'
            '           width="%d" height="%d" alt="%s" loading="lazy" decoding="async">\n'
            '      <figcaption class="caps"><span class="place">%s</span>'
            '<span class="year">%d</span></figcaption>\n'
            "    </a>\n  </figure></li>"
            % (c["slug"], c["slug"], c["slug"], c["slug"],
               c["cover"]["w"], c["cover"]["h"], html.escape(c["title"]),
               html.escape(c["title"]), c["year"])
        )
    n_photos = sum(len(c["photos"]) for c in data["collections"])
    return page(
        "photos/index.html",
        title="Photos — Daniel Goldberg",
        description="Twelve collections, from Martha's Vineyard to Berlin. All available for print.",
        content=fill(tpl("photos.html"), covers="\n".join(covers),
                     n_collections=len(data["collections"]), n_photos=n_photos),
        current="photos",
    )


def build_gallery(data, i):
    cols = data["collections"]
    c = cols[i]
    shots = []
    for p in c["photos"]:
        shots.append(
            '  <button type="button" class="shot" style="--a:%s"'
            ' data-full="{{root}}img/photos/%s/%02d-w%d.webp" data-w="%d" data-h="%d">'
            '<img src="{{root}}img/photos/%s/%02d-w%d.webp" width="%d" height="%d"'
            ' alt="%s" loading="lazy" decoding="async"></button>'
            % (p["aspect"], c["slug"], p["n"], FULL_W, p["w"], p["h"],
               c["slug"], p["n"], GRID_W, p["grid_w"], p["grid_h"], alt_text(c, p))
        )

    def link(j, label):
        if not (0 <= j < len(cols)):
            return "<span></span>"
        return '<a href="{{root}}photos/%s/">%s %s</a>' % (
            cols[j]["slug"], label, html.escape(cols[j]["title"]))

    return page(
        "photos/%s/index.html" % c["slug"],
        title="%s %d — Daniel Goldberg" % (c["title"], c["year"]),
        description="%s, %d — %d photographs by Daniel Goldberg."
                    % (c["title"], c["year"], len(c["photos"])),
        content=fill(tpl("gallery.html"),
                     title=html.escape(c["title"]), year=c["year"], n=len(c["photos"]),
                     shots="\n".join(shots),
                     prev=link(i - 1, "←"), next=link(i + 1, "→")),
        current="photos",
        scripts='<script src="{{root}}assets/js/lightbox.js" defer></script>',
    )


def build_projects():
    path = os.path.join(ROOT, "data", "projects.json")
    projects = json.load(open(path)) if os.path.exists(path) else []
    if not projects:
        # The how-to is a note to Daniel, not copy for visitors — keep it in the source.
        body = (
            "  <!-- To fill this page in: add entries to data/projects.json (each takes\n"
            "       name, blurb, and optional url, repo, year), then run\n"
            "       python3 tools/build_pages.py -->\n"
            "  <p>Nothing published here yet — this is where code and side projects will live.</p>\n"
            '  <p>Everything I\'ve pushed publicly is on <a href="%s" rel="me noopener" target="_blank">GitHub</a>.</p>'
            % GITHUB
        )
    else:
        items = []
        for p in projects:
            links = []
            if p.get("url"):
                links.append('<a href="%s" rel="noopener" target="_blank">%s ↗</a>'
                             % (html.escape(p["url"]), html.escape(p.get("url_label", "Live"))))
            if p.get("repo"):
                links.append('<a href="%s" rel="noopener" target="_blank">Source ↗</a>'
                             % html.escape(p["repo"]))
            # A repo Daniel keeps private has no link worth offering — say so rather than
            # sending visitors to a 404.
            if not links and p.get("note"):
                links.append('<span class="muted">%s</span>' % html.escape(p["note"]))

            items.append(
                '    <article class="cv-entry">\n'
                "      <h3>%s</h3>\n"
                '      <span class="cv-meta">%s</span>\n'
                "      <p>%s</p>\n"
                '      <p class="project-links">%s</p>\n'
                "    </article>"
                % (html.escape(p["name"]), p.get("year", ""),
                   html.escape(p.get("blurb", "")), " · ".join(links))
            )
        body = "\n".join(items)

    return page(
        "projects/index.html",
        title="Projects — Daniel Goldberg",
        description="Code and side projects.",
        content=fill(tpl("projects.html"), projects=body),
        current="projects", main_class="wrap--prose",
    )


def build_static():
    return [
        build_projects(),
        page("resume/index.html", title="Résumé — Daniel Goldberg",
             description="Résumé and background for Daniel Goldberg.",
             content=tpl("resume.html"), current="resume", main_class="wrap--prose"),
        page("contact/index.html", title="Contact — Daniel Goldberg",
             description="Get in touch about prints, commissions, or anything else.",
             content=tpl("contact.html"), current="contact", main_class="wrap--prose"),
    ]


def build_meta(data, pages):
    urls = sorted({SITE + "/" + p.replace("index.html", "") for p in pages})
    write("sitemap.xml",
          '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join("  <url><loc>%s</loc></url>\n" % u for u in urls)
          + "</urlset>\n")
    write("robots.txt", "User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % SITE)
    write("favicon.svg",
          '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
          '<rect width="32" height="32" rx="4" fill="#17161a"/>'
          '<text x="16" y="22" font-family="system-ui,sans-serif" font-size="17"'
          ' font-weight="600" fill="#fbfaf9" text-anchor="middle">DG</text></svg>\n')


def main():
    data = json.load(open(os.path.join(ROOT, "data", "photos.json")))
    pages = [build_home(data), build_photos_index(data)]
    pages += [build_gallery(data, i) for i in range(len(data["collections"]))]
    pages += build_static()
    build_meta(data, pages)

    print("%d pages written:" % len(pages), file=sys.stderr)
    for p in pages:
        print("  " + p, file=sys.stderr)
    if re.fullmatch(r"https://github\.com/?", GITHUB):
        print("\nNOTE: GITHUB in tools/build_pages.py is still the bare github.com URL.",
              file=sys.stderr)


if __name__ == "__main__":
    main()
