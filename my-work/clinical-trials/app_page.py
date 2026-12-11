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
from html import escape
import os
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import streamlit as st
from dotenv import load_dotenv

from facets import matches
from trials import age_band_fits, age_in_years, sex_fits
from texts import CITY_NAMES_DE, LANGUAGES, MONTHS_DE, TEXTS
from trial_table import trial_table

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


@st.cache_data(ttl=86400, show_spinner=False)
def site_map_png(facility: str, zip_code: str, city: str, country: str) -> tuple[bytes, bool] | None:
    """The hospital's small map, drawn by our server from OpenStreetMap (the browser never contacts a map provider)."""
    try:
        response = httpx.get(f"{API_URL}/site-map", headers=HEADERS, timeout=TIMEOUT,
                             params={"facility": facility, "zip": zip_code, "city": city, "country": country})
    except httpx.HTTPError:
        return None
    if response.status_code != 200:
        return None
    return response.content, response.headers.get("X-Map-Precise") == "1"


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
    """'2014-06' or '2014-06-15' -> 'Juni 2014' / 'June 2014'. The registry sometimes gives no day."""
    try:
        day = date.fromisoformat(iso_date if len(iso_date or "") > 7 else f"{iso_date}-01")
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


def fact_rows(trial: dict) -> list[tuple[str, str, str]]:
    """(label, value, style) for the fact sheet: one fact per line, restrictions bold, no restriction grey."""
    lo, hi = age_in_years(trial.get("minimum_age")), age_in_years(trial.get("maximum_age"))
    if hi and hi >= 99:  # Some registries enter 99 or 100 for "no upper limit".
        hi = None
    age = (t("who_age_range", lo=f"{lo:.0f}", hi=f"{hi:.0f}") if lo and hi
           else t("who_age_from", lo=f"{lo:.0f}") if lo else t("who_age_any"))
    sex = trial.get("sex", "ALL")
    new = trial["study_type"] == "INTERVENTIONAL"
    rows = [(t("f_treatment"), t("treatment_short") if new else t("observational_short"), "badge new" if new else "badge same"),
            (t("f_age"), age, ""),
            (t("f_sex"), t(f"who_sex_{sex}"), "restricted" if sex != "ALL" else "")]
    open_values = {t("type_all"), t("stage_any"), t("prior_any")}
    for label, value in zip([t("col_ctype"), t("col_stage"), t("col_prior")], facet_texts(trial)):
        if value:
            rows.append((label, value, "open" if value in open_values else "restricted"))
    if trial.get("start_date") or trial.get("end_date"):
        rows.append((t("f_time"), t("time_value", start=month_year(trial.get("start_date") or ""),
                                    end=month_year(trial.get("end_date") or "")), ""))
    return rows


def fact_sheet_html(rows: list[tuple[str, str, str]]) -> str:
    """The fact sheet as HTML. Every text is escaped: it comes from the registry or from an AI."""
    cells = []
    for label, value, style in rows:
        shown = f'<span class="{style}">{escape(value)}</span>' if style.startswith("badge") else escape(value)
        cells.append(f'<span class="k">{escape(label)}</span>'
                     f'<span class="v {"" if style.startswith("badge") else style}">{shown}</span>')
    return '<div class="facts">' + "".join(cells) + "</div>"


