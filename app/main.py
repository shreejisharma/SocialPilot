from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.config import settings
from app.core.database import init_db
from app.core.logging import setup_logging
from app.core.security import require_api_key
from app.scheduler.scheduler import start_scheduler, stop_scheduler

settings.media_dir.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    init_db()
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")   # Instagram fetches from here
app.include_router(router, prefix="/v1", dependencies=[Depends(require_api_key)])


@app.get("/health", tags=["ops"])
def health():
    return {"status": "ok", "env": settings.environment, "dry_run": settings.dry_run}
