"""Breast cancer trial finder: the API server.

What the app does and why: PLAN.md. How it is built: IMPLEMENTATION.md.

Endpoints:
    GET  /health    Is the server up? Public, spends nothing.
    GET  /options   The answers the basic questions allow: age ranges, cities, travel choices.
    POST /search    Recruiting trials the patient could reach, nearest first (trials.py).
    POST /profiles          Save the basic answers; returns a 4-word code, shown once (profiles.py).
    POST /profiles/load     The saved answers for a code. Code in the body, never in the URL.
    POST /profiles/delete   Remove a saved search.
    (Coming next: /results and /pdf. Build order in IMPLEMENTATION.md.)

    Saving needs DATABASE_URL and CODE_HASH_KEY; without them /profiles/* answer 503 and
    everything else still works.

    Every endpoint except /health, /docs and /openapi.json needs the X-API-Key header,
    which must equal API_ACCESS_KEY (same check as week 1).

What runs what (from my-work/clinical-trials, after `source .venv/bin/activate`):
    uvicorn main:app --port 8000 --reload   API server (this file)
                                            -> http://127.0.0.1:8000/docs  (try every endpoint)
    pytest                                  automatic checks in tests/
    On Render the server runs with: uvicorn main:app --host 0.0.0.0 --port $PORT
"""

import logging
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import httpx
import psycopg
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, Response, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field

import facets
import profiles
import site_map
import trial_numbers
import trial_reads
import trials

# ---------------------------------------------------------------------------
# 1. Setup: runs once, when the server starts.
# ---------------------------------------------------------------------------

