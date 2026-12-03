"""How readings are scored against the golden set. Plain code ([fixed]): no AI in here.

A "reading" is one set of answers to the trial questions, in the same format as the golden
labels: {nct_id: {question_id: {"answer": ..., "quote": ...}}}. Claude produces readings in
step 6 (reader.py); the drafts in the golden file can be scored the same way.

Not every mistake is equally bad. For each answer we ask what the app would do for a patient
WITH the condition and a patient WITHOUT it:
    fits   the trial can stay in "worth asking"
    maybe  the trial goes to "maybe - the doctor can check"
    no     the trial goes to "probably not"
Then a wrong answer is
    too_permissive  the golden answer says "no", the reading says "fits": false hope (the worst)
    too_strict      the golden answer says "fits" or "maybe", the reading says "no": a trial is hidden
    other           any other difference (for example depends vs. doesn't say)
    missing         no answer at all
For question 0 only the "with" side counts (the patient has breast cancer): too permissive there
means a non-breast trial is shown, too strict means a real breast cancer trial is dropped.
"""

from collections import Counter, defaultdict

from questions import QUESTION_IDS, quote_found

# (patient with the condition, patient without it)
EFFECT = {
    "required": ("fits", "no"),
    "ruled_out": ("no", "fits"),
    "allowed": ("fits", "fits"),
    "depends": ("maybe", "fits"),
    "doesnt_say": ("fits", "fits"),  # No rule in the text = no reason to rule the patient out.
}
KINDS = ["correct", "too_permissive", "too_strict", "other", "missing"]


def compare(question: str, golden_answer: str, reading_answer: str | None) -> str:
    if reading_answer is None or reading_answer not in EFFECT:
        return "missing"
    if reading_answer == golden_answer:
        return "correct"
    sides = [0] if question == "q0" else [0, 1]
    gold, read = EFFECT[golden_answer], EFFECT[reading_answer]
    if any(gold[s] == "no" and read[s] == "fits" for s in sides):
        return "too_permissive"
    if any(gold[s] != "no" and read[s] == "no" for s in sides):
        return "too_strict"
    return "other"


def score(golden_trials: dict, readings: list[dict], texts: dict[str, str]) -> dict:
    """Score one or more readings (repeats) against golden labels.

    golden_trials: {nct_id: entry} from the golden file (only the trials to score).
    readings: list of {nct_id: {q: {"answer", "quote"}}}, one per repeat.
    texts: {nct_id: trial text} for the quote check.
    """
    per_question = {q: Counter() for q in QUESTION_IDS}
    quotes = Counter()
    mistakes = []  # Every wrong answer, so a human can read them (error analysis).
    for repeat, reading in enumerate(readings, start=1):
        for nct_id, entry in golden_trials.items():
            for q, gold in entry["labels"].items():
                got = reading.get(nct_id, {}).get(q, {})
                kind = compare(q, gold["answer"], got.get("answer"))
                per_question[q][kind] += 1
                if got.get("answer") and got["answer"] != "doesnt_say":
                    quotes["checked"] += 1
                    quotes["found"] += quote_found(got.get("quote", ""), texts[nct_id])
                if kind != "correct":
                    mistakes.append({"repeat": repeat, "nct_id": nct_id, "question": q, "kind": kind,
                                     "golden": gold["answer"], "reading": got.get("answer"),
                                     "reading_quote": got.get("quote", "")})

    # Consistency: does the same trial get the same answer in every repeat?
    answers = defaultdict(set)
    for reading in readings:
        for nct_id, entry in golden_trials.items():
            for q in entry["labels"]:
                answers[(nct_id, q)].add(reading.get(nct_id, {}).get(q, {}).get("answer"))
    unstable = sorted(f"{n} {q}" for (n, q), seen in answers.items() if len(seen) > 1)

    q0 = [m for m in mistakes if m["question"] == "q0"]
    return {
        "trials": len(golden_trials),
        "repeats": len(readings),
        "per_question": {q: dict(c) for q, c in per_question.items() if c},
        "totals": dict(sum(per_question.values(), Counter())),
        "filter": {
            "non_breast_shown": sorted({m["nct_id"] for m in q0 if m["kind"] == "too_permissive"}),
            "real_breast_dropped": sorted({m["nct_id"] for m in q0 if m["kind"] == "too_strict"}),
        },
        "quotes": dict(quotes),
        "unstable": unstable,
        "mistakes": mistakes,
    }
