#!/usr/bin/env python3
"""Build the website into ./site from templates/ + data/ + assets/.

    python build.py                       # build (website + CV PDF)
    python build.py --no-pdf              # skip the PDF (faster)
    python -m http.server -d site 8000    # preview at http://localhost:8000

The CV PDF is printed from templates/cv_pdf.html with headless Chrome/Chromium.
It is never committed: every build regenerates it, replacing the previous one.
"""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import urllib.parse
from itertools import groupby
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "site"
CHROME_CANDIDATES = [
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]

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
        "papers": papers,
        "today": dt.date.today().isoformat(),
        "papers_by_year": [(y, list(g)) for y, g in groupby(papers, key=lambda p: p["year"])],
        "selected": [by_arxiv[a] for a in selected if a in by_arxiv],
        "ads_url": f"https://ui.adsabs.harvard.edu/search/q={query}&sort=date%20desc",
        "build_id": dt.datetime.now().strftime("%Y%m%d%H%M%S"),
        "year": dt.date.today().year,
    }


def find_chrome():
    for c in [os.environ.get("CHROME")] + CHROME_CANDIDATES:
        if c and (shutil.which(c) or Path(c).exists()):
            return shutil.which(c) or c
    return None


def build_pdf(env, ctx):
    """Render the print template and turn it into the CV PDF with headless Chrome."""
    dest = OUT / ctx["site"]["author"]["cv_pdf"].lstrip("/")
    chrome = find_chrome()
    if not chrome:
        if os.environ.get("CI"):
            sys.exit("Chrome/Chromium not found: cannot build the CV PDF")
        print("! Chrome not found: skipping the CV PDF (set CHROME=/path/to/chrome)")
        return
    photo = ROOT / ctx["site"]["author"]["photo"].lstrip("/")
    html = env.get_template("cv_pdf.html").render(photo_uri=photo.as_uri(), **ctx)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "cv.html"
        src.write_text(html)
        subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu",
                        "--no-pdf-header-footer", "--virtual-time-budget=15000",
                        f"--user-data-dir={tmp}/profile",
                        f"--print-to-pdf={dest}", src.as_uri()],
                       check=True, capture_output=True, timeout=180)
    print(f"Built CV PDF: {dest.relative_to(ROOT)} ({dest.stat().st_size // 1024} KB)")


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
    if "--no-pdf" not in sys.argv:
        build_pdf(env, ctx)


if __name__ == "__main__":
    main()
