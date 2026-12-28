"""
Phase 3 orchestration: atomic claim -> adapter.publish -> persist result.
Retry policy: retryable errors are rescheduled with exponential backoff (2, 4, 8... min)
up to MAX_PUBLISH_ATTEMPTS; non-retryable errors fail immediately and surface in the UI.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import select, update

from app.config import settings
from app.core.database import session_scope
from app.models import Delivery, DeliveryStatus, utcnow
from app.platforms import get_adapter
from app.platforms.base import PublishError, PublishResult

log = logging.getLogger(__name__)


def _claim(db, delivery_id: int) -> bool:
    res = db.execute(update(Delivery)
                     .where(Delivery.id == delivery_id, Delivery.status.in_(["scheduled", "draft", "failed"]))
                     .values(status=DeliveryStatus.PUBLISHING.value))
    db.commit()
    return res.rowcount == 1


def publish_delivery(delivery_id: int) -> None:
    with session_scope() as db:
        if not _claim(db, delivery_id):
            return                                               # someone else owns it / already done
        d = db.get(Delivery, delivery_id)
        d.attempts += 1
        try:
            if settings.dry_run:
                result = PublishResult(f"dryrun-{d.platform}-{d.id}", f"https://example.com/dryrun/{d.id}")
            else:
                adapter = get_adapter(d.platform)
                if not adapter.is_configured():
                    raise PublishError(f"{d.platform} credentials are not configured")
                path = settings.media_dir / d.image_path if d.image_path else None
                from app.services.content_service import image_url
                result = adapter.publish(d.text, path, image_url(d.image_path))
            d.status = DeliveryStatus.PUBLISHED.value
            d.external_id, d.external_url = result.external_id, result.url
            d.published_at, d.error = utcnow(), None
            log.info("Published delivery %s on %s", d.id, d.platform)
        except PublishError as exc:
            _handle_failure(d, str(exc), exc.retryable)
        except Exception as exc:                                  # unexpected: treat as retryable once
            log.exception("Unexpected publish error")
            _handle_failure(d, f"{type(exc).__name__}: {exc}", True)


def _handle_failure(d: Delivery, msg: str, retryable: bool) -> None:
    d.error = msg
    if retryable and d.attempts < settings.max_publish_attempts:
        d.status = DeliveryStatus.SCHEDULED.value
        d.scheduled_at = utcnow() + timedelta(minutes=2 ** d.attempts)
        log.warning("Delivery %s will retry at %s: %s", d.id, d.scheduled_at, msg)
    else:
        d.status = DeliveryStatus.FAILED.value
        log.error("Delivery %s failed permanently: %s", d.id, msg)


def dispatch_due() -> int:
    with session_scope() as db:
        ids = list(db.scalars(select(Delivery.id).where(
            Delivery.status == "scheduled", Delivery.scheduled_at <= utcnow())))
    for i in ids:
        publish_delivery(i)
    return len(ids)
