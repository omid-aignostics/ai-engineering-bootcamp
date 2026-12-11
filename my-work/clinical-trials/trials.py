"""ClinicalTrials.gov client: find recruiting breast cancer trials near the patient.

All plain code ([fixed] in IMPLEMENTATION.md): the same registry data always gives the same result.

    search_trials()   recruiting trials with a recruiting hospital within reach, nearest first
    nearest_site()    the closest recruiting hospital of one trial, and its distance

Two registry problems this file works around (found 2026-12-03, IMPLEMENTATION.md section 6):
1. Wrong coordinates. The registry places most "München" sites in villages of the same name
   (one 400 km away), and many "Frankfurt" sites in a village in Bavaria. So site_point()
   uses our own checked city coordinates when a site's city is in data/cities.json but its
   coordinates are more than 30 km from that city.
2. The registry's own distance filter counts hospitals that are not recruiting, and it uses
   the wrong coordinates above. So for Germany we download all recruiting trials with a
   recruiting German site (about 100) and measure distances here.
"""

import json
import math
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus

import httpx

API_URL = "https://clinicaltrials.gov/api/v2/studies"
TRIAL_PAGE_URL = "https://clinicaltrials.gov/study/{nct_id}"
CITIES_FILE = Path(__file__).resolve().parent / "data" / "cities.json"

# Only the parts of each trial the app uses. Hospital lists are most of the size anyway.
FIELDS = "|".join(
    "protocolSection." + m
    for m in ["identificationModule", "statusModule", "conditionsModule", "eligibilityModule",
              "contactsLocationsModule.locations", "designModule.studyType", "designModule.phases",
              "descriptionModule.briefSummary"]  # The summary text is read by Claude (reader.py).
)

# The travel question (PLAN.md step 1): answer -> km, or None for "anywhere in the country".
TRAVEL_KM = {
    "up_to_50_km": 50,
    "up_to_150_km": 150,
    "whole_country": None,
    "other_countries_too": 1000,  # Any country, but a hospital within 1,000 km.
    "not_sure": 150,
}
AGE_BANDS = {"18-29": (18, 29), "30-39": (30, 39), "40-49": (40, 49), "50-59": (50, 59),
             "60-69": (60, 69), "70-79": (70, 79), "80+": (80, 120)}
MAX_RESULTS = 150  # All of Germany fits (about 110); abroad is cut to the nearest. Unread trials cost money.
CACHE_SECONDS = 600
SITE_FIX_KM = 30  # A site this far from its named city gets the city's own coordinates.


@dataclass
class Site:
    facility: str
    city: str
    country: str
    distance_km: float | None  # None when no city was chosen.
    zip: str = ""  # Postcode; missing for about 1 in 5 German sites.
    maps_url: str = ""  # Google Maps search for the hospital (or only its area, see maps_link).


def has_real_name(facility: str) -> bool:
    """Many sponsors hide the hospital behind "Research Site"."""
    return facility.strip().lower() not in {"", "research site", "unnamed site", "investigational site"}


def maps_link(facility: str, zip_code: str, city: str, country: str) -> str:
    """A Google Maps search link. Only the hospital's public address goes in it, never patient data.

    With a real hospital name the search finds the hospital; for "Research Site" it can only show
    the postcode area, and the screen says so.
    """
    place = " ".join(p for p in [zip_code, city] if p)
    parts = [facility, place, country] if has_real_name(facility) else [place, country]
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(", ".join(p for p in parts if p))


@dataclass
class TrialHit:
    nct_id: str
    title: str
    study_type: str
    last_updated: str
    url: str
    nearest_site: Site
    study: dict  # The registry's protocolSection, for later steps (reading the rules).


# ---------------------------------------------------------------------------
# Cities and distances
# ---------------------------------------------------------------------------


def load_cities() -> dict[str, list[dict]]:
    data = json.loads(CITIES_FILE.read_text(encoding="utf-8"))
    return {country: cities for country, cities in data.items() if not country.startswith("_")}


CITIES = load_cities()


def _norm(name: str) -> str:
    return re.sub(r"\s+", " ", name or "").strip().lower()


# Every way a known city is written -> (lat, lon), per country.
_KNOWN_POINTS = {
    (country, _norm(alias)): (c["lat"], c["lon"])
    for country, cities in CITIES.items()
    for c in cities
    for alias in [c["name"], *c["also_written"]]
}


def find_city(country: str, name: str) -> dict | None:
    return next((c for c in CITIES.get(country, []) if c["name"] == name), None)


def distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Straight-line distance on the Earth's surface (haversine formula)."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def site_point(site: dict) -> tuple[float, float] | None:
    """The site's coordinates, corrected when the registry put a known city in the wrong place."""
    geo = site.get("geoPoint")
    point = (geo["lat"], geo["lon"]) if geo else None
    known = _KNOWN_POINTS.get((site.get("country"), _norm(site.get("city", ""))))
    if known and (point is None or distance_km(point, known) > SITE_FIX_KM):
        return known
    return point


def nearest_site(study: dict, origin: tuple[float, float] | None, country: str | None = None) -> Site | None:
    """Closest hospital that is itself recruiting (optionally only in one country), or None.

    Without an origin (no city chosen) it is the first recruiting site, with no distance.
    """
    best = None
    for site in study.get("contactsLocationsModule", {}).get("locations", []):
        if site.get("status") != "RECRUITING" or (country and site.get("country") != country):
            continue
        point = site_point(site)
        if origin is not None and point is None:
            continue
        d = None if origin is None else distance_km(origin, point)
        if best is None or (d is not None and d < best.distance_km):
            facility, city, country_name = site.get("facility", "Unnamed site"), site.get("city", ""), site.get("country", "")
            zip_code = site.get("zip") or ""
            best = Site(facility, city, country_name, None if d is None else round(d), zip_code,
                        maps_link(facility, zip_code, city, country_name))
            if origin is None:
                break
    return best


