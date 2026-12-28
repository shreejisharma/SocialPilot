"""Phase 5 expansion example: Bluesky (AT Protocol) in ~60 lines."""
from datetime import datetime, timezone

from app.config import settings
from app.platforms.base import (MetricsSnapshot, PlatformAdapter, PublishError, PublishResult,
                                check, client, register)

PDS = "https://bsky.social/xrpc"


@register
class BlueskyAdapter(PlatformAdapter):
    name = "bluesky"

    def is_configured(self) -> bool:
        return bool(settings.bluesky_handle and settings.bluesky_app_password)

    def _session(self, c) -> dict:
        return check(c.post(f"{PDS}/com.atproto.server.createSession", json={
            "identifier": settings.bluesky_handle, "password": settings.bluesky_app_password}),
            "Bluesky login").json()

    def publish(self, text, image_path, image_url=None) -> PublishResult:
        with client() as c:
            s = self._session(c)
            auth = {"Authorization": f"Bearer {s['accessJwt']}"}
            record = {"$type": "app.bsky.feed.post", "text": text,
                      "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")}
            if image_path:
                blob = check(c.post(f"{PDS}/com.atproto.repo.uploadBlob", headers={**auth, "Content-Type": "image/jpeg"},
                                    content=image_path.read_bytes()), "Bluesky uploadBlob").json()["blob"]
                record["embed"] = {"$type": "app.bsky.embed.images",
                                   "images": [{"alt": text[:100], "image": blob}]}
            r = check(c.post(f"{PDS}/com.atproto.repo.createRecord", headers=auth, json={
                "repo": s["did"], "collection": "app.bsky.feed.post", "record": record}), "Bluesky post").json()
        if "uri" not in r:
            raise PublishError("Bluesky returned no URI")
        rkey = r["uri"].rsplit("/", 1)[-1]
        return PublishResult(r["uri"], f"https://bsky.app/profile/{settings.bluesky_handle}/post/{rkey}")

    def fetch_metrics(self, external_id) -> MetricsSnapshot:
        with client() as c:
            p = check(c.get(f"{PDS}/app.bsky.feed.getPosts", params={"uris": external_id}),
                      "Bluesky getPosts").json().get("posts", [{}])[0]
        return MetricsSnapshot(likes=p.get("likeCount", 0), comments=p.get("replyCount", 0),
                               shares=p.get("repostCount", 0) + p.get("quoteCount", 0))
