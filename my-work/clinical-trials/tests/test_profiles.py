"""Checks for saved searches (profiles.py and the /profiles endpoints).

The database tests need a Postgres to talk to. They use TEST_DATABASE_URL and are skipped
without it, so `pytest` still works anywhere. To run them on your Mac with Docker:

    docker run -d --name trials-test-db -e POSTGRES_PASSWORD=test -p 54329:5432 postgres:17
    TEST_DATABASE_URL=postgresql://postgres:test@localhost:54329/postgres pytest
    docker rm -f trials-test-db      # when done
"""

import os

import pytest
from fastapi.testclient import TestClient

import main
import profiles

TEST_DB = os.environ.get("TEST_DATABASE_URL")
needs_db = pytest.mark.skipif(not TEST_DB, reason="set TEST_DATABASE_URL to run the database tests")
ANSWERS = {"age_band": "50-59", "sex": "female", "country": "Germany", "city": "Berlin", "travel": "up_to_50_km"}


@pytest.fixture(autouse=True)
def _keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_ACCESS_KEY", "test-key")
    monkeypatch.setenv("CODE_HASH_KEY", "test-hash-key")
    monkeypatch.setattr(main, "wrong_tries", profiles.WrongTries(per_address=3, total=5))


# --- codes ------------------------------------------------------------------------------


def test_word_list_is_complete() -> None:
    assert len(profiles.ALL_WORDS) == 7772
    assert len(profiles.WORDS) == len(profiles.WORD_SET) == 7772 - len(profiles.BLOCKED) > 7000
    assert all(w.isalpha() and w.islower() for w in profiles.WORDS)


def test_blocked_words_never_appear_in_codes() -> None:
    assert {"casket", "chemo", "grief", "deception", "mammogram"} <= profiles.BLOCKED
    assert not profiles.BLOCKED & profiles.WORD_SET
    words_seen = {w for _ in range(2000) for w in profiles.new_code().split("-")}
    assert not words_seen & profiles.BLOCKED


def test_codes_with_a_word_blocked_later_still_load() -> None:
    assert profiles.normalise("casket-candle-spoon-pebble") == "casket-candle-spoon-pebble"


def test_new_code_is_four_words_from_the_list() -> None:
    words = profiles.new_code().split("-")
    assert len(words) == 4 and all(w in profiles.WORD_SET for w in words)


def test_new_codes_differ() -> None:
    assert len({profiles.new_code() for _ in range(1000)}) == 1000


@pytest.mark.parametrize("typed", ["Canal Candle spoon-pebble", " canal.candle.spoon.pebble ", "CANAL-CANDLE-SPOON-PEBBLE"])
def test_typing_is_forgiving(typed: str) -> None:
    assert profiles.normalise(typed) == "canal-candle-spoon-pebble"


@pytest.mark.parametrize("typed", ["canal-candle-spoon", "canal-candle-spoon-pebble-extra", "canal-candle-spoon-xqzt", ""])
def test_wrong_shapes_are_not_codes(typed: str) -> None:
    assert profiles.normalise(typed) is None


def test_hash_is_stable_and_depends_on_the_secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    first = profiles.hash_code("canal-candle-spoon-pebble")
    assert first == profiles.hash_code("canal-candle-spoon-pebble")
    assert "canal" not in first
    monkeypatch.setenv("CODE_HASH_KEY", "another-key")
    assert profiles.hash_code("canal-candle-spoon-pebble") != first


def test_no_hash_key_means_saving_is_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CODE_HASH_KEY")
    with pytest.raises(profiles.NotConfigured):
        profiles.hash_code("canal-candle-spoon-pebble")


# --- wrong-try limits -------------------------------------------------------------------


def test_limit_per_address() -> None:
    limit = profiles.WrongTries(per_address=2, total=100)
    limit.record("1.1.1.1", now=0)
    assert not limit.blocked("1.1.1.1", now=1)
    limit.record("1.1.1.1", now=1)
    assert limit.blocked("1.1.1.1", now=2)
    assert not limit.blocked("2.2.2.2", now=2)  # Other people are not affected.
    assert not limit.blocked("1.1.1.1", now=3602)  # An hour later it is open again.


def test_limit_across_all_addresses() -> None:
    limit = profiles.WrongTries(per_address=100, total=3)
    for i in range(3):
        limit.record(f"10.0.0.{i}", now=0)
    assert limit.blocked("10.0.0.99", now=1)  # Guessing spread over many addresses is stopped too.