# ---------------------------------------------------------------------------
# Age and sex (from the registry's structured fields, not from Claude)
# ---------------------------------------------------------------------------

_UNIT_YEARS = {"year": 1, "month": 1 / 12, "week": 1 / 52, "day": 1 / 365}


def age_in_years(text: str | None) -> float | None:
    """'18 Years' -> 18.0, '6 Months' -> 0.5, missing -> None (no limit)."""
    match = re.match(r"\s*(\d+(?:\.\d+)?)\s*(year|month|week|day)", text or "", re.IGNORECASE)
    return float(match.group(1)) * _UNIT_YEARS[match.group(2).lower()] if match else None


def age_band_fits(band: str, eligibility: dict) -> bool:
    """True if any age in the band is allowed by the trial's minimum and maximum age."""
    low, high = AGE_BANDS[band]
    minimum = age_in_years(eligibility.get("minimumAge"))
    maximum = age_in_years(eligibility.get("maximumAge"))
    return (minimum is None or high >= minimum) and (maximum is None or low <= maximum)


def sex_fits(sex: str, eligibility: dict) -> bool:
    allowed = eligibility.get("sex", "ALL")
    return allowed == "ALL" or allowed == sex.upper()


# ---------------------------------------------------------------------------
# Registry download (cached for a few minutes; the rate limit is unknown)
# ---------------------------------------------------------------------------

_cache: dict[tuple, tuple[float, list[dict], datetime]] = {}
last_fetched: datetime | None = None  # When the registry data behind the latest search was downloaded (UTC).


def fetch_studies(params: dict) -> list[dict]:
    """All pages of a registry search, as protocolSection dicts."""
    key = tuple(sorted(params.items()))
    global last_fetched
    if key in _cache and time.monotonic() - _cache[key][0] < CACHE_SECONDS:
        last_fetched = _cache[key][2]
        return _cache[key][1]
    studies, page_params = [], {**params, "fields": FIELDS, "pageSize": 200}
    while True:
        response = httpx.get(API_URL, params=page_params, timeout=60)
        response.raise_for_status()
        page = response.json()
        studies += [s["protocolSection"] for s in page["studies"]]
        if not page.get("nextPageToken"):
            break
        page_params["pageToken"] = page["nextPageToken"]
    last_fetched = datetime.now(timezone.utc)
    _cache[key] = (time.monotonic(), studies, last_fetched)
    return studies


def registry_params(country: str, origin: tuple[float, float], travel: str) -> dict:
    params = {"query.cond": "breast cancer", "filter.overallStatus": "RECRUITING"}
    if travel == "other_countries_too":
        # Wrong German coordinates are still well within 1,000 km, so nothing is lost here.
        params["filter.geo"] = f"distance({origin[0]},{origin[1]},{TRAVEL_KM[travel]}km)"
    else:
        params["query.locn"] = f"SEARCH[Location](AREA[LocationCountry]{country} AND AREA[LocationStatus]RECRUITING)"
    return params


# ---------------------------------------------------------------------------
# The search
# ---------------------------------------------------------------------------


def search_trials(age_band: str | None, sex: str | None, country: str, city: str | None, travel: str | None,
                  fetch=None) -> tuple[list[TrialHit], int]:
    """Recruiting trials, narrowed by whichever criteria are given: (up to MAX_RESULTS hits, total found).

    Every criterion is optional. No city: all trials in the country, newest entries first, no distance.
    A city without a travel choice means "anywhere in the country", nearest first.
    `fetch` can be swapped in tests, so they run on the saved snapshot without the internet.
    """
    fetch = fetch or fetch_studies
    origin = None
    if city is not None:
        place = find_city(country, city)
        if place is None:
            raise ValueError(f"Unknown city for {country}: {city}")
        origin = (place["lat"], place["lon"])
    travel = (travel or "whole_country") if origin else "whole_country"
    limit_km = TRAVEL_KM[travel]
    only_country = None if travel == "other_countries_too" else country

    hits = []
    for study in fetch(registry_params(country, origin or (0.0, 0.0), travel)):
        eligibility = study.get("eligibilityModule", {})
        if (sex and not sex_fits(sex, eligibility)) or (age_band and not age_band_fits(age_band, eligibility)):
            continue
        site = nearest_site(study, origin, only_country)
        if site is None or (limit_km is not None and site.distance_km > limit_km):
            continue
        ident = study["identificationModule"]
        hits.append(TrialHit(
            nct_id=ident["nctId"],
            title=ident.get("briefTitle", ""),
            study_type=study.get("designModule", {}).get("studyType", "UNKNOWN"),
            last_updated=study.get("statusModule", {}).get("lastUpdatePostDateStruct", {}).get("date", ""),
            url=TRIAL_PAGE_URL.format(nct_id=ident["nctId"]),
            nearest_site=site,
            study=study,
        ))
    if origin:
        hits.sort(key=lambda h: (h.nearest_site.distance_km, h.nct_id))
    else:  # No place to measure from: newest registry entries first.
        hits.sort(key=lambda h: (h.last_updated, h.nct_id), reverse=True)
    return hits[:MAX_RESULTS], len(hits)
