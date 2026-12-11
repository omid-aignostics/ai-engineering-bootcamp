"""Three medical columns per trial, from Claude's stored reading. Plain code ([fixed]), no AI here.

The table shows, for every trial, what it requires about cancer type, stage and earlier treatment,
so people can scan and filter without first typing in their own medical details.

    facets(answers) -> {"type": ..., "stage": ..., "prior": ...}

    type   "all"  or a list of the types the trial is open to: "hr", "her2", "tnbc"
    stage  "any" | "early" | "advanced"
    prior  "any" | "untreated" | "treated"

Rules (answers about patients WITH the condition, see questions.py):
- Type: types marked "required" are the only ones; otherwise every type not "ruled_out".
- Stage (q2, spread): required -> advanced, ruled_out -> early, anything else -> any.
- Prior (q8, newly diagnosed and untreated): required -> untreated, ruled_out -> treated, else any.
"Depends" and "doesn't say" never narrow anything: a wrong narrowing would hide a trial.
"""

TYPES = {"q1a": "hr", "q1b": "her2", "q1c": "tnbc"}


def facets(answers: dict) -> dict:
    def answer(q: str) -> str:
        return answers.get(q, {}).get("answer", "doesnt_say")

    required = [name for q, name in TYPES.items() if answer(q) == "required"]
    open_to = [name for q, name in TYPES.items() if answer(q) != "ruled_out"]
    if required:
        cancer_type = required
    elif len(open_to) == len(TYPES) or not open_to:
        cancer_type = "all"
    else:
        cancer_type = open_to
    stage = {"required": "advanced", "ruled_out": "early"}.get(answer("q2"), "any")
    prior = {"required": "untreated", "ruled_out": "treated"}.get(answer("q8"), "any")
    return {"type": cancer_type, "stage": stage, "prior": prior}


def matches(trial_facets: dict | None, cancer_type: str | None, stage: str | None, prior: str | None) -> bool:
    """Does a trial fit the chosen filters? None = not chosen. A trial without a reading always stays."""
    if trial_facets is None:
        return True
    if cancer_type and trial_facets["type"] != "all" and cancer_type not in trial_facets["type"]:
        return False
    if stage and trial_facets["stage"] not in ("any", stage):
        return False
    if prior and trial_facets["prior"] not in ("any", prior):
        return False
    return True
