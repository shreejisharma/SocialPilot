import time

from app.config import settings
from app.platforms.base import (MetricsSnapshot, PlatformAdapter, PublishError, PublishResult,
                                check, client, register)

GRAPH = f"https://graph.facebook.com/{settings.graph_api_version}"


@register
class InstagramAdapter(PlatformAdapter):
    """Instagram Content Publishing: create container from a PUBLIC image URL -> poll -> publish."""
    name = "instagram"

    def is_configured(self) -> bool:
        return bool(settings.instagram_user_id and (settings.instagram_token or settings.facebook_page_token))

    @property
    def _token(self) -> str:
        return settings.instagram_token or settings.facebook_page_token

    def publish(self, text, image_path, image_url=None) -> PublishResult:
        if not image_url:
            raise PublishError("Instagram requires an image")
        if "localhost" in image_url or "127.0.0.1" in image_url:
            raise PublishError("PUBLIC_BASE_URL must be publicly reachable for Instagram (use a tunnel/CDN)")
        uid = settings.instagram_user_id
        with client() as c:
            container = check(c.post(f"{GRAPH}/{uid}/media", data={
                "image_url": image_url, "caption": text, "access_token": self._token}),
                "Instagram create container").json()["id"]
            for _ in range(15):                                   # wait for FINISHED (<= ~30s)
                st = check(c.get(f"{GRAPH}/{container}", params={
                    "fields": "status_code", "access_token": self._token}), "Instagram status").json()
                if st.get("status_code") == "FINISHED":
                    break
                if st.get("status_code") == "ERROR":
                    raise PublishError(f"Instagram container error: {st}")
                time.sleep(2)
            else:
                raise PublishError("Instagram container timed out", retryable=True)
            media_id = check(c.post(f"{GRAPH}/{uid}/media_publish", data={
                "creation_id": container, "access_token": self._token}), "Instagram publish").json()["id"]
            permalink = ""
            meta = c.get(f"{GRAPH}/{media_id}", params={"fields": "permalink", "access_token": self._token})
            if meta.is_success:
                permalink = meta.json().get("permalink", "")
        return PublishResult(media_id, permalink)

    def fetch_metrics(self, external_id) -> MetricsSnapshot:
        with client() as c:
            r = check(c.get(f"{GRAPH}/{external_id}", params={
                "fields": "like_count,comments_count", "access_token": self._token}), "Instagram metrics").json()
            reach = 0
            ins = c.get(f"{GRAPH}/{external_id}/insights",
                        params={"metric": "reach", "access_token": self._token})
            if ins.is_success and ins.json().get("data"):
                reach = ins.json()["data"][0]["values"][0]["value"]
        return MetricsSnapshot(impressions=reach, likes=r.get("like_count", 0), comments=r.get("comments_count", 0))
