"""Phase 4 - Streamlit control panel (talks to the FastAPI service only; no direct DB access)."""
import os
from datetime import datetime, time, timedelta

import httpx
import pandas as pd
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
API_KEY = os.getenv("API_KEY", "change-me")

def _headers() -> dict:
    h = {"X-API-Key": API_KEY}
    if st.session_state.get("token"):
        h["Authorization"] = f"Bearer {st.session_state['token']}"
    return h

st.set_page_config(page_title="SocialPilot", page_icon="📣", layout="wide")


def api(method: str, path: str, **kw):
    try:
        r = httpx.request(method, f"{API_URL}/v1{path}", headers=_headers(), timeout=180, **kw)
        r.raise_for_status()
        return r.json() if r.content else None
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 402:
            st.warning("Not enough credits. Please buy a pack from the Credits page.")
        else:
            st.error(f"API {e.response.status_code}: {e.response.text[:300]}")
    except httpx.HTTPError as e:
        st.error(f"Cannot reach API at {API_URL}: {e}")
    return None


# ------------------------------------------------------------------ Login gate
if not st.session_state.get("token"):
    st.title("SocialPilot – Sign in")
    tab_in, tab_up = st.tabs(["Login", "Create account (30 free credits)"])
    for tab, path, label in ((tab_in, "/auth/login", "Login"), (tab_up, "/auth/register", "Sign up")):
        with tab:
            em = st.text_input("Email", key=f"em{path}")
            pw = st.text_input("Password (8+ characters)", type="password", key=f"pw{path}")
            if st.button(label, key=f"b{path}"):
                res = api("POST", path, json={"email": em, "password": pw})
                if res:
                    st.session_state["token"] = res["token"]
                    st.rerun()
    st.stop()

me = api("GET", "/me") or {}
st.sidebar.metric("Credits", "Unlimited" if me.get("unlimited") else me.get("credits", 0))
if st.sidebar.button("Log out"):
    st.session_state.clear()
    st.rerun()

page = st.sidebar.radio("Navigate", ["🎓 Event Poster", "✍️ Compose", "🗓️ Queue", "📊 Analytics", "💳 Credits", "🔌 Platforms"])
st.sidebar.caption(f"API: {API_URL}")

