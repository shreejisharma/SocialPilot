install:  ; pip install -r requirements.txt
api:      ; uvicorn app.main:app --reload --port 8000
ui:       ; streamlit run ui/streamlit_app.py
test:     ; pytest -q
up:       ; docker compose up --build
