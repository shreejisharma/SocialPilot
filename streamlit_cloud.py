"""One-command launcher: API (background thread) + UI. Works locally and on Streamlit Cloud."""
import os
import runpy
import socket
import sys
import threading
import time
from pathlib import Path

import httpx
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

# Streamlit Cloud "Secrets" -> environment variables (locally .env is used)
try:
    for k, v in st.secrets.items():
        if isinstance(v, (str, int, float, bool)):
            os.environ[k] = str(v)
except Exception:
    pass  # no secrets file on a laptop

from app.config import settings  # noqa: E402

PORT = 8000
os.environ["API_URL"] = f"http://127.0.0.1:{PORT}"
os.environ["API_KEY"] = settings.api_key


def port_open() -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", PORT)) == 0


@st.cache_resource(show_spinner=False)
def start_api():
    if not port_open():
        import uvicorn
        threading.Thread(target=uvicorn.run, args=("app.main:app",),
                         kwargs={"host": "127.0.0.1", "port": PORT}, daemon=True).start()
    for _ in range(60):
        if port_open():
            return True
        time.sleep(0.5)
    raise RuntimeError("API did not start - check the logs")


start_api()

# Site password (set APP_PASSWORD in Streamlit secrets for online use)
password = os.getenv("APP_PASSWORD")
if password and not st.session_state.get("site_ok"):
    typed = st.text_input("Site password", type="password")
    if typed != password:
        st.stop()
    st.session_state["site_ok"] = True
    st.rerun()

# The browser cannot reach the internal API online, so fetch images on the server side
if not hasattr(st, "_original_image"):
    st._original_image = st.image

    def image(src, *args, **kwargs):
        base = settings.public_base_url.rstrip("/") + "/media/"
        if isinstance(src, str) and src.startswith(base):
            src = httpx.get(f"http://127.0.0.1:{PORT}/media/{src[len(base):]}", timeout=30).content
        return st._original_image(src, *args, **kwargs)

    st.image = image

runpy.run_path(str(ROOT / "ui" / "streamlit_app.py"), run_name="__main__")
