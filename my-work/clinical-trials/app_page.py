"""The page the user sees (Streamlit). All logic lives in the API server (main.py).

One page: the four basic questions at the top, the trials below. Changing any answer updates
the trials at once, so everything can be changed in one place.

Run, from my-work/clinical-trials after `source .venv/bin/activate`, with the server running:
    streamlit run app_page.py           -> http://localhost:8501
    TRIALS_API_URL=https://<your-service>.onrender.com streamlit run app_page.py   (talk to Render)

Writing rules for every text here (PLAN.md): short sentences, everyday words, "the patient"
(never "you" for the patient), never "eligible", "qualify" or a score.
"""

import os
from datetime import date
from pathlib import Path

import httpx
import streamlit as st
from dotenv import load_dotenv

# API_ACCESS_KEY must be the same value as on the server this page talks to.
load_dotenv(Path(__file__).resolve().parent / ".env")
API_URL = os.environ.get("TRIALS_API_URL", "https://cancer-trial-finder.onrender.com").rstrip("/")
HEADERS = {"X-API-Key": os.environ.get("API_ACCESS_KEY", "")}
TIMEOUT = 90  # The free Render server can take about a minute to wake up.
PAGE_SIZE = 10
QUESTIONS = ("age_band", "sex", "city", "travel")  # Also the widget keys in session_state.

st.set_page_config(page_title="Breast cancer trial finder", page_icon=":material/search:", layout="centered")
state = st.session_state
state.setdefault("shown", PAGE_SIZE)
state.setdefault("loaded_code", None)  # Set when the answers came from a saved code.
state.setdefault("saved_answers", None)  # The answers stored under loaded_code.


# ---------------------------------------------------------------------------
# Talking to the API
# ---------------------------------------------------------------------------


class ApiProblem(Exception):
    """A message that is safe and useful to show on screen."""


def call(method: str, path: str, body: dict | None = None) -> dict:
    try:
        response = httpx.request(method, f"{API_URL}{path}", json=body, headers=HEADERS, timeout=TIMEOUT)
    except httpx.HTTPError:
        raise ApiProblem(f"The server at {API_URL} did not answer. Is it running?")
    if response.status_code == 401:
        raise ApiProblem("The access key is missing or wrong. Check API_ACCESS_KEY in .env.")
    if response.status_code >= 400:
        detail = response.json().get("detail") if "json" in response.headers.get("content-type", "") else None
        raise ApiProblem(detail if isinstance(detail, str) else f"Something went wrong (error {response.status_code}).")
    return response.json()


@st.cache_data(ttl=600, show_spinner=False)
def options() -> dict:
    return call("GET", "/options")


@st.cache_data(ttl=600, show_spinner=False)
def search(age_band: str, sex: str, city: str, travel: str) -> dict:
    """Cached, so moving between answers and back does not ask the server again."""
    return call("POST", "/search", {"age_band": age_band, "sex": sex, "country": "Germany",
                                    "city": city, "travel": travel})


def answers() -> dict | None:
    """The four answers, or None while one is still missing."""
    values = {q: state.get(q) for q in QUESTIONS}
    return None if None in values.values() else values


def fill_answers(saved: dict) -> None:
    """Put loaded answers into the question widgets (only allowed before they are drawn)."""
    for q in QUESTIONS:
        state[q] = saved[q]


# ---------------------------------------------------------------------------
# Small text helpers
# ---------------------------------------------------------------------------


def month_year(iso_date: str) -> str:
    try:
        return date.fromisoformat(iso_date).strftime("%B %Y")
    except ValueError:
        return iso_date or "unknown"


HIDDEN_NAMES = {"", "research site", "unnamed site", "investigational site"}


def named(site: dict) -> bool:
    """Many sponsors hide the hospital behind "Research Site"."""
    return site["facility"].strip().lower() not in HIDDEN_NAMES


def where(site: dict) -> str:
    """For example: "Klinikum rechts der Isar, 81675 München, about 3 km away"."""
    place = site["facility"] if named(site) else "A study site (the registry does not name the hospital)"
    town = " ".join(p for p in [site.get("zip", ""), site["city"]] if p)
    distance = "" if site["distance_km"] < 5 else f", about {site['distance_km']:.0f} km away"
    return f"{place}, {town}{distance}"


def travel_phrase(travel: str, city: str) -> str:
    return {
        "up_to_50_km": f"within about 50 km of {city}",
        "up_to_150_km": f"within about 150 km of {city}",
        "not_sure": f"within about 150 km of {city}",
        "whole_country": "anywhere in Germany",
        "other_countries_too": f"within about 1,000 km of {city}, also abroad",
    }[travel]


# ---------------------------------------------------------------------------
# The page
# ---------------------------------------------------------------------------

try:
    opts = options()
except ApiProblem as problem:
    st.error(str(problem))
    st.stop()

# Loading a code must happen before the question widgets are drawn.
if "pending_load" in state:
    fill_answers(state.pop("pending_load"))

st.title("Find open breast cancer trials the patient may be able to join")
st.caption("A few simple questions. No name, no account.")

with st.expander("Continue a saved search", icon=":material/key:"):
    typed = st.text_input("The four words of the code", placeholder="for example: canal candle spoon pebble")
    if st.button("Continue", disabled=not typed.strip()):
        try:
            saved = call("POST", "/profiles/load", {"code": typed})
        except ApiProblem as problem:
            st.error(str(problem))
        else:
            state.pending_load, state.loaded_code, state.saved_answers = saved, typed, saved
            st.rerun()