# ------------------------------------------------------------------ Event Poster
if page == "🎓 Event Poster":
    import base64
    st.title("Event Poster")
    cost = me.get("poster_cost", 10)
    FONTS = ["Bold Sans", "Sans", "Serif Bold", "Mono"]

    # ---------------- step 1: details form (no event yet)
    if "event" not in st.session_state:
        st.caption(f"Creating a poster costs {cost} credits. Editing and publishing are free.")
        title = st.text_input("Event title")
        c1, c2 = st.columns(2)
        date_ = c1.text_input("Date", placeholder="12 January 2027")
        time_ = c2.text_input("Time", placeholder="10:00 AM onwards")
        venue = st.text_input("Venue")
        link = st.text_input("Registration link (optional)")

        st.subheader("Resource persons / speakers (optional)")
        n = st.number_input("How many speakers?", 0, 4, 0)
        speakers = []
        for i in range(int(n)):
            with st.container(border=True):
                st.markdown(f"**Speaker {i + 1}**")
                a, b = st.columns([1, 2])
                photo = a.file_uploader("Photo", type=["jpg", "jpeg", "png"], key=f"ph{i}")
                nm = b.text_input("Name", key=f"nm{i}")
                ds = b.text_input("Designation", key=f"ds{i}")
                co = b.text_input("Company", key=f"co{i}")
                speakers.append({"name": nm, "designation": ds, "company": co,
                                 "photo_b64": base64.b64encode(photo.getvalue()).decode() if photo else None})

        mode = st.radio("Poster background", ["Fixed blue template", "AI generated"], horizontal=True)
        ready = all([title, date_, time_, venue]) and all(s["name"] and s["designation"] and s["company"] for s in speakers)
        if st.button(f"🎨 Create poster ({cost} credits)", type="primary", disabled=not ready):
            with st.spinner("Designing your poster..."):
                res = api("POST", "/events", json={
                    "title": title, "event_date": date_, "event_time": time_, "venue": venue,
                    "speakers": speakers, "registration_link": link or None,
                    "background_mode": "ai" if mode == "AI generated" else "template"})
            if res:
                st.session_state["event"] = res
                st.rerun()

    # ---------------- step 2: preview + editor
    else:
        ev = st.session_state["event"]
        lay = ev["layout"]
        left, right = st.columns([3, 2])
        with left:
            st.image(ev["preview_url"] + f"?v={st.session_state.get('rev', 0)}", caption="Header and footer are fixed")
        with right:
            st.subheader("Editor")
            st.caption("Change text, font, colour and position. Click Apply to refresh the preview.")

            def edit_el(label, el, key):
                with st.expander(label, expanded=False):
                    el["text"] = st.text_input("Text", el["text"], key=f"{key}t")
                    c1, c2 = st.columns(2)
                    el["size"] = c1.slider("Size", 14, 120, int(el["size"]), key=f"{key}s")
                    el["font"] = c2.selectbox("Font", FONTS, FONTS.index(el.get("font", "Bold Sans")), key=f"{key}f")
                    el["color"] = st.color_picker("Colour", el.get("color", "#ffffff"), key=f"{key}c")
                    p1, p2 = st.columns(2)
                    el["x"] = p1.slider("Left / right", 0, 1080, int(el["x"]), key=f"{key}x")
                    el["y"] = p2.slider("Up / down", 170, 1230, int(el["y"]), key=f"{key}y")

            for k, lab in (("title", "Title"), ("date", "Date"), ("time", "Time"), ("venue", "Venue")):
                edit_el(lab, lay[k], k)
            for i, sp in enumerate(lay.get("speakers", [])):
                with st.expander(f"Speaker {i + 1} photo and text"):
                    ph = sp["photo"]
                    ph["size"] = st.slider("Photo size", 80, 420, int(ph["size"]), key=f"ps{i}")
                    q1, q2 = st.columns(2)
                    ph["x"] = q1.slider("Photo left / right", 0, 1080, int(ph["x"]), key=f"px{i}")
                    ph["y"] = q2.slider("Photo up / down", 170, 1230, int(ph["y"]), key=f"py{i}")
                for k in ("name", "designation", "company"):
                    edit_el(f"Speaker {i + 1} {k}", sp[k], f"s{i}{k}")

            caption = st.text_area("Caption", ev["caption"], height=220)
            if st.button("🔄 Apply changes"):
                res = api("PUT", f"/events/{ev['event_id']}/layout", json={"layout": lay, "caption": caption})
                if res:
                    st.session_state["event"] = res
                    st.session_state["rev"] = st.session_state.get("rev", 0) + 1
                    st.rerun()
            st.divider()
            if st.button("✅ Approve & publish to Facebook", type="primary"):
                api("PUT", f"/events/{ev['event_id']}/layout", json={"layout": lay, "caption": caption})
                res = api("POST", f"/events/{ev['event_id']}/approve", json={"platforms": ["facebook"]})
                if res:
                    st.success("Approved. Publishing to Facebook now.")
                    st.session_state.pop("event")
            if st.button("New poster"):
                st.session_state.pop("event")
                st.rerun()

# ------------------------------------------------------------------ Credits
elif page == "💳 Credits":
    st.title("Credits")
    st.write(f"Each poster costs {me.get('poster_cost', 10)} credits. New accounts get 30 free credits.")
    for pid, p in (api("GET", "/plans") or {}).items():
        c = st.columns([3, 2, 2])
        c[0].write(f"**{p['label']}**")
        c[1].write(f"${p['price_usd']}" + ("" if p["unlimited"] else f" for {p['credits']} credits"))
        c[2].button("Buy (coming soon)", key=pid, disabled=True)

