"""Phase 5a - periodic metric collection for recently published deliveries."""
import logging
import random
from datetime import timedelta

from sqlalchemy import select

from app.config import settings
from app.core.database import session_scope
from app.models import Delivery, Metric, utcnow
from app.platforms import get_adapter
from app.platforms.base import MetricsSnapshot

log = logging.getLogger(__name__)


def _engagement_rate(m: MetricsSnapshot) -> float:
    eng = m.likes + m.comments + m.shares + m.clicks
    return round(eng / m.impressions, 4) if m.impressions else 0.0


def collect_all() -> int:
    since = utcnow() - timedelta(days=settings.metrics_lookback_days)
    n = 0
    with session_scope() as db:
        rows = db.scalars(select(Delivery).where(Delivery.status == "published", Delivery.published_at >= since))
        for d in rows:
            try:
                if settings.dry_run:                               # synthetic data for demos / UI development
                    rnd = random.Random(f"{d.id}-{utcnow():%Y%m%d%H}")
                    imp = rnd.randint(200, 5000)
                    snap = MetricsSnapshot(imp, rnd.randint(5, imp // 20), rnd.randint(0, 30),
                                           rnd.randint(0, 20), rnd.randint(0, imp // 40))
                else:
                    snap = get_adapter(d.platform).fetch_metrics(d.external_id)
                db.add(Metric(delivery_id=d.id, impressions=snap.impressions, likes=snap.likes,
                              comments=snap.comments, shares=snap.shares, clicks=snap.clicks,
                              engagement_rate=_engagement_rate(snap)))
                n += 1
            except Exception as exc:                               # one bad post must not stop the sweep
                log.warning("Metrics failed for delivery %s (%s): %s", d.id, d.platform, exc)
    log.info("Collected metrics for %s deliveries", n)
    return n