# Load .env from this folder, so keys are found whatever folder the shell is in.
# On Render the keys come from the service's Environment settings instead.
load_dotenv(Path(__file__).resolve().parent / ".env")
log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Create the tables if they are missing. Without a database the rest still works."""
    try:
        profiles.init_db()
        trial_reads.init_db()
        trial_numbers.init_db()
    except (profiles.NotConfigured, psycopg.Error) as error:
        # Only the error type: the message could contain the database address.
        log.warning("Saved searches and trial summaries are off: %s", type(error).__name__)
    yield


app = FastAPI(
    title="Breast cancer trial finder",
    description="Finds recruiting breast cancer trials near the patient. See PLAN.md.",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# 2. Access key (copied from week 1)
# ---------------------------------------------------------------------------

# Declared as APIKeyHeader so /docs shows an "Authorize" button for entering it.
api_key_header = APIKeyHeader(
    name="X-API-Key", scheme_name="AccessKey", auto_error=False, description="Must equal API_ACCESS_KEY."
)


def check_key(given: str | None, env_name: str, header_name: str) -> None:
    """Allow the request only if the header matches the secret in the environment variable.

    The secret lives in .env locally and in Render's Environment settings; it is never returned
    or logged. Fail closed: if the variable isn't set, nobody gets in (503). compare_digest
    compares in constant time, so response times don't hint at how much of a guess was right.
    """

    expected = os.environ.get(env_name)
    if not expected:
        raise HTTPException(status_code=503, detail=f"This endpoint is disabled: {env_name} is not set on the server.")
    if not given or not secrets.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail=f"Missing or wrong {header_name} header.")


def require_api_key(key: str | None = Security(api_key_header)) -> None:
    """Gate for every endpoint except /health and /docs. Add it with dependencies=[Depends(require_api_key)]."""
    check_key(key, "API_ACCESS_KEY", "X-API-Key")


# ---------------------------------------------------------------------------
# 3. Endpoints
# ---------------------------------------------------------------------------


AgeBand = Literal["18-29", "30-39", "40-49", "50-59", "60-69", "70-79", "80+"]
Travel = Literal["up_to_50_km", "up_to_150_km", "whole_country", "other_countries_too", "not_sure"]

# What the screens show for each travel answer (PLAN.md, step 1).
TRAVEL_LABELS = {
    "up_to_50_km": "Up to about 1 hour (about 50 km)",
    "up_to_150_km": "Up to about 2 hours (about 150 km)",
    "whole_country": "Anywhere in the country",
    "other_countries_too": "Also other countries",
    "not_sure": "I'm not sure",
}


class SearchRequest(BaseModel):
    """The basic answers from step 1. Unknown fields are rejected (422)."""

    model_config = ConfigDict(extra="forbid")
    age_band: AgeBand | None = None  # Every criterion is optional: missing = no filter on it.
    sex: Literal["female", "male"] | None = None
    country: Literal["Germany"] = "Germany"  # More countries need their own city list in data/cities.json.
    city: str | None = None
    travel: Travel | None = None  # Only used with a city; without one it means anywhere in the country.


class SiteOut(BaseModel):
    facility: str
    city: str
    country: str
    distance_km: float | None  # None when no city was chosen.
    zip: str  # Postcode, "" when the registry has none.
    maps_url: str  # Google Maps search for the hospital, or only its postcode area for "Research Site".


class TrialOut(BaseModel):
    nct_id: str
    title: str
    study_type: str
    last_updated: str
    url: str
    nearest_site: SiteOut
    summary: str | None  # One plain sentence written by Claude from the trial text; None = not read yet.
    summary_de: str | None  # The same sentence in German (translate.py); None = not translated yet.
    line_de: str | None  # One-line description for the table, at most 70 characters (short_lines.py).
    line_en: str | None  # The same in English.
    facets: dict | None  # Type, stage and earlier treatment the trial requires (facets.py); None = not read yet.
    gains: dict | None  # What taking part means, per the trial text: {"benefits": [...], "involves": [...]},
    # each point {"de", "en", "quote"} (gains.py).
    phases: list[str]  # Registry phases, e.g. ["PHASE1", "PHASE2"]; empty for observational studies.
    sex: str  # Registry field: "ALL", "FEMALE" or "MALE".
    start_date: str | None  # Registry: when the trial started (YYYY-MM or YYYY-MM-DD).
    end_date: str | None  # Registry: when it is planned to end (completion date).
    end_estimated: bool  # True when the end date is an estimate (almost always for open trials).
    minimum_age: str | None  # Registry fields, e.g. "18 Years"; None = no limit.
    maximum_age: str | None
    number: int | None  # Fixed short number, e.g. 104 for "Studie 104" (trial_numbers.py); None without a database.


class SearchResponse(BaseModel):
    total_found: int  # All trials within reach; `trials` holds the nearest MAX_RESULTS.
    travel_km: int | None  # The distance used; None = anywhere in the country.
    trials: list[TrialOut]
    not_breast_cancer_hidden: int  # Trials Claude read as not for breast cancer (question 0).
    not_read_yet: int  # Shown trials without a reading yet (summary missing, filter not applied).
    fetched_at: str | None  # When this registry data was downloaded (UTC, ISO 8601); at most 10 minutes old.


MAX_READS_PER_SEARCH = 10  # New or updated trials read during one search; the rest wait for the next.


class CodeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(max_length=100, examples=["canal-candle-spoon-pebble"])


class SaveResponse(BaseModel):
    code: str  # Shown to the user once. The server keeps only its scrambled form.
    saved: SearchRequest  # Exactly what was stored, so the screen can show it.


@app.get("/health")
def health() -> dict:
    """Public check that the server is running. Calls nothing outside and spends no tokens."""
    return {"ok": True}


@app.get("/options", dependencies=[Depends(require_api_key)])
def options() -> dict:
    """Everything the basic questions can be answered with, so the screens never hard-code it."""
    return {
        "age_bands": list(trials.AGE_BANDS),
        "sexes": ["female", "male"],
        "cities": {country: [c["name"] for c in cities] for country, cities in trials.CITIES.items()},
        "travel": [{"value": v, "label": TRAVEL_LABELS[v], "km": trials.TRAVEL_KM[v]} for v in TRAVEL_LABELS],
    }


@app.post(
    "/search",
    dependencies=[Depends(require_api_key)],
    responses={422: {"description": "Unknown city or invalid answers"},
               502: {"description": "The trial registry did not answer"}},
)
def search(body: SearchRequest) -> SearchResponse:
    """Recruiting breast cancer trials with a recruiting hospital within reach, nearest first.

    Only the basic answers are used here. Age and sex are checked against the registry's own
    fields. Claude's stored readings (trial_reads.py) add a plain summary and drop trials read
    as "not for breast cancer"; trials not read yet are read now, at most MAX_READS_PER_SEARCH.
    The patient's answers are never sent to Claude: only the trial's own text is.
    """
    if body.city is not None and trials.find_city(body.country, body.city) is None:
        raise HTTPException(status_code=422, detail=f"Unknown city for {body.country}. See GET /options.")
    try:
        hits, total = trials.search_trials(body.age_band, body.sex, body.country, body.city, body.travel)
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="The trial registry did not answer. Please try again in a minute.")
    reads = trial_reads.lookup([h.study for h in hits])
    missing = [h.study for h in hits if h.nct_id not in reads]
    reads.update(trial_reads.read_missing(missing, limit=MAX_READS_PER_SEARCH))

    def not_breast(nct_id: str) -> bool:
        return reads.get(nct_id, {}).get("answers", {}).get("q0", {}).get("answer") == "ruled_out"

    kept = [h for h in hits if not not_breast(h.nct_id)]
    numbers = trial_numbers.numbers_for([h.nct_id for h in kept])
    return SearchResponse(
        total_found=total - (len(hits) - len(kept)),
        travel_km=trials.TRAVEL_KM[body.travel] if body.city and body.travel else None,
        trials=[TrialOut(nct_id=h.nct_id, title=h.title, study_type=h.study_type, last_updated=h.last_updated,
                         url=h.url, nearest_site=SiteOut(**vars(h.nearest_site)),
                         summary=reads.get(h.nct_id, {}).get("summary"),
                         summary_de=reads.get(h.nct_id, {}).get("summary_de"),
                         line_de=reads.get(h.nct_id, {}).get("line_de"),
                         line_en=reads.get(h.nct_id, {}).get("line_en"),
                         facets=facets.facets(reads[h.nct_id]["answers"]) if h.nct_id in reads else None,
                         gains=reads.get(h.nct_id, {}).get("gains"),
                         phases=h.study.get("designModule", {}).get("phases", []),
                         sex=h.study.get("eligibilityModule", {}).get("sex", "ALL"),
                         start_date=h.study.get("statusModule", {}).get("startDateStruct", {}).get("date"),
                         end_date=h.study.get("statusModule", {}).get("completionDateStruct", {}).get("date"),
                         end_estimated=h.study.get("statusModule", {}).get("completionDateStruct", {}).get("type")
                         != "ACTUAL",
                         minimum_age=h.study.get("eligibilityModule", {}).get("minimumAge"),
                         maximum_age=h.study.get("eligibilityModule", {}).get("maximumAge"),
                         number=numbers.get(h.nct_id)) for h in kept],
        not_breast_cancer_hidden=len(hits) - len(kept),
        not_read_yet=sum(h.nct_id not in reads for h in kept),
        fetched_at=trials.last_fetched.isoformat(timespec="seconds") if trials.last_fetched else None,
    )


# ---------------------------------------------------------------------------
# 4. Saved searches (Session 4)
# ---------------------------------------------------------------------------

wrong_tries = profiles.WrongTries(per_address=10, total=200)
PROFILE_ERRORS = {
    404: {"description": "No saved search for this code"},
    429: {"description": "Too many wrong codes; try again later"},
    503: {"description": "Saving is off or the database is not reachable"},
}


def client_address(request: Request) -> str:
    """The caller's internet address, for the wrong-try limit.

    On Render a proxy sits in front of the app and adds the caller's address as the LAST entry of
    X-Forwarded-For; earlier entries can be faked by the caller, so only the last one is used.
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def database_call(function, *args):
    """Run a profiles.py call, turning a missing setup or database outage into a clear 503."""
    try:
        return function(*args)
    except profiles.NotConfigured:
        raise HTTPException(status_code=503, detail="Saving searches is switched off on this server.")
    except psycopg.Error as error:
        log.warning("Database error: %s", type(error).__name__)  # Never the code or the answers.
        raise HTTPException(status_code=503, detail="The database is not reachable. Please try again later.")


