"""Phase 5b - aggregate analytics with pandas: per-platform KPIs, trend, best posting hours, top posts."""
from datetime import timedelta

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Delivery, Metric, Post, utcnow

COLS = ["delivery_id", "platform", "topic", "published_at", "url", "collected_at",
        "impressions", "likes", "comments", "shares", "clicks"]


def _latest_frame(db: Session, days: int) -> pd.DataFrame:
    since = utcnow() - timedelta(days=days)
    q = (select(Delivery.id, Delivery.platform, Post.topic, Delivery.published_at, Delivery.external_url,
                Metric.collected_at, Metric.impressions, Metric.likes, Metric.comments, Metric.shares,
                Metric.clicks)
         .join(Post, Post.id == Delivery.post_id).join(Metric, Metric.delivery_id == Delivery.id)
         .where(Delivery.published_at >= since))
    df = pd.DataFrame(db.execute(q).all(), columns=COLS)
    if df.empty:
        return df
    df = df.sort_values("collected_at").groupby("delivery_id", as_index=False).tail(1)
    df["engagements"] = df[["likes", "comments", "shares", "clicks"]].sum(axis=1)
    return df


def build_report(db: Session, days: int = 30) -> dict:
    df = _latest_frame(db, days)
    if df.empty:
        return {"days": days, "totals": {}, "platforms": [], "timeseries": [], "best_hours": [], "top_posts": []}

    def rate(g):  # impression-weighted engagement rate
        return round(float(g["engagements"].sum() / g["impressions"].sum()), 4) if g["impressions"].sum() else 0.0

    plat = [{"platform": p, "posts": int(len(g)), "impressions": int(g.impressions.sum()),
             "engagements": int(g.engagements.sum()), "engagement_rate": rate(g)}
            for p, g in df.groupby("platform")]
    df["day"] = pd.to_datetime(df.published_at).dt.date.astype(str)
    ts = (df.groupby(["day", "platform"])[["impressions", "engagements"]].sum().reset_index()
          .to_dict("records"))
    df["hour"] = pd.to_datetime(df.published_at).dt.hour
    best = (df.groupby("hour")["engagements"].mean().round(1).sort_values(ascending=False)
            .head(5).reset_index().to_dict("records"))
    top = (df.sort_values("engagements", ascending=False).head(5)
           [["platform", "topic", "engagements", "impressions", "url"]].to_dict("records"))
    return {"days": days,
            "totals": {"posts": int(len(df)), "impressions": int(df.impressions.sum()),
                       "engagements": int(df.engagements.sum()), "engagement_rate": rate(df)},
            "platforms": plat, "timeseries": ts, "best_hours": best, "top_posts": top}
