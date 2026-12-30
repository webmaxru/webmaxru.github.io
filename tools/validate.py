#!/usr/bin/env python3
"""Validate dist/: internal links resolve, JSON-LD parses, data JSON parses,
sitemap URLs exist on disk, RSS parses, required agent files present."""
import json, re, sys
import xml.etree.ElementTree as ET
from pathlib import Path

DIST = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "dist")
errors, pages = [], list(DIST.rglob("*.html"))

def resolves(href):
    path = href.split("#")[0].split("?")[0]
    if not path or path.startswith(("http", "mailto:", "data:")): return True
    target = DIST / path.lstrip("/")
    return target.is_file() or (target / "index.html").is_file()

for page in pages:
    text = page.read_text(encoding="utf-8")
    for href in re.findall(r'(?:href|src)="([^"]+)"', text):
        if href.startswith("/") and not resolves(href):
            errors.append(f"{page.relative_to(DIST)}: broken internal link {href}")
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
        try: json.loads(block)
        except json.JSONDecodeError as e: errors.append(f"{page.relative_to(DIST)}: JSON-LD {e}")
    for needle in ('rel="canonical"', 'property="og:title"', 'name="twitter:card"', '<main'):
        if needle not in text: errors.append(f"{page.relative_to(DIST)}: missing {needle}")

# Every Markdown twin starts with its H1 ("# <title>"), not the kicker line.
# projects/ and agentprose/ are other builds copied in after validation.
for twin in DIST.rglob("index.md"):
    if twin.relative_to(DIST).parts[0] in ("projects", "agentprose"): continue
    if not twin.read_text(encoding="utf-8").startswith("# "):
        errors.append(f"{twin.relative_to(DIST)}: Markdown twin does not start with '# '")

for f in (DIST / "data").glob("*.json"):
    try: json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e: errors.append(f"data/{f.name}: {e}")

for name in ("sitemap.xml", "feed.xml", "robots.txt", "llms.txt", "404.html",
             "data/search-index.json", "data/sections.json", "assets/style.css", "assets/app.js",
             "llms-full.txt", "ads.txt", "index.md", ".well-known/security.txt",
             ".well-known/ard.json", ".well-known/agent-skills/index.json", "privacy/index.html",
             "terms/index.html"):
    if not (DIST / name).is_file(): errors.append(f"missing {name}")

try:
    sm = ET.parse(DIST / "sitemap.xml")
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    for loc in sm.getroot().findall(".//s:loc", ns):
        path = re.sub(r"^https?://[^/]+", "", loc.text)
        if not resolves(path): errors.append(f"sitemap URL not on disk: {loc.text}")
    ET.parse(DIST / "feed.xml")
except ET.ParseError as e:
    errors.append(f"XML parse: {e}")

print(f"checked {len(pages)} html pages in {DIST}")
if errors:
    print("\n".join("FAIL " + e for e in errors)); sys.exit(1)
print("OK: internal links, JSON-LD, data JSON, sitemap, RSS, required files")
