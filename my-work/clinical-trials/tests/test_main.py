"""Checks for the server skeleton: /health is public, the access key check fails closed."""

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from main import app, require_api_key


# A throwaway endpoint behind the key, so the key check can be tested before real endpoints exist.
@app.get("/_test_protected", dependencies=[Depends(require_api_key)], include_in_schema=False)
def _protected() -> dict:
    return {"ok": True}


client = TestClient(app)


def test_health_is_public(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("API_ACCESS_KEY", raising=False)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_no_key_set_on_server_means_nobody_gets_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("API_ACCESS_KEY", raising=False)
    assert client.get("/_test_protected", headers={"X-API-Key": "anything"}).status_code == 503


def test_missing_or_wrong_key_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_ACCESS_KEY", "right-key")
    assert client.get("/_test_protected").status_code == 401
    assert client.get("/_test_protected", headers={"X-API-Key": "wrong-key"}).status_code == 401


def test_right_key_gets_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_ACCESS_KEY", "right-key")
    assert client.get("/_test_protected", headers={"X-API-Key": "right-key"}).status_code == 200
