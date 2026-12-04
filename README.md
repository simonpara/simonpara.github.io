# simonpara.github.io

Personal website of Simone Paradiso — <https://simonpara.github.io>

A tiny static site: one Python script (`build.py`, Jinja2 templates) and a
hand-written Material 3 stylesheet. No frameworks, no Ruby.

| What | Where |
| --- | --- |
| Page templates | `templates/` (`base.html` is the shared layout) |
| Site info (name, links, nav) | `data/site.yml` |
| CV (single source of truth) | `data/cv.yml` → `/cv/` |
| CV PDF | generated from `data/cv.yml` + ADS on every build (`templates/cv_pdf.html`) |
| Publications (auto-generated) | `data/publications.json` → `/publications/` |
| Papers highlighted on the home page | `data/selected.yml` (arXiv ids) |
| ADS query / exclusions | `data/ads.json` |
| Styles / JS | `assets/css/site.css`, `assets/js/site.js` |

## Local preview

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python build.py
.venv/bin/python -m http.server -d site 8000   # http://localhost:8000
```

## Publications from NASA ADS

`scripts/fetch_ads.py` (standard library only) queries the ADS API and rewrites
`data/publications.json`. The GitHub workflow runs it on every push and every
Monday, then builds and deploys the site.

One-time setup: create a token at <https://ui.adsabs.harvard.edu/user/settings/token>
and add it as a repository secret named `ADS_API_TOKEN`
(Settings → Secrets and variables → Actions). Without it, the committed JSON is used.
To run it locally: `ADS_API_TOKEN=... python3 scripts/fetch_ads.py`.

To drop a wrong match, add its bibcode to `exclude_bibcodes` in `data/ads.json`.

## Deployment

`.github/workflows/deploy.yml` builds `site/` and publishes it with GitHub Pages
(Settings → Pages → Source: **GitHub Actions**).