def test_only_the_last_forwarded_address_counts() -> None:
    client = TestClient(main.app)
    headers = {"X-API-Key": "test-key", "X-Forwarded-For": "6.6.6.6, 203.0.113.7"}
    seen = []
    original = main.client_address
    try:
        main.client_address = lambda request: seen.append(original(request)) or "x"
        client.post("/profiles/load", json={"code": "not a code"}, headers=headers)
    finally:
        main.client_address = original
    assert seen == ["203.0.113.7"]


# --- endpoints without a database -------------------------------------------------------

client = TestClient(main.app)
KEY = {"X-API-Key": "test-key"}


def test_profiles_need_the_access_key() -> None:
    assert client.post("/profiles", json=ANSWERS).status_code == 401
    assert client.post("/profiles/load", json={"code": "a-b-c-d"}).status_code == 401


def test_without_database_saving_is_off_with_a_clear_message(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    response = client.post("/profiles", json=ANSWERS, headers=KEY)
    assert response.status_code == 503
    assert "switched off" in response.json()["detail"]


def test_wrong_codes_are_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(profiles, "load", lambda code: None)
    statuses = [client.post("/profiles/load", json={"code": "x"}, headers=KEY).status_code for _ in range(4)]
    assert statuses == [404, 404, 404, 429]


def test_code_in_the_url_is_not_accepted() -> None:
    assert client.get("/profiles/load?code=canal-candle-spoon-pebble", headers=KEY).status_code == 405


# --- with a real database ---------------------------------------------------------------


@pytest.fixture
def db(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATABASE_URL", TEST_DB)
    profiles.init_db()
    with profiles.connect() as conn:
        conn.execute("TRUNCATE profiles")
    yield


@needs_db
def test_save_load_delete_round_trip(db) -> None:
    code = profiles.save(ANSWERS)
    assert profiles.load(code.upper().replace("-", " ")) == ANSWERS
    assert profiles.delete(code) is True
    assert profiles.load(code) is None
    assert profiles.delete(code) is False


@needs_db
def test_only_the_hash_is_stored(db) -> None:
    code = profiles.save(ANSWERS)
    with profiles.connect() as conn:
        row = conn.execute("SELECT * FROM profiles").fetchone()
    assert row["code_hash"] == profiles.hash_code(code)
    assert code not in str(row) and not any(w in str(row) for w in code.split("-"))
    assert set(row) == {"code_hash", *ANSWERS, "created_at", "last_used_at"}


@needs_db
def test_unused_for_30_days_is_forgotten(db) -> None:
    old, fresh = profiles.save(ANSWERS), profiles.save(ANSWERS)
    with profiles.connect() as conn:
        conn.execute("UPDATE profiles SET last_used_at = now() - interval '31 days' WHERE code_hash = %s",
                     (profiles.hash_code(old),))
    assert profiles.load(fresh) == ANSWERS  # Any load also clears out old rows.
    assert profiles.load(old) is None


@needs_db
def test_endpoints_round_trip(db) -> None:
    saved = client.post("/profiles", json=ANSWERS, headers=KEY)
    assert saved.status_code == 200
    code = saved.json()["code"]
    assert client.post("/profiles/load", json={"code": code}, headers=KEY).json() == ANSWERS
    assert client.post("/profiles/delete", json={"code": code}, headers=KEY).json() == {"deleted": True}
    assert client.post("/profiles/load", json={"code": code}, headers=KEY).status_code == 404


# --- fixed trial numbers (trial_numbers.py) -------------------------------------------------

import trial_numbers  # noqa: E402


def test_no_database_means_no_numbers() -> None:
    assert trial_numbers.numbers_for(["NCT00000001"]) == {}


@needs_db
def test_numbers_are_fixed_and_new_trials_get_the_next_ones(db) -> None:
    trial_numbers.init_db()
    with profiles.connect() as conn:
        conn.execute("TRUNCATE trial_numbers RESTART IDENTITY")
    trial_numbers._remembered.clear()  # Numbers are remembered in memory; start fresh with the empty table.
    first = trial_numbers.numbers_for(["NCT00000002", "NCT00000001"])
    assert first == {"NCT00000001": 101, "NCT00000002": 102}  # In ID order, starting at 101.
    later = trial_numbers.numbers_for(["NCT00000003", "NCT00000001"])
    assert later == {"NCT00000001": 101, "NCT00000003": 103}  # Old numbers never change.
