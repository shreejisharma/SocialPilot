"""
Phase 2a - AI image generation behind a provider interface.
  OpenAIImageProvider : real text-to-image (gpt-image-1) via REST
  ProceduralProvider  : deterministic offline art (CI, dry-run, outage fallback)
Swap in Stability / Replicate / Imagen by implementing ImageProvider.generate().
"""
from __future__ import annotations

import base64
import hashlib
import io
import logging
import random
from abc import ABC, abstractmethod

import httpx
from PIL import Image, ImageDraw, ImageFilter

from app.config import settings

log = logging.getLogger(__name__)


class ImageProvider(ABC):
    name: str

    @abstractmethod
    def generate(self, prompt: str) -> Image.Image: ...


class OpenAIImageProvider(ImageProvider):
    name = "openai"

    def generate(self, prompt: str) -> Image.Image:
        resp = httpx.post(
            "https://api.openai.com/v1/images/generations",
            headers={"Authorization": f"Bearer {settings.openai_api_key}"},
            json={"model": settings.image_model, "prompt": prompt, "size": "1536x1024", "n": 1},
            timeout=120,
        )
        resp.raise_for_status()
        item = resp.json()["data"][0]
        if "b64_json" in item:
            raw = base64.b64decode(item["b64_json"])
        else:  # url-style responses
            raw = httpx.get(item["url"], timeout=60).content
        return Image.open(io.BytesIO(raw)).convert("RGB")


class ProceduralProvider(ImageProvider):
    """Seeded gradient + soft geometric shapes. Same prompt -> same image."""
    name = "procedural"

    def generate(self, prompt: str) -> Image.Image:
        seed = int(hashlib.sha256(prompt.encode()).hexdigest(), 16) % (2**32)
        rng = random.Random(seed)
        w, h = 1536, 1024
        c1 = tuple(rng.randint(20, 120) for _ in range(3))
        c2 = tuple(rng.randint(80, 230) for _ in range(3))
        img = Image.new("RGB", (w, h))
        px = ImageDraw.Draw(img)
        for y in range(h):
            t = y / (h - 1)
            px.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(c1, c2)))
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for _ in range(14):
            r = rng.randint(80, 380)
            x, y = rng.randint(0, w), rng.randint(0, h)
            col = tuple(rng.randint(100, 255) for _ in range(3)) + (rng.randint(30, 90),)
            d.ellipse([x - r, y - r, x + r, y + r], fill=col)
        layer = layer.filter(ImageFilter.GaussianBlur(18))
        return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def get_provider() -> ImageProvider:
    if settings.openai_api_key and not settings.dry_run:
        return OpenAIImageProvider()
    return ProceduralProvider()


def build_prompt(topic: str, keywords: list[str], brand: str | None = None) -> str:
    kw = ", ".join(keywords[:4])
    return (f"Professional, modern social-media hero illustration about: {topic}. "
            f"Themes: {kw}. Clean composition, ample negative space for a headline, "
            f"no text, no logos, no watermarks, high quality.")


def generate_base_image(prompt: str) -> Image.Image:
    provider = get_provider()
    try:
        return provider.generate(prompt)
    except Exception as exc:  # never let the image step block publishing
        log.warning("Image provider %s failed (%s); using procedural fallback", provider.name, exc)
        return ProceduralProvider().generate(prompt)
