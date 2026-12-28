import re
from pathlib import Path
from urllib.parse import quote

from app.config import settings
from app.platforms.base import (MetricsSnapshot, PlatformAdapter, PublishError, PublishResult,
                                check, client, register)

# LinkedIn "little text" reserved characters must be escaped in commentary (# is left for hashtags)
_RESERVED = re.compile(r"([\\|{}@\[\]()<>*_~])")


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {settings.linkedin_access_token}",
        "LinkedIn-Version": settings.linkedin_api_version,
        "X-Restli-Protocol-Version": "2.0.0",
    }


@register
class LinkedInAdapter(PlatformAdapter):
    name = "linkedin"
    base = "https://api.linkedin.com/rest"

    def is_configured(self) -> bool:
        return bool(settings.linkedin_access_token and settings.linkedin_author_urn)

    def _upload_image(self, c, path: Path) -> str:
        init = check(c.post(f"{self.base}/images?action=initializeUpload", headers=_headers(),
                            json={"initializeUploadRequest": {"owner": settings.linkedin_author_urn}}),
                     "LinkedIn initializeUpload").json()["value"]
        check(c.put(init["uploadUrl"], content=path.read_bytes(),
                    headers={"Authorization": f"Bearer {settings.linkedin_access_token}"}),
              "LinkedIn image upload")
        return init["image"]

    def publish(self, text, image_path, image_url=None) -> PublishResult:
        with client() as c:
            body = {
                "author": settings.linkedin_author_urn,
                "commentary": _RESERVED.sub(r"\\\1", text),
                "visibility": "PUBLIC",
                "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [],
                                 "thirdPartyDistributionChannels": []},
                "lifecycleState": "PUBLISHED",
                "isReshareDisabledByAuthor": False,
            }
            if image_path:
                body["content"] = {"media": {"id": self._upload_image(c, image_path)}}
            r = check(c.post(f"{self.base}/posts", headers=_headers(), json=body), "LinkedIn create post")
            urn = r.headers.get("x-restli-id")
            if not urn:
                raise PublishError("LinkedIn returned no post URN")
            return PublishResult(urn, f"https://www.linkedin.com/feed/update/{urn}")

    def fetch_metrics(self, external_id) -> MetricsSnapshot:
        # Member posts expose likes/comments via socialActions; impressions need org-level statistics.
        with client() as c:
            r = check(c.get(f"{self.base}/socialActions/{quote(external_id, safe='')}", headers=_headers()),
                      "LinkedIn socialActions").json()
        return MetricsSnapshot(
            likes=r.get("likesSummary", {}).get("totalLikes", 0),
            comments=r.get("commentsSummary", {}).get("aggregatedTotalComments", 0),
        )
