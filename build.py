#!/usr/bin/env python3
"""salnikov.no static builder — Python 3 stdlib only, no dependencies.

Reads  data/*.json + posts/*.md + assets/
Writes dist/  (deployable as-is to GitHub Pages / any static host)

Usage: python3 build.py [--out dist] [--base https://salnikov.no]
"""
import argparse, base64, hashlib, html, json, re, shutil, sys
from datetime import date
from email.utils import format_datetime
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape as xesc

ROOT = Path(__file__).resolve().parent
SECTIONS = [
    ("builds", "Products that are live", "Things I built and shipped — calculators, scanners and sites people (and agents) use."),
    ("maintains", "Open source I keep alive", "Agent skill sets, awesome lists and libraries I maintain in the open."),
    ("writes", "Books", "Books on AI agents and the web. Read free online; the WebMCP book also sells as PDF/EPUB."),
    ("presents", "Talks & sessions", "Where I have presented — map, list, and machine-readable session data."),
    ("experiments", "The lab bench", "Experiments and prototypes. Some graduate to builds/; most teach me something and stay here."),
    ("posts", "Posts", "Notes on agent-ready websites, WebMCP, APM and AI-native development."),
    ("works", "CV", "Work history, skills and links — the structured version."),
]
COLORS = {"builds": "#ffcf4d", "maintains": "#7dd3a8", "writes": "#f9a8c9",
          "presents": "#93b8ff", "experiments": "#c4b5fd", "posts": "#fda4af", "works": "#fcd34d"}

def esc(s): return html.escape(str(s), quote=True)
def load(p): return json.loads((ROOT / p).read_text(encoding="utf-8"))

# ---------- tiny Markdown (headings, lists, code, quote, links, bold/italic) --
def md_inline(s):
    s = esc(s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+|/[^)\s]*)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", s)
    return s

def md_to_html(md):
    out, para, lst, code = [], [], None, None
    def flush_para():
        if para: out.append(f"<p>{md_inline(' '.join(para))}</p>"); para.clear()
    def flush_list():
        nonlocal lst
        if lst: out.append(f"</{lst}>"); lst = None
    for line in md.splitlines():
        if code is not None:
            if line.startswith("```"): out.append("</code></pre>"); code = None
            else: out.append(esc(line))
            continue
        if line.startswith("```"):
            flush_para(); flush_list(); out.append("<pre><code>"); code = True; continue
        m = re.match(r"(#{1,4})\s+(.*)", line)
        if m:
            flush_para(); flush_list(); n = len(m.group(1)) + 1
            out.append(f"<h{n}>{md_inline(m.group(2))}</h{n}>"); continue
        if re.match(r"\s*[-*]\s+", line) or re.match(r"\s*\d+\.\s+", line):
            flush_para(); kind = "ol" if re.match(r"\s*\d+\.", line) else "ul"
            if lst != kind: flush_list(); out.append(f"<{kind}>"); lst = kind
            out.append(f"<li>{md_inline(re.sub(r'^\\s*(?:[-*]|\\d+\\.)\\s+', '', line))}</li>"); continue
        if line.startswith("> "):
            flush_para(); flush_list()
            out.append(f"<blockquote><p>{md_inline(line[2:])}</p></blockquote>"); continue
        if re.match(r"^-{3,}$", line.strip()):
            flush_para(); flush_list(); out.append("<hr>"); continue
        if not line.strip(): flush_para(); flush_list(); continue
        para.append(line.strip())
    flush_para(); flush_list()
    if code is not None: out.append("</code></pre>")
    return "\n".join(out)

def parse_post(path):
    text = path.read_text(encoding="utf-8")
    meta, body = {}, text
    if text.startswith("---"):
        _, fm, body = text.split("---", 2)
        for line in fm.strip().splitlines():
            if ":" in line:
                k, v = line.split(":", 1); meta[k.strip()] = v.strip()
    slug = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", path.stem)
    meta.setdefault("title", slug.replace("-", " ").title())
    meta.setdefault("date", "1970-01-01"); meta.setdefault("description", "")
    meta["tags"] = [t.strip() for t in meta.get("tags", "").split(",") if t.strip()]
    meta["slug"] = slug; meta["html"] = md_to_html(body.strip())
    meta["text"] = re.sub(r"\s+", " ", re.sub(r"[#>*`\-]", " ", body)).strip()
    return meta

