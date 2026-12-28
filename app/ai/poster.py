"""
Event poster engine.
Fixed: header band + footer band (brand.py). Editable: everything in the middle block.
Layout is a plain dict so the Streamlit editor can override any element (text, font size, colour, x/y, photo scale).
"""
from __future__ import annotations

import base64
import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from app.brand import BRAND
from app.config import settings

W, H = 1080, 1350                      # 4:5, works on Facebook, Instagram and LinkedIn
HEADER_H, FOOTER_H = 170, 120

FONT_DIRS = ["/usr/share/fonts/truetype/dejavu/", "/usr/share/fonts/dejavu/", "/Library/Fonts/", "C:/Windows/Fonts/"]
FONTS = {  # name shown in editor -> candidate file names
    "Bold Sans": ["DejaVuSans-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf"],
    "Sans": ["DejaVuSans.ttf", "Arial.ttf", "arial.ttf"],
    "Serif Bold": ["DejaVuSerif-Bold.ttf", "Georgia Bold.ttf", "georgiab.ttf"],
    "Mono": ["DejaVuSansMono-Bold.ttf", "Courier New Bold.ttf", "courbd.ttf"],
}


def font(name: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    custom = settings.assets_dir / "font.ttf"
    cands = [str(custom)] if custom.exists() and name == "Bold Sans" else []
    for f in FONTS.get(name, FONTS["Bold Sans"]):
        cands += [d + f for d in FONT_DIRS] + [f]
    for p in cands:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _hex(c, default):
    if isinstance(c, str) and c.startswith("#") and len(c) == 7:
        return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    return default


def to_hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(rgb)


def default_layout(title: str, date: str, time_: str, venue: str, speakers: list[dict]) -> dict:
    """Initial positions; the editor tweaks these. Coordinates are px on the 1080x1350 canvas (centre-anchored x)."""
    n = len(speakers)
    body_top = HEADER_H
    body_bot = H - FOOTER_H
    lay = {
        "title": {"text": title, "x": W // 2, "y": body_top + 110, "size": 66, "font": "Bold Sans",
                  "color": to_hex(BRAND.text_light), "max_w": W - 140},
        "date": {"text": f"\U0001F4C5 {date}", "x": W // 2, "y": body_top + 330, "size": 38, "font": "Bold Sans",
                 "color": to_hex(BRAND.accent)},
        "time": {"text": f"\u23F0 {time_}", "x": W // 2, "y": body_top + 385, "size": 38, "font": "Bold Sans",
                 "color": to_hex(BRAND.accent)},
        "venue": {"text": f"\U0001F4CD {venue}", "x": W // 2, "y": body_top + 440, "size": 38, "font": "Bold Sans",
                  "color": to_hex(BRAND.accent), "max_w": W - 140},
        "speakers": [],
    }
    if n:
        photo = 250 if n == 1 else 210 if n == 2 else 170
        gap = W // (n + 1)
        cy = body_top + 700
        for i, sp in enumerate(speakers):
            cx = gap * (i + 1)
            lay["speakers"].append({
                "photo": {"x": cx, "y": cy, "size": photo},
                "name": {"text": sp["name"], "x": cx, "y": cy + photo // 2 + 40, "size": 32 if n < 3 else 26,
                         "font": "Bold Sans", "color": to_hex(BRAND.text_light), "max_w": gap - 20},
                "designation": {"text": sp["designation"], "x": cx, "y": cy + photo // 2 + 85,
                                "size": 25 if n < 3 else 21, "font": "Sans",
                                "color": to_hex(BRAND.secondary), "max_w": gap - 20},
                "company": {"text": sp["company"], "x": cx, "y": cy + photo // 2 + 125,
                            "size": 25 if n < 3 else 21, "font": "Sans",
                            "color": to_hex(BRAND.secondary), "max_w": gap - 20},
            })
    return lay


# ------------------------------------------------------------------ drawing helpers
def _wrap(draw, text, fnt, max_w):
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=fnt) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines or [""]


def _text(draw, el: dict, anchor_center=True, shadow=True):
    size = int(el.get("size", 32))
    fnt = font(el.get("font", "Bold Sans"), size)
    color = _hex(el.get("color"), (255, 255, 255))
    max_w = int(el.get("max_w", W - 100))
    lines = _wrap(draw, str(el.get("text", "")), fnt, max_w)
    y = int(el.get("y", 0))
    for line in lines:
        w = draw.textlength(line, font=fnt)
        x = int(el.get("x", W // 2)) - w / 2 if anchor_center else int(el.get("x", 0))
        if shadow:
            draw.text((x + 2, y + 2), line, font=fnt, fill=(0, 0, 0, 140))
        draw.text((x, y), line, font=fnt, fill=color)
        y += int(size * 1.22)


def _circle_photo(img_bytes: bytes | None, size: int) -> Image.Image:
    if img_bytes:
        try:
            ph = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        except Exception:
            ph = None
    else:
        ph = None
    if ph is None:                                           # neutral silhouette placeholder
        ph = Image.new("RGB", (size, size), BRAND.secondary)
        d = ImageDraw.Draw(ph)
        d.ellipse([size * .33, size * .18, size * .67, size * .52], fill=BRAND.primary)
        d.ellipse([size * .16, size * .58, size * .84, size * 1.2], fill=BRAND.primary)
    ph = ImageOps.fit(ph, (size, size), Image.LANCZOS, centering=(0.5, 0.3))
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size * 4 - 1, size * 4 - 1], fill=255)
    mask = mask.resize((size, size), Image.LANCZOS)
    out = Image.new("RGBA", (size + 12, size + 12), (0, 0, 0, 0))
    ring = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse([0, 0, out.width - 1, out.height - 1], fill=BRAND.accent + (255,))
    out = Image.alpha_composite(out, ring)
    out.paste(ph, (6, 6), mask)
    return out


