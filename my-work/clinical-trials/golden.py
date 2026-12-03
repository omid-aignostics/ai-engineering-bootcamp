"""The golden set: the "correct" answers to the trial questions, kept in data/golden/.

File format (reading_v1.json):
    {"questions_version": 1, "snapshot": "data/trials_snapshot.json",
     "trials": {"NCT...": {"reviewed": false, "notes": "",
                           "labels": {"q0": {"answer": "required", "quote": "...", "note": "",
                                             "by": "claude-draft" | "human"}}}}}

Who wrote a label matters (IMPLEMENTATION.md section 8). Claude drafted the first labels at the
user's request; a trial counts as golden only once a human has reviewed it on label_page.py
("reviewed": true). The eval reports scores on reviewed trials only, and drafts separately.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from questions import ANSWERS, FULL_SET, QUESTION_IDS, quote_found, trial_text

ROOT = Path(__file__).resolve().parent
# GOLDEN_FILE can point elsewhere for tests, so they never touch the real labels.
GOLDEN_FILE = Path(os.environ.get("GOLDEN_FILE", ROOT / "data" / "golden" / "reading_v1.json"))
SNAPSHOT_FILE = ROOT / "data" / "trials_snapshot.json"


def load_snapshot() -> dict[str, dict]:
    """NCT ID -> the registry's protocolSection, from the fixed test set."""
    data = json.loads(SNAPSHOT_FILE.read_text(encoding="utf-8"))
    return {t["nct_id"]: t["study"] for t in data["trials"]}


def load_golden(path: Path | None = None) -> dict:
    path = path or GOLDEN_FILE
    if not path.exists():
        return {"questions_version": 1, "snapshot": "data/trials_snapshot.json", "trials": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def save_golden(golden: dict, path: Path | None = None) -> None:
    """Write via a temporary file, so a crash never leaves half a file."""
    path = path or GOLDEN_FILE
    golden["saved_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(golden, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def questions_for(nct_id: str) -> list[str]:
    return QUESTION_IDS if nct_id in FULL_SET else ["q0"]


def problems(golden: dict, snapshot: dict[str, dict]) -> list[str]:
    """Everything wrong or missing in the golden file. Empty list = complete and consistent."""
    found = []
    for nct_id, study in snapshot.items():
        entry = golden["trials"].get(nct_id)
        if entry is None:
            found.append(f"{nct_id}: not labelled yet")
            continue
        text = trial_text(study)
        for q in questions_for(nct_id):
            label = entry["labels"].get(q)
            if label is None:
                found.append(f"{nct_id} {q}: missing")
                continue
            if label["answer"] not in ANSWERS:
                found.append(f"{nct_id} {q}: unknown answer {label['answer']!r}")
            if label["answer"] != "doesnt_say" and not quote_found(label.get("quote", ""), text):
                found.append(f"{nct_id} {q}: quote not found word for word in the trial text")
            if label["answer"] == "depends" and not label.get("note", "").strip():
                found.append(f"{nct_id} {q}: 'depends' needs a note saying on what")
            if label.get("by") not in {"human", "claude-draft"}:
                found.append(f"{nct_id} {q}: 'by' must be 'human' or 'claude-draft'")
    return found
