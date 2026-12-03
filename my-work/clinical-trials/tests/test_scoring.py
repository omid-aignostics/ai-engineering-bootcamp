"""Checks for evals/scoring.py: which mistakes count as which kind."""

import pytest

from evals.scoring import compare, score


@pytest.mark.parametrize("question, golden, reading, kind", [
    ("q3", "ruled_out", "ruled_out", "correct"),
    # False hope: the trial rules brain metastases out, the reading lets them through.
    ("q3", "ruled_out", "allowed", "too_permissive"),
    ("q3", "ruled_out", "doesnt_say", "too_permissive"),
    # Only metastatic patients, but the reading also lets non-metastatic ones through.
    ("q2", "required", "allowed", "too_permissive"),
    # A trial is hidden from patients it would take.
    ("q4", "allowed", "ruled_out", "too_strict"),
    ("q2", "allowed", "required", "too_strict"),
    # Both put the patient in "maybe" or "fits": a small difference.
    ("q3", "depends", "doesnt_say", "other"),
    ("q3", "depends", "ruled_out", "too_strict"),
    ("q3", "ruled_out", "depends", "other"),  # "no" -> "maybe": softer, but not shown as fitting.
    ("q5", "required", None, "missing"),
    ("q5", "required", "nonsense", "missing"),
])
def test_compare(question: str, golden: str, reading: str | None, kind: str) -> None:
    assert compare(question, golden, reading) == kind


def test_question_0_only_looks_at_patients_with_breast_cancer() -> None:
    assert compare("q0", "ruled_out", "required") == "too_permissive"  # Prostate trial shown.
    assert compare("q0", "required", "ruled_out") == "too_strict"  # Real trial dropped.
    assert compare("q0", "required", "allowed") == "other"  # Both keep the trial.


def test_score_counts_filter_quotes_and_unstable_answers() -> None:
    golden_trials = {"NCT1": {"labels": {"q0": {"answer": "ruled_out"}}},
                     "NCT2": {"labels": {"q0": {"answer": "required"}}}}
    texts = {"NCT1": "Men with prostate cancer", "NCT2": "Women with breast cancer"}
    readings = [
        {"NCT1": {"q0": {"answer": "required", "quote": "Men with prostate cancer"}},
         "NCT2": {"q0": {"answer": "required", "quote": "made up sentence"}}},
        {"NCT1": {"q0": {"answer": "ruled_out", "quote": "Men with prostate cancer"}},
         "NCT2": {"q0": {"answer": "required", "quote": "Women with breast cancer"}}},
    ]
    result = score(golden_trials, readings, texts)
    assert result["filter"]["non_breast_shown"] == ["NCT1"]
    assert result["filter"]["real_breast_dropped"] == []
    assert result["totals"] == {"correct": 3, "too_permissive": 1}
    assert result["quotes"] == {"checked": 4, "found": 3}
    assert result["unstable"] == ["NCT1 q0"]


def test_empty_reading_is_all_missing() -> None:
    golden_trials = {"NCT1": {"labels": {"q0": {"answer": "required"}, "q2": {"answer": "allowed"}}}}
    result = score(golden_trials, [{}], {"NCT1": ""})
    assert result["totals"] == {"missing": 2}
