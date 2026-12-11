"""Checks for trials.py and POST /search. They run on the saved snapshot, without the internet."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import trials
from main import app

SNAPSHOT = Path(__file__).resolve().parent.parent / "data" / "trials_snapshot.json"
STUDIES = [t["study"] for t in json.loads(SNAPSHOT.read_text(encoding="utf-8"))["trials"]]
BERLIN = (52.520, 13.405)
MUNICH = (48.137, 11.575)


def offline_fetch(params: dict) -> list[dict]:
    return STUDIES


# --- distances and coordinates ---------------------------------------------------------


def test_distance_berlin_hamburg_is_about_255_km() -> None:
    assert 250 < trials.distance_km(BERLIN, (53.551, 9.994)) < 260


def test_wrong_registry_point_for_munich_is_corrected() -> None:
    # The registry puts many "München" sites in a village 400 km north (found 2026-12-03).
    site = {"city": "München", "country": "Germany", "geoPoint": {"lat": 51.607, "lon": 13.312}}
    assert trials.site_point(site) == MUNICH


def test_right_registry_point_is_kept() -> None:
    site = {"city": "Berlin", "country": "Germany", "geoPoint": {"lat": 52.5244, "lon": 13.4105}}
    assert trials.site_point(site) == (52.5244, 13.4105)


def test_frankfurt_oder_is_not_moved_to_frankfurt_am_main() -> None:
    site = {"city": "Frankfurt (Oder)", "country": "Germany", "geoPoint": {"lat": 52.347, "lon": 14.551}}
    assert trials.site_point(site) == (52.347, 14.551)


def test_nearest_site_ignores_hospitals_that_are_not_recruiting() -> None:
    study = {"contactsLocationsModule": {"locations": [
        {"facility": "Near but closed", "city": "Berlin", "country": "Germany", "status": "COMPLETED",
         "geoPoint": {"lat": 52.52, "lon": 13.40}},
        {"facility": "Far but open", "city": "Hamburg", "country": "Germany", "status": "RECRUITING",
         "geoPoint": {"lat": 53.55, "lon": 9.99}},
    ]}}
    site = trials.nearest_site(study, BERLIN)
    assert site.facility == "Far but open"


# --- age and sex ------------------------------------------------------------------------


@pytest.mark.parametrize("text, years", [("18 Years", 18), ("6 Months", 0.5), (None, None), ("", None)])
def test_age_in_years(text: str | None, years: float | None) -> None:
    assert trials.age_in_years(text) == years


def test_age_band_overlap() -> None:
    rules = {"minimumAge": "18 Years", "maximumAge": "75 Years"}
    assert trials.age_band_fits("70-79", rules)  # 70-75 is allowed.
    assert not trials.age_band_fits("80+", rules)
    assert trials.age_band_fits("80+", {"minimumAge": "18 Years"})  # No maximum = no limit.


def test_sex() -> None:
    assert trials.sex_fits("male", {"sex": "ALL"})
    assert not trials.sex_fits("female", {"sex": "MALE"})
    assert trials.sex_fits("male", {"sex": "MALE"})


# --- the search -------------------------------------------------------------------------


def test_search_keeps_only_reachable_trials_nearest_first() -> None:
    hits, total = trials.search_trials("50-59", "female", "Germany", "Berlin", "up_to_50_km", fetch=offline_fetch)
    assert total == len(hits) > 0
    distances = [h.nearest_site.distance_km for h in hits]
    assert distances == sorted(distances)
    assert all(d <= 50 for d in distances)


def test_wider_travel_finds_at_least_as_many_trials() -> None:
    counts = [trials.search_trials("50-59", "female", "Germany", "Berlin", t, fetch=offline_fetch)[1]
              for t in ["up_to_50_km", "up_to_150_km", "whole_country"]]
    assert counts == sorted(counts)


def test_men_only_trials_are_not_shown_to_women() -> None:
    men_only = {s["identificationModule"]["nctId"] for s in STUDIES if s["eligibilityModule"].get("sex") == "MALE"}
    hits, _ = trials.search_trials("50-59", "female", "Germany", "Berlin", "whole_country", fetch=offline_fetch)
    assert men_only and not men_only & {h.nct_id for h in hits}


# --- the endpoint -----------------------------------------------------------------------

client = TestClient(app)
KEY = {"X-API-Key": "test-key"}
BODY = {"age_band": "50-59", "sex": "female", "country": "Germany", "city": "Munich", "travel": "up_to_50_km"}


@pytest.fixture(autouse=True)
def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_ACCESS_KEY", "test-key")
    monkeypatch.setattr(trials, "fetch_studies", offline_fetch)


def test_search_needs_the_access_key() -> None:
    assert client.post("/search", json=BODY).status_code == 401


def test_search_rejects_unknown_city_and_extra_fields() -> None:
    assert client.post("/search", json={**BODY, "city": "Atlantis"}, headers=KEY).status_code == 422
    assert client.post("/search", json={**BODY, "name": "Jane"}, headers=KEY).status_code == 422


def test_search_in_munich_finds_munich_hospitals() -> None:
    # Without the coordinate fix, sites written "München" would look 400 km away.
    response = client.post("/search", json=BODY, headers=KEY)
    assert response.status_code == 200
    data = response.json()
    assert data["travel_km"] == 50
    assert all(t["nearest_site"]["distance_km"] <= 50 for t in data["trials"])
    # These two have Munich hospitals only under wrong "München" coordinates in the registry.
    # Without the fix the snapshot gives 3 trials near Munich instead of 7.
    found = {t["nct_id"] for t in data["trials"]}
    assert {"NCT05696626", "NCT07281833"} <= found
    assert data["total_found"] == 7


def test_options_lists_cities_and_travel_choices() -> None:
    data = client.get("/options", headers=KEY).json()
    assert "Munich" in data["cities"]["Germany"]
    assert [t["value"] for t in data["travel"]][:2] == ["up_to_50_km", "up_to_150_km"]


# --- postcode and map link --------------------------------------------------------------


def test_map_link_searches_for_the_named_hospital() -> None:
    url = trials.maps_link("Klinikum rechts der Isar", "81675", "München", "Germany")
    assert url.startswith("https://www.google.com/maps/search/?api=1&query=")
    assert "Klinikum+rechts+der+Isar%2C+81675+M%C3%BCnchen%2C+Germany" in url


def test_map_link_for_a_hidden_hospital_shows_only_the_area() -> None:
    url = trials.maps_link("Research Site", "10117", "Berlin", "Germany")
    assert url.endswith("query=10117+Berlin%2C+Germany")
    assert "Research" not in url


def test_search_returns_postcode_and_map_link() -> None:
    response = client.post("/search", json=BODY, headers=KEY)
    sites = [t["nearest_site"] for t in response.json()["trials"]]
    assert all(s["maps_url"].startswith("https://www.google.com/maps/") for s in sites)
    assert any(s["zip"] for s in sites)


# --- summaries and the breast cancer filter (Claude's readings faked here) ----------------

import trial_reads  # noqa: E402


def test_search_hides_non_breast_trials_and_adds_summaries(monkeypatch: pytest.MonkeyPatch) -> None:
    body = {**BODY, "city": "Berlin", "travel": "whole_country"}
    everything = client.post("/search", json=body, headers=KEY).json()
    first, second, *_ = [t["nct_id"] for t in everything["trials"]]
    fake = {first: {"answers": {"q0": {"answer": "ruled_out"}}, "summary": "not shown"},
            second: {"answers": {"q0": {"answer": "required"}}, "summary": "This trial tests a new drug."}}
    monkeypatch.setattr(trial_reads, "lookup", lambda studies: dict(fake))
    monkeypatch.setattr(trial_reads, "read_missing", lambda studies, limit=None: {})

    data = client.post("/search", json=body, headers=KEY).json()
    ids = [t["nct_id"] for t in data["trials"]]
    assert first not in ids and data["not_breast_cancer_hidden"] == 1
    assert data["total_found"] == everything["total_found"] - 1
    assert next(t for t in data["trials"] if t["nct_id"] == second)["summary"] == "This trial tests a new drug."
    assert data["not_read_yet"] == len(ids) - 1


def test_search_reads_at_most_the_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    asked = {}
    monkeypatch.setattr(trial_reads, "lookup", lambda studies: {})
    monkeypatch.setattr(trial_reads, "read_missing", lambda studies, limit=None: asked.update(n=len(studies), limit=limit) or {})
    client.post("/search", json={**BODY, "travel": "whole_country"}, headers=KEY)
    assert asked["limit"] == 10 and asked["n"] > 10


def test_without_a_database_nothing_is_read() -> None:
    study = STUDIES[0]
    assert trial_reads.lookup([study]) == {}
    assert trial_reads.read_missing([study]) == {}  # No database: Claude is never called.


def test_search_says_when_the_registry_data_was_fetched(monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import datetime, timezone
    monkeypatch.setattr(trials, "last_fetched", datetime(2026, 12, 11, 22, 8, tzinfo=timezone.utc))
    data = client.post("/search", json=BODY, headers=KEY).json()
    assert data["fetched_at"] == "2026-12-11T22:08:00+00:00"


# --- every criterion optional ---------------------------------------------------------------


def test_no_criteria_shows_everything_newest_first() -> None:
    data = client.post("/search", json={}, headers=KEY).json()
    men_only = client.post("/search", json={"sex": "male"}, headers=KEY).json()
    assert data["total_found"] == len(STUDIES)
    dates = [t["last_updated"] for t in data["trials"]]
    assert dates == sorted(dates, reverse=True)
    assert all(t["nearest_site"]["distance_km"] is None for t in data["trials"])
    assert men_only["total_found"] < data["total_found"]


def test_city_without_travel_means_whole_country_nearest_first() -> None:
    data = client.post("/search", json={"city": "Munich"}, headers=KEY).json()
    distances = [t["nearest_site"]["distance_km"] for t in data["trials"]]
    assert distances == sorted(distances) and distances[0] is not None


def test_saving_needs_all_four_criteria(monkeypatch: pytest.MonkeyPatch) -> None:
    response = client.post("/profiles", json={"city": "Munich"}, headers=KEY)
    assert response.status_code == 422