def check_not_blocked(address: str) -> None:
    if wrong_tries.blocked(address):
        raise HTTPException(status_code=429, detail="Too many wrong codes. Please try again in an hour.")


@app.post("/profiles", dependencies=[Depends(require_api_key)], responses=PROFILE_ERRORS)
def save_profile(body: SearchRequest) -> SaveResponse:
    """Save the basic answers (and nothing else) under a new 4-word code. Only call after the user agreed."""
    if None in (body.age_band, body.sex, body.city, body.travel):
        raise HTTPException(status_code=422, detail="To save a search, all four criteria are needed.")
    if trials.find_city(body.country, body.city) is None:
        raise HTTPException(status_code=422, detail=f"Unknown city for {body.country}. See GET /options.")
    code = database_call(profiles.save, body.model_dump())
    return SaveResponse(code=code, saved=body)


@app.post("/profiles/load", dependencies=[Depends(require_api_key)], responses=PROFILE_ERRORS)
def load_profile(body: CodeRequest, request: Request) -> SearchRequest:
    """The saved basic answers for a code. The screen then runs POST /search with them."""
    address = client_address(request)
    check_not_blocked(address)
    answers = database_call(profiles.load, body.code)
    if answers is None:
        wrong_tries.record(address)
        raise HTTPException(status_code=404, detail="No saved search found for this code. Check the four words.")
    return SearchRequest(**answers)


