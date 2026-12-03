"""Shared test setup: tests never touch the real database and never call Claude.

main.py loads .env, which holds the live DATABASE_URL and ANTHROPIC_API_KEY. Here both are removed
for every test, and Claude's client is replaced by one that fails loudly, so a test that would call
Claude breaks instead of quietly costing money. Tests that need a database use TEST_DATABASE_URL
(see test_profiles.py).
"""

import pytest

import reader


def _no_claude():
    raise RuntimeError("Tests must not call Claude. Replace reader.read_trial in this test instead.")


@pytest.fixture(autouse=True)
def _no_live_services(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(reader, "client", _no_claude)
