# Breast cancer trial finder

Helps relatives find open breast cancer trials the patient may be able to join.
What it does and why: [PLAN.md](PLAN.md). How it is built: [IMPLEMENTATION.md](IMPLEMENTATION.md).
Other tools in this space: [COMPETITORS.md](COMPETITORS.md).

Status: build steps 1-4 of 9 done (Session 4 milestone):
- server skeleton with access key and `/health`;
- fixed test set of 30 trials in `data/trials_snapshot.json`;
- `POST /search`: recruiting trials within the chosen travel distance, nearest first;
- saved searches with 4-word codes (`/profiles`), and the screens (`app_page.py`);
- live on Render (web service + Render Postgres, Frankfurt). Memory check passed
  2026-12-03: a search saved on one server was loaded on a newly created one.

Step 5 (golden set and eval script) done on 2026-12-03, with Claude's draft labels waiting
for human review on `label_page.py`. Step 6 started: `reader.py` (Claude Sonnet 5.5 reads each
trial; `python reader.py NCT07173751` reads one), first eval run saved in `evals/runs/`.
The family page shows Claude's one-sentence summary on each card and hides trials Claude read
as not for breast cancer. All 106 recruiting trials in Germany were read ahead on 2026-12-03
($1.29, stored in `trial_reads`); a search reads at most 10 new or updated trials itself.

## Deploy on Render

| Setting | Value |
|---|---|
| Branch / Root Directory | `clinical-trials` / `my-work/clinical-trials` |
| Region | Frankfurt, same as the database |
| Build / Start | `pip install -r requirements.txt` / `uvicorn main:app --host 0.0.0.0 --port $PORT` |
| Health Check Path | `/health` |
| Environment | `API_ACCESS_KEY`, `CODE_HASH_KEY` (same as local `.env`), `DATABASE_URL` (Internal URL) |

The free Render Postgres expires 30 days after creation (created 2026-12-03, so on
2027-01-02). Upgrade it or move to another Postgres before then; only `DATABASE_URL`
changes, and `CODE_HASH_KEY` must stay the same or saved codes stop working.

Screens on your Mac against the live server:
`TRIALS_API_URL=https://<your-service>.onrender.com streamlit run app_page.py`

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
streamlit run label_page.py --server.port 8502   # review the golden labels (no server needed)
python evals/run_eval.py reading        # eval: Claude's readings vs. the golden set (step 6 on)
python evals/run_eval.py drafts         # how many of Claude's draft labels you changed
python scripts/read_ahead.py --dry-run  # trials without a stored reading, and the rough cost
python scripts/read_ahead.py            # read them now (Claude Sonnet, about 1-2 cents per trial)
```