@app.post("/profiles/delete", dependencies=[Depends(require_api_key)], responses=PROFILE_ERRORS)
def delete_profile(body: CodeRequest, request: Request) -> dict:
    """Remove a saved search at once. Wrong codes count towards the same limit as loading."""
    address = client_address(request)
    check_not_blocked(address)
    if not database_call(profiles.delete, body.code):
        wrong_tries.record(address)
        raise HTTPException(status_code=404, detail="No saved search found for this code. Check the four words.")
    return {"deleted": True}


# ---------------------------------------------------------------------------
# 5. Small map of a trial hospital (site_map.py)
# ---------------------------------------------------------------------------


@app.get("/site-map", dependencies=[Depends(require_api_key)],
         responses={200: {"content": {"image/png": {}}}, 502: {"description": "The map could not be made"}})
def site_map_image(facility: str, city: str, zip: str = "", country: str = "Germany",
                   overview: bool = True) -> Response:
    """A PNG map drawn here from OpenStreetMap, so the visitor's browser never contacts a map provider.

    overview=true (default): Germany with a dot on the hospital's city. overview=false: the street map
    around the hospital. Header X-Map-Precise: 1 = the hospital itself, 0 = its postcode area or city."""
    try:
        if overview:
            png, precise = site_map.overview(city, country, zip), False
            return Response(content=png, media_type="image/png",
                            headers={"X-Map-Precise": "0", "Cache-Control": "private, max-age=86400"})
        lat, lon, precise = site_map.locate(facility, zip, city, country)
        png = site_map.render(lat, lon, zoom=15 if precise else 13)
    except (httpx.HTTPError, OSError):
        raise HTTPException(status_code=502, detail="The map could not be made right now.")
    return Response(content=png, media_type="image/png",
                    headers={"X-Map-Precise": "1" if precise else "0", "Cache-Control": "private, max-age=86400"})
