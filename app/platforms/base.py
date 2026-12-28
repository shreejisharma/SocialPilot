"""Adapter contract + registry. A new network = one subclass + @register + one PlatformSpec."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

import httpx

from app.platforms.specs import PLATFORM_SPECS, PlatformSpec


class PublishError(Exception):
    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


@dataclass
class PublishResult:
    external_id: str
    url: str = ""


@dataclass
class MetricsSnapshot:
    impressions: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    clicks: int = 0


def check(resp: httpx.Response, what: str) -> httpx.Response:
    """Translate HTTP failures into PublishError; 429/5xx are retryable."""
    if resp.is_success:
        return resp
    retry = resp.status_code == 429 or resp.status_code >= 500
    raise PublishError(f"{what} failed [{resp.status_code}]: {resp.text[:400]}", retryable=retry)


def client() -> httpx.Client:
    return httpx.Client(timeout=httpx.Timeout(45.0, connect=10.0))


class PlatformAdapter(ABC):
    name: str

    @property
    def spec(self) -> PlatformSpec:
        return PLATFORM_SPECS[self.name]

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def publish(self, text: str, image_path: Path | None, image_url: str | None) -> PublishResult: ...

    @abstractmethod
    def fetch_metrics(self, external_id: str) -> MetricsSnapshot: ...


_REGISTRY: dict[str, type[PlatformAdapter]] = {}


def register(cls: type[PlatformAdapter]) -> type[PlatformAdapter]:
    _REGISTRY[cls.name] = cls
    return cls


def get_adapter(name: str) -> PlatformAdapter:
    if name not in _REGISTRY:
        raise KeyError(f"Unknown platform '{name}'")
    return _REGISTRY[name]()


def registered_platforms() -> list[str]:
    return sorted(_REGISTRY)
