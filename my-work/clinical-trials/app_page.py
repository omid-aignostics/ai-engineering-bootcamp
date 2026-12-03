"""The screens the user sees (Streamlit). All logic lives in the API server (main.py).

Run, from my-work/clinical-trials after `source .venv/bin/activate`, with the server running:
    streamlit run app_page.py           -> http://localhost:8501
    TRIALS_API_URL=https://<your-service>.onrender.com streamlit run app_page.py   (talk to Render)

Writing rules for every text here (PLAN.md): short sentences, everyday words, "the patient"
(never "you" for the patient), never "eligible", "qualify" or a score.
"""

import os
from pathlib import Path

import httpx
import streamlit as st
from dotenv import load_dotenv

# API_ACCESS_KEY must be the same value as on the server this page talks to.
load_dotenv(Path(__file__).resolve().parent / ".env")
API_URL = os.environ.get("TRIALS_API_URL", "http://127.0.0.1:8000").rstrip("/")
HEADERS = {"X-API-Key": os.environ.get("API_ACCESS_KEY", "")}
TIMEOUT = 90  # The free Render server can take about a minute to wake up.

st.set_page_config(page_title="Breast cancer trial finder", page_icon=":material/search:", layout="centered")
state = st.session_state
state.setdefault("screen", "start")
state.setdefault("answers", {})
state.setdefault("loaded_code", None)  # Set when the search came from a saved code.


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


def go(screen: str) -> None:
    state.screen = screen
    st.rerun()


def answer_and_go(key: str, value: str, next_screen: str) -> None:
    state.answers[key] = value
    go(next_screen)


def choice_buttons(values: list[str], labels: dict[str, str], key: str, next_screen: str) -> None:
    """One big button per answer; tapping it answers and moves on."""
    for value in values:
        chosen = state.answers.get(key) == value
        if st.button(labels.get(value, value), key=f"{key}-{value}", width="stretch",
                     type="primary" if chosen else "secondary"):
            answer_and_go(key, value, next_screen)


def back_button(screen: str) -> None:
    if st.button("Back", key=f"back-{state.screen}", icon=":material/arrow_back:"):
        go(screen)


# ---------------------------------------------------------------------------
# Screens
# ---------------------------------------------------------------------------


def start_screen() -> None:
    st.title("Find open breast cancer trials the patient may be able to join.")
    st.write("A few simple questions. No name, no account.")
    left, right = st.columns(2)
    if left.button("Start", type="primary", width="stretch"):
        state.answers, state.loaded_code = {}, None
        go("age")
    if right.button("I have a code", width="stretch"):
        go("enter_code")


def age_screen(opts: dict) -> None:
    st.caption("Question 1 of 4")
    st.subheader("How old is the patient?")
    choice_buttons(opts["age_bands"], {}, "age_band", "sex")
    back_button("start")


def sex_screen() -> None:
    st.caption("Question 2 of 4")
    st.subheader("What is the patient's sex?")
    st.write("Men can also get breast cancer.")
    choice_buttons(["female", "male"], {"female": "Female", "male": "Male"}, "sex", "city")
    back_button("age")


def city_screen(opts: dict) -> None:
    st.caption("Question 3 of 4")
    st.subheader("Where does the patient live?")
    state.answers["country"] = "Germany"
    st.write("Country: Germany. More countries will follow.")
    cities = opts["cities"]["Germany"]
    current = state.answers.get("city")
    city = st.selectbox("The nearest larger city", cities, index=cities.index(current) if current in cities else None,
                        placeholder="Choose a city")
    if st.button("Next", type="primary", disabled=city is None):
        answer_and_go("city", city, "travel")
    back_button("sex")


def travel_screen(opts: dict) -> None:
    st.caption("Question 4 of 4")
    st.subheader("How far could the patient travel to the trial hospital, again and again?")
    st.write("Many trials need regular visits, often every few weeks, for months. "
             "Pick a distance the patient could manage that often.")
    labels = {t["value"]: t["label"] for t in opts["travel"]}
    choice_buttons(list(labels), labels, "travel", "results")
    back_button("city")


def distance_text(site: dict) -> str:
    if site["distance_km"] < 5:
        return f"in {site['city']}"
    return f"{site['city']}, about {site['distance_km']:.0f} km away"


