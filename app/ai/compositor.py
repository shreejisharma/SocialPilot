"""
Phase 2b - PIL compositing: smart cover-crop to platform size, legibility gradient,
wrapped headline, brand tag, optional logo watermark. Output is always JPEG (Instagram requirement),
with adaptive quality for platforms that cap file size (Bluesky).
"""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from app.config import settings
from app.platforms.specs import PLATFORM_SPECS

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    custom = settings.assets_dir / "font.ttf"
    for p in [str(custom), *FONT_CANDIDATES]:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def _gradient_overlay(size: tuple[int, int], strength: int = 215) -> Image.Image:
    w, h = size
    grad = Image.linear_gradient("L").resize((w, h))          # black(top) -> white(bottom)
    alpha = grad.point(lambda v: int(strength * (v / 255) ** 1.6))
    overlay = Image.new("RGBA", size, (8, 10, 20, 0))
    overlay.putalpha(alpha)
    return overlay


def render(base: Image.Image, headline: str, platform: str, brand: str | None = None) -> Image.Image:
    spec = PLATFORM_SPECS[platform]
    w, h = spec.image_size
    img = ImageOps.fit(base.convert("RGB"), (w, h), method=Image.LANCZOS, centering=(0.5, 0.4)).convert("RGBA")
    img = Image.alpha_composite(img, _gradient_overlay((w, h)))
    draw = ImageDraw.Draw(img)

    margin = int(w * 0.07)
    size = int(w * 0.062)
    font = _font(size)
    lines = _wrap(draw, headline.strip(), font, w - 2 * margin)
    while len(lines) > 4 and size > 24:                       # shrink to fit
        size = int(size * 0.88)
        font = _font(size)
        lines = _wrap(draw, headline.strip(), font, w - 2 * margin)

    line_h = int(size * 1.22)
    y = h - margin - line_h * len(lines) - int(size * 0.9)
    for line in lines:
        draw.text((margin + 2, y + 2), line, font=font, fill=(0, 0, 0, 160))   # shadow
        draw.text((margin, y), line, font=font, fill=(255, 255, 255, 255))
        y += line_h

    tag_font = _font(max(18, int(w * 0.022)))
    draw.text((margin, h - margin - int(size * 0.3)), (brand or settings.brand_name).upper(),
              font=tag_font, fill=(255, 255, 255, 200))

    logo_path = settings.assets_dir / "logo.png"
    if logo_path.exists():
        logo = Image.open(logo_path).convert("RGBA")
        logo.thumbnail((int(w * 0.16), int(h * 0.16)))
        img.alpha_composite(logo, (w - logo.width - margin // 2, margin // 2))
    return img.convert("RGB")


def save_jpeg(img: Image.Image, path: Path, max_bytes: int | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    quality = 92
    while True:
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
        if not max_bytes or buf.tell() <= max_bytes or quality <= 40:
            break
        quality -= 8
    path.write_bytes(buf.getvalue())
    return path


def render_for_platform(base: Image.Image, headline: str, platform: str, post_id: int) -> str:
    """Render + save; returns path relative to media_dir (what the DB stores)."""
    spec = PLATFORM_SPECS[platform]
    rel = Path(str(post_id)) / f"{platform}.jpg"
    save_jpeg(render(base, headline, platform), settings.media_dir / rel, spec.max_image_bytes)
    return rel.as_posix()
