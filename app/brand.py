"""Fixed brand frame: header + footer are predefined and never editable. Only the middle block changes."""
from dataclasses import dataclass
from pathlib import Path

from app.config import settings


@dataclass(frozen=True)
class BrandFrame:
    name: str = "Indraprastha Engineering College"
    tagline: str = "Approved by AICTE  |  Affiliated to AKTU"
    footer_line1: str = "Indraprastha Engineering College, Ghaziabad"
    footer_line2: str = "www.example.edu  |  +91-00000-00000  |  info@example.edu"
    primary: tuple = (12, 52, 130)        # deep blue
    secondary: tuple = (120, 175, 235)    # light blue
    accent: tuple = (255, 196, 40)        # gold highlight
    text_light: tuple = (255, 255, 255)
    text_dark: tuple = (12, 30, 70)

    @property
    def logo_path(self) -> Path:
        return settings.assets_dir / "logo.png"

    @property
    def header_image(self) -> Path:       # optional: a ready-made header image overrides the drawn one
        return settings.assets_dir / "header.png"

    @property
    def footer_image(self) -> Path:
        return settings.assets_dir / "footer.png"


BRAND = BrandFrame()
