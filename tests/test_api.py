from fastapi.testclient import TestClient

from app.main import app

H = {"X-API-Key": "test-key"}
BODY = "Edge AI is changing IoT. Learn how local inference cuts latency and cloud cost for industrial teams today."


def test_auth_required():
    with TestClient(app) as c:
        assert c.get("/v1/platforms").status_code == 401


def test_full_flow_publish_and_analytics():
    from app.analytics.collector import collect_all
    from app.services.publisher import dispatch_due
    with TestClient(app) as c:
        r = c.post("/v1/posts", headers=H, json={
            "topic": "Edge AI for IoT", "body": BODY, "platforms": ["linkedin", "instagram", "twitter"],
            "publish_now": True})
        assert r.status_code == 201, r.text
        post = r.json()
        assert len(post["deliveries"]) == 3 and all(d["image_url"] for d in post["deliveries"])
        dispatch_due()                                  # background task may already have run; both are safe
        got = c.get(f"/v1/posts/{post['id']}", headers=H).json()
        assert {d["status"] for d in got["deliveries"]} == {"published"}
        collect_all()
        rep = c.get("/v1/analytics/report?days=7", headers=H).json()
        assert rep["totals"]["posts"] == 3
        media = c.get(post["deliveries"][0]["image_url"].replace("http://localhost:8000", ""))
        assert media.status_code == 200 and media.headers["content-type"] == "image/jpeg"


def test_unknown_platform():
    with TestClient(app) as c:
        r = c.post("/v1/posts", headers=H, json={"topic": "abc", "body": BODY, "platforms": ["myspace"]})
        assert r.status_code == 422
