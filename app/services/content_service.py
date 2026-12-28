"""Orchestrates Phase 1 + 2: SEO -> image -> per-platform variants -> persisted deliveries."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import compositor, image_generator
from app.config import settings
from app.models import Delivery, DeliveryStatus, Post, utcnow
from app.platforms import registered_platforms
from app.platforms.specs import PLATFORM_SPECS
from app.schemas import DeliveryOut, PostCreate, PostOut
from app.seo import engine as seo

log = logging.getLogger(__name__)


def to_utc_naive(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo(settings.default_timezone))
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def image_url(rel_path: str | None) -> str | None:
    return f"{settings.public_base_url.rstrip('/')}/media/{rel_path}" if rel_path else None


def to_out(post: Post) -> PostOut:
    return PostOut(
        id=post.id, topic=post.topic, body=post.body, keywords=post.keywords, hashtags=post.hashtags,
        seo_score=post.seo_score, created_at=post.created_at,
        deliveries=[DeliveryOut(**{**{c: getattr(d, c) for c in DeliveryOut.model_fields if c != "image_url"},
                                   "image_url": image_url(d.image_path)}) for d in post.deliveries])


def create_post(db: Session, req: PostCreate) -> Post:
    unknown = [p for p in req.platforms if p not in registered_platforms()]
    if unknown:
        raise ValueError(f"Unsupported platform(s): {unknown}. Available: {registered_platforms()}")

    report = seo.analyze(req.body, req.target_keywords)
    post = Post(topic=req.topic, body=req.body, keywords=report.keywords,
                hashtags=report.hashtags, seo_score=report.score)
    db.add(post)
    db.flush()                                                   # need post.id for media paths

    needs_image = req.generate_image or any(PLATFORM_SPECS[p].requires_image for p in req.platforms)
    base = None
    if needs_image:
        prompt = req.image_prompt or image_generator.build_prompt(req.topic, report.keywords)
        base = image_generator.generate_base_image(prompt)

    when = to_utc_naive(req.scheduled_at) if req.scheduled_at else None
    if req.publish_now:
        when = utcnow()
    status = DeliveryStatus.SCHEDULED if when else DeliveryStatus.DRAFT

    for platform in req.platforms:
        text = seo.adapt_for_platform(req.body, platform, report.hashtags, str(req.link) if req.link else None)
        rel = compositor.render_for_platform(base, req.headline or req.topic, platform, post.id) if base else None
        post.deliveries.append(Delivery(platform=platform, text=text, image_path=rel,
                                        status=status.value, scheduled_at=when))
    db.commit()
    db.refresh(post)
    log.info("Created post %s for %s (SEO %s)", post.id, req.platforms, report.score)
    return post


def list_posts(db: Session, limit: int = 50) -> list[Post]:
    return list(db.scalars(select(Post).order_by(Post.created_at.desc()).limit(limit)))
