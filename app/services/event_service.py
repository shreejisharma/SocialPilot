"""Event poster lifecycle: create -> preview -> (edit -> re-render)* -> approve -> publish pipeline."""
from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy.orm import Session

from app.ai import poster
from app.config import settings
from app.models import Delivery, DeliveryStatus, Event, Post, utcnow
from app.schemas import EventCreate
from app.seo import engine as seo
from app.services import event_caption

log = logging.getLogger(__name__)


def _save(event_id: int, img) -> str:
    rel = Path("events") / f"{event_id}.jpg"
    path = settings.media_dir / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "JPEG", quality=92, optimize=True)
    return rel.as_posix()


def _speaker_dicts(ev: Event) -> list[dict]:
    return list(ev.speakers or [])


def _render(ev: Event) -> None:
    sps = _speaker_dicts(ev)
    img = poster.render_poster(ev.layout, poster.decode_photos(sps), mode=ev.background_mode,
                               keywords=[ev.title])
    ev.poster_path = _save(ev.id, img)


def create_event(db: Session, req: EventCreate, user_id: int | None = None) -> Event:
    sps = [s.model_dump() for s in req.speakers]
    ev = Event(user_id=user_id, title=req.title, event_date=req.event_date, event_time=req.event_time, venue=req.venue,
               speakers=sps, background_mode=req.background_mode,
               registration_link=str(req.registration_link) if req.registration_link else None)
    ev.layout = req.layout or poster.default_layout(req.title, req.event_date, req.event_time, req.venue, sps)
    ev.hashtags = event_caption.event_hashtags(req.title)
    ev.caption = event_caption.build_caption(req.title, req.event_date, req.event_time, req.venue, sps,
                                             ev.registration_link, ev.hashtags)
    db.add(ev)
    db.flush()                                   # need id for the file name
    _render(ev)
    db.commit()
    db.refresh(ev)
    return ev


def update_layout(db: Session, ev: Event, layout: dict | None = None, caption: str | None = None) -> Event:
    """Editor save: header/footer are not part of the layout, so they cannot be altered here."""
    if ev.status != "preview":
        raise ValueError("Event already approved; create a new one to change it")
    if layout is not None:
        ev.layout = layout
        ev.title = layout.get("title", {}).get("text", ev.title)
    if caption is not None:
        ev.caption = caption
    _render(ev)
    db.commit()
    db.refresh(ev)
    return ev


def approve(db: Session, ev: Event, platforms: list[str]) -> Post:
    """Turn the approved poster into a Post + one Delivery per platform, scheduled immediately."""
    if ev.status != "preview":
        raise ValueError("Event already approved")
    report = seo.analyze(ev.caption)
    post = Post(topic=ev.title, body=ev.caption, keywords=report.keywords,
                hashtags=ev.hashtags, seo_score=report.score)
    db.add(post)
    db.flush()
    for p in platforms:
        post.deliveries.append(Delivery(platform=p, text=ev.caption, image_path=ev.poster_path,
                                        status=DeliveryStatus.SCHEDULED.value, scheduled_at=utcnow()))
    ev.status, ev.post_id = "approved", post.id
    db.commit()
    db.refresh(post)
    return post