def trial_details(trial: dict) -> None:
    """The pop-up for one row (its title is the trial number): what it does and offers, the facts at a
    glance, and beside them the map and address."""
    site = trial["nearest_site"]
    text_col, place_col = st.columns([3, 2], gap="medium")
    with text_col:
        st.html(f'<div class="label">{escape(t("m_what"))}</div>')
        st.markdown(summary(trial))
        lists = trial.get("gains") if isinstance(trial.get("gains"), dict) else {}
        for part in ("benefits", "involves"):  # Possible benefits first, then what comes with taking part.
            points = [g.get(state.lang) or g.get("en") for g in lists.get(part, [])]
            if points:
                st.html(f'<div class="label">{escape(t(f"m_{part}"))}</div>')
                st.markdown("\n".join(f"- {g}" for g in points))
        st.html(fact_sheet_html(fact_rows(trial)))
    with place_col:
        shown = site_map_png(site["facility"], site.get("zip", ""), site["city"], site["country"])
        if shown:  # Click the map to open Google Maps; the image itself comes from our server.
            png, precise = shown
            image = "data:image/png;base64," + base64.b64encode(png).decode()
            label = t("map_help") if precise else t("map_area_help")
            st.html(f'<a href="{escape(site.get("maps_url", ""))}" target="_blank" rel="noopener" title="{escape(label)}">'
                    f'<img src="{image}" alt="{escape(t("m_where"))}" style="width:100%;max-width:300px;display:block;'
                    f'margin:0 auto;border-radius:0.6rem;border:1px solid #DDE3E1"></a>')
        place = where(site)
        if site["distance_km"] is not None:
            place += " · " + (t("in_city") if site["distance_km"] < 5 else t("km_away", km=f"{site['distance_km']:.0f}"))
        st.caption(place)
        st.link_button(t("official_page"), trial["url"], type="primary", width="stretch")


def open_trial(trial: dict) -> None:
    """Open the pop-up; its title is the trial's number ("Studie 152"), not a generic word."""
    title = t("study_n", n=trial["number"]) if trial.get("number") else t("details")
    st.dialog(title, width="large")(trial_details)(trial)


def what_is_a_trial() -> None:
    """The explainer pop-up: one click away, so it never pushes the results down."""
    st.markdown(f"**{t('who')}**")
    st.write(t("what_is_text"))
    st.markdown(t("what_is_points"))
    st.markdown(f"**{t('gain_title')}**\n{t('gains')}")


def facet_texts(trial: dict) -> tuple[str, str, str]:
    """The three medical columns in words; empty when the trial has no reading yet."""
    f = trial.get("facets")
    if not f:
        return "", "", ""
    if f["type"] == "all":
        cancer_type = t("type_all")
    else:
        names = [t(f"t_{x}") for x in f["type"]]
        cancer_type = t("type_only", types=names[0]) if len(names) == 1 else t("type_or").join(names)
    return cancer_type, t(f"stage_{f['stage']}"), t(f"prior_{f['prior']}")


def line(trial: dict) -> str:
    """The one-line table description in the page language; else the full summary; else the title."""
    return trial.get(f"line_{state.lang}") or summary(trial)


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

