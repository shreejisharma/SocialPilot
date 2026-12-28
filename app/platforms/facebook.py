from app.config import settings
from app.platforms.base import (MetricsSnapshot, PlatformAdapter, PublishError, PublishResult,
                                check, client, register)

GRAPH = f"https://graph.facebook.com/{settings.graph_api_version}"


@register
class FacebookAdapter(PlatformAdapter):
    name = "facebook"

    def is_configured(self) -> bool:
        return bool(settings.facebook_page_id and settings.facebook_page_token)

    def publish(self, text, image_path, image_url=None) -> PublishResult:
        token = {"access_token": settings.facebook_page_token}
        with client() as c:
            if image_path:
                with open(image_path, "rb") as fh:
                    r = check(c.post(f"{GRAPH}/{settings.facebook_page_id}/photos",
                                     data={"message": text, **token}, files={"source": fh}),
                              "Facebook photo post").json()
                post_id = r.get("post_id") or r.get("id")
            else:
                r = check(c.post(f"{GRAPH}/{settings.facebook_page_id}/feed",
                                 data={"message": text, **token}), "Facebook feed post").json()
                post_id = r.get("id")
        if not post_id:
            raise PublishError("Facebook returned no post id")
        return PublishResult(post_id, f"https://www.facebook.com/{post_id}")

    def fetch_metrics(self, external_id) -> MetricsSnapshot:
        token = settings.facebook_page_token
        with client() as c:
            r = check(c.get(f"{GRAPH}/{external_id}", params={
                "fields": "reactions.summary(true),comments.summary(true),shares", "access_token": token}),
                "Facebook metrics").json()
            impressions = 0
            ins = c.get(f"{GRAPH}/{external_id}/insights",
                        params={"metric": "post_impressions", "access_token": token})
            if ins.is_success and ins.json().get("data"):
                impressions = ins.json()["data"][0]["values"][0]["value"]
        return MetricsSnapshot(
            impressions=impressions,
            likes=r.get("reactions", {}).get("summary", {}).get("total_count", 0),
            comments=r.get("comments", {}).get("summary", {}).get("total_count", 0),
            shares=r.get("shares", {}).get("count", 0),
        )
