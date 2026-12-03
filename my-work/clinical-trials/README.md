# Breast cancer trial finder

Helps relatives find open breast cancer trials the patient may be able to join.
What it does and why: [PLAN.md](PLAN.md). How it is built: [IMPLEMENTATION.md](IMPLEMENTATION.md).
Other tools in this space: [COMPETITORS.md](COMPETITORS.md).

Status: build steps 1-3 of 9 done, step 4 in progress:
- server skeleton with access key and `/health`;
- fixed test set of 30 trials in `data/trials_snapshot.json`;
- `POST /search`: recruiting trials within the chosen travel distance, nearest first;
- saved searches with 4-word codes (`/profiles`), and the screens (`app_page.py`).
  Not yet live on Render.

## Try a search

```bash
curl -s -X POST http://127.0.0.1:8000/search \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <your API_ACCESS_KEY from .env>" \
  -d '{"age_band": "50-59", "sex": "female", "country": "Germany", "city": "Berlin", "travel": "up_to_50_km"}'
```

`GET /options` lists the allowed cities, age ranges and travel choices.

## Setup

```bash
cd my-work/clinical-trials
cp .env.example .env          # then fill in API_ACCESS_KEY, CODE_HASH_KEY, DATABASE_URL
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
uvicorn main:app --port 8000 --reload   # API: open http://127.0.0.1:8000/docs
streamlit run app_page.py               # screens, in a second terminal: http://localhost:8501
pytest                                  # automatic checks
```