# ---------- page shell -------------------------------------------------------
class Site:
    def __init__(self, base, out):
        self.base, self.out = base.rstrip("/"), out
        self.cfg = load("data/site.json"); self.pages = []  # (path, lastmod)
    def url(self, path): return self.base + path
    def write(self, rel, content, lastmod=None):
        p = self.out / rel; p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        if rel.endswith("index.html"):  # Markdown twin, advertised via rel=alternate
            text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", content, flags=re.S)
            m = re.search(r"<main[^>]*>(.*?)</main>", text, flags=re.S)
            text = m.group(1) if m else text
            # Keep heading structure in the twin (# .. ######); stripping the
            # tags alone left plain text with no heading at all.
            def heading(mm):
                inner = html.unescape(re.sub(r"<[^>]+>", " ", mm.group(2)))
                return ("\n\n" + "#" * int(mm.group(1)) + " "
                        + re.sub(r"\s+", " ", inner).strip() + "\n\n")
            text = re.sub(r"<h([1-6])[^>]*>(.*?)</h\1>", heading, text, flags=re.S)
            text = re.sub(r"</(p|li|tr|div|section|article)>", "\n\n", text)
            text = re.sub(r"<[^>]+>", " ", text)
            text = html.unescape(re.sub(r"[ \t]+", " ", text))
            text = "\n".join(l.strip() for l in text.splitlines())
            text = re.sub(r"\n{3,}", "\n\n", text).strip()
            # The kicker line precedes <h1> in the HTML; a Markdown twin
            # starts with its H1, so hoist that block to the top.
            blocks = text.split("\n\n")
            for i, block in enumerate(blocks):
                if block.startswith("# "):
                    if i: blocks.insert(0, blocks.pop(i))
                    break
            text = "\n\n".join(blocks)
            (p.parent / "index.md").write_text(text + "\n", encoding="utf-8")
        if rel.endswith("index.html"):
            self.pages.append(("/" + str(Path(rel).parent).replace(".", "").strip("/") + ("/" if str(Path(rel).parent) != "." else ""), lastmod))
    def og_url(self, slug):
        # Per-page image if generated (tools/make-og.py), else the section/home card.
        if not (ROOT / "assets" / "og" / f"{slug}.png.b64").is_file():
            slug = "posts" if slug.startswith("post-") else "home"
        return f"{self.base}/assets/og/{slug}.png"
    def shell(self, *, path, title, desc, body, crumbs, status, jsonld, og_type="website",
              extra_head="", og_image="home", article=None):
        nav = "".join(f'<a href="/{s}/"{" aria-current=\"page\"" if path == f"/{s}/" else ""}>{s}/</a>'
                      for s, _, _ in SECTIONS)
        crumb = " / ".join(f'<a href="{u}">{esc(t)}</a>' if u else esc(t) for t, u in crumbs)
        ld = "\n".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in jsonld)
        og_img, og_alt = self.og_url(og_image), f"{title} — salnikov.no"
        rel_me = "".join(f'<link rel="me" href="{esc(u)}">\n' for u in self.cfg.get("relMe", []))
        profile_meta = ("""<meta property="profile:first_name" content="Maxim">
<meta property="profile:last_name" content="Salnikov">
<meta property="profile:username" content="webmaxru">
""" if og_type == "profile" else "")
        article_meta = ""
        if article:
            article_meta = (f'<meta property="article:author" content="{self.base}/">\n'
                            f'<meta property="article:published_time" content="{article["date"]}T00:00:00+00:00">\n'
                            + "".join(f'<meta property="article:tag" content="{esc(t)}">\n'
                                      for t in article.get("tags", [])))
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="author" content="Maxim Salnikov">
<meta name="theme-color" content="#ffcf4d">
<link rel="canonical" href="{self.url(path)}">
{rel_me}<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="salnikov.no">
<meta property="og:locale" content="en_US">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{self.url(path)}">
<meta property="og:image" content="{og_img}">
<meta property="og:image:secure_url" content="{og_img}">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(og_alt)}">
{profile_meta}{article_meta}<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@webmaxru">
<meta name="twitter:creator" content="@webmaxru">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{og_img}">
<meta name="twitter:image:alt" content="{esc(og_alt)}">
<link rel="alternate" type="application/rss+xml" title="salnikov.no posts" href="/feed.xml">
{f'<link rel="alternate" type="text/markdown" href="{path}index.md">' if path.endswith("/") else ""}
<link rel="privacy-policy" href="/privacy/">
<link rel="terms-of-service" href="/terms/">
<link rel="describedby" type="text/plain" href="/llms.txt">
<link rel="sitemap" type="application/xml" href="/sitemap.xml">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; base-uri 'self'">
<meta name="referrer" content="strict-origin-when-cross-origin">
<link rel="stylesheet" href="/assets/style.css">
{extra_head}<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 80'%3E%3Cpath d='M4 14a8 8 0 0 1 8-8h26l10 12h40a8 8 0 0 1 8 8v40a8 8 0 0 1-8 8H12a8 8 0 0 1-8-8z' fill='%23ffcf4d' stroke='%2317202b' stroke-width='5'/%3E%3C/svg%3E">
{ld}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="menubar">
<a class="brand" href="/">⌂ salnikov.no</a>
<nav aria-label="Sections">{nav}</nav>
<span class="clock" data-clock aria-hidden="true"></span>
</header>
<div class="wrap">
<div class="window">
<div class="titlebar" aria-hidden="true"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span><span class="path">~/maxim{crumb}</span></div>
<main id="main" class="window-body">
{body}
</main>
<div class="statusbar"><span>{esc(status)}</span><span>no JS required</span><span><a href="/llms.txt">llms.txt</a></span><span><a href="/data/search-index.json">data/</a></span></div>
</div>
</div>
<footer class="site">
<span>© {date.today().year} Maxim Salnikov</span>
<a href="https://github.com/webmaxru" rel="me">GitHub</a>
<a href="https://x.com/webmaxru" rel="me">X</a>
<a href="https://dev.to/webmaxru" rel="me">dev.to</a>
<a href="https://isainative.substack.com/" rel="me">Substack</a>
<a href="mailto:{esc(self.cfg['email'])}">{esc(self.cfg['email'])}</a>
<a href="/feed.xml">RSS</a><a href="/sitemap.xml">Sitemap</a><a href="/privacy/">Privacy</a><a href="/terms/">Terms</a>
</footer>
<script src="/assets/app.js" defer></script>
</body>
</html>
"""
    def person_ld(self, og_image="home", context=True):
        person = {"@type": "Person", "name": self.cfg["name"], "alternateName": "webmaxru",
                  "givenName": "Maxim", "familyName": "Salnikov",
                  "url": self.base + "/", "email": "mailto:" + self.cfg["email"],
                  "image": self.og_url(og_image),
                  "jobTitle": self.cfg["jobTitle"], "description": self.cfg["description"],
                  "sameAs": self.cfg["sameAs"], "knowsAbout": self.cfg["knowsAbout"]}
        return {"@context": "https://schema.org", **person} if context else person
    def profile_ld(self, path, og_image):
        return {"@context": "https://schema.org", "@type": "ProfilePage",
                "name": f"{self.cfg['name']} — salnikov.no", "url": self.base + path,
                "image": self.og_url(og_image), "dateModified": date.today().isoformat(),
                "mainEntity": self.person_ld(og_image, context=False)}
    def website_ld(self):
        return {"@context": "https://schema.org", "@type": "WebSite", "name": "salnikov.no",
                "url": self.base + "/", "author": {"@type": "Person", "name": self.cfg["name"]},
                # schema.org SearchAction: `query` is the defined property
                # (Google's old `query-input` is not in the schema.org vocabulary).
                "potentialAction": {"@type": "SearchAction",
                                    "target": {"@type": "EntryPoint",
                                               "urlTemplate": self.base + "/?query={query}"},
                                    "query": "required name=query"}}

def folder_svg(color):
    return (f'<svg viewBox="0 0 100 80" role="img" aria-hidden="true">'
            f'<path d="M4 16a8 8 0 0 1 8-8h24l10 12h42a8 8 0 0 1 8 8v38a8 8 0 0 1-8 8H12a8 8 0 0 1-8-8z" fill="{color}" stroke="#17202b" stroke-width="3.5"/>'
            f'<path d="M4 30h92" stroke="#17202b" stroke-width="3.5" opacity=".35"/></svg>')

ISBN_FORMATS = [("epub", "EPUB"), ("pdf", "PDF"), ("softcover", "Softcover"), ("hardcover", "Hardcover")]

def isbn_text(c):
    return " · ".join(f"{label} ISBN {c['isbn'][k]}" for k, label in ISBN_FORMATS if c.get("isbn", {}).get(k))

def card_html(c):
    tags = "".join(f'<span class="tag">{esc(t)}</span>' for t in c.get("tags", []))
    src = f'<a href="{esc(c["source"])}" rel="noopener">source ↗</a>' if c.get("source") and c["source"] != c["url"] else ""
    isbn = f'<p class="isbn">{esc(isbn_text(c))}</p>' if c.get("isbn") else ""
    return f"""<li class="card" data-card>
