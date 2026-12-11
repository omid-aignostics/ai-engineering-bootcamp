"""Claude's readings of trials, stored in Postgres so each trial is read once, not once per search.

Table trial_reads: one row per (trial, registry last-update date, prompt version). When the
registry updates a trial, or PROMPT_VERSION changes, the trial is read again. No patient data.

    lookup()         stored readings for a list of trials ([fixed])
    read_missing()   read trials that have no stored reading yet, in parallel ([LLM]), and store them
    save()           store one reading

Without DATABASE_URL nothing is read at all: reading without storing would cost money on every search.
"""

import json
import logging
from concurrent.futures import ThreadPoolExecutor

import psycopg

import profiles

log = logging.getLogger("uvicorn.error")
WORKERS = 5

SCHEMA = """
CREATE TABLE IF NOT EXISTS trial_reads (
    nct_id         TEXT NOT NULL,
    last_update    TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    model          TEXT NOT NULL,
    answers        JSONB NOT NULL,
    summary        TEXT NOT NULL,
    problems       JSONB NOT NULL,
    cost_usd       REAL NOT NULL,
    read_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (nct_id, last_update, prompt_version)
)
"""


def last_update(study: dict) -> str:
    return study.get("statusModule", {}).get("lastUpdatePostDateStruct", {}).get("date", "")


def init_db() -> None:
    with profiles.connect() as conn:
        conn.execute(SCHEMA)
        # Added 2026-12-11: the German page shows a German summary (translate.py).
        conn.execute("ALTER TABLE trial_reads ADD COLUMN IF NOT EXISTS summary_de TEXT")


def lookup(studies: list[dict]) -> dict[str, dict]:
    """NCT ID -> stored reading for the trial's current version. Empty dict if there is no database."""
    import reader  # noqa: PLC0415  (imported late: the server starts fine without the Anthropic SDK set up)

    wanted = {s["identificationModule"]["nctId"]: last_update(s) for s in studies}
    if not wanted:
        return {}
    try:
        with profiles.connect() as conn:
            rows = conn.execute(
                "SELECT nct_id, last_update, answers, summary, summary_de, problems FROM trial_reads"
                " WHERE nct_id = ANY(%s) AND prompt_version = %s",
                (list(wanted), reader.PROMPT_VERSION),
            ).fetchall()
    except (profiles.NotConfigured, psycopg.Error) as error:
        log.warning("Trial readings unavailable: %s", type(error).__name__)
        return {}
    return {r["nct_id"]: r for r in rows if wanted[r["nct_id"]] == r["last_update"]}


def save(study: dict, result: dict, summary_de: str | None = None) -> None:
    import reader  # noqa: PLC0415

    with profiles.connect() as conn:
        conn.execute(
            "INSERT INTO trial_reads (nct_id, last_update, prompt_version, model, answers, summary, summary_de,"
            " problems, cost_usd) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            (study["identificationModule"]["nctId"], last_update(study), reader.PROMPT_VERSION, result["model"],
             json.dumps(result["labels"]), result["summary"], summary_de, json.dumps(result["problems"]),
             result["cost_usd"]),
        )


def save_german(translations: dict[str, str]) -> None:
    """Store German summaries for readings of the current prompt version."""
    import reader  # noqa: PLC0415

    with profiles.connect() as conn:
        for nct_id, text in translations.items():
            conn.execute("UPDATE trial_reads SET summary_de = %s WHERE nct_id = %s AND prompt_version = %s",
                         (text, nct_id, reader.PROMPT_VERSION))


def read_missing(studies: list[dict], limit: int | None = None) -> dict[str, dict]:
    """Read (and store) trials without a stored reading, at most `limit` of them. Returns the new readings.

    A failed read is skipped and logged by error type only; the trial is simply shown without a summary.
    """
    import reader  # noqa: PLC0415
    import translate  # noqa: PLC0415

    try:
        profiles.connect().close()  # No database, no reading (see module docstring).
    except (profiles.NotConfigured, psycopg.Error):
        return {}
    have = lookup(studies)
    todo = [s for s in studies if s["identificationModule"]["nctId"] not in have][:limit]

    def one(study: dict) -> tuple[str, dict | None]:
        nct_id = study["identificationModule"]["nctId"]
        try:
            result = reader.read_trial(study)
            try:  # A failed translation only means the German page shows the English summary.
                summary_de = translate.to_german({nct_id: result["summary"]})[0].get(nct_id)
            except Exception as error:
                log.warning("Translating %s failed: %s", nct_id, type(error).__name__)
                summary_de = None
            save(study, result, summary_de)
            return nct_id, {"answers": result["labels"], "summary": result["summary"], "summary_de": summary_de,
                            "problems": result["problems"], "cost_usd": result["cost_usd"]}
        except Exception as error:  # Never let one trial break a search.
            log.warning("Reading %s failed: %s", nct_id, type(error).__name__)
            return nct_id, None

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        return {n: r for n, r in pool.map(one, todo) if r is not None}
