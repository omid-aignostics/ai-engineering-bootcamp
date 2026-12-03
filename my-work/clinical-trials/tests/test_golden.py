"""Checks for the golden set: the quote check, and that data/golden/reading_v1.json is consistent."""

import pytest

import golden
from questions import FULL_SET, QUESTION_IDS, quote_found

SNAPSHOT = golden.load_snapshot()


# --- the quote check (also used for Claude's quotes later) -------------------------------


def test_quote_ignores_markdown_escapes_spaces_and_case() -> None:
    text = "* Fasting cholesterol level \\>400 mg/dL at\n   screening.\n* Severe \\[CHF\\] excluded"
    assert quote_found("fasting cholesterol level >400 mg/dL at screening.", text)
    assert quote_found("Severe [CHF] excluded", text)


def test_quote_must_really_be_in_the_text() -> None:
    text = "Eastern Cooperative Oncology Group (ECOG) performance score of 0 or 1"
    assert not quote_found("ECOG performance score of 0, 1 or 2", text)
    assert not quote_found("", text)
    assert not quote_found("of", text)  # Too short to prove anything.


# --- the golden file ----------------------------------------------------------------------


def test_full_set_is_in_the_snapshot() -> None:
    assert len(FULL_SET) == len(set(FULL_SET)) == 10
    assert set(FULL_SET) <= set(SNAPSHOT)


def test_golden_file_is_complete_and_consistent() -> None:
    """Every trial labelled, every answer valid, every quote found word for word."""
    assert golden.problems(golden.load_golden(), SNAPSHOT) == []


def test_every_label_says_who_wrote_it() -> None:
    for nct_id, entry in golden.load_golden()["trials"].items():
        for q, label in entry["labels"].items():
            assert label["by"] in {"human", "claude-draft"}, (nct_id, q)
            if entry["reviewed"]:
                assert label["by"] == "human", f"{nct_id} {q}: a reviewed trial has only human labels"


def test_the_filter_cases_are_labelled_as_planned() -> None:
    """The four question-0 cases from IMPLEMENTATION.md section 8."""
    labels = golden.load_golden()["trials"]
    assert labels["NCT06952803"]["labels"]["q0"]["answer"] == "ruled_out"  # prostate cancer
    for kept in ["NCT04585750", "NCT07806266", "NCT07311083"]:  # many cancers, typo, "Microbiome"
        assert labels[kept]["labels"]["q0"]["answer"] in {"required", "allowed"}


@pytest.mark.parametrize("answer, quote, note, expected", [
    ("depends", "Men With High-risk Prostate Cancer", "", "needs a note"),
    ("ruled_out", "a sentence that is not there", "", "quote not found"),
    ("maybe", "Men With High-risk Prostate Cancer", "", "unknown answer"),
])
def test_problems_are_found(answer: str, quote: str, note: str, expected: str) -> None:
    bad = {"trials": {"NCT06952803": {"reviewed": False, "notes": "", "labels": {
        "q0": {"answer": answer, "quote": quote, "note": note, "by": "human"}}}}}
    found = golden.problems(bad, {"NCT06952803": SNAPSHOT["NCT06952803"]})
    assert any(expected in p for p in found), found


def test_full_set_trials_need_every_question() -> None:
    assert golden.questions_for(FULL_SET[0]) == QUESTION_IDS
    assert golden.questions_for("NCT06952803") == ["q0"]
