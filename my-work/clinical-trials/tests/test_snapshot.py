"""Checks that the fixed test set (data/trials_snapshot.json) is complete and usable."""

import json
from pathlib import Path

SNAPSHOT = Path(__file__).resolve().parent.parent / "data" / "trials_snapshot.json"
trials = json.loads(SNAPSHOT.read_text(encoding="utf-8"))["trials"]


def test_thirty_different_trials() -> None:
    ids = [t["nct_id"] for t in trials]
    assert len(ids) == 30
    assert len(set(ids)) == 30


def test_every_trial_was_recruiting_in_germany_at_download() -> None:
    for t in trials:
        study = t["study"]
        assert study["statusModule"]["overallStatus"] == "RECRUITING", t["nct_id"]
        sites = study["contactsLocationsModule"]["locations"]
        assert any(s.get("country") == "Germany" and s.get("status") == "RECRUITING" for s in sites), t["nct_id"]


def test_every_trial_has_entry_rules_to_read() -> None:
    for t in trials:
        assert t["study"]["eligibilityModule"].get("eligibilityCriteria", "").strip(), t["nct_id"]
