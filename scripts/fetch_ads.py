#!/usr/bin/env python3
"""Fetch my publication list from NASA ADS and write data/publications.json.

Usage:
    ADS_API_TOKEN=xxxx python3 scripts/fetch_ads.py

Get a token at https://ui.adsabs.harvard.edu/user/settings/token and store it
as the repository secret ADS_API_TOKEN so the deploy workflow can use it.
The query, the regex that identifies me in author lists, and any records to
exclude live in data/ads.json. Without a token the script leaves the
committed publications.json untouched (so builds never break).
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, "data", "ads.json")
OUT = os.path.join(ROOT, "data", "publications.json")
API = "https://api.adsabs.harvard.edu/v1/search/query"
FIELDS = ("bibcode,title,author,author_count,year,pubdate,pub,volume,page,"
          "doi,identifier,citation_count,property,doctype")
SHOW_AUTHORS = 4  # authors listed before "+N others"


def short_name(full):
    """'Di Valentino, Eleonora' -> 'E. Di Valentino'."""
    if "," not in full:
        return full.strip()
    last, first = [p.strip() for p in full.split(",", 1)]
    initials = []
    for part in first.split():
        bits = [b for b in part.split("-") if b]
        initials.append("-".join(b[0] + "." if not b.endswith(".") else b for b in bits))
    return (" ".join(initials) + " " + last).strip()


def author_block(authors, total, me_re):
    me_idx = next((i for i, a in enumerate(authors) if me_re.search(a)), None)
    shown = list(range(min(SHOW_AUTHORS, len(authors))))
    if me_idx is not None and me_idx not in shown:
        shown.append(me_idx)
    out = [{"name": short_name(authors[i]), "me": i == me_idx,
            "gap": i == me_idx and i > SHOW_AUTHORS} for i in shown]
    return out, max(total - len(shown), 0), me_idx


def merge_duplicates(papers):
    """ADS sometimes keeps a preprint and its proceedings/journal version as
    separate records. Keep the published one, borrowing the arXiv id and the
    higher citation count from its twin."""
    def key(p):
        return re.sub(r"[^a-z0-9]", "", p["title"].lower())[:50]

    def rank(p):  # higher = better record to keep
        return (p["refereed"], not p["preprint"], p["citations"])

    merged = {}
    for p in papers:
        k = key(p)
        if k not in merged:
            merged[k] = p
            continue
        keep, other = sorted([merged[k], p], key=rank, reverse=True)
        keep["arxiv"] = keep["arxiv"] or other["arxiv"]
        keep["doi"] = keep["doi"] or other["doi"]
        keep["citations"] = max(keep["citations"], other["citations"])
        merged[k] = keep
    return list(merged.values())


def h_index(cites):
    cites = sorted(cites, reverse=True)
    return sum(1 for i, c in enumerate(cites, 1) if c >= i)


def main():
    token = os.environ.get("ADS_API_TOKEN") or os.environ.get("ADS_TOKEN")
    if not token:
        print("ADS_API_TOKEN not set: keeping existing data/publications.json")
        return 0
    cfg = json.load(open(CONFIG))
    me_re = re.compile(cfg["me"], re.I)

    params = urllib.parse.urlencode({"q": cfg["query"], "fl": FIELDS,
                                     "rows": 500, "sort": "date desc"})
    req = urllib.request.Request(f"{API}?{params}",
                                 headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            docs = json.load(r)["response"]["docs"]
    except Exception as exc:  # never break the build on a network hiccup
        print(f"ADS request failed ({exc}); keeping existing data", file=sys.stderr)
        return 0

    papers = []
    for d in docs:
        if d["bibcode"] in cfg["exclude_bibcodes"]:
            continue
        if d.get("doctype") in cfg["exclude_doctypes"]:
            continue
        authors = d.get("author") or []
        shown, others, me_idx = author_block(authors, d.get("author_count", len(authors)), me_re)
        arxiv = next((i.split(":", 1)[1] for i in d.get("identifier", [])
                      if i.lower().startswith("arxiv:")), None)
        props = d.get("property") or []
        pub = d.get("pub", "")
        papers.append({
            "title": (d.get("title") or [""])[0],
            "authors": shown,
            "others": others,
            "first_author": me_idx == 0,
            "year": int(d.get("year", 0)),
            "pub": pub,
            "volume": d.get("volume"),
            "page": (d.get("page") or [None])[0],
            "doi": (d.get("doi") or [None])[0],
            "arxiv": arxiv,
            "bibcode": d["bibcode"],
            "citations": d.get("citation_count", 0),
            "refereed": "REFEREED" in props,
            "preprint": pub.lower().startswith("arxiv"),
            "doctype": d.get("doctype"),
        })

    papers = merge_duplicates(papers)
    cites = [p["citations"] for p in papers]
    data = {
        "source": "NASA ADS",
        "updated": dt.date.today().isoformat(),
        "metrics": {
            "papers": len(papers),
            "refereed": sum(p["refereed"] for p in papers),
            "first_author": sum(p["first_author"] for p in papers),
            "citations": sum(cites),
            "h_index": h_index(cites),
        },
        "papers": papers,
    }
    with open(OUT, "w") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    print(f"Wrote {len(papers)} papers to {os.path.relpath(OUT, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
