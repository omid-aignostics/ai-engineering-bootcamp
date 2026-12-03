"""Labelling page: write or correct the golden answers for the trials in the fixed test set.

Run, from my-work/clinical-trials after `source .venv/bin/activate` (no API server needed):
    streamlit run label_page.py --server.port 8502      -> http://localhost:8502

No AI runs here. The page shows a trial's own text on the left and the questions on the right,
checks every quote word for word against the text, and saves to data/golden/reading_v1.json.
"Save as reviewed" marks every label of the trial as yours ("by": "human").
"""

import streamlit as st

import golden
from questions import ANSWERS, FULL_SET, QUESTIONS, quote_found, trial_text

SHORT = {"required": "Required", "ruled_out": "Ruled out", "allowed": "Allowed", "depends": "Depends",
         "doesnt_say": "Doesn't say"}
TEXT = {q: (question, guide) for q, question, guide in QUESTIONS}

st.set_page_config(page_title="Golden labels", page_icon=":material/fact_check:", layout="wide")
snapshot = golden.load_snapshot()
data = golden.load_golden()


def status(nct_id: str) -> str:
    entry = data["trials"].get(nct_id)
    if entry is None:
        return "not started"
    return "reviewed" if entry.get("reviewed") else "draft"


# --- Sidebar: progress and trial picker ----------------------------------------------------

with st.sidebar:
    st.header("Golden labels")
    reviewed = sum(status(n) == "reviewed" for n in snapshot)
    st.progress(reviewed / len(snapshot), text=f"{reviewed} of {len(snapshot)} trials reviewed")
    only_full = st.toggle("Only the 10 trials with all questions", value=False)
    ids = [n for n in snapshot if not only_full or n in FULL_SET]
    ids.sort(key=lambda n: (n not in FULL_SET, n))
    nct_id = st.selectbox(
        "Trial", ids,
        format_func=lambda n: f"{n} · {'all questions' if n in FULL_SET else 'q0 only'} · {status(n)}")
    with st.expander("How to label"):
        st.markdown(
            "Every answer is about **patients with** the condition in the question.\n\n"
            + "\n".join(f"- **{SHORT[k]}**: {v.split(': ', 1)[-1]}" for k, v in ANSWERS.items())
            + "\n\nRules:\n- Use only this trial's text. Don't look things up, don't ask an AI.\n"
              "- Paste the one sentence that decides the answer. Not needed for 'Doesn't say'.\n"
              "- 'Depends' always gets a note saying on what.\n"
              "- Unsure? Pick your best answer and write why in the note.")

# --- Main: trial text left, questions right ------------------------------------------------

study = snapshot[nct_id]
entry = data["trials"].get(nct_id, {"reviewed": False, "notes": "", "labels": {}})
text = trial_text(study)
elig = study.get("eligibilityModule", {})

if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))
st.subheader(study["identificationModule"].get("briefTitle", nct_id))
st.caption(f"{nct_id} · {study['designModule'].get('studyType', '')} · sex: {elig.get('sex', '?')} · "
           f"age: {elig.get('minimumAge', 'no minimum')} to {elig.get('maximumAge', 'no maximum')} · "
           f"[official page](https://clinicaltrials.gov/study/{nct_id})")
if status(nct_id) == "draft":
    st.warning("These answers are Claude's drafts. Check each one against the text, change what is wrong, "
               "then click 'Save as reviewed'.")

left, right = st.columns([3, 2], gap="large")
with left:
    with st.container(height=760):
        st.code(text, language=None, wrap_lines=True)

with right, st.form(f"form-{nct_id}"):
    for q in golden.questions_for(nct_id):
        question, guide = TEXT[q]
        saved = entry["labels"].get(q, {})
        st.markdown(f"**{q}. {question}**")
        st.radio(q, list(SHORT), format_func=SHORT.get, horizontal=True, label_visibility="collapsed",
                 index=list(SHORT).index(saved["answer"]) if saved.get("answer") in SHORT else None,
                 key=f"{nct_id}:{q}:answer", help=guide)
        st.text_area("Quote", value=saved.get("quote", ""), height=68, key=f"{nct_id}:{q}:quote",
                     placeholder="Paste the deciding sentence from the text on the left")
        st.text_input("Note", value=saved.get("note", ""), key=f"{nct_id}:{q}:note",
                      placeholder="Optional; required for 'Depends'")
        if saved.get("by") == "claude-draft":
            st.caption("Draft by Claude")
        st.divider()
    notes = st.text_area("Notes on this trial", value=entry.get("notes", ""), height=68)
    c1, c2 = st.columns(2)
    save_draft = c1.form_submit_button("Save, keep as draft")
    save_reviewed = c2.form_submit_button("Save as reviewed", type="primary")

if save_draft or save_reviewed:
    labels = {}
    for q in golden.questions_for(nct_id):
        old = entry["labels"].get(q, {})
        answer = st.session_state[f"{nct_id}:{q}:answer"]
        label = {"answer": answer, "quote": st.session_state[f"{nct_id}:{q}:quote"].strip(),
                 "note": st.session_state[f"{nct_id}:{q}:note"].strip(),
                 "by": "human" if save_reviewed else old.get("by", "human")}
        if "draft_answer" in old:  # Keep Claude's original answer, to count later how many you changed.
            label["draft_answer"] = old["draft_answer"]
        labels[q] = label
    data["trials"][nct_id] = {"reviewed": bool(save_reviewed), "notes": notes.strip(), "labels": labels}
    issues = [p for p in golden.problems({"trials": {nct_id: data["trials"][nct_id]}}, {nct_id: study})]
    if save_reviewed and issues:
        st.error("Not saved as reviewed. Fix these first:\n\n" + "\n".join(f"- {i}" for i in issues))
    else:
        golden.save_golden(data)
        st.session_state.flash = "Saved" + (" as reviewed." if save_reviewed else " as draft.") + (
            " Still to fix: " + "; ".join(issues) if issues else "")
        st.rerun()

# Live quote check under the form, so a wrong paste is visible before saving.
with right:
    for q in golden.questions_for(nct_id):
        quote = st.session_state.get(f"{nct_id}:{q}:quote", "")
        answer = st.session_state.get(f"{nct_id}:{q}:answer")
        if quote and not quote_found(quote, text):
            st.error(f"{q}: the quote is not in the text word for word.")
        elif answer and answer != "doesnt_say" and not quote:
            st.info(f"{q}: add a quote.")
