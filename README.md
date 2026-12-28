# SocialPilot — Automated Social Media Management System

FastAPI + SEO engine → AI imagery & PIL compositing → LinkedIn / Facebook / Instagram / Twitter(X) / Bluesky
→ APScheduler + Streamlit → analytics. SQLite by default, Postgres-ready via `DATABASE_URL`.

## Architecture
```
Streamlit UI (ui/) ──HTTP+API key──▶ FastAPI (app/main.py, /v1)
                                       │
   Phase 1  app/api/routes.py · app/seo/engine.py · app/schemas.py
   Phase 2  app/ai/image_generator.py (provider interface) · app/ai/compositor.py (PIL)
   Phase 3  app/platforms/{base,specs,linkedin,facebook,instagram,twitter}.py · services/publisher.py
   Phase 4  app/scheduler/scheduler.py (dispatch every 30s) · ui/streamlit_app.py
   Phase 5  app/analytics/{collector,reports}.py · platforms/bluesky.py (plug-in example)
                                       │
                              SQLAlchemy: Post → Delivery → Metric
```
Request flow: `POST /v1/posts` → SEO analysis → base image (AI or procedural fallback) → per-platform text
adaptation + image crop/overlay → one `Delivery` row per platform → scheduler (or "publish now") claims the row
atomically, calls the adapter, records external id/URL; failures retry with exponential backoff.

## Quick start
```bash
cp .env.example .env            # keep DRY_RUN=true first
pip install -r requirements.txt
make api                        # http://localhost:8000/docs
make ui                         # http://localhost:8501
make test
# or: docker compose up --build
```
Go live: set `DRY_RUN=false`, fill credentials, and set `PUBLIC_BASE_URL` to a public HTTPS URL (Instagram
downloads the image from `/media/...`).

## Credentials needed
| Platform | What you need |
|---|---|
| LinkedIn | OAuth token with `w_member_social` (or `w_organization_social`), author URN, Posts API version |
| Facebook | Page ID + long-lived **Page** token (`pages_manage_posts`, `pages_read_engagement`) |
| Instagram | Business/Creator IG user ID linked to the Page; `instagram_content_publish` |
| Twitter/X | App with Read+Write; API key/secret + access token/secret (OAuth 1.0a) |
| Bluesky | Handle + app password |

## Adding a platform (Phase 5)
1. Add a `PlatformSpec` in `app/platforms/specs.py`.
2. Create `app/platforms/<name>.py` with a `@register` adapter (`is_configured`, `publish`, `fetch_metrics`).
3. Import it in `app/platforms/__init__.py`. The API, UI, scheduler and analytics pick it up automatically.

## Production hardening checklist
- Replace SQLite with Postgres; run API with multiple workers **and** set `ENABLE_SCHEDULER=true` on exactly one
  instance (or move jobs to Celery/RQ — the `publish_delivery` claim step is already idempotent).
- Store tokens in a secrets manager; implement LinkedIn/Meta token refresh (tokens expire in ~60 days).
- Put the API behind HTTPS + a reverse proxy; serve `/media` from S3/CDN for Instagram.
- Verify current API versions/scopes in each platform's docs; these change frequently.
- Replace the static API key with OAuth/JWT if multiple users are needed.


## Event Poster flow (added)
Login -> Event Poster page -> title, date, time, venue, optional speakers (photo, name, designation, company)
-> poster is rendered (fixed header/footer from `app/brand.py` + `assets/logo.png`, `header.png`, `footer.png`;
middle is a blue template or AI background) -> editor (text, font, colour, position, photo size/position)
-> Approve -> queued to Facebook by the scheduler.

Credits: 30 free on signup, 10 per poster (`SIGNUP_CREDITS`, `POSTER_COST` in `.env`). Packs live in
`app/billing_plans.py`. **Payment is not wired yet** - add a Razorpay/Stripe webhook that calls
`credit_service.grant_plan()` after a verified payment. Set a strong `JWT_SECRET` before going live.

Not built yet: reach-based keyword/hashtag/caption learning with approval.
