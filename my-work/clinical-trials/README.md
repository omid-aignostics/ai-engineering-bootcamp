# Breast cancer trial finder

Helps relatives find open breast cancer trials the patient may be able to join.
What it does and why: [PLAN.md](PLAN.md). How it is built: [IMPLEMENTATION.md](IMPLEMENTATION.md).
Other tools in this space: [COMPETITORS.md](COMPETITORS.md).

Status: build steps 1-2 of 9 done (server skeleton with access key and `/health`; fixed
test set of 30 trials in `data/trials_snapshot.json`).

## Setup

```bash
cd my-work/clinical-trials
cp .env.example .env          # then fill in API_ACCESS_KEY (more keys in later steps)
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
uvicorn main:app --port 8000 --reload   # then open http://127.0.0.1:8000/docs
pytest                                  # automatic checks
```
