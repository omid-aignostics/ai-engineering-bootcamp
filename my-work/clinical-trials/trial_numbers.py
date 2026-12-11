"""Short, fixed numbers for trials ("Studie 104"), so people can find a trial again days later.

Registry IDs (NCT05696626) and medical titles are hard to remember. Every trial gets a number the
first time the app shows it, stored in Postgres, and keeps it forever: "Studie 104" next week is
still the same trial. Numbers start at 101, so they have three digits for a long time.

    numbers_for()   {nct_id: number} for a list of trials, giving new trials the next free numbers.

Plain code ([fixed]), no AI. Without a database there are no numbers; the page then shows none.
"""

import logging

import psycopg

import profiles

log = logging.getLogger("uvicorn.error")
_remembered: dict[str, int] = {}  # A trial's number never changes, so once known it stays in memory.

SCHEMA = """
CREATE TABLE IF NOT EXISTS trial_numbers (
    nct_id      TEXT PRIMARY KEY,
    number      INTEGER GENERATED ALWAYS AS IDENTITY (START WITH 101) UNIQUE,
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


def init_db() -> None:
    with profiles.connect() as conn:
        conn.execute(SCHEMA)


def numbers_for(nct_ids: list[str]) -> dict[str, int]:
    """Existing numbers, plus new ones for trials seen for the first time (in ID order, so it is repeatable)."""
    known = {n: _remembered[n] for n in nct_ids if n in _remembered}
    missing = [n for n in nct_ids if n not in known]
    if not missing:
        return known
    try:
        with profiles.pooled() as conn:
            known.update({r["nct_id"]: r["number"] for r in conn.execute(
                "SELECT nct_id, number FROM trial_numbers WHERE nct_id = ANY(%s)", (missing,))})
            for nct_id in sorted(set(missing) - set(known)):
                row = conn.execute("INSERT INTO trial_numbers (nct_id) VALUES (%s) ON CONFLICT (nct_id) DO NOTHING"
                                   " RETURNING number", (nct_id,)).fetchone()
                if row is None:  # Another search assigned it at the same moment.
                    row = conn.execute("SELECT number FROM trial_numbers WHERE nct_id = %s", (nct_id,)).fetchone()
                known[nct_id] = row["number"]
    except (profiles.NotConfigured, psycopg.Error) as error:
        log.warning("Trial numbers unavailable: %s", type(error).__name__)
        return known
    _remembered.update(known)
    return known
