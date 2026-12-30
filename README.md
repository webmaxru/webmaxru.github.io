# salnikov.no — computer-folders rebuild

Static site, **zero dependencies** (Python 3 stdlib only). Source here; `dist/` is the deployable site.

## Build & preview

```bash
python3 build.py                 # -> dist/
python3 tools/validate.py        # internal links, JSON-LD, JSON, sitemap, RSS
python3 -m http.server -d dist 8000   # http://localhost:8000
```

## Structure

| Path | What |
|---|---|
| `build.py` | The whole generator: pages, RSS, sitemap, robots, llms.txt, search index, presents map |
| `data/site.json` | Name, canonical URL, bio, sameAs |
| `data/projects.json` | Cards for builds / maintains / writes / experiments (name, url, source, description, tags, status) |
| `data/experiments-current-site.json` | The 5 Experimental projects from the previous site (merged into projects.json with finops/webiq/maskinporten) |
| `data/sessions.json` | 95 real Sessionize session titles + 7 past events (month/year; map pins only for known cities; no invented dates/mapping) |
| `data/cv.json` | CV for /works/ (public sources; title variants flagged in `_note`) |
| `posts/*.md` | Posts: frontmatter (`title`, `date`, `description`, `tags`) + Markdown subset (headings, lists, code, quotes, links, bold/italic) |
| `assets/style.css`, `assets/app.js` | Folder/desktop design; JS is progressive enhancement only |
| `tools/sessionize-export.py` | Sessions JSON ⇄ CSV / GeoJSON / iCal (also imports Sessionize-style JSON/CSV) |
| `tools/validate.py` | Post-build checks |

## URLs

`/` home folder grid · `/builds/` `/maintains/` `/writes/` `/presents/` `/experiments/` `/posts/` `/posts/<slug>/` `/works/` · `/feed.xml` `/sitemap.xml` `/robots.txt` `/llms.txt` `/data/*.json`

## Adding content

- **Card:** add an object to the right array in `data/projects.json`, rebuild.
- **Post:** drop `posts/YYYY-MM-DD-slug.md`, rebuild (page + RSS + sitemap + search index update).
- **Sessions:** `python3 tools/sessionize-export.py <export.json|csv> --to json -o data/sessions.json`, rebuild. Export anytime: `--to csv|geojson|ical`.
- **CV:** edit `data/cv.json`, rebuild.

## SEO / agent layer

Semantic HTML + landmarks, canonical, OpenGraph/Twitter (`summary_large_image`, 1200×630 per-page images), `rel=me` identity links, JSON-LD (`ProfilePage`+`Person` with `sameAs`, `WebSite`+`SearchAction`, `ItemList`, `Blog`/`BlogPosting`, session `Event`s), `llms.txt`, `robots.txt`, sitemap, agent-readable `/data/*.json` (incl. generated `search-index.json`, `sections.json`), works fully without JS.

**OG images:** `tools/make-og.py` (dev-only, needs Pillow) renders home/section/post cards to `assets/og/<slug>.png.b64`; `build.py` (stdlib) decodes them to `dist/assets/og/<slug>.png`. Re-run it after adding a post — a post without its own card falls back to the `posts` card.

**WebMCP:** declarative search form (`toolname`/`tooldescription`/`toolparamdescription`) on home + card sections; imperative tools in `assets/app.js` — `search_site`, `list_sections`, `get_sessions` — registered via `document.modelContext` with legacy `navigator.modelContext` fallback, feature-detected and silent where unsupported. Tools are read-only and fetch `/data/*.json`.

## Deploy to webmaxru.github.io (salnikov.no)

The repo `webmaxru/webmaxru.github.io` is a GitHub Pages user site; `dist/` already contains `CNAME` (`salnikov.no`) and `.nojekyll`.

Option A — manual: build, copy `dist/*` into the repo root, commit, push. Pages serves it; custom domain from `CNAME`.

Option B — Actions (recommended, used by the PR): this source lives at the repo root; `.github/workflows/pages.yml` builds it and preserves Launchpane:

```yaml
name: Deploy salnikov.no
on: { push: { branches: [master] }, workflow_dispatch: {} }
permissions: { contents: read, pages: write, id-token: write }
concurrency: { group: pages, cancel-in-progress: true }
jobs:
  build-deploy:
    runs-on: ubuntu-latest
    environment: { name: github-pages, url: "${{ steps.dep.outputs.page_url }}" }
    steps:
      - uses: actions/checkout@v4
      - uses: actions/checkout@v4
        with: { repository: webmaxru/Launchpane, path: launchpane }
      - run: python3 build.py && python3 tools/validate.py
      - run: |
          (cd launchpane && node scripts/build-site.mjs)
          mkdir -p dist/projects && cp -R launchpane/dist/site dist/projects/launchpane
      - uses: actions/upload-pages-artifact@v3
        with: { path: dist }
      - id: dep
        uses: actions/deploy-pages@v4
```

Then repo Settings → Pages → Source: **GitHub Actions**, Custom domain: `salnikov.no`, Enforce HTTPS. DNS at the registrar: apex `A` records to GitHub Pages (`185.199.108.153`, `.109.153`, `.110.153`, `.111.153`) or `ALIAS/ANAME` to `webmaxru.github.io`; `www` CNAME to `webmaxru.github.io`. Verify current Pages IPs in GitHub docs before changing DNS, and keep the old site live until the new deploy is verified.

⚠️ **Before launch / merge:**
- **`/agentprose/` path:** agentprose docs live at salnikov.no/agentprose/ as a separate GitHub Pages project site (webmaxru/agentprose) under this user site's custom domain — this build does **not** emit that path, and deploying this build does not replace it. Its cookieless PostHog must report to the AgentProse project (358745); it previously pointed at Is AI-Native (363537) via that repo's Actions variable, polluting isainative.dev analytics with salnikov.no/agentprose/* pageviews. This root build runs no analytics at all, and `tools/validate.py` fails if a PostHog script/token/proxy host appears in `dist/`.
- **Launchpane:** /builds/ card links `https://launchpane.salnikov.no` (source `webmaxru/Launchpane`).
- **nordlys/qravn domains:** cards use the brief domains `nordlys.salnikov.no` / `qravn.salnikov.no`; the previous site linked `nordlys.isainative.dev` / `qravn.isainative.dev`. Confirm canonical + DNS (ads.txt already anticipates nordlys.salnikov.no).
- **CV title variants** are flagged in `data/cv.json` `_note` (LinkedIn vs Sessionize vs site jobTitle) — Maxim to pick one wording.
- **Posts:** 14 LinkedIn newsletter editions are index pages linking to the originals (12 from the agentprose demo mirror + 2026-10-28 + 2026-12-28); full text stays on LinkedIn until an export/mirror source is chosen.
- **Checker:** isainative.dev baseline for the current site is 75/100; this build estimates ~91 on GitHub Pages. Literal 100 needs server behaviour Pages cannot provide (Markdown negotiation + Vary, Link headers, HSTS/security headers) and/or DNS-AID records + a WebMCP origin-trial token.
- OG image still absent (`summary` card, no image) — add if desired.