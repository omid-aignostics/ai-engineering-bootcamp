"""The page the user sees (Streamlit). All logic lives in the API server (main.py).

One page: a welcome band, the four basic questions in one row, the trials as compact cards below.
Changing any answer updates the trials at once. English and German: every text is in texts.py;
the page starts in German and can be switched to English at the top right.

Run, from my-work/clinical-trials after `source .venv/bin/activate`, with the server running:
    streamlit run app_page.py           -> http://localhost:8501
The server address comes from TRIALS_API_URL in .env (default: http://127.0.0.1:8000). Keep the
Render address in .env, not in this file: the repository is public.

Writing rules for every text (PLAN.md, texts.py): short sentences, everyday words, "the patient"
(never "you" for the patient), never "eligible", "qualify" or a score.
"""

import base64
import os
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import streamlit as st
from dotenv import load_dotenv

from texts import CITY_NAMES_DE, LANGUAGES, MONTHS_DE, TEXTS

# API_ACCESS_KEY must be the same value as on the server this page talks to.
load_dotenv(Path(__file__).resolve().parent / ".env")
API_URL = (os.environ.get("TRIALS_API_URL") or "http://127.0.0.1:8000").rstrip("/")
HEADERS = {"X-API-Key": os.environ.get("API_ACCESS_KEY", "")}
TIMEOUT = 90  # The free Render server can take about a minute to wake up.
QUESTIONS = ("age_band", "sex", "city", "travel")  # Also the widget keys in session_state.

state = st.session_state
state.setdefault("lang", "de")  # German first; English is one click away (top right).
# The logo as a data URI image: Streamlit's HTML filter removes inline <svg> drawings.
LOGO = "data:image/svg+xml;base64," + base64.b64encode(
    (Path(__file__).resolve().parent / "assets" / "logo.svg").read_bytes()).decode()
state.setdefault("loaded_code", None)  # Set when the answers came from a saved code.
state.setdefault("saved_answers", None)  # The answers stored under loaded_code.


def t(key: str, **values) -> str:
    """The text for `key` in the current language, with {placeholders} filled in."""
    return TEXTS[state.lang][key].format(**values)


st.set_page_config(page_title=t("page_title"), page_icon=":material/volunteer_activism:", layout="centered")


# ---------------------------------------------------------------------------
# Talking to the API
# ---------------------------------------------------------------------------


class ApiProblem(Exception):
    """A message that is safe and useful to show on screen."""


def call(method: str, path: str, body: dict | None = None) -> dict:
    try:
        response = httpx.request(method, f"{API_URL}{path}", json=body, headers=HEADERS, timeout=TIMEOUT)
    except httpx.HTTPError:
        raise ApiProblem(t("server_down"))
    if response.status_code == 401:
        raise ApiProblem("The access key is missing or wrong. Check API_ACCESS_KEY in .env.")
    if response.status_code >= 400:
        detail = response.json().get("detail") if "json" in response.headers.get("content-type", "") else None
        raise ApiProblem(detail if isinstance(detail, str) else t("error", code=response.status_code))
    return response.json()


@st.cache_data(ttl=600, show_spinner=False)
def options() -> dict:
    return call("GET", "/options")


@st.cache_data(ttl=600, show_spinner=False)
def search(age_band: str | None, sex: str | None, city: str | None, travel: str | None) -> dict:
    """Cached, so moving between answers and back does not ask the server again."""
    return call("POST", "/search", {"age_band": age_band, "sex": sex, "country": "Germany",
                                    "city": city, "travel": travel})


def answers() -> dict:
    """The four search criteria; any of them may be None (= no filter on it)."""
    return {q: state.get(q) for q in QUESTIONS}


def fill_answers(saved: dict) -> None:
    """Put loaded answers into the question widgets (only allowed before they are drawn)."""
    for q in QUESTIONS:
        state[q] = saved[q]


# ---------------------------------------------------------------------------
# Small text helpers
# ---------------------------------------------------------------------------


def month_year(iso_date: str) -> str:
    try:
        day = date.fromisoformat(iso_date)
    except ValueError:
        return iso_date or "?"
    return f"{MONTHS_DE[day.month - 1]} {day.year}" if state.lang == "de" else day.strftime("%B %Y")