# Look: precise, calm and modern. Thin soft lines and white cards instead of coloured boxes, medium
# corners, the device's own system font (set in .streamlit/config.toml).
# Order: trust first, then results at once, then the next step.
INK, TEAL, MUTED, LINE, HAIR = "#15211E", "#1D5C50", "#5C6B67", "#DDE3E1", "#EDF1EF"
CARD = f"background: #FFFFFF; border: 1px solid {LINE}; border-radius: 0.75rem; box-shadow: 0 1px 2px rgba(21,33,30,0.04);"
st.html(f"""<style>
  [data-testid="stMainBlockContainer"] {{ max-width: 1200px; padding-top: 5.75rem; }}
  [data-testid="stDecoration"], [data-testid="stHeader"] {{ display: none; }}
  h1, h2, h3, h4 {{ letter-spacing: -0.015em; }}
  .st-key-topbar {{ position: fixed; top: 0; left: 0; right: 0; z-index: 1000; background: rgba(255,255,255,0.92);
                   backdrop-filter: blur(8px); border-bottom: 1px solid {HAIR}; padding: 0.7rem 2rem; }}
  .brand {{ display: flex; align-items: center; gap: 0.8rem; }}
  .brand img {{ width: 2.3rem; height: 2.3rem; flex: none; }}
  .brand .name {{ font-size: 1.2rem; font-weight: 650; color: {INK}; line-height: 1.2; letter-spacing: -0.015em; }}
  .brand .subtitle {{ font-size: 0.86rem; color: {MUTED}; margin-top: 0.1rem; }}

  /* Section labels: small, quiet, in the accent colour. */
  .label {{ font-size: 0.82rem; font-weight: 600; color: {TEAL}; margin: 0.4rem 0 -0.4rem; }}

  .st-key-filters {{ {CARD} padding: 0.1rem 0.6rem 0.3rem; }}
  .st-key-filters [data-testid="stExpander"] details {{ border: none; background: transparent; }}
  .st-key-filters [data-testid="stExpander"] summary {{ background: transparent; }}
  .st-key-filters [data-testid="stExpander"] summary p {{ font-weight: 600; }}
  .st-key-filters [data-testid="stCaptionContainer"] p {{ font-size: 0.82rem; font-weight: 600; color: {MUTED}; }}
  .st-key-filters [data-testid="stWidgetLabel"] p {{ font-size: 0.86rem; color: {MUTED}; }}
  .st-key-filters [data-testid="stButtonGroup"] button {{ min-height: 2.5rem; padding: 0 0.5rem; }}
  .st-key-filters [data-testid="stButtonGroup"] button p {{ font-size: 0.9rem; }}  /* Same height as the dropdowns. */
  [class*="st-key-chip-"] button {{ min-height: 1.9rem; padding: 0.1rem 0.65rem; border-color: {LINE};
                                    border-radius: 999px; }}
  [class*="st-key-chip-"] button p {{ font-size: 0.85rem; }}

  .st-key-nextstep {{ background: #F4F8F6; border-radius: 0.75rem; padding: 1.25rem 1.5rem; }}
  [data-testid="stImage"] img {{ border-radius: 0.6rem; }}

  [data-testid="stDialog"] [data-testid="stVerticalBlock"] {{ gap: 0.5rem; }}
  [data-testid="stDialog"] h3 {{ padding-top: 0; }}
  .facts {{ display: grid; grid-template-columns: max-content 1fr; margin: 0.5rem 0; font-size: 0.93rem;
           border-top: 1px solid {HAIR}; }}
  .facts > span {{ padding: 0.45rem 0; border-bottom: 1px solid {HAIR}; }}
  .facts .k {{ color: {MUTED}; padding-right: 1.5rem; }}
  .facts .v {{ color: {INK}; }}
  .facts .v.restricted {{ font-weight: 500; }}
  .facts .v.open {{ color: #63726E; }}
  .badge {{ display: inline-block; padding: 0.1rem 0.5rem; border-radius: 0.35rem; font-weight: 550; font-size: 0.8rem; }}
  .badge.new {{ background: #E8F2EE; color: {TEAL}; }}
  .badge.same {{ background: #EBF0F6; color: #34506E; }}

  /* Small, quick movements that confirm what just happened; off when the device asks for less motion. */
  @keyframes rise {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
  @keyframes pop {{ from {{ opacity: 0; transform: scale(0.94); }} to {{ opacity: 1; transform: none; }} }}
  [class*="st-key-chip-"] {{ animation: pop 200ms cubic-bezier(0.2, 0.7, 0.2, 1) both; }}
  [data-testid="stDialog"] [role="dialog"] {{ animation: rise 240ms cubic-bezier(0.2, 0.7, 0.2, 1) both; }}
  .st-key-results-head {{ animation: rise 260ms cubic-bezier(0.2, 0.7, 0.2, 1) both; }}
  button, [data-baseweb="select"] > div, [data-baseweb="input"] {{
      transition: border-color 140ms ease, background-color 140ms ease, box-shadow 140ms ease, color 140ms ease; }}
  [data-baseweb="select"] > div:hover, [data-baseweb="input"]:hover {{ border-color: #9DB8B0; }}
  .brand img {{ transition: transform 300ms cubic-bezier(0.2, 0.7, 0.2, 1); }}
  .brand:hover img {{ transform: rotate(-8deg); }}
  @media (prefers-reduced-motion: reduce) {{
    *, *::before, *::after {{ animation: none !important; transition: none !important; }}
  }}
</style>""")

# --- Top bar, outside the page column: logo, name, subtitle, language. Stays visible. -------

with st.container(key="topbar"):
    brand_col, lang_col = st.columns([5, 1.2], vertical_alignment="center")
    brand_col.html(f'<div class="brand"><img src="{LOGO}" alt=""><div><div class="name">{t("name")}</div>'
                   f'<div class="subtitle">{t("subtitle")}</div></div></div>')
    lang_col.segmented_control("Language", list(LANGUAGES), format_func=LANGUAGES.get, key="lang",
                               label_visibility="collapsed", width="stretch")

