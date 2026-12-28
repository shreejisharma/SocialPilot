"""Central typed configuration (12-factor: everything comes from env / .env)."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    # core
    app_name: str = "SocialPilot"
    environment: str = "development"
    api_key: str = "change-me"
    database_url: str = "sqlite:///./data/app.db"
    media_dir: Path = Path("data/media")
    assets_dir: Path = Path("assets")
    public_base_url: str = "http://localhost:8000"
    default_timezone: str = "Asia/Kolkata"
    dry_run: bool = True
    brand_name: str = "SocialPilot"

    # accounts & credits
    jwt_secret: str = "change-this-secret"
    jwt_expire_hours: int = 72
    signup_credits: int = 30          # free credits for every new account
    poster_cost: int = 10             # credits deducted per new poster

    # scheduler
    dispatch_interval_seconds: int = 30
    metrics_interval_hours: int = 6
    metrics_lookback_days: int = 14
    max_publish_attempts: int = 3
    enable_scheduler: bool = True

    # image generation
    openai_api_key: str = ""
    image_model: str = "gpt-image-1"

    # linkedin
    linkedin_access_token: str = ""
    linkedin_author_urn: str = ""
    linkedin_api_version: str = "202506"

    # meta graph
    graph_api_version: str = "v21.0"
    facebook_page_id: str = ""
    facebook_page_token: str = ""
    instagram_user_id: str = ""
    instagram_token: str = ""

    # twitter / x
    twitter_api_key: str = ""
    twitter_api_secret: str = ""
    twitter_access_token: str = ""
    twitter_access_secret: str = ""

    # bluesky
    bluesky_handle: str = ""
    bluesky_app_password: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
