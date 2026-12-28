from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl, field_validator


class SEORequest(BaseModel):
    text: str = Field(min_length=10)
    target_keywords: list[str] = []


class SEOResponse(BaseModel):
    keywords: list[str]
    hashtags: list[str]
    word_count: int
    readability: float
    score: int
    suggestions: list[str]


class PostCreate(BaseModel):
    topic: str = Field(min_length=3, max_length=300)
    body: str = Field(min_length=20, max_length=10_000)
    platforms: list[str] = Field(min_length=1)
    link: HttpUrl | None = None
    target_keywords: list[str] = []
    generate_image: bool = True
    image_prompt: str | None = None
    headline: str | None = Field(default=None, max_length=120)
    scheduled_at: datetime | None = Field(
        default=None, description="ISO-8601. Naive values are interpreted in DEFAULT_TIMEZONE.")
    publish_now: bool = False

    @field_validator("platforms")
    @classmethod
    def _lower(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(p.lower() for p in v))


class DeliveryOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    platform: str
    text: str
    image_url: str | None = None
    status: str
    scheduled_at: datetime | None
    published_at: datetime | None
    external_url: str | None
    attempts: int
    error: str | None


class PostOut(BaseModel):
    id: int
    topic: str
    body: str
    keywords: list[str]
    hashtags: list[str]
    seo_score: int
    created_at: datetime
    deliveries: list[DeliveryOut]


# ------------------------------------------------------------------ Event poster flow
class SpeakerIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    designation: str = Field(min_length=2, max_length=100)
    company: str = Field(min_length=2, max_length=100)
    photo_b64: str | None = Field(default=None, description="Base64 JPEG/PNG; optional")


class EventCreate(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    event_date: str = Field(min_length=3, max_length=40, description="e.g. 12 January 2027")
    event_time: str = Field(min_length=3, max_length=40, description="e.g. 10:00 AM onwards")
    venue: str = Field(min_length=2, max_length=120)
    speakers: list[SpeakerIn] = Field(default_factory=list, max_length=4)
    background_mode: str = Field(default="template", pattern="^(template|ai)$")
    layout: dict = Field(default_factory=dict, description="Editor overrides (text, font, colour, positions)")
    registration_link: HttpUrl | None = None
    platforms: list[str] = Field(default_factory=lambda: ["facebook"])


class EventPreviewOut(BaseModel):
    event_id: int
    preview_url: str
    layout: dict
    caption: str
    hashtags: list[str]
