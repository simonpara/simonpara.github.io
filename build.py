#!/usr/bin/env python3
"""Build the website into ./site from templates/ + data/ + assets/.

    python build.py                       # build
    python -m http.server -d site 8000    # preview at http://localhost:8000
"""
import datetime as dt
import json
import re
import shutil
import unicodedata
import urllib.parse
from itertools import groupby
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "site"

# page template -> output path (and URL)
PAGES = {
    "index.html": "/",
    "publications.html": "/publications/",
    "cv.html": "/cv/",
    "404.html": "/404.html",
}


def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def fmt_date(iso, fmt):
    d = dt.date.fromisoformat(iso)
    return d.strftime(fmt).replace(" 0", " ").lstrip("0")


def load():
    site = yaml.safe_load((DATA / "site.yml").read_text())
    cv = yaml.safe_load((DATA / "cv.yml").read_text())
    selected = yaml.safe_load((DATA / "selected.yml").read_text()) or []
    ads = json.loads((DATA / "ads.json").read_text())
    pubs = json.loads((DATA / "publications.json").read_text())

    papers = sorted(pubs["papers"], key=lambda p: -p["year"])
    by_arxiv = {p["arxiv"]: p for p in papers if p.get("arxiv")}
    query = urllib.parse.quote(ads["query"], safe="")
    return {
        "site": site,
        "cv": cv,
        "pubs": pubs,
        "papers_by_year": [(y, list(g)) for y, g in groupby(papers, key=lambda p: p["year"])],
        "selected": [by_arxiv[a] for a in selected if a in by_arxiv][:6],
        "ads_url": f"https://ui.adsabs.harvard.edu/search/q={query}&sort=date%20desc",
        "build_id": dt.datetime.now().strftime("%Y%m%d%H%M%S"),
        "year": dt.date.today().year,
    }


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "assets", OUT / "assets")

    env = Environment(loader=FileSystemLoader(ROOT / "templates"),
                      autoescape=select_autoescape(["html"]),
                      trim_blocks=True, lstrip_blocks=True)
    env.filters["slugify"] = slugify
    env.filters["date"] = fmt_date
    ctx = load()

    for tpl, url in PAGES.items():
        html = env.get_template(tpl).render(url=url, **ctx)
        dest = OUT / url.strip("/") if url.endswith(".html") else OUT / url.strip("/") / "index.html"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(html)

    base = ctx["site"]["url"].rstrip("/")
    urls = "".join(f"<url><loc>{base}{u}</loc></url>" for u in PAGES.values() if u != "/404.html")
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")
    (OUT / ".nojekyll").write_text("")
    print(f"Built {len(PAGES)} pages into {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