def results_screen() -> None:
    try:
        with st.spinner("Looking for open trials..."):
            found = call("POST", "/search", state.answers)
    except ApiProblem as problem:
        st.error(str(problem))
        back_button("travel")
        return

    if "flash" in state:
        st.success(state.pop("flash"))
    total, shown = found["total_found"], found["trials"]
    if total == 0:
        st.subheader("We found no open trials within reach.")
        st.write("The patient's doctor may know other options. A wider travel distance may also help.")
    else:
        st.subheader(f"We found {total} open trials within reach.")
        if total > len(shown):
            st.write(f"Showing the nearest {len(shown)}.")
    st.info("These trials are not yet checked against the patient's medical details. "
            "That step comes later. Only the study team can say if the patient can join.")

    for trial in shown:
        site = trial["nearest_site"]
        with st.container(border=True):
            st.markdown(f"**{trial['title']}**")
            st.write(f"Nearest hospital: {site['facility']}, {distance_text(site)}.")
            kind = "Tests a treatment." if trial["study_type"] == "INTERVENTIONAL" else "Collects information, no new treatment."
            st.caption(f"{kind} Still looking for patients. Last updated: {trial['last_updated']}.")
            st.caption("Ask the study team how often the patient must come, and whether travel costs are paid.")
            st.link_button("Official trial page", trial["url"])

    st.divider()
    left, right = st.columns(2)
    if state.loaded_code:
        if left.button("Delete my saved search", width="stretch"):
            go("delete")
    elif left.button("Save for later", type="primary", width="stretch"):
        go("save")
    if right.button("Start again", width="stretch"):
        state.answers, state.loaded_code = {}, None
        go("start")


def summary_lines(opts: dict) -> list[str]:
    a = state.answers
    travel = {t["value"]: t["label"] for t in opts["travel"]}[a["travel"]]
    return [f"Age: {a['age_band']}", f"Sex: {a['sex']}", f"Country: {a['country']}", f"City: {a['city']}",
            f"Travel: {travel}"]


def save_screen(opts: dict) -> None:
    st.subheader("Save this search for later?")
    st.write("Only these answers would be saved:")
    st.markdown("\n".join(f"- {line}" for line in summary_lines(opts)))
    st.write("Nothing else. No name, no medical details. "
             "The saved search is deleted after 30 days without use.")
    left, right = st.columns(2)
    if left.button("Save", type="primary", width="stretch"):
        try:
            state.new_code = call("POST", "/profiles", state.answers)["code"]
        except ApiProblem as problem:
            st.error(str(problem))
            return
        state.loaded_code = state.new_code  # Kept in this browser session, so "Delete" works.
        go("show_code")
    if right.button("Don't save", width="stretch"):
        go("results")


def show_code_screen() -> None:
    code = state.pop("new_code", None)
    if code is None:  # Shown once only: after leaving this screen it is gone.
        go("results")
    st.subheader("The search is saved.")
    st.write("This is the code. Write the four words down or take a screenshot.")
    st.code(code, language=None)
    st.warning("We cannot show this code again. There is no way to recover a lost code.")
    if st.button("Back to the trials", type="primary"):
        go("results")


def enter_code_screen() -> None:
    st.subheader("Continue a saved search")
    typed = st.text_input("The four words", placeholder="for example: canal candle spoon pebble")
    if st.button("Continue", type="primary", disabled=not typed.strip()):
        try:
            state.answers = call("POST", "/profiles/load", {"code": typed})
        except ApiProblem as problem:
            st.error(str(problem))
            return
        state.loaded_code = typed
        go("results")
    back_button("start")


def delete_screen() -> None:
    st.subheader("Delete the saved search?")
    st.write("The saved answers are removed at once. The code will stop working.")
    left, right = st.columns(2)
    if left.button("Delete", type="primary", width="stretch"):
        try:
            call("POST", "/profiles/delete", {"code": state.loaded_code})
        except ApiProblem as problem:
            st.error(str(problem))
            return
        state.loaded_code = None
        state.flash = "Deleted. Nothing is saved any more."
        go("results")
    if right.button("Keep it", width="stretch"):
        go("results")


# ---------------------------------------------------------------------------
# Which screen to show
# ---------------------------------------------------------------------------

try:
    opts = options() if state.screen in {"age", "city", "travel", "save"} else None
except ApiProblem as problem:
    st.error(str(problem))
    st.stop()

screens = {
    "start": start_screen,
    "age": lambda: age_screen(opts),
    "sex": sex_screen,
    "city": lambda: city_screen(opts),
    "travel": lambda: travel_screen(opts),
    "results": results_screen,
    "save": lambda: save_screen(opts),
    "show_code": show_code_screen,
    "enter_code": enter_code_screen,
    "delete": delete_screen,
}
screens[state.screen]()
