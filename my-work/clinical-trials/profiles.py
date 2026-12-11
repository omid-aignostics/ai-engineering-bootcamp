"""Saved searches: 4-word codes, stored scrambled in Postgres (Session 4 memory).

What is stored (IMPLEMENTATION.md section 5): one row per code with the basic answers only
(age range, sex, country, city, travel choice) and two dates. Never the code itself, never
the follow-up answers, no history, no names. Rows unused for 30 days are deleted.

    new_code()      4 random words, for example canal-candle-spoon-pebble
    normalise()     "Canal Candle spoon-pebble" -> "canal-candle-spoon-pebble", or None
    hash_code()     HMAC-SHA256 with CODE_HASH_KEY; the database only ever sees this
    save/load/delete/forget_old   the database work
    WrongTries      limits wrong codes per internet address and across the whole app

Why 4 words and not 3 (IMPLEMENTATION.md section 3): with 1,000 saved searches and an
attacker using 1,000 internet addresses, 3 words give about a 1 in 5 chance per year of
opening someone's search; 4 words about 1 in 40,000.
"""

import atexit
import hashlib
import hmac
import os
import re
import secrets
import time
from collections import defaultdict, deque
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

DATA = Path(__file__).resolve().parent / "data"


def read_words(name: str) -> list[str]:
    """One word per line; lines starting with # are comments."""
    lines = (DATA / name).read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


# The EFF list minus words that would hurt or alarm a family facing breast cancer
# (casket, chemo, grief, ...): data/wordlist_blocked.txt, reviewed by a human.
BLOCKED = set(read_words("wordlist_blocked.txt"))
ALL_WORDS = set(read_words("wordlist_en.txt"))
WORDS = [w for w in read_words("wordlist_en.txt") if w not in BLOCKED]  # New codes use only these.
WORD_SET = set(WORDS)
CODE_WORDS = 4
FORGET_AFTER_DAYS = 30
ANSWER_FIELDS = ("age_band", "sex", "country", "city", "travel")

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
    code_hash    TEXT PRIMARY KEY,
    age_band     TEXT NOT NULL,
    sex          TEXT NOT NULL,
    country      TEXT NOT NULL,
    city         TEXT NOT NULL,
    travel       TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_used_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


class NotConfigured(RuntimeError):
    """CODE_HASH_KEY or DATABASE_URL is missing: saving is off (fail closed)."""


# ---------------------------------------------------------------------------
# Codes
# ---------------------------------------------------------------------------


def new_code() -> str:
    # secrets, not random: random's choices can be predicted from earlier ones.
    return "-".join(secrets.choice(WORDS) for _ in range(CODE_WORDS))


def normalise(code: str) -> str | None:
    """Forgiving typing: any case, spaces, dashes or dots between words. None if not a valid code."""
    words = [w for w in re.split(r"[^a-z]+", code.lower()) if w]
    # ALL_WORDS, not WORD_SET: a code saved before a word was blocked must still load.
    if len(words) != CODE_WORDS or not all(w in ALL_WORDS for w in words):
        return None
    return "-".join(words)


def hash_code(code: str) -> str:
    """Same code -> same hash, so it can be the table key. Without the key the hash is useless."""
    key = os.environ.get("CODE_HASH_KEY")
    if not key:
        raise NotConfigured("CODE_HASH_KEY is not set on the server.")
    return hmac.new(key.encode(), code.encode(), hashlib.sha256).hexdigest()


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------


def connect() -> psycopg.Connection:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise NotConfigured("DATABASE_URL is not set on the server.")
    return psycopg.connect(url, row_factory=dict_row, connect_timeout=10)


_pools: dict[str, ConnectionPool] = {}


@atexit.register
def _close_pools() -> None:
    for pool in _pools.values():
        pool.close()


def pooled():
    """A reused connection for the frequent lookups during a search (`with profiles.pooled() as conn:`).

    Opening a fresh connection to the database takes about a second from far away; a pool keeps a few
    open and hands them out again. Commits when the block ends without an error.
    """
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise NotConfigured("DATABASE_URL is not set on the server.")
    if url not in _pools:
        _pools[url] = ConnectionPool(url, min_size=1, max_size=4, open=True, timeout=15,
                                     kwargs={"row_factory": dict_row, "connect_timeout": 10})
    return _pools[url].connection()


def init_db() -> None:
    with connect() as conn:
        conn.execute(SCHEMA)


def forget_old(conn: psycopg.Connection) -> int:
    """Delete rows unused for FORGET_AFTER_DAYS. Runs on every save, load and delete."""
    cur = conn.execute(
        "DELETE FROM profiles WHERE last_used_at < now() - make_interval(days => %s)", (FORGET_AFTER_DAYS,)
    )
    return cur.rowcount


def save(answers: dict) -> str:
    """Store the basic answers under a new code and return the code. It is shown once, never stored."""
    values = [answers[f] for f in ANSWER_FIELDS]
    with connect() as conn:
        forget_old(conn)
        while True:  # A clash between two random codes is practically impossible, but cheap to handle.
            code = new_code()
            cur = conn.execute(
                "INSERT INTO profiles (code_hash, age_band, sex, country, city, travel)"
                " VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (code_hash) DO NOTHING",
                (hash_code(code), *values),
            )
            if cur.rowcount == 1:
                return code


def load(code: str) -> dict | None:
    """The saved answers for a code, or None. Also marks the row as used today."""
    normal = normalise(code)
    if normal is None:
        return None
    with connect() as conn:
        forget_old(conn)
        row = conn.execute(
            "UPDATE profiles SET last_used_at = now() WHERE code_hash = %s"
            " RETURNING age_band, sex, country, city, travel",
            (hash_code(normal),),
        ).fetchone()
    return dict(row) if row else None


def delete(code: str) -> bool:
    """Remove a saved search. True if there was one."""
    normal = normalise(code)
    if normal is None:
        return False
    with connect() as conn:
        forget_old(conn)
        cur = conn.execute("DELETE FROM profiles WHERE code_hash = %s", (hash_code(normal),))
    return cur.rowcount == 1


# ---------------------------------------------------------------------------
# Limits on wrong codes
# ---------------------------------------------------------------------------


class WrongTries:
    """Counts wrong codes in the last hour, per internet address and across the whole app.

    Kept in the server's memory: a restart resets the counts. That is acceptable for v1, since
    the free Render server is a single process; the global limit is what stops guessing spread
    over many addresses. The cost: an attacker can briefly block loading for everyone.
    """

    def __init__(self, per_address: int = 10, total: int = 200, window_seconds: int = 3600) -> None:
        self.per_address, self.total, self.window = per_address, total, window_seconds
        self._by_address: dict[str, deque] = defaultdict(deque)
        self._all: deque = deque()

    def _trim(self, times: deque, now: float) -> None:
        while times and now - times[0] > self.window:
            times.popleft()

    def blocked(self, address: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        self._trim(self._all, now)
        mine = self._by_address.get(address)
        if mine is not None:
            self._trim(mine, now)
            if not mine:
                del self._by_address[address]  # Don't keep empty entries for every address ever seen.
                mine = None
        return len(self._all) >= self.total or (mine is not None and len(mine) >= self.per_address)

    def record(self, address: str, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        self._all.append(now)
        self._by_address[address].append(now)
