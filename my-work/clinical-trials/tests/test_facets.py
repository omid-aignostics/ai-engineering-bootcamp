"""Checks for facets.py: the three medical columns and the matching filters."""

from facets import facets, matches


def a(**answers: str) -> dict:
    return {q: {"answer": v} for q, v in answers.items()}


def test_required_type_is_the_only_type() -> None:
    assert facets(a(q1b="required", q1a="doesnt_say", q1c="ruled_out"))["type"] == ["her2"]


def test_ruled_out_types_are_left_out() -> None:
    assert facets(a(q1a="allowed", q1b="ruled_out", q1c="allowed"))["type"] == ["hr", "tnbc"]


def test_no_type_rule_means_all_types() -> None:
    assert facets(a(q1a="doesnt_say", q1b="allowed", q1c="depends"))["type"] == "all"


def test_stage_and_prior() -> None:
    f = facets(a(q2="required", q8="ruled_out"))
    assert (f["stage"], f["prior"]) == ("advanced", "treated")
    f = facets(a(q2="ruled_out", q8="required"))
    assert (f["stage"], f["prior"]) == ("early", "untreated")
    f = facets(a(q2="depends", q8="doesnt_say"))
    assert (f["stage"], f["prior"]) == ("any", "any")  # Unclear answers never narrow.


def test_matching_keeps_open_trials_and_unread_ones() -> None:
    her2_only = {"type": ["her2"], "stage": "early", "prior": "any"}
    assert matches(her2_only, "her2", "early", "treated")
    assert not matches(her2_only, "hr", None, None)
    assert not matches(her2_only, None, "advanced", None)
    assert matches({"type": "all", "stage": "any", "prior": "any"}, "tnbc", "advanced", "untreated")
    assert matches(None, "hr", "early", "untreated")  # No reading yet: never hidden.
    assert matches(her2_only, None, None, None)  # Nothing chosen: everything stays.
