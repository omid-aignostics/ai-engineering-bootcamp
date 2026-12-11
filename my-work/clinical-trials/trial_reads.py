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
import os
from concurrent.futures import ThreadPoolExecutor

import psycopg

import profiles

log = logging.getLogger("uvicorn.error")
WORKERS = 5

# Readings already fetched from the database, by (trial, registry version, prompt version). A stored
# reading never changes for that key, so it can be kept in memory: filter changes then need no database.
_remembered: dict[tuple[str, str, str], dict] = {}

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
        # Added 2026-12-11: one-line table descriptions, at most 70 characters (short_lines.py).
        conn.execute("ALTER TABLE trial_reads ADD COLUMN IF NOT EXISTS line_de TEXT")
        conn.execute("ALTER TABLE trial_reads ADD COLUMN IF NOT EXISTS line_en TEXT")
        # Added 2026-12-12: what taking part concretely offers, with quotes (gains.py).
        conn.execute("ALTER TABLE trial_reads ADD COLUMN IF NOT EXISTS gains JSONB")


def lookup(studies: list[dict]) -> dict[str, dict]:
    """NCT ID -> stored reading for the trial's current version. Empty dict if there is no database."""
    import reader  # noqa: PLC0415  (imported late: the server starts fine without the Anthropic SDK set up)

    wanted = {s["identificationModule"]["nctId"]: last_update(s) for s in studies}
    found = {n: _remembered[(n, u, reader.PROMPT_VERSION)] for n, u in wanted.items()
             if (n, u, reader.PROMPT_VERSION) in _remembered}
    missing = [n for n in wanted if n not in found]
    if not missing:
        return found
    try:
        with profiles.pooled() as conn:
            rows = conn.execute(
                "SELECT nct_id, last_update, answers, summary, summary_de, line_de, line_en, gains, problems FROM trial_reads"
                " WHERE nct_id = ANY(%s) AND prompt_version = %s",
                (missing, reader.PROMPT_VERSION),
            ).fetchall()
    except (profiles.NotConfigured, psycopg.Error) as error:
        log.warning("Trial readings unavailable: %s", type(error).__name__)
        return found
    for r in rows:
        if wanted[r["nct_id"]] == r["last_update"]:
            found[r["nct_id"]] = r
            _remembered[(r["nct_id"], r["last_update"], reader.PROMPT_VERSION)] = r
    return found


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


def save_lines(lines: dict[str, dict[str, str]]) -> None:
    """Store one-line table descriptions for readings of the current prompt version."""
    import reader  # noqa: PLC0415

    with profiles.connect() as conn:
        for nct_id, line in lines.items():
            conn.execute("UPDATE trial_reads SET line_de = %s, line_en = %s WHERE nct_id = %s AND prompt_version = %s",
                         (line["de"], line["en"], nct_id, reader.PROMPT_VERSION))


def save_gains(nct_id: str, items: list[dict]) -> None:
    """Store what taking part offers (gains.py) for the reading of the current prompt version."""
    import reader  # noqa: PLC0415

    with profiles.connect() as conn:
        conn.execute("UPDATE trial_reads SET gains = %s WHERE nct_id = %s AND prompt_version = %s",
                     (json.dumps(items), nct_id, reader.PROMPT_VERSION))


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
    import short_lines  # noqa: PLC0415
    import translate  # noqa: PLC0415

    if not studies or not os.environ.get("DATABASE_URL"):  # Nothing to do, or no database: no reading.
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
            line = {}
            try:  # A missing line only means the table shows the summary instead.
                line = short_lines.describe({nct_id: result["summary"]})[0].get(nct_id, {})
                if line:
                    save_lines({nct_id: line})
            except Exception as error:
                log.warning("Shortening %s failed: %s", nct_id, type(error).__name__)
            return nct_id, {"answers": result["labels"], "summary": result["summary"], "summary_de": summary_de,
                            "line_de": line.get("de"), "line_en": line.get("en"),
                            "problems": result["problems"], "cost_usd": result["cost_usd"]}
        except Exception as error:  # Never let one trial break a search.
            log.warning("Reading %s failed: %s", nct_id, type(error).__name__)
            return nct_id, None

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        return {n: r for n, r in pool.map(one, todo) if r is not None}