<h3><a href="{esc(c['url'])}" rel="noopener">{esc(c['name'])}</a></h3>
<p>{esc(c['description'])}</p>{isbn}
<div class="meta"><span class="status">{esc(c.get('status',''))}</span>{tags}</div>
<div class="links"><a href="{esc(c['url'])}" rel="noopener">open ↗</a>{src}</div>
</li>"""

def itemlist_ld(site, name, cards):
    return {"@context": "https://schema.org", "@type": "ItemList", "name": name,
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": c["name"], "url": c["url"]}
                                for i, c in enumerate(cards)]}

def books_ld(site, cards):
    # Book + one BookEdition per format, each carrying its own ISBN.
    fmt = {"epub": "https://schema.org/EBook", "pdf": "https://schema.org/EBook",
           "softcover": "https://schema.org/Paperback", "hardcover": "https://schema.org/Hardcover"}
    books = []
    for c in cards:
        book = {"@type": "Book", "name": c["name"], "url": c["url"],
                "description": c["description"],
                "author": {"@type": "Person", "name": site.cfg["name"], "url": site.base + "/"},
                "publisher": {"@type": "Organization", "name": "Future Skills by Maxim Salnikov"}}
        if c.get("isbn"):
            book["isbn"] = c["isbn"]["epub"]
            book["workExample"] = [
                {"@type": "BookEdition", "name": f"{c['name']} ({label})",
                 "isbn": c["isbn"][k], "bookFormat": fmt[k], "url": c["url"]}
                for k, label in ISBN_FORMATS if c["isbn"].get(k)]
        books.append(book)
    return {"@context": "https://schema.org", "@type": "ItemList", "name": "Books by Maxim Salnikov",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": b}
                                for i, b in enumerate(books)]}

def search_form(action="/"):
    # Declarative WebMCP: a real form humans can submit; agents that support
    # declarative tools read toolname/tooldescription + named inputs.
    return f"""<form class="search" action="{action}" method="get" role="search"
 toolname="search_site_form" tooldescription="Search Maxim Salnikov's projects, books, experiments and posts on salnikov.no">
