"""Phase 1 - REST API (versioned under /v1, API-key protected)."""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics.collector import collect_all
from app.analytics.reports import build_report
from app.config import settings
from app.core.database import get_db
from app.models import Delivery, DeliveryStatus, Post
from app.platforms import get_adapter, registered_platforms
from app.platforms.specs import PLATFORM_SPECS
from app.models import Event
from app.schemas import EventCreate, PostCreate, PostOut, SEORequest, SEOResponse
from app.billing_plans import PLANS
from app.core.auth import current_user, make_token
from app.models import User
from app.services import credit_service as cr
from app.services import event_service as es
from app.seo import engine as seo
from app.services import content_service as cs
from app.services.publisher import publish_delivery

router = APIRouter()


@router.post("/seo/analyze", response_model=SEOResponse, tags=["seo"])
def seo_analyze(req: SEORequest):
    return seo.analyze(req.text, req.target_keywords).to_dict()


@router.get("/platforms", tags=["platforms"])
def platforms():
    return [{"name": n, "label": PLATFORM_SPECS[n].label, "text_limit": PLATFORM_SPECS[n].text_limit,
             "image_size": PLATFORM_SPECS[n].image_size,
             "configured": settings.dry_run or get_adapter(n).is_configured()}
            for n in registered_platforms()]


@router.post("/posts", response_model=PostOut, status_code=201, tags=["posts"])
def create_post(req: PostCreate, bg: BackgroundTasks, db: Session = Depends(get_db)):
    try:                                    # sync endpoint -> runs in threadpool (image gen is blocking)
        post = cs.create_post(db, req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if req.publish_now:
        for d in post.deliveries:
            bg.add_task(publish_delivery, d.id)
    return cs.to_out(post)


@router.get("/posts", response_model=list[PostOut], tags=["posts"])
def list_posts(limit: int = Query(50, le=200), db: Session = Depends(get_db)):
    return [cs.to_out(p) for p in cs.list_posts(db, limit)]


@router.get("/posts/{post_id}", response_model=PostOut, tags=["posts"])
def get_post(post_id: int, db: Session = Depends(get_db)):
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(404, "Post not found")
    return cs.to_out(post)


@router.post("/deliveries/{delivery_id}/publish", tags=["posts"])
def publish_now(delivery_id: int, bg: BackgroundTasks, db: Session = Depends(get_db)):
    d = db.get(Delivery, delivery_id)
    if not d:
        raise HTTPException(404, "Delivery not found")
    if d.status == DeliveryStatus.PUBLISHED.value:
        raise HTTPException(409, "Already published")
    bg.add_task(publish_delivery, delivery_id)
    return {"queued": delivery_id}


@router.post("/deliveries/{delivery_id}/cancel", tags=["posts"])
def cancel(delivery_id: int, db: Session = Depends(get_db)):
    d = db.get(Delivery, delivery_id)
    if not d or d.status not in ("draft", "scheduled", "failed"):
        raise HTTPException(409, "Delivery cannot be cancelled")
    d.status = DeliveryStatus.CANCELLED.value
    db.commit()
    return {"cancelled": delivery_id}


@router.delete("/posts/{post_id}", status_code=204, tags=["posts"])
def delete_post(post_id: int, db: Session = Depends(get_db)):
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(404, "Post not found")
    db.delete(post)
    db.commit()


@router.get("/analytics/report", tags=["analytics"])
def analytics(days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db)):
    return build_report(db, days)


@router.post("/analytics/refresh", tags=["analytics"])
def refresh(bg: BackgroundTasks):
    bg.add_task(collect_all)
    return {"queued": True}


# ------------------------------------------------------------------ Event poster flow
def _event_out(ev: Event) -> dict:
    return {"event_id": ev.id, "status": ev.status, "post_id": ev.post_id,
            "preview_url": cs.image_url(ev.poster_path), "layout": ev.layout,
            "caption": ev.caption, "hashtags": ev.hashtags, "speakers": [
                {k: v for k, v in s.items() if k != "photo_b64"} for s in ev.speakers]}


@router.post("/events", status_code=201, tags=["events"])
def create_event(req: EventCreate, db: Session = Depends(get_db), user: User = Depends(current_user)):
    try:
        cr.spend(db, user, settings.poster_cost, "poster_create")      # 10 credits; blocks at 0
    except cr.InsufficientCredits as exc:
        raise HTTPException(402, str(exc)) from exc
    try:
        ev = es.create_event(db, req, user.id)
    except Exception:
        cr.refund(db, user, settings.poster_cost, "poster_failed_refund")   # never charge for a failed render
        db.commit()
        raise
    db.commit()
    return _event_out(ev)


@router.get("/events/{event_id}", tags=["events"])
def get_event(event_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    ev = db.get(Event, event_id)
    if not ev or ev.user_id != user.id:
        raise HTTPException(404, "Event not found")
    return _event_out(ev)


@router.put("/events/{event_id}/layout", tags=["events"])
def save_layout(event_id: int, payload: dict, db: Session = Depends(get_db), user: User = Depends(current_user)):
    ev = db.get(Event, event_id)
    if not ev or ev.user_id != user.id:
        raise HTTPException(404, "Event not found")
    try:
        return _event_out(es.update_layout(db, ev, payload.get("layout"), payload.get("caption")))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/events/{event_id}/approve", tags=["events"])
def approve_event(event_id: int, payload: dict, db: Session = Depends(get_db), user: User = Depends(current_user)):
    ev = db.get(Event, event_id)
    if not ev or ev.user_id != user.id:
        raise HTTPException(404, "Event not found")
    try:
        post = es.approve(db, ev, [p.lower() for p in payload.get("platforms", ["facebook"])])
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"post_id": post.id, "deliveries": [d.id for d in post.deliveries]}


# ------------------------------------------------------------------ Accounts & credits
@router.post("/auth/register", status_code=201, tags=["auth"])
def register(payload: dict, db: Session = Depends(get_db)):
    email, pw = payload.get("email", ""), payload.get("password", "")
    if "@" not in email or len(pw) < 8:
        raise HTTPException(422, "Valid email and a password of 8+ characters required")
    try:
        u = cr.register(db, email, pw)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"token": make_token(u.id), "credits": u.credits}


@router.post("/auth/login", tags=["auth"])
def login(payload: dict, db: Session = Depends(get_db)):
    u = cr.authenticate(db, payload.get("email", ""), payload.get("password", ""))
    if not u:
        raise HTTPException(401, "Wrong email or password")
    return {"token": make_token(u.id), "credits": u.credits, "unlimited": u.unlimited}


@router.get("/me", tags=["auth"])
def me(user: User = Depends(current_user)):
    return {"email": user.email, "credits": user.credits, "unlimited": user.unlimited,
            "poster_cost": settings.poster_cost}


@router.get("/plans", tags=["billing"])
def plans():
    return PLANS
