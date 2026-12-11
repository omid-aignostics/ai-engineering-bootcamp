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
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from facets import matches
from trials import age_band_fits, sex_fits
from texts import CITY_NAMES_DE, LANGUAGES, MONTHS_DE, TEXTS

# API_ACCESS_KEY must be the same value as on the server this page talks to.
load_dotenv(Path(__file__).resolve().parent / ".env")
API_URL = (os.environ.get("TRIALS_API_URL") or "http://127.0.0.1:8000").rstrip("/")
HEADERS = {"X-API-Key": os.environ.get("API_ACCESS_KEY", "")}
TIMEOUT = 90  # The free Render server can take about a minute to wake up.
QUESTIONS = ("age_band", "sex", "city", "travel")  # Also the widget keys in session_state.
SUMMARY_CHARS = 54  # Table column widths, in characters (about 7 pixels each at the table's font size).
FACET_CHARS = 24  # Wide enough for every fixed value ("HR+ oder Triple-negativ"), so those are never cut.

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
    """The pop-up for one table row: number, full summary, where, links, and the exact registry facts."""
    site = trial["nearest_site"]
    if trial.get("number"):
        st.subheader(t("study_n", n=trial["number"]))
    st.markdown(f"**{summary(trial)}**")
    st.write(t("treatment_study") if trial["study_type"] == "INTERVENTIONAL" else t("observational_study"))
    place = where(site)
    if site["distance_km"] is not None:
        place += " · " + (t("in_city") if site["distance_km"] < 5 else t("km_away", km=f"{site['distance_km']:.0f}"))
    st.caption(place)
    page_col, map_col = st.columns(2)
    page_col.link_button(t("official_page"), trial["url"], type="primary", width="stretch")
    if site.get("maps_url"):  # Older servers do not send it yet.
        map_col.link_button(t("map") if named(site) else t("map_area"), site["maps_url"], width="stretch",
                            help=t("map_help") if named(site) else t("map_area_help"))
    st.caption(t("official_title", title=trial["title"]))
    st.caption(t("registry_nr", nct=trial["nct_id"]) + " · " + t("details_line", nct=trial["nct_id"],
               date=month_year(trial["last_updated"])).split(" · ", 1)[1] + (t("by_ai") if trial.get("summary") else ""))
    st.caption(t("ask_team"))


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


def clip(text: str, max_chars: int) -> str:
    """Shorten to fit a table column, at a word boundary, ending in an ellipsis. Full text is in the pop-up."""
    if len(text) <= max_chars:
        return text
    cut = text[: max_chars - 1].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return cut + "…"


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

# Calm, professional look. Order: trust first, then results at once, then the next step.
st.html("""<style>
  [data-testid="stMainBlockContainer"] { max-width: 1200px; padding-top: 5.5rem; }
  [data-testid="stDecoration"], [data-testid="stHeader"] { display: none; }
  .st-key-topbar { position: fixed; top: 0; left: 0; right: 0; z-index: 1000; background: #FFFFFF;
                   border-bottom: 1px solid #E3E9E7; padding: 0.75rem 2rem; box-shadow: 0 1px 6px rgba(31,45,42,0.05); }
  .st-key-filters { background: #EEF6F2; border-radius: 1rem; padding: 0.25rem 0.5rem; }
  .st-key-filters [data-testid="stExpander"] details { border: none; background: transparent; }
  .st-key-filters [data-testid="stExpander"] summary p { font-weight: 700; }
  .st-key-filters [data-baseweb="select"] > div { background: #FFFFFF; }
  .st-key-filters [data-testid="stButtonGroup"] button { min-height: 2.5rem; }  /* Same height as the dropdowns. */
  .st-key-nextstep { background: #FBF3EE; border-radius: 1rem; padding: 1.25rem 1.5rem; }
  [data-testid="stImage"] img { border-radius: 0.75rem; }
  .brand { display: flex; align-items: center; gap: 0.85rem; }
  .brand img { width: 2.75rem; height: 2.75rem; flex: none; }
  .brand .name { font-size: 1.4rem; font-weight: 700; color: #1F2D2A; line-height: 1.15; letter-spacing: -0.01em; }
  .brand .subtitle { font-size: 0.98rem; color: #2F7D6D; font-weight: 600; margin-top: 0.1rem; }
</style>""")

# --- Top bar, outside the page column: logo, name, subtitle, language. Stays visible. -------

with st.container(key="topbar"):
    brand_col, lang_col = st.columns([5, 1.2], vertical_alignment="center")
    brand_col.html(f'<div class="brand"><img src="{LOGO}" alt=""><div><div class="name">{t("name")}</div>'
                   f'<div class="subtitle">{t("subtitle")}</div></div></div>')
    lang_col.segmented_control("Language", list(LANGUAGES), format_func=LANGUAGES.get, key="lang",
                               label_visibility="collapsed", width="stretch")

# --- Trust first: who it is for, where the data comes from, what is never asked --------------

trust_col, explain_col, saved_col = st.columns([4, 1.4, 1.3], vertical_alignment="center")
trust_col.caption(f"{t('who')} {t('trust_plain')}")
if explain_col.button(t("what_is"), type="tertiary", icon=":material/help:"):
    st.dialog(t("what_is"), width="large")(what_is_a_trial)()

