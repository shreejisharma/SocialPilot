"""Static, declarative per-platform constraints. Add a platform = add one entry here."""
from dataclasses import dataclass


@dataclass(frozen=True)
class PlatformSpec:
    name: str
    label: str
    text_limit: int
    max_hashtags: int
    image_size: tuple[int, int]
    requires_image: bool = False
    supports_links: bool = True
    link_cost: int | None = None          # fixed char cost of a URL (Twitter t.co = 23)
    max_image_bytes: int | None = None


PLATFORM_SPECS: dict[str, PlatformSpec] = {
    "linkedin": PlatformSpec("linkedin", "LinkedIn", 3000, 5, (1200, 627)),
    "facebook": PlatformSpec("facebook", "Facebook", 5000, 4, (1200, 630)),
    "instagram": PlatformSpec("instagram", "Instagram", 2200, 15, (1080, 1350),
                              requires_image=True, supports_links=False),
    "twitter": PlatformSpec("twitter", "Twitter / X", 280, 2, (1600, 900), link_cost=23),
    "bluesky": PlatformSpec("bluesky", "Bluesky", 300, 2, (1200, 675), max_image_bytes=950_000),
}
