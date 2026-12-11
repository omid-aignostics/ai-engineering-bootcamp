# Breast cancer trial finder: rules for coding agents

What the app does and why: PLAN.md. How it is built, build order and evals: IMPLEMENTATION.md.
Read both before changing behaviour. The user is learning: explain changes in plain words.

## Run

```bash
source .venv/bin/activate
uvicorn main:app --port 8000 --reload   # API, http://127.0.0.1:8000/docs
streamlit run app_page.py               # screens, http://localhost:8501
pytest                                  # checks; database tests need TEST_DATABASE_URL (see tests/test_profiles.py)
```

## Rules that must never break

Patient safety and honesty:
- Never show "eligible", "qualify", a score or a percentage. Say "may be able to join".
  Code checks this; do not rely on a prompt.
- Only trials from ClinicalTrials.gov are shown. Claude never adds or invents trials.
- Every reason shown for a trial quotes the trial's own text, checked word for word.
- No treatment advice, ever.

Privacy:
- The patient's answers are never sent to Claude. Claude reads trial texts only.
- Store only the basic answers (age range, sex, country, city, travel), only after the
  user agrees. Never the follow-up (medical) answers, never names, no history.
- Codes: 4 random words (`secrets`, never `random`), stored only as an HMAC with
  CODE_HASH_KEY, never in a URL, never in logs.
- Logs show status and timing only: no request bodies, codes, answers or database URLs.

Evals (IMPLEMENTATION.md section 8):
- `data/trials_snapshot.json` is never edited; fresher trials go into a new version file.
  Files in `data/golden/` change only through label_page.py (the human's review).
- Golden labels: Claude drafted the first set only because the user asked (2026-12-03).
  Never mark a label as `"by": "human"` or a trial as reviewed yourself; only the human
  does that on label_page.py. Never draft new labels without being asked. Never change a
  reviewed label; if Claude's reading disagrees, tell the user and let them decide.
- While designing an AI text (summaries, one-line descriptions, benefits, translations), generate it
  only for the 5 trials in design_sample.py (`--sample`) and show the user. Run it for all trials only
  after the user approves the result: a full run costs about a dollar each time.
- After any change to a prompt or model, run the evals and compare with the last run.
  A change that raises "may fit when it doesn't" or "non-breast trial shown" does not ship.

## Code style

- Plain code ([fixed]) and AI steps ([LLM]) stay separate; mark which is which in docstrings.
- Keys only in `.env` locally and in Render's Environment settings. Never commit `.env`.
- Typed request models with `extra="forbid"`; every endpoint except /health and /docs
  needs X-API-Key.
- Tests run without the internet: use the snapshot, not the live registry.