def city_name(city: str) -> str:
    return CITY_NAMES_DE.get(city, city) if state.lang == "de" else city


HIDDEN_NAMES = {"", "research site", "unnamed site", "investigational site"}


def named(site: dict) -> bool:
    """Many sponsors hide the hospital behind "Research Site"."""
    return site["facility"].strip().lower() not in HIDDEN_NAMES


def where(site: dict) -> str:
    """For example: "Klinikum rechts der Isar, 81675 München". The distance is shown as a badge."""
    place = site["facility"] if named(site) else t("unnamed_site")
    town = " ".join(p for p in [site.get("zip", ""), site["city"]] if p)
    return f"{place}, {town}"


def travel_phrase(travel: str, city: str) -> str:
    key = {"up_to_50_km": "reach_50", "up_to_150_km": "reach_150", "not_sure": "reach_150",
           "whole_country": "reach_country", "other_countries_too": "reach_abroad"}[travel]
    return t(key, city=city_name(city))


def fetched_text(iso: str | None) -> str:
    """'Registerdaten abgerufen: heute, 23:14 Uhr', in German time, or '' if unknown."""
    if not iso:
        return ""
    moment = datetime.fromisoformat(iso).astimezone(ZoneInfo("Europe/Berlin"))
    today = datetime.now(ZoneInfo("Europe/Berlin")).date()
    if state.lang == "de":
        day = "heute" if moment.date() == today else moment.strftime("%d.%m.%Y")
        return t("fetched", when=f"{day}, {moment:%H:%M} Uhr")
    day = "today" if moment.date() == today else moment.strftime("%d %b %Y")
    return t("fetched", when=f"{day}, {moment:%H:%M}")


def summary(trial: dict) -> str:
    """Claude's summary in the page language; English if no translation is stored yet; else the title."""
    if state.lang == "de" and trial.get("summary_de"):
        return trial["summary_de"]
    return trial.get("summary") or trial["title"]


def trial_details(trial: dict) -> None:
    """The pop-up for one table row."""
    site = trial["nearest_site"]
    st.subheader(summary(trial))
    kind = t("treatment_study") if trial["study_type"] == "INTERVENTIONAL" else t("observational_study")
    if site["distance_km"] is None:
        st.caption(kind)
    else:
        distance = t("in_city") if site["distance_km"] < 5 else t("km_away", km=f"{site['distance_km']:.0f}")
        st.caption(f"{kind} · {distance}")
    st.write(where(site))
    page_col, map_col = st.columns(2)
    page_col.link_button(t("official_page"), trial["url"], type="primary", width="stretch")
    if site.get("maps_url"):  # Older servers do not send it yet.
        map_col.link_button(t("map") if named(site) else t("map_area"), site["maps_url"], width="stretch", help=t("map_help") if named(site) else t("map_area_help"))
    st.caption(t("official_title", title=trial["title"]))
    st.caption(t("details_line", nct=trial["nct_id"], date=month_year(trial["last_updated"]))
               + (t("by_ai") if trial.get("summary") else ""))
    st.caption(t("ask_team"))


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

# Calm, professional look: one centred column, read from top to bottom in three numbered steps.
# Identity and language sit in a fixed top bar outside the column and stay visible while scrolling.
st.html("""<style>
  [data-testid="stMainBlockContainer"] { max-width: 1000px; padding-top: 5.5rem; }
  [data-testid="stDecoration"], [data-testid="stHeader"] { display: none; }
  .st-key-topbar { position: fixed; top: 0; left: 0; right: 0; z-index: 1000; background: #FFFFFF;
                   border-bottom: 1px solid #E3E9E7; padding: 0.75rem 2rem; box-shadow: 0 1px 6px rgba(31,45,42,0.05); }
  .st-key-criteria { background: #F3F6F5; border-radius: 1rem; padding: 1rem 1.25rem 0.75rem; }
  .st-key-criteria [data-baseweb="select"] > div { background: #FFFFFF; }
  [data-testid="stImage"] img { border-radius: 1rem; }
  .brand { display: flex; align-items: center; gap: 0.85rem; }
  .brand img { width: 2.75rem; height: 2.75rem; flex: none; }
  .brand .name { font-size: 1.4rem; font-weight: 700; color: #1F2D2A; line-height: 1.15; letter-spacing: -0.01em; }
  .brand .subtitle { font-size: 0.98rem; color: #2F7D6D; font-weight: 600; margin-top: 0.1rem; }
  .step { display: flex; align-items: center; gap: 0.75rem; margin-top: 0.25rem; }
  .step .num { width: 2rem; height: 2rem; border-radius: 50%; background: #2F7D6D; color: #FFFFFF;
               display: flex; align-items: center; justify-content: center; font-weight: 700; flex: none; }
  .step .label { font-size: 1.35rem; font-weight: 700; color: #1F2D2A; }
</style>""")