<label class="skip" for="q">Search this site</label>
<input id="q" type="search" name="query" placeholder="Search builds, books, posts…" data-filter
 toolparamdescription="Words to search for, e.g. webmcp or birthday" autocomplete="off">
<button type="submit">Search</button>
</form>"""

# ---------- presents map (static SVG, equirectangular) ----------------------
def world_map(sessions):
    W, H = 960, 480
    def xy(lat, lon): return (lon + 180) / 360 * W, (90 - lat) / 180 * H
    grat = []
    for lon in range(-180, 181, 30):
        x, _ = xy(0, lon); grat.append(f'<line x1="{x:.0f}" y1="0" x2="{x:.0f}" y2="{H}" stroke="#b9cdea" stroke-width="1"/>')
    for lat in range(-60, 91, 30):
        _, y = xy(lat, 0); grat.append(f'<line x1="0" y1="{y:.0f}" x2="{W}" y2="{y:.0f}" stroke="#b9cdea" stroke-width="1"/>')
    # crude continent dot-field: landmass hint boxes sampled as dots (decorative)
    land = [(-168, 66, -55, 72), (-125, 25, -66, 50), (-80, -55, -35, 10), (-18, 36, 45, 70),
            (-18, -35, 52, 36), (45, 5, 180, 77), (95, -45, 155, -10), (112, -39, 154, -11)]
    dots = []
    for lon in range(-178, 180, 6):
        for lat in range(-58, 84, 6):
            if any(a <= lon <= c and b <= lat <= d for a, b, c, d in land):
                x, y = xy(lat, lon)
                dots.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="2.6" fill="#9db9dd"/>')
    pins, seen = [], {}
    for s in sessions:
        key = (round(s["lat"], 1), round(s["lon"], 1)); seen[key] = seen.get(key, 0) + 1
    for s in sessions:
        x, y = xy(s["lat"], s["lon"])
        label = f'{s["city"]}, {s["country"]}'
        pins.append(f'<g><title>{esc(s["title"])} — {esc(label)}</title>'
                    f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8" fill="#e85d8a" stroke="#17202b" stroke-width="2.5"/>'
                    f'<text x="{x + 12:.1f}" y="{y + 4:.1f}" font-size="15" font-weight="700" fill="#17202b">{esc(s["city"])}</text></g>')
    return (f'<svg class="map" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="World map with {len(sessions)} presentation locations: '
            f'{esc(", ".join(sorted({s["city"] for s in sessions})))}">'
            + "".join(grat) + "".join(dots) + "".join(pins) + "</svg>")

# ---------- build ------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="dist")
    ap.add_argument("--base", default=None); a = ap.parse_args()
    out = (ROOT / a.out).resolve()
    cfg = load("data/site.json"); base = a.base or cfg["url"]
    if out.exists(): shutil.rmtree(out)
    out.mkdir(parents=True)
    site = Site(base, out); today = date.today().isoformat()
    projects, sessions, cv = load("data/projects.json"), load("data/sessions.json"), load("data/cv.json")
    posts = sorted((parse_post(p) for p in (ROOT / "posts").glob("*.md")),
                   key=lambda p: p["date"], reverse=True)

    # assets + agent-readable data (copied verbatim, plus generated indexes)
    shutil.copytree(ROOT / "assets", out / "assets",
                    ignore=shutil.ignore_patterns("og"))
    og_out = out / "assets" / "og"; og_out.mkdir(parents=True)
    for b64 in sorted((ROOT / "assets" / "og").glob("*.png.b64")):
        (og_out / b64.name[:-4]).write_bytes(base64.b64decode(b64.read_text(encoding="ascii")))
    (out / "data").mkdir()
    for f in (ROOT / "data").glob("*.json"):
        shutil.copy(f, out / "data" / f.name)
    sections_json = {"sections": [{"name": s, "url": f"{base}/{s}/", "description": d}
                                  for s, _, d in SECTIONS]}
    (out / "data/sections.json").write_text(json.dumps(sections_json, indent=2), encoding="utf-8")
    index = []
    for s, _, _ in SECTIONS:
        for c in projects.get(s, []):
            item = {"title": c["name"], "description": c["description"],
                    "url": c["url"], "section": s, "tags": c.get("tags", [])}
            if c.get("isbn"): item["isbn"] = c["isbn"]
            index.append(item)
    for p in posts:
        index.append({"title": p["title"], "description": p["description"],
                      "url": f"{base}/posts/{p['slug']}/", "section": "posts", "tags": p["tags"]})
    (out / "data/search-index.json").write_text(
        json.dumps({"generated": today, "items": index}, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    (out / "CNAME").write_text("salnikov.no\n", encoding="utf-8")

    # home — folder grid
    folders = "".join(
        f'<li><a class="folder" href="/{s}/">{folder_svg(COLORS[s])}'
        f'<span class="fname">{s}/</span><span class="fdesc">{esc(d)}</span></a></li>'
        for s, d, _ in SECTIONS)
    featured = [projects["builds"][3], projects["maintains"][5], projects["writes"][0]]
    body = f"""<p class="kicker">~/maxim — home folder</p>