# --- The four questions, all in one place -------------------------------------------------

with st.container(border=True):
    st.subheader("About the patient")
    left, right = st.columns(2)
    with left:
        st.selectbox("How old is the patient?", opts["age_bands"], index=None, placeholder="Choose an age range",
                     key="age_band")
        st.selectbox("Nearest larger city (Germany)", opts["cities"]["Germany"], index=None,
                     placeholder="Choose a city", key="city")
    with right:
        st.segmented_control("Sex", ["female", "male"], format_func=str.capitalize, key="sex",
                             help="Men can also get breast cancer.")
    travel_labels = {t["value"]: t["label"] for t in opts["travel"]}
    st.radio("How far could the patient travel to the trial hospital, again and again?", list(travel_labels),
             format_func=travel_labels.get, index=None, key="travel",
             help="Many trials need regular visits, often every few weeks, for months. "
                  "Pick a distance the patient could manage that often.")

current = answers()
if current is None:
    st.info("Answer the four questions above. The trials appear here right away.")
    st.stop()
if state.get("last_answers") != current:  # New answers: start the list from the top again.
    state.last_answers, state.shown = current, PAGE_SIZE

# --- The trials ----------------------------------------------------------------------------

try:
    with st.spinner("Looking for open trials..."):
        found = search(**current)
except ApiProblem as problem:
    st.error(str(problem))
    st.stop()

if "flash" in state:
    st.success(state.pop("flash"))

total, trials = found["total_found"], found["trials"]
reach = travel_phrase(current["travel"], current["city"])
if total == 0:
    st.subheader(f"No open trials {reach}.")
    st.write("A wider travel distance may help. The patient's doctor may also know other options.")
else:
    st.subheader(f"{total} open trials {reach}")
    st.caption("Nearest first. Only the study team can say if the patient can join. "
               "The patient's medical details are not checked yet.")

    kind = st.segmented_control("Show", ["All", "Treatment studies", "Observational studies"], default="All",
                                key="kind", help="Treatment studies test a new treatment. "
                                "Observational studies only collect information; the treatment does not change.")
    if kind == "Treatment studies":
        trials = [t for t in trials if t["study_type"] == "INTERVENTIONAL"]
    elif kind == "Observational studies":
        trials = [t for t in trials if t["study_type"] != "INTERVENTIONAL"]

    for trial in trials[: state.shown]:
        with st.container(border=True):
            label = "Treatment study" if trial["study_type"] == "INTERVENTIONAL" else "Observational study"
            if trial.get("summary"):
                st.markdown(f"**{trial['summary']}**")
                st.caption(f"Summary written by AI from the trial text. Official title: {trial['title']}")
            else:
                st.markdown(f"**{trial['title']}**")
            st.write(f":material/location_on: {where(trial['nearest_site'])}")
            st.caption(f"{label} · Looking for patients · Updated {month_year(trial['last_updated'])} · "
                       "Ask the study team how often the patient must come and whether travel costs are paid.")
            site = trial["nearest_site"]
            page_col, map_col = st.columns(2)
            page_col.link_button("Official trial page", trial["url"], icon=":material/open_in_new:", width="stretch")
            if site.get("maps_url"):  # Older servers do not send it yet.
                map_col.link_button("Map" if named(site) else "Map of the area", site["maps_url"], icon=":material/map:",
                                    width="stretch", help="Opens Google Maps. Only the hospital's address is sent."
                                    if named(site) else "The hospital is not named, so the map shows its postcode area.")

    if len(trials) > state.shown and st.button(f"Show more ({len(trials) - state.shown} left)"):
        state.shown += PAGE_SIZE
        st.rerun()
    if total > len(found["trials"]):
        st.caption(f"Only the nearest {len(found['trials'])} of {total} trials are listed.")
    if found.get("not_breast_cancer_hidden"):
        st.caption(f"{found['not_breast_cancer_hidden']} trial(s) hidden: the AI read their rules as not for "
                   "breast cancer.")
    if found.get("not_read_yet"):
        st.caption(f"{found['not_read_yet']} trial(s) are not summarised yet. Search again later to see more.")

# --- Save, or delete a saved search --------------------------------------------------------

st.divider()
if state.loaded_code:
    if current == state.saved_answers:
        st.write("These answers are saved under a code.")
    else:
        st.write("The saved search still has the answers from when it was saved. Changes here are not saved.")
    if st.button("Delete my saved search", icon=":material/delete:"):
        try:
            call("POST", "/profiles/delete", {"code": state.loaded_code})
        except ApiProblem as problem:
            st.error(str(problem))
        else:
            state.loaded_code, state.saved_answers = None, None
            state.flash = "Deleted. Nothing is saved any more."
            st.rerun()
elif "new_code" in state:
    st.success("The search is saved. This is the code. Write the four words down or take a screenshot.")
    st.code(state.new_code, language=None)
    st.warning("We cannot show this code again. There is no way to recover a lost code.")
    if st.button("Done, I have written it down"):
        state.loaded_code = state.pop("new_code")
        st.rerun()
else:
    with st.expander("Save these answers for later", icon=":material/bookmark:"):
        st.write("Only the four answers above would be saved, nothing else: no name, no medical details. "
                 "The saved search is deleted after 30 days without use.")
        if st.button("Save", type="primary"):
            try:
                state.new_code = call("POST", "/profiles", {**current, "country": "Germany"})["code"]
                state.saved_answers = current
            except ApiProblem as problem:
                st.error(str(problem))
            else:
                st.rerun()
