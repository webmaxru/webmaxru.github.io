#!/usr/bin/env python3
"""Generate 1200x630 Open Graph images -> assets/og/<slug>.png.b64

Dev-only tool (needs Pillow); build.py stays stdlib-only and decodes the
base64 files into dist/assets/og/<slug>.png. Base64 keeps the images
pushable through text-only tooling. Re-run after adding a post/section:

    python3 tools/make-og.py
"""
import base64, io, json, re, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "og"
INK, PAPER, WIN, MUTED, BLUE = "#17202b", "#f6f3ea", "#fffdf7", "#52606f", "#2456d6"
SECTIONS = [
    ("builds", "#ffcf4d", "Products that are live"),
    ("maintains", "#7dd3a8", "Open source I keep alive"),
    ("writes", "#f9a8c9", "Books"),
    ("presents", "#93b8ff", "Talks & sessions"),
    ("experiments", "#c4b5fd", "The lab bench"),
    ("posts", "#fda4af", "Posts"),
    ("works", "#fcd34d", "CV"),
]
COLORS = dict((s, c) for s, c, _ in SECTIONS)
BOLD = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

def font(path, size): return ImageFont.truetype(path, size)
def tint(hexcolor, f=0.45):
    r, g, b = (int(hexcolor[i:i + 2], 16) for i in (1, 3, 5))
    return tuple(int(c + (255 - c) * f) for c in (r, g, b))

def folder(d, x, y, w, color):
    """Folder shape like assets/style.css folder_svg, scaled to width w."""
    h = w * 0.8; lw = max(3, int(w * 0.035))
    d.rounded_rectangle([x + 14, y + 14, x + w + 14, y + h + 14], radius=w * 0.09, fill=INK)
    pts = [(x + .04 * w, y + .20 * h), (x + .04 * w, y + .10 * h), (x + .12 * w, y + .10 * h),
           (x + .36 * w, y + .10 * h), (x + .46 * w, y + .25 * h), (x + .88 * w, y + .25 * h),
           (x + .96 * w, y + .25 * h), (x + .96 * w, y + .90 * h), (x + .88 * w, y + .93 * h),
           (x + .12 * w, y + .93 * h), (x + .04 * w, y + .90 * h)]
    d.polygon(pts, fill=color, outline=INK, width=lw)
    d.line([x + .04 * w, y + .40 * h, x + .96 * w, y + .40 * h], fill=INK, width=lw)

def wrap(d, text, fnt, max_w, max_lines):
    words, lines, cur = text.split(), [], ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if d.textlength(trial, font=fnt) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur); cur = word
    if cur: lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        while d.textlength(lines[-1] + "…", font=fnt) > max_w and " " in lines[-1]:
            lines[-1] = lines[-1].rsplit(" ", 1)[0]
        lines[-1] += "…"
    return lines

def canvas(color, path_label):
    img = Image.new("RGB", (1200, 630), PAPER)
    d = ImageDraw.Draw(img)
    d.ellipse([-260, -300, 420, 380], fill="#ffe9a8")
    d.ellipse([880, 330, 1420, 870], fill="#d7e4ff")
    d.rounded_rectangle([74, 69, 1154, 589], radius=22, fill=INK)          # hard shadow
    d.rounded_rectangle([60, 55, 1140, 575], radius=22, fill=WIN, outline=INK, width=4)
    d.rounded_rectangle([60, 55, 1140, 133], radius=22, fill=tint(color, .55))
    d.rectangle([60, 110, 1140, 133], fill=tint(color, .55))
    d.line([60, 133, 1140, 133], fill=INK, width=4)
    for i, c in enumerate(("#ff6b6b", "#ffcf4d", "#51cf66")):
        x = 92 + i * 42
        d.ellipse([x, 82, x + 24, 106], fill=c, outline=INK, width=3)
    d.text((232, 80), path_label, font=font(MONO, 27), fill=INK)
    d.text((96, 512), "salnikov.no", font=font(BOLD, 34), fill=BLUE)
    return img, d

def save(img, slug):
    buf = io.BytesIO()
    img.quantize(colors=128, method=Image.Quantize.MEDIANCUT).save(buf, "PNG", optimize=True)
    data = buf.getvalue()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{slug}.png.b64").write_text(base64.encodebytes(data).decode(), encoding="ascii")
    print(f"{slug}: {len(data) // 1024} KiB png")
    return len(data)

def main():
    total = 0
    # home
    img, d = canvas("#ffcf4d", "~/maxim")
    d.text((96, 176), "Maxim", font=font(BOLD, 104), fill=INK)
    d.text((96, 288), "Salnikov", font=font(BOLD, 104), fill=INK)
    d.text((100, 424), "builds · maintains · writes · presents", font=font(REG, 33), fill=MUTED)
    for i, (s, c, _) in enumerate(SECTIONS):
        folder(d, 700 + (i % 3) * 148, 196 + (i // 3) * 128, 118, c)
    total += save(img, "home")
    # sections
    for s, color, short in SECTIONS:
        img, d = canvas(color, f"~/maxim/{s}")
        d.text((96, 208), f"{s}/", font=font(BOLD, 118), fill=INK)
        for i, line in enumerate(wrap(d, short, font(REG, 40), 600, 2)):
            d.text((100, 368 + i * 52), line, font=font(REG, 40), fill=MUTED)
        folder(d, 792, 208, 300, color)
        total += save(img, s)
    # posts
    for p in sorted((ROOT / "posts").glob("*.md")):
        text = p.read_text(encoding="utf-8")
        meta = {}
        if text.startswith("---"):
            for line in text.split("---", 2)[1].strip().splitlines():
                if ":" in line:
                    k, v = line.split(":", 1); meta[k.strip()] = v.strip()
        slug = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", p.stem)
        title = meta.get("title", slug.replace("-", " ").title())
        img, d = canvas(COLORS["posts"], "~/maxim/posts")
        d.text((96, 168), f"posts/ · {meta.get('date', '')}", font=font(MONO, 28), fill=MUTED)
        size = 66
        while size > 40:
            lines = wrap(d, title, font(BOLD, size), 700, 99)
            if len(lines) <= 4: break
            size -= 6
        lines = wrap(d, title, font(BOLD, size), 700, 4)
        for i, line in enumerate(lines):
            d.text((96, 216 + i * int(size * 1.22)), line, font=font(BOLD, size), fill=INK)
        d.text((100, 470), "by Maxim Salnikov", font=font(REG, 30), fill=MUTED)
        folder(d, 872, 250, 210, COLORS["posts"])
        total += save(img, f"post-{slug}")
    print(f"total png {total // 1024} KiB")

if __name__ == "__main__":
    main()