def _background(mode: str, title: str, keywords: list[str]) -> Image.Image:
    """Template = flat blue/light-blue gradient with soft shapes. AI = generated art darkened for legibility."""
    if mode == "ai":
        from app.ai import image_generator          # lazy: only needed for AI backgrounds
        art = image_generator.generate_base_image(image_generator.build_prompt(title, keywords))
        art = ImageOps.fit(art.convert("RGB"), (W, H), Image.LANCZOS)
        tint = Image.new("RGB", (W, H), BRAND.primary)
        return Image.blend(art, tint, 0.62)
    bg = Image.new("RGB", (W, H), BRAND.primary)
    px = ImageDraw.Draw(bg)
    for y in range(H):                                       # top deep blue -> bottom slightly lighter
        t = y / (H - 1)
        px.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * t * 0.55) for a, b in zip(BRAND.primary, BRAND.secondary)))
    shapes = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(shapes)
    d.ellipse([-250, 400, 450, 1100], fill=BRAND.secondary + (45,))
    d.ellipse([650, 150, 1350, 850], fill=BRAND.secondary + (35,))
    d.ellipse([300, 900, 1000, 1600], fill=(255, 255, 255, 18))
    shapes = shapes.filter(ImageFilter.GaussianBlur(10))
    return Image.alpha_composite(bg.convert("RGBA"), shapes).convert("RGB")


def _header(img: Image.Image):
    if BRAND.header_image.exists():
        hd = ImageOps.fit(Image.open(BRAND.header_image).convert("RGB"), (W, HEADER_H), Image.LANCZOS)
        img.paste(hd, (0, 0))
        return
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, HEADER_H], fill=BRAND.primary)
    d.rectangle([0, HEADER_H - 8, W, HEADER_H], fill=BRAND.accent)
    x0 = 40
    if BRAND.logo_path.exists():
        lg = Image.open(BRAND.logo_path).convert("RGBA")
        lg.thumbnail((130, 130))
        img.paste(lg, (40, (HEADER_H - 8 - lg.height) // 2), lg)
        x0 = 40 + lg.width + 28
    name_f, tag_f = font("Bold Sans", 40), font("Sans", 22)
    lines = _wrap(d, BRAND.name, name_f, W - x0 - 30)
    y = 36 if len(lines) > 1 else 50
    for ln in lines:
        d.text((x0, y), ln, font=name_f, fill=BRAND.text_light)
        y += 48
    d.text((x0, y + 4), BRAND.tagline, font=tag_f, fill=BRAND.secondary)


def _footer(img: Image.Image):
    if BRAND.footer_image.exists():
        ft = ImageOps.fit(Image.open(BRAND.footer_image).convert("RGB"), (W, FOOTER_H), Image.LANCZOS)
        img.paste(ft, (0, H - FOOTER_H))
        return
    d = ImageDraw.Draw(img)
    d.rectangle([0, H - FOOTER_H, W, H], fill=BRAND.primary)
    d.rectangle([0, H - FOOTER_H, W, H - FOOTER_H + 6], fill=BRAND.accent)
    f1, f2 = font("Bold Sans", 28), font("Sans", 22)
    for txt, f, y, col in ((BRAND.footer_line1, f1, H - FOOTER_H + 28, BRAND.text_light),
                           (BRAND.footer_line2, f2, H - FOOTER_H + 72, BRAND.secondary)):
        d.text(((W - d.textlength(txt, font=f)) / 2, y), txt, font=f, fill=col)


# ------------------------------------------------------------------ public API
def render_poster(layout: dict, photos: list[bytes | None], mode: str = "template",
                  keywords: list[str] | None = None, bg_cache: Image.Image | None = None) -> Image.Image:
    """Compose the poster. Header/footer are painted LAST so no edit can cover or move them."""
    bg = (bg_cache or _background(mode, layout["title"]["text"], keywords or [])).convert("RGBA")
    img = bg.copy()
    d = ImageDraw.Draw(img)
    for key in ("title", "date", "time", "venue"):
        if key in layout:
            _text(d, layout[key])
    for i, sp in enumerate(layout.get("speakers", [])):
        ph = sp["photo"]
        circ = _circle_photo(photos[i] if i < len(photos) else None, int(ph["size"]))
        img.alpha_composite(circ, (int(ph["x"] - circ.width / 2), int(ph["y"] - circ.height / 2)))
        for k in ("name", "designation", "company"):
            _text(d, sp[k])
    img = img.convert("RGB")
    _header(img)
    _footer(img)
    return img


def decode_photos(speakers: list[dict]) -> list[bytes | None]:
    out = []
    for sp in speakers:
        b = sp.get("photo_b64")
        out.append(base64.b64decode(b) if b else None)
    return out