# --- Trust first: who it is for, where the data comes from, what is never asked --------------

def remember_jump() -> None:
    """Callback when Enter is pressed in the number field: keep the request, empty the field."""
    state.jump_request, state["jump_input"] = state.get("jump_input", "").strip(), ""


trust_col, explain_col, saved_col = st.columns([4, 1.4, 1.3], vertical_alignment="center")
trust_col.caption(f"{t('who')} {t('trust_plain')}")
if explain_col.button(t("what_is"), type="tertiary", icon=":material/help:"):
    st.dialog(t("what_is"), width="large")(what_is_a_trial)()

# --- Filters right above the results: all optional, each one narrows the list -----------------

# The server is asked only about the place (city and distance). Age, sex and the medical points are
# filtered here on the page, so every option can show how many trials it leaves, and so the medical
# answers never leave the page (never sent to the server or to Claude, never saved).
LOCAL_FILTERS = ("age_band", "sex", "f_type", "f_stage", "f_prior", "f_goal")
try:
    with st.spinner(t("searching")):
        found = search(None, None, state.get("city"), state.get("travel") if state.get("city") else None)
except ApiProblem as problem:
    st.error(str(problem))
    st.stop()
base_trials = found["trials"]


def goal(trial: dict) -> str:
    """What the trial is for, from the registry: 'early' (phase 1: dose, tolerability), 'effect' (whether
    it helps: phase 2-4, or a new treatment without a drug phase such as laser or lifestyle), 'none' (observational)."""
    if trial["study_type"] != "INTERVENTIONAL":
        return "none"
    return "early" if set(trial.get("phases") or []) & {"EARLY_PHASE1", "PHASE1"} else "effect"


def passes(trial: dict, chosen: dict) -> bool:
    limits = {"minimumAge": trial.get("minimum_age"), "maximumAge": trial.get("maximum_age"), "sex": trial.get("sex", "ALL")}
    if chosen.get("age_band") and not age_band_fits(chosen["age_band"], limits):
        return False
    if chosen.get("sex") and not sex_fits(chosen["sex"], limits):
        return False
    if chosen.get("f_goal") and goal(trial) != chosen["f_goal"]:
        return False
    return matches(trial.get("facets"), chosen.get("f_type"), chosen.get("f_stage"), chosen.get("f_prior"))


chosen_now = {k: state.get(k) for k in LOCAL_FILTERS}


def label_of(key: str, value: str) -> str:
    return {"age_band": lambda v: v, "sex": t, "f_type": lambda v: t(f"t_{v}"),
            "f_stage": lambda v: t(f"opt_{v}"), "f_prior": lambda v: t(f"opt_{v}"),
            "f_goal": lambda v: t(f"goal_{v}")}[key](value)


def counted(key: str):
    return lambda value: f"{label_of(key, value)} ({sum(passes(x, {**chosen_now, key: value}) for x in base_trials)})"


def clear(*keys: str) -> None:
    """Callback for the filter labels: runs before the page is drawn again, so widget values may change."""
    for key in keys:
        state[key] = None
    if "city" in keys:
        state["travel"] = None