def step(number: int, label: str) -> None:
    st.html(f'<div class="step"><span class="num">{number}</span><span class="label">{label}</span></div>')


# --- Top bar, outside the page column: logo, name, subtitle, language. Stays visible. -------

with st.container(key="topbar"):
    brand_col, lang_col = st.columns([5, 1.2], vertical_alignment="center")
    brand_col.html(f'<div class="brand"><img src="{LOGO}" alt=""><div><div class="name">{t("name")}</div>'
                   f'<div class="subtitle">{t("subtitle")}</div></div></div>')
    lang_col.segmented_control("Language", list(LANGUAGES), format_func=LANGUAGES.get, key="lang",
                               label_visibility="collapsed", width="stretch")

# --- Who this is for and what it offers: shown fully until a criterion is chosen ---------------

explained = not any(answers().values())  # First look: full explanation with photo. Then: folded away.
if explained:
    text_col, photo_col = st.columns([3, 2], gap="large", vertical_alignment="center")
    with text_col:
        st.markdown(t("lead"))
        st.markdown(f"{t('gain_title')}\n{t('gains')}")
        st.caption(t("trust_plain"))
    with photo_col:
        st.image(str(Path(__file__).resolve().parent / "assets" / "hero.jpg"), width="stretch")
        st.caption(t("photo_credit"))
else:
    st.markdown(t("lead"))
    with st.expander(t("gain_title").rstrip(":")):
        st.markdown(t("gains"))
    st.caption(t("trust_plain"))
st.divider()

# --- Step 1: search criteria, all optional, in one compact bar ---------------------------------

step(1, t("step1"))
with st.container(key="criteria"):
    st.caption(t("step1_note"))
    age_col, sex_col, city_col, travel_col = st.columns([1.1, 1, 1.2, 1.6])
    age_col.selectbox(t("age"), opts["age_bands"], index=None, placeholder=t("all_ages"), key="age_band")
    sex_col.segmented_control(t("sex"), ["female", "male"], format_func=t, key="sex")
    city_col.selectbox(t("city"), opts["cities"]["Germany"], format_func=city_name, index=None,
                       placeholder=t("all_cities"), key="city")
    travel_col.selectbox(t("travel"), [o["value"] for o in opts["travel"]], format_func=lambda v: t(f"travel_{v}"),
                         index=None, placeholder=t("choose_distance") if state.get("city") else t("city_first"),
                         key="travel", help=t("travel_help"), disabled=not state.get("city"))
current = answers()
complete = all(current.values())

if not state.loaded_code:
    with st.expander(t("open_saved")):
        typed = st.text_input(t("code_label"), placeholder="canal candle spoon pebble")
        if st.button(t("continue"), disabled=not typed.strip()):
            try:
                saved = call("POST", "/profiles/load", {"code": typed})
            except ApiProblem as problem:
                st.error(str(problem))
            else:
                state.pending_load, state.loaded_code, state.saved_answers = saved, typed, saved
                st.rerun()

# --- Step 2: the trials, always shown, narrowed by the criteria ----------------------------------

step(2, t("step2"))
if "flash" in state:
    st.success(t(state.pop("flash")))
try:
    with st.spinner(t("searching")):
        found = search(**current)
except ApiProblem as problem:
    st.error(str(problem))
    st.stop()