<h1>Maxim Salnikov</h1>
<p class="lede">I build agent-ready websites, maintain open-source agent skills, write books on AI agents and the web, and present on WebMCP. Everything lives in a folder:</p>
{search_form()}
<ul class="folders">{folders}</ul>
<h2>Start here</h2>
<ul class="cards">{''.join(card_html(c) for c in featured)}</ul>
<p>Agents: read <a href="/llms.txt">llms.txt</a>, browse <a href="/data/search-index.json">/data/</a>, or call this site's WebMCP tools (<code>search_site</code>, <code>list_sections</code>, <code>get_sessions</code>).</p>"""
    site.write("index.html", site.shell(path="/", title=cfg["title"], desc=cfg["description"],
               body=body, crumbs=[("", "")], status=f"{len(SECTIONS)} folders · {len(index)} indexed items",
               og_type="profile", og_image="home",
               jsonld=[site.profile_ld("/", "home"), site.website_ld()]), today)

    # card sections
    for s, short, long in SECTIONS:
        if s in ("presents", "posts", "works"): continue
        cards = projects.get(s, [])
        extra = ""
        body = f"""<p class="kicker">~/{s}</p><h1>{s}/</h1><p class="lede">{esc(long)}</p>
{search_form(f'/{s}/')}<p data-filter-count aria-live="polite">{len(cards)} items</p>
<ul class="cards">{''.join(card_html(c) for c in cards)}</ul>{extra}"""
        extra_head = "".join(
            f'<meta name="citation_isbn" content="{c["isbn"][k]}">\n'
            for c in cards for k, _ in ISBN_FORMATS if c.get("isbn", {}).get(k)) if s == "writes" else ""
        site.write(f"{s}/index.html", site.shell(
            path=f"/{s}/", title=f"{s}/ — Maxim Salnikov", desc=long, body=body,
            crumbs=[(s, None)], status=f"{len(cards)} items in {s}/", extra_head=extra_head,
            og_image=s,
            jsonld=[books_ld(site, cards) if s == "writes"
                    else itemlist_ld(site, f"Maxim Salnikov — {s}", cards)]), today)

    # presents — 95 Sessionize session titles + 7 past events (no invented dates/coords)
    sess = sessions["sessions"]; events = sessions.get("events", [])
    ev_rows = "".join(f'<tr><td>{esc(x["when"])}</td><td>{esc(x["name"])}</td>'
                      f'<td>{esc(x.get("city",""))}{", " + esc(x["country"]) if x.get("country") else ""}</td></tr>'
                      for x in events)
    sess_items = "".join(f'<li>{esc(x["title"])} <span class="tag">{esc(x["type"])}</span></li>' for x in sess)
    body = f"""<p class="kicker">~/presents</p><h1>presents/</h1>
<p class="lede">{len(sess)} session titles in the repertoire and {len(events)} past events, from <a href="https://sessionize.com/maxim-salnikov/" rel="noopener">Sessionize</a>. Sessionize publishes no session-to-event mapping, exact dates or planned events, so none are invented here. Data: <a href="/data/sessions.json">sessions.json</a> — export with <code>tools/sessionize-export.py</code>.</p>
{world_map([{**x, "title": x["name"]} for x in events if "lat" in x])}
<h2>Past events</h2>
<table><caption class="skip">Past events</caption>
<thead><tr><th scope="col">When</th><th scope="col">Event</th><th scope="col">Place</th></tr></thead>
<tbody>{ev_rows}</tbody></table>
<h2>Session repertoire ({len(sess)})</h2>
<ul class="postlist">{sess_items}</ul>"""
    site.write("presents/index.html", site.shell(
        path="/presents/", title="presents/ — Maxim Salnikov",
        desc="Maxim Salnikov's talks: 95 Sessionize session titles, 7 past events, map and machine-readable data.",
        body=body, crumbs=[("presents", None)], status=f"{len(sess)} sessions · {len(events)} events",
        og_image="presents",
        jsonld=[{"@context": "https://schema.org", "@type": "ItemList", "name": "Presentation sessions",
                 "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": x["title"],
                                      "url": x["url"]} for i, x in enumerate(sess)]},
                {"@context": "https://schema.org", "@type": "ItemList", "name": "Past events",
                 "itemListElement": [{"@type": "ListItem", "position": i + 1,
                                      "item": {"@type": "Event", "name": x["name"], "startDate": x["month"],
                                               "location": {"@type": "Place", "name": x.get("where") or x.get("city", "")},
                                               "performer": {"@type": "Person", "name": cfg["name"]}}}
                                     for i, x in enumerate(events)]}]), today)

    # posts index + pages
    items = "".join(f'<li><time datetime="{p["date"]}">{p["date"]}</time> '
                    f'<h3><a href="/posts/{p["slug"]}/">{esc(p["title"])}</a></h3>'
                    f'<p>{esc(p["description"])}</p></li>' for p in posts)
    body = f"""<p class="kicker">~/posts</p><h1>posts/</h1>
<p class="lede">Markdown in <code>posts/</code>, HTML out. Subscribe via <a href="/feed.xml">RSS</a>.</p>
<ul class="postlist">{items}</ul>"""
    site.write("posts/index.html", site.shell(
        path="/posts/", title="posts/ — Maxim Salnikov",
        desc="Posts by Maxim Salnikov on agent-ready websites, WebMCP, APM and AI-native development.",
        body=body, crumbs=[("posts", None)], status=f"{len(posts)} posts", og_image="posts",
        jsonld=[{"@context": "https://schema.org", "@type": "Blog", "name": "salnikov.no posts",
                 "url": base + "/posts/", "author": {"@type": "Person", "name": cfg["name"]},
                 "blogPost": [{"@type": "BlogPosting", "headline": p["title"],
                               "datePublished": p["date"], "url": f'{base}/posts/{p["slug"]}/'}
                              for p in posts]}]), today)
    for p in posts:
        body = f"""<article class="post"><p class="kicker">~/posts/{p['slug']}.md</p>
<h1>{esc(p['title'])}</h1>
<p><time datetime="{p['date']}">{p['date']}</time> · Maxim Salnikov · {' '.join(f'<span class="tag">{esc(t)}</span>' for t in p['tags'])}</p>
{p['html']}
<p><a href="/posts/">← all posts</a></p></article>"""
        site.write(f"posts/{p['slug']}/index.html", site.shell(
            path=f"/posts/{p['slug']}/", title=f"{p['title']} — Maxim Salnikov",
            desc=p["description"] or p["title"], body=body,
            crumbs=[("posts", "/posts/"), (p["slug"], None)], status=f"posts/{p['slug']}",
            og_type="article", og_image=f"post-{p['slug']}",
            article={"date": p["date"], "tags": p["tags"]},
            jsonld=[{"@context": "https://schema.org", "@type": "BlogPosting",
                     "headline": p["title"], "description": p["description"],
                     "datePublished": p["date"], "url": f"{base}/posts/{p['slug']}/",
                     "mainEntityOfPage": f"{base}/posts/{p['slug']}/",
                     "image": site.og_url(f"post-{p['slug']}"),
                     "author": {"@type": "Person", "name": cfg["name"], "url": base + "/",
                                "alternateName": "webmaxru", "sameAs": cfg["sameAs"]},
                     "keywords": ", ".join(p["tags"])}]), p["date"])

    # works / CV
    def timeline(rows):
        return '<ul class="timeline">' + "".join(
            f'<li><h3>{esc(r["title"] + " — " if r.get("title") else "")}{esc(r["org"])}</h3>'
            f'<p><time>{esc(r["start"])}</time> – <time>{esc(r["end"])}</time></p>'
            + (f'<p>{esc(r["summary"])}</p>' if r.get("summary") else "")
            + ("<ul>" + "".join(f"<li>{esc(h)}</li>" for h in r.get("highlights", [])) + "</ul>"
               if r.get("highlights") else "") + "</li>" for r in rows) + "</ul>"
    body = f"""<p class="kicker">~/works</p><h1>works/</h1>
<p class="lede">{esc(cv['headline'])}</p>
<p>Machine-readable copy: <a href="/data/cv.json">/data/cv.json</a>.</p>
<h2>Experience</h2>{timeline(cv['roles'])}
<h2>Education</h2>{timeline(cv['education'])}
<h2>Community</h2><ul>{''.join(f'<li>{esc(x)}</li>' for x in cv.get('community', []))}</ul>
<h2>Skills</h2><p>{' '.join(f'<span class="tag">{esc(s)}</span>' for s in cv['skills'])}</p>
<h2>Links</h2><ul>{''.join(f'<li><a href="{esc(l["url"])}">{esc(l["label"])}</a></li>' for l in cv['links'])}</ul>"""
    site.write("works/index.html", site.shell(
        path="/works/", title="works/ — Maxim Salnikov CV",
        desc="Maxim Salnikov's CV: experience, education, skills and links.",
        body=body, crumbs=[("works", None)], status="CV", og_type="profile", og_image="works",
        jsonld=[site.profile_ld("/works/", "works")]), today)

    site.write("privacy/index.html", site.shell(
        path="/privacy/", title="privacy/ — salnikov.no",
        desc="Privacy on salnikov.no: a static site, no cookies, no tracking in this build.",
        body=f"""<p class="kicker">~/privacy</p><h1>privacy/</h1>
<p class="lede">This is a static site. This build sets no cookies and runs no analytics or tracking scripts; the only JavaScript enhances search and registers read-only WebMCP tools.</p>
<p>Hosting (GitHub Pages) may log requests under its own policy. Links to other sites (books, Gumroad, LinkedIn, project subdomains) are governed by those sites' policies.</p>
<p>Contact: <a href="mailto:{esc(cfg['email'])}">{esc(cfg['email'])}</a>. Security contact: <a href="/.well-known/security.txt">security.txt</a>.</p>""",
        crumbs=[("privacy", None)], status="privacy", jsonld=[]), today)

    site.write("terms/index.html", site.shell(
        path="/terms/", title="terms/ — salnikov.no",
        desc="Terms for salnikov.no: a personal static site, content as-is, external services under their own terms.",
        body=f"""<p class="kicker">~/terms</p><h1>terms/</h1>
<p class="lede">salnikov.no is Maxim Salnikov's personal site. Content here is provided as-is, for information; it is not professional advice, and it may change or disappear without notice.</p>
<p>Books, tools and services linked from here are governed by their own terms — for example, purchases run through Gumroad under Gumroad's terms, and open-source projects under the licence in each repository. Nothing on this site grants a licence to its content beyond what a linked repository or book page states.</p>
<p>Agents are welcome: see <a href="/llms.txt">llms.txt</a> and <a href="/robots.txt">robots.txt</a> for the machine-readable map and crawler policy. Privacy is covered in <a href="/privacy/">privacy/</a>.</p>
<p>Contact: <a href="mailto:{esc(cfg['email'])}">{esc(cfg['email'])}</a>.</p>""",
        crumbs=[("terms", None)], status="terms", jsonld=[]), today)

    # 404, RSS, sitemap, robots, llms.txt
    site.write("404.html", site.shell(path="/404.html", title="404 — salnikov.no",
               desc="That file is not in this folder.", crumbs=[("404", None)], status="not found",
               jsonld=[], body='<h1>404 — no such file</h1><p class="lede">That path is not in this folder. '
               'Try the <a href="/">home folder</a>.</p>' + "".join(
                   f'<p><a href="/{s}/">{s}/</a></p>' for s, _, _ in SECTIONS)))
    rss_items = "".join(f"""<item><title>{xesc(p['title'])}</title>
<link>{base}/posts/{p['slug']}/</link><guid>{base}/posts/{p['slug']}/</guid>
<description>{xesc(p['description'])}</description>
<pubDate>{format_datetime(datetime.fromisoformat(p['date']).replace(tzinfo=timezone.utc))}</pubDate></item>\n"""
                        for p in posts)
    (out / "feed.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>salnikov.no posts</title><link>{base}/posts/</link>
<description>Posts by Maxim Salnikov</description><language>en</language>
{rss_items}</channel></rss>\n""", encoding="utf-8")
    urls = "".join(f"<url><loc>{base}{p}</loc><lastmod>{m or today}</lastmod></url>\n"
                   for p, m in site.pages)
    (out / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n',
        encoding="utf-8")
    ai_bots = ["GPTBot","OAI-SearchBot","ChatGPT-User","ClaudeBot","Claude-SearchBot","Claude-User",
               "anthropic-ai","PerplexityBot","Perplexity-User","Google-Extended","Applebot-Extended",
               "CCBot","cohere-ai","Amazonbot","meta-externalagent","Amzn-SearchBot","Amzn-User",
               "MistralAI-Index","MistralAI-User","MistralAI-Training"]
    robots = ["User-agent: *", "Content-Signal: search=yes, ai-input=yes, ai-train=yes", "Allow: /", ""]
    for b in ai_bots: robots += [f"User-agent: {b}", "Allow: /", ""]
    robots += [f"Sitemap: {base}/sitemap.xml", f"Agentmap: {base}/.well-known/ard.json", ""]
    (out / "robots.txt").write_text("\n".join(robots), encoding="utf-8")
    (out / "ads.txt").write_text("# ads.txt for salnikov.no (https://salnikov.no/ads.txt)\n"
        "# Google reads ads.txt from the root of the domain; this also covers subdomains\n"
        "# such as nordlys.salnikov.no.\n"
        "google.com, pub-6118980043742623, DIRECT, f08c47fec0942fa0\n", encoding="utf-8")
    wk = out / ".well-known"; wk.mkdir(exist_ok=True)
    (wk / "security.txt").write_text(
        f"Contact: mailto:{cfg['email']}\nExpires: 2027-12-30T00:00:00.000Z\n"
        f"Preferred-Languages: en, ru\nCanonical: {base}/.well-known/security.txt\n", encoding="utf-8")
    (wk / "gpc.json").write_text(json.dumps({"gpc": True, "lastUpdate": today}), encoding="utf-8")
    ard = {"specVersion": "1.0", "host": {"displayName": "salnikov.no", "identifier": "salnikov.no"},
           "entries": [
             {"identifier": "urn:air:salnikov.no:content:llms", "displayName": "salnikov.no llms.txt",
              "type": "text/plain", "url": f"{base}/llms.txt"},
             {"identifier": "urn:air:salnikov.no:data:search-index", "displayName": "salnikov.no search index",
              "type": "application/json", "url": f"{base}/data/search-index.json"},
             {"identifier": "urn:air:salnikov.no:data:sessions", "displayName": "Maxim Salnikov sessions",
              "type": "application/json", "url": f"{base}/data/sessions.json"},
             {"identifier": "urn:air:salnikov.no:skills:index", "displayName": "salnikov.no agent skills",
              "type": "application/json", "url": f"{base}/.well-known/agent-skills/index.json"}]}
    (wk / "ard.json").write_text(json.dumps(ard, indent=2), encoding="utf-8")
    skill = ("---\nname: search-salnikov-no\ndescription: Search Maxim Salnikov's projects, books, "
             "experiments, posts and talks on salnikov.no using its machine-readable data.\n---\n\n"
             "# Search salnikov.no\n\nFetch https://salnikov.no/data/search-index.json for every card "
             "and post, https://salnikov.no/data/sessions.json for talks, and "
             "https://salnikov.no/llms.txt for the site map. Prefer these over scraping HTML.\n")
    skdir = wk / "agent-skills" / "search-salnikov-no"; skdir.mkdir(parents=True)
    (skdir / "SKILL.md").write_text(skill, encoding="utf-8")
    (wk / "agent-skills" / "index.json").write_text(json.dumps({
        "$schema": "https://schemas.agentskills.io/discovery/0.2.0/schema.json",
        "skills": [{"name": "search-salnikov-no", "type": "skill-md",
                    "description": "Search Maxim Salnikov's projects, books, experiments, posts and talks on salnikov.no.",
                    "url": "/.well-known/agent-skills/search-salnikov-no/SKILL.md",
                    "digest": "sha256:" + hashlib.sha256(skill.encode()).hexdigest()}]}, indent=2),
        encoding="utf-8")
    llms = [f"# {cfg['name']} — salnikov.no", "", f"> {cfg['description']}", "",
            "## Sections", ""]
    llms += [f"- [{s}/]({base}/{s}/): {d}" for s, d, _ in SECTIONS]
    for s, _, _ in SECTIONS:
        if projects.get(s):
            llms += ["", f"## {s}", ""] + [
                f"- [{c['name']}]({c['url']}): {c['description']}"
                + (f" {isbn_text(c)}." if c.get("isbn") else "") for c in projects[s]]
    llms += ["", "## Posts", ""] + [
        f"- [{p['title']}]({base}/posts/{p['slug']}/): {p['description']}" for p in posts]
    llms += ["", "## Machine-readable data", "",
             f"- [search-index.json]({base}/data/search-index.json): every card and post",
             f"- [projects.json]({base}/data/projects.json): builds/maintains/writes/experiments",
             f"- [sessions.json]({base}/data/sessions.json): presentation sessions",
             f"- [cv.json]({base}/data/cv.json): CV", f"- [sections.json]({base}/data/sections.json)",
             f"- [privacy]({base}/privacy/): no cookies, no tracking in this build",
             f"- [terms]({base}/terms/): personal site, content as-is",
             "", "WebMCP tools on this site: search_site, list_sections, get_sessions.", ""]
    (out / "llms.txt").write_text("\n".join(llms), encoding="utf-8")
    full = llms + ["", "## Session repertoire", ""] + [f"- {x['title']}" for x in sessions["sessions"]]
    full += ["", "## Posts (full text)", ""]
    for p in posts: full += [f"### {p['title']} ({p['date']})", "", p["text"], ""]
    (out / "llms-full.txt").write_text("\n".join(full), encoding="utf-8")

    n = sum(1 for _ in out.rglob("*") if _.is_file())
    print(f"built {len(site.pages)} pages, {n} files -> {out}")

if __name__ == "__main__":
    main()