# A folding section, open at first. Its label stays the same, so it keeps its open/closed state;
# the active filters are shown as labels below it, visible even when it is closed.
with st.container(key="filters"), st.expander(t("narrow"), expanded=True, icon=":material/tune:"):
    # Bottom-aligned, so fields of different heights (buttons vs. dropdowns) sit on one line.
    cancer_col, age_col, sex_col, city_col, travel_col = st.columns([1.1, 1.1, 1, 1.2, 1.4],
                                                                     vertical_alignment="bottom")
    cancer_col.selectbox(t("cancer_type"), ["breast"], format_func=lambda v: t(f"cancer_{v}"), key="cancer",
                         help=t("cancer_help"))
    age_col.selectbox(t("age"), opts["age_bands"], format_func=counted("age_band"), index=None,
                      placeholder=t("all_ages"), key="age_band")
    sex_col.segmented_control(t("sex"), ["female", "male"], format_func=counted("sex"), key="sex", width="stretch")
    city_col.selectbox(t("city"), opts["cities"]["Germany"], format_func=city_name, index=None,
                       placeholder=t("all_cities"), key="city")
    travel_col.selectbox(t("travel"), [o["value"] for o in opts["travel"]], format_func=lambda v: t(f"travel_{v}"),
                         index=None, placeholder=t("choose_distance") if state.get("city") else t("city_first"),
                         key="travel", help=t("travel_help"), disabled=not state.get("city"))
    st.caption(t("medical_label"))
    type_col, stage_col, prior_col, goal_col, jump_col = st.columns([1.1, 1.1, 1, 1.2, 1.4], vertical_alignment="bottom")
    goal_col.selectbox(t("f_goal"), ["effect", "early", "none"], format_func=counted("f_goal"), index=None,
                       placeholder=t("f_any"), key="f_goal", help=t("goal_help"))
    jump_col.text_input(t("jump_label"), key="jump_input", placeholder=t("jump"), on_change=remember_jump,
                        icon=":material/search:", help=t("jump_help"))
    type_col.selectbox(t("col_ctype"), ["hr", "her2", "tnbc"], format_func=counted("f_type"), index=None,
                       placeholder=t("f_any"), key="f_type", help=t("type_help"))
    stage_col.selectbox(t("col_stage"), ["early", "advanced"], format_func=counted("f_stage"), index=None,
                        placeholder=t("f_any"), key="f_stage", help=t("stage_help"))
    prior_col.selectbox(t("col_prior"), ["untreated", "treated"], format_func=counted("f_prior"), index=None,
                        placeholder=t("f_any"), key="f_prior", help=t("prior_help"))
current = answers()
complete = all(current.values())
medical = (state.get("f_type"), state.get("f_stage"), state.get("f_prior"))

# Active filters as small labels: one click removes one; the last one resets everything.
active = [(key, f"{name}: {shown}") for key, name, shown in [
    ("age_band", t("age"), state.get("age_band")),
    ("sex", t("sex"), state.get("sex") and t(state["sex"])),
    ("city", t("chip_city"), state.get("city") and city_name(state["city"])),
    ("travel", t("travel"), state.get("travel") and t(f"travel_{state['travel']}")),
    ("f_type", t("col_ctype"), state.get("f_type") and t(f"t_{state['f_type']}")),
    ("f_stage", t("col_stage"), state.get("f_stage") and t(f"opt_{state['f_stage']}")),
    ("f_prior", t("col_prior"), state.get("f_prior") and t(f"opt_{state['f_prior']}")),
    ("f_goal", t("f_goal"), state.get("f_goal") and t(f"goal_{state['f_goal']}")),
] if shown]
if active:
    with st.container(horizontal=True, gap="small"):
        for key, text in active:
            st.button(text, key=f"chip-{key}", icon=":material/close:", on_click=clear, args=(key,))
        st.button(t("reset_all"), key="chip-all", type="tertiary",
                  on_click=clear, args=("age_band", "sex", "city", "travel", "f_type", "f_stage", "f_prior", "f_goal"))

# Saved search: open one with a code, save these criteria, or delete. Next to the criteria it stores.
with saved_col.popover(t("have_code"), icon=":material/bookmark:", width="stretch"):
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
    else:
        typed = st.text_input(t("code_label"), placeholder="canal candle spoon pebble")
        if st.button(t("continue"), disabled=not typed.strip()):
            try:
                saved = call("POST", "/profiles/load", {"code": typed})
            except ApiProblem as problem:
                st.error(str(problem))
            else:
                state.pending_load, state.loaded_code, state.saved_answers = saved, typed, saved
                st.rerun()
        st.divider()
        st.markdown(f"**{t('save_title')}**")
        if not complete:
            st.caption(t("save_needs_all"))
        elif "new_code" not in state:
            st.caption(t("save_text"))
            if st.button(t("save"), type="primary"):
                try:
                    state.new_code = call("POST", "/profiles", {**current, "country": "Germany"})["code"]
                    state.saved_answers = current
                except ApiProblem as problem:
                    st.error(str(problem))
                else:
                    st.rerun()