total, trials = found["total_found"], found["trials"]
if current["city"]:
    reach = travel_phrase(current["travel"] or "whole_country", current["city"])
    order = t("sorted")
else:
    reach, order = t("in_germany"), t("newest_first")
when = fetched_text(found.get("fetched_at"))
if total == 0:
    st.markdown(f"**{t('none_found', reach=reach)}**")
    st.write(t("none_found_tip"))
else:
    count_col, filter_col = st.columns([3, 2], vertical_alignment="bottom")
    with count_col:
        st.markdown(f"**{t('found_count', total=total)}** {reach}")
        st.caption(" · ".join(x for x in [order, when] if x))
    kind = filter_col.segmented_control(
        "Show", ["kind_all", "kind_treatment", "kind_observational"], format_func=t, default="kind_all",
        key="kind", label_visibility="collapsed", help=t("kind_help"), width="stretch")
    if kind == "kind_treatment":
        trials = [x for x in trials if x["study_type"] == "INTERVENTIONAL"]
    elif kind == "kind_observational":
        trials = [x for x in trials if x["study_type"] != "INTERVENTIONAL"]

    show_distance = current["city"] is not None
    rows = [{
        "nct_id": x["nct_id"],
        t("col_summary"): summary(x),
        t("col_type"): t("treatment_short") if x["study_type"] == "INTERVENTIONAL" else t("observational_short"),
        t("col_distance"): x["nearest_site"]["distance_km"],
        t("col_place"): " ".join(p for p in [x["nearest_site"].get("zip", ""), x["nearest_site"]["city"]] if p),
    } for x in trials]
    columns = [t("col_summary"), t("col_type")] + ([t("col_distance")] if show_distance else []) + [t("col_place")]
    picked = st.dataframe(
        rows,
        key=f"table-{state.get('table_version', 0)}-{state.lang}-{kind}-{'-'.join(str(v) for v in current.values())}",
        on_select="rerun",
        selection_mode=["multi-row", "single-cell"],  # A click on any cell opens the pop-up; checkboxes: later.
        hide_index=True,
        row_height=44,
        height=min(44 * len(rows) + 42, 660),
        column_order=columns,
        column_config={
            t("col_summary"): st.column_config.TextColumn(width="large"),
            t("col_distance"): st.column_config.NumberColumn(format="%d km", help=t("distance_help")),
        },
    )
    cells = picked.selection.cells
    if cells:  # [(row position, column name)]: open the pop-up for that row.
        state.table_version = state.get("table_version", 0) + 1  # Clears the click, so the same row opens again.
        st.dialog(t("details"), width="large")(trial_details)(trials[cells[0][0]])

    notes = [t("table_note")]
    if total > len(found["trials"]):
        notes.append(t("only_nearest", shown=len(found["trials"]), total=total))
    if found.get("not_breast_cancer_hidden"):
        notes.append(t("hidden", n=found["not_breast_cancer_hidden"]))
    if found.get("not_read_yet"):
        notes.append(t("not_read", n=found["not_read_yet"]))
    st.caption(" ".join(notes))

# --- Step 3: talk it over, and keep the search for later ---------------------------------------

step(3, t("step3"))
st.write(t("step3_text"))
if state.loaded_code:
    st.caption(t("saved_same") if current == state.saved_answers else t("saved_changed"))
    if st.button(t("delete")):
        try:
            call("POST", "/profiles/delete", {"code": state.loaded_code})
        except ApiProblem as problem:
            st.error(str(problem))
        else:
            state.loaded_code, state.saved_answers, state.flash = None, None, "deleted"
            st.rerun()
elif "new_code" in state:
    st.success(t("code_shown"))
    st.code(state.new_code, language=None)
    st.warning(t("code_once"))
    if st.button(t("code_done")):
        state.loaded_code = state.pop("new_code")
        st.rerun()
elif not complete:
    st.caption(t("save_needs_all"))
else:
    with st.expander(t("save_title")):
        st.write(t("save_text"))
        if st.button(t("save"), type="primary"):
            try:
                state.new_code = call("POST", "/profiles", {**current, "country": "Germany"})["code"]
                state.saved_answers = current
            except ApiProblem as problem:
                st.error(str(problem))
            else:
                st.rerun()