# ------------------------------------------------------------------ Compose
elif page == "✍️ Compose":
    st.title("Compose & Schedule")
    platforms = api("GET", "/platforms") or []
    left, right = st.columns([3, 2])
    with left:
        topic = st.text_input("Topic / headline", placeholder="Why edge AI is reshaping IoT")
        body = st.text_area("Post copy", height=220)
        kws = st.text_input("Target keywords (comma separated)")
        link = st.text_input("Link (optional)")
        names = st.multiselect("Platforms", [p["name"] for p in platforms],
                               default=[p["name"] for p in platforms][:2],
                               format_func=lambda n: next(p["label"] for p in platforms if p["name"] == n))
        gen_img = st.checkbox("Generate AI image + branded overlay", value=True)
        img_prompt = st.text_input("Custom image prompt (optional)") if gen_img else None
        mode = st.radio("When", ["Save as draft", "Publish now", "Schedule"], horizontal=True)
        sched = None
        if mode == "Schedule":
            c1, c2 = st.columns(2)
            d = c1.date_input("Date", datetime.now().date() + timedelta(days=1))
            t = c2.time_input("Time", time(10, 0))
            sched = datetime.combine(d, t).isoformat()   # naive -> server DEFAULT_TIMEZONE
    with right:
        st.subheader("SEO preview")
        if st.button("Analyze", disabled=len(body) < 10):
            rep = api("POST", "/seo/analyze", json={
                "text": body, "target_keywords": [k.strip() for k in kws.split(",") if k.strip()]})
            if rep:
                st.metric("SEO score", f"{rep['score']}/100")
                st.progress(rep["score"] / 100)
                st.write(f"**Readability:** {rep['readability']}  ·  **Words:** {rep['word_count']}")
                st.write("**Keywords:** " + ", ".join(rep["keywords"]))
                st.write("**Hashtags:** " + " ".join(rep["hashtags"]))
                for s in rep["suggestions"]:
                    st.warning(s)
    if st.button("🚀 Create", type="primary", disabled=not (topic and len(body) >= 20 and names)):
        with st.spinner("Optimising copy, generating & compositing images…"):
            res = api("POST", "/posts", json={
                "topic": topic, "body": body, "platforms": names, "link": link or None,
                "target_keywords": [k.strip() for k in kws.split(",") if k.strip()],
                "generate_image": gen_img, "image_prompt": img_prompt or None,
                "scheduled_at": sched, "publish_now": mode == "Publish now"})
        if res:
            st.success(f"Post #{res['id']} created (SEO {res['seo_score']}).")
            cols = st.columns(max(len(res["deliveries"]), 1))
            for col, d in zip(cols, res["deliveries"]):
                with col:
                    st.caption(f"{d['platform']} · {d['status']}")
                    if d["image_url"]:
                        st.image(d["image_url"])
                    st.text(d["text"])

# ------------------------------------------------------------------ Queue
elif page == "🗓️ Queue":
    st.title("Publishing Queue")
    if st.button("Refresh"):
        st.rerun()
    posts = api("GET", "/posts") or []
    for p in posts:
        with st.expander(f"#{p['id']} · {p['topic']} · SEO {p['seo_score']}"):
            for d in p["deliveries"]:
                c = st.columns([2, 2, 3, 1, 1])
                c[0].write(f"**{d['platform']}**")
                c[1].write(d["status"] + (f" ({d['attempts']}x)" if d["attempts"] else ""))
                c[2].write(d["scheduled_at"] or "—")
                if d["external_url"]:
                    c[2].markdown(f"[open]({d['external_url']})")
                if d["error"]:
                    st.caption(f"⚠️ {d['error']}")
                if d["status"] in ("draft", "scheduled", "failed") and c[3].button("Now", key=f"n{d['id']}"):
                    api("POST", f"/deliveries/{d['id']}/publish")
                    st.toast("Queued")
                if d["status"] in ("draft", "scheduled", "failed") and c[4].button("✖", key=f"c{d['id']}"):
                    api("POST", f"/deliveries/{d['id']}/cancel")
                    st.rerun()

# ------------------------------------------------------------------ Analytics
elif page == "📊 Analytics":
    st.title("Analytics")
    days = st.slider("Window (days)", 7, 90, 30)
    c1, c2 = st.columns([1, 5])
    if c1.button("Refresh metrics"):
        api("POST", "/analytics/refresh")
        st.toast("Collection queued")
    rep = api("GET", f"/analytics/report?days={days}")
    if rep and rep["totals"]:
        t = rep["totals"]
        m = st.columns(4)
        m[0].metric("Posts", t["posts"])
        m[1].metric("Impressions", f"{t['impressions']:,}")
        m[2].metric("Engagements", f"{t['engagements']:,}")
        m[3].metric("Engagement rate", f"{t['engagement_rate']:.2%}")
        st.subheader("By platform")
        st.dataframe(pd.DataFrame(rep["platforms"]), use_container_width=True)
        ts = pd.DataFrame(rep["timeseries"])
        if not ts.empty:
            st.subheader("Engagements over time")
            st.line_chart(ts.pivot_table(index="day", columns="platform", values="engagements", aggfunc="sum"))
        a, b = st.columns(2)
        a.subheader("Best posting hours (UTC)")
        a.bar_chart(pd.DataFrame(rep["best_hours"]).set_index("hour"))
        b.subheader("Top posts")
        b.dataframe(pd.DataFrame(rep["top_posts"]), use_container_width=True)
    else:
        st.info("No metrics yet — publish something and click *Refresh metrics*.")

# ------------------------------------------------------------------ Platforms
else:
    st.title("Connected Platforms")
    for p in api("GET", "/platforms") or []:
        st.write(f"{'✅' if p['configured'] else '❌'} **{p['label']}** — limit {p['text_limit']} chars, "
                 f"image {p['image_size'][0]}×{p['image_size'][1]}")