# --- Filters right above the results: all optional, each one narrows the list -----------------

# The server is asked only about the place (city and distance). Age, sex and the medical points are
# filtered here on the page, so every option can show how many trials it leaves, and so the medical
# answers never leave the page (never sent to the server or to Claude, never saved).
LOCAL_FILTERS = ("age_band", "sex", "f_type", "f_stage", "f_prior")
try:
    with st.spinner(t("searching")):
        found = search(None, None, state.get("city"), state.get("travel") if state.get("city") else None)
except ApiProblem as problem:
    st.error(str(problem))
    st.stop()
base_trials = found["trials"]


def passes(trial: dict, chosen: dict) -> bool:
    limits = {"minimumAge": trial.get("minimum_age"), "maximumAge": trial.get("maximum_age"), "sex": trial.get("sex", "ALL")}
    if chosen.get("age_band") and not age_band_fits(chosen["age_band"], limits):
        return False
    if chosen.get("sex") and not sex_fits(chosen["sex"], limits):
        return False
    return matches(trial.get("facets"), chosen.get("f_type"), chosen.get("f_stage"), chosen.get("f_prior"))


chosen_now = {k: state.get(k) for k in LOCAL_FILTERS}


def label_of(key: str, value: str) -> str:
    return {"age_band": lambda v: v, "sex": t, "f_type": lambda v: t(f"t_{v}"),
            "f_stage": lambda v: t(f"opt_{v}"), "f_prior": lambda v: t(f"opt_{v}")}[key](value)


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
    type_col, stage_col, prior_col, _, _ = st.columns([1.1, 1.1, 1, 1.2, 1.4], vertical_alignment="bottom")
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
] if shown]
if active:
    with st.container(horizontal=True, gap="small"):
        for key, text in active:
            st.button(text, key=f"chip-{key}", icon=":material/close:", on_click=clear, args=(key,))
        st.button(t("reset_all"), key="chip-all", type="tertiary",
                  on_click=clear, args=("age_band", "sex", "city", "travel", "f_type", "f_stage", "f_prior"))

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
    st.markdown(f"#### {t('found_count', total=total)} {reach}")
    st.caption(" · ".join(x for x in [order, when] if x))

    show_distance = current["city"] is not None
    table = pd.DataFrame([{
        t("col_number"): x.get("number"),
        t("col_summary"): clip(line(x), SUMMARY_CHARS),
        t("col_type"): t("treatment_short") if x["study_type"] == "INTERVENTIONAL" else t("observational_short"),
        **dict(zip([t("col_ctype"), t("col_stage"), t("col_prior")], (clip(v, FACET_CHARS) for v in facet_texts(x)))),
        t("col_distance"): x["nearest_site"]["distance_km"],
    } for x in trials])
    colours = {t("treatment_short"): "background-color: #E3F2EC; color: #1E6B57; font-weight: 600",
               t("observational_short"): "background-color: #E6EEF8; color: #2B5A8C; font-weight: 600"}
    open_values = {t("type_all"), t("stage_any"), t("prior_any")}  # No restriction: shown quieter.
    medical_cols = [t("col_ctype"), t("col_stage"), t("col_prior")]
    styled = (table.style.map(lambda v: colours.get(v, ""), subset=[t("col_type")])
              .map(lambda v: "color: #7A8A86" if v in open_values else "font-weight: 600", subset=medical_cols))
    columns = ([t("col_number")] if table[t("col_number")].notna().any() else []) \
        + [t("col_summary"), t("col_type"), *medical_cols] + ([t("col_distance")] if show_distance else [])
    picked = st.dataframe(
        styled,
        key=f"table-{state.get('table_version', 0)}-{state.lang}-{'-'.join(str(v) for v in (*current.values(), *medical))}",
        on_select="rerun",
        selection_mode=["multi-row", "single-cell"],  # A click on any cell opens the pop-up; checkboxes: later.
        hide_index=True,
        row_height=42,
        height=min(42 * len(table) + 42, 640),
        column_order=columns,
        column_config={  # Fixed widths in pixels; texts are clipped to fit them (clip()).
            t("col_number"): st.column_config.NumberColumn(format="%d", width=55),
            t("col_summary"): st.column_config.TextColumn(width=SUMMARY_CHARS * 7),
            t("col_type"): st.column_config.TextColumn(width=165),
            t("col_ctype"): st.column_config.TextColumn(help=t("type_help"), width=FACET_CHARS * 7),
            t("col_stage"): st.column_config.TextColumn(help=t("stage_help"), width=FACET_CHARS * 7),
            t("col_prior"): st.column_config.TextColumn(help=t("prior_help"), width=FACET_CHARS * 7),
            t("col_distance"): st.column_config.NumberColumn(format="%d km", help=t("distance_help"), width=95),
        },
    )
    cells = picked.selection.cells
    if cells:  # [(row position, column name)]: open the pop-up for that row.
        state.table_version = state.get("table_version", 0) + 1  # Clears the click, so the same row opens again.
        st.dialog(t("details"), width="large")(trial_details)(trials[cells[0][0]])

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
