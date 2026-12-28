"""Engagement-oriented caption for event posters: hook -> details -> speakers -> CTA question -> hashtags."""
from __future__ import annotations

from app.brand import BRAND


def build_caption(title: str, date: str, time_: str, venue: str, speakers: list[dict],
                  link: str | None = None, hashtags: list[str] | None = None,
                  hook: str | None = None, cta: str | None = None) -> str:
    hook = hook or f"\U0001F680 Something big is coming to {BRAND.name}!"
    lines = [hook, "", f"\U0001F4E2 {title}", "",
             f"\U0001F4C5 Date: {date}", f"\u23F0 Time: {time_}", f"\U0001F4CD Venue: {venue}"]
    if speakers:
        lines += ["", "\U0001F3A4 Our speaker" + ("s" if len(speakers) > 1 else "") + ":"]
        for s in speakers:
            lines.append(f"\u2022 {s['name']} - {s['designation']}, {s['company']}")
    lines += ["", cta or "Who are you bringing along? Tag a friend who should not miss this! \U0001F447"]
    if link:
        lines.append(f"\U0001F517 Register here: {link}")
    if hashtags:
        lines += ["", " ".join(hashtags)]
    return "\n".join(lines)


def event_hashtags(title: str, extra: list[str] | None = None) -> list[str]:
    from app.seo import engine as seo
    kws = seo.extract_keywords(title, top_n=4, boost=extra)
    base = ["#" + "".join(w.capitalize() for w in BRAND.name.split()[:2])]
    return list(dict.fromkeys(base + seo.make_hashtags(kws, limit=3) + ["#Workshop", "#EngineeringEvents"]))[:6]