# A new code is shown once, clearly, under the filters: not hidden in the closed button.
if "new_code" in state:
    st.success(t("code_shown"))
    st.code(state.new_code, language=None)
    st.warning(t("code_once"))
    if st.button(t("code_done")):
        state.loaded_code = state.pop("new_code")
        st.rerun()
if "flash" in state:
    st.success(t(state.pop("flash")))

# --- Results, at once: all open trials, narrowed by whatever was chosen --------------------------

# Jump to a trial by its number (or registry number), even when the current filters hide it.
if state.get("jump_request"):
    wanted = state.pop("jump_request").upper().removeprefix("STUDIE").removeprefix("TRIAL").strip(" .:#")
    try:
        everything = search(None, None, None, None)["trials"]  # All open trials, cached.
    except ApiProblem as problem:
        everything = []
        st.error(str(problem))
    hit = next((x for x in everything if str(x.get("number")) == wanted or x["nct_id"] == wanted), None)
    if hit:
        open_trial(hit)
    elif wanted:
        st.warning(t("jump_not_found", n=wanted))

total, trials = found["total_found"], base_trials
if any(chosen_now.values()):
    trials = [x for x in base_trials if passes(x, chosen_now)]
    total = len(trials)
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
    with st.container(key="results-head"):
        st.markdown(f"#### {t('found_count', total=total)} {reach}")
        st.caption(" · ".join(x for x in [order, when] if x))

    show_distance = current["city"] is not None
    open_values = {t("type_all"), t("stage_any"), t("prior_any")}  # No restriction: shown quieter.

    def medical_cell(text: str) -> dict:
        return {"text": text, "style": "open" if text in open_values else ("restricted" if text else "")}

    rows = []
    for x in trials:
        ctype, stage, prior = facet_texts(x)
        new_treatment = x["study_type"] == "INTERVENTIONAL"
        rows.append({
            "id": x["nct_id"],
            "number": x.get("number"),
            "summary": line(x),
            "treatment": {"text": t("treatment_short") if new_treatment else t("observational_short"),
                          "style": "new" if new_treatment else "same"},
            "ctype": medical_cell(ctype), "stage": medical_cell(stage), "prior": medical_cell(prior),
            "distance": x["nearest_site"]["distance_km"],
        })
    columns = ([{"key": "number", "label": t("col_number"), "width": "4.2rem", "kind": "num"}]
               if any(r["number"] for r in rows) else []) + [
        {"key": "summary", "label": t("col_summary")},
        {"key": "treatment", "label": t("col_type"), "width": "12.5rem", "kind": "badge"},
        {"key": "ctype", "label": t("col_ctype"), "width": "11.5rem", "help": t("type_help")},
        {"key": "stage", "label": t("col_stage"), "width": "10.5rem", "help": t("stage_help")},
        {"key": "prior", "label": t("col_prior"), "width": "11rem", "help": t("prior_help")},
    ] + ([{"key": "distance", "label": t("col_distance"), "width": "6.5rem", "kind": "num", "suffix": " km",
           "help": t("distance_help")}] if show_distance else [])
    opened = trial_table(columns, rows, key="trial-table")
    if opened:  # A row was clicked or chosen with Enter: open its pop-up once.
        open_trial(next(x for x in trials if x["nct_id"] == opened))

    notes = [t("table_note"), t("facets_note")]
    if total > len(found["trials"]):
        notes.append(t("only_nearest", shown=len(found["trials"]), total=total))
    if found.get("not_breast_cancer_hidden"):
        notes.append(t("hidden", n=found["not_breast_cancer_hidden"]))
    if found.get("not_read_yet"):
        notes.append(t("not_read", n=found["not_read_yet"]))
    st.caption(" ".join(notes))

# --- Next step: talk it over with the care team --------------------------------------------------

st.space("small")
with st.container(key="nextstep"):
    text_col, photo_col = st.columns([3, 2], gap="large", vertical_alignment="center")
    with text_col:
        st.markdown(f"#### {t('next_step')}")
        st.write(t("step3_text"))
    with photo_col:
        st.image(str(Path(__file__).resolve().parent / "assets" / "hero.jpg"), width="stretch")
        st.caption(t("photo_credit"))
