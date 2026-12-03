"""Download recruiting breast cancer trials in Germany and save a fixed set of 30 for evals.

Run once, from my-work/clinical-trials:
    python scripts/make_snapshot.py                 writes data/trials_snapshot.json
    python scripts/make_snapshot.py --out data/x.json   writes somewhere else (to try changes)

The snapshot is the fixed test set (IMPLEMENTATION.md, section 8): scores are only comparable
while it stays the same. So this script refuses to overwrite an existing file. Fresher trials
go into a new file (for example trials_snapshot_v2.json); old snapshots are never edited.

How the 30 are picked: trials are put into groups by what their title, conditions and keywords
say (cancer type, treatment vs. observational study). A fixed number is taken from each group,
at random but with a fixed seed, so the mix covers the cases the app must handle. See QUOTAS.
"""

import argparse
import json
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx

API_URL = "https://clinicaltrials.gov/api/v2/studies"
SEARCH_PARAMS = {
    "query.cond": "breast cancer",
    "filter.overallStatus": "RECRUITING",
    # The trial must have a site in Germany that is itself recruiting.
    "query.locn": "SEARCH[Location](AREA[LocationCountry]Germany AND AREA[LocationStatus]RECRUITING)",
    "pageSize": 200,
}
SEED = 42
DEFAULT_OUT = Path(__file__).resolve().parent.parent / "data" / "trials_snapshot.json"

# Cancer type, checked in this order against title + conditions + keywords (lower case).
# The first match wins, so a "HER2-low" trial is not also counted as HER2-positive.
TYPE_RULES = [
    ("her2-low", r"her2[- ]?low|her2[- ]?ultralow"),
    ("her2-positive", r"her2[- ]?positive|her2\+|her2-enriched"),
    ("triple-negative", r"triple[- ]?negative|tnbc"),
    ("hr-positive", r"hr\+|hr-positive|hormone[- ]receptor[- ]positive|er\+|er-positive"
                    r"|estrogen[- ]receptor[- ]positive|luminal|her2[- ]?negative"),
]

# How many trials to take per (group, study type). Men-only trials are always all kept.
QUOTAS = {
    ("hr-positive", "INTERVENTIONAL"): 5,
    ("hr-positive", "OBSERVATIONAL"): 2,
    ("her2-positive", "INTERVENTIONAL"): 4,
    ("her2-positive", "OBSERVATIONAL"): 1,
    ("triple-negative", "INTERVENTIONAL"): 4,
    ("triple-negative", "OBSERVATIONAL"): 1,
    ("her2-low", "INTERVENTIONAL"): 1,
    ("her2-low", "OBSERVATIONAL"): 1,
    ("no type named", "INTERVENTIONAL"): 5,
    ("no type named", "OBSERVATIONAL"): 4,
}


def download_all() -> list[dict]:
    """Every matching trial, following nextPageToken until the last page."""
    studies, params = [], dict(SEARCH_PARAMS)
    while True:
        response = httpx.get(API_URL, params=params, timeout=60)
        response.raise_for_status()
        page = response.json()
        studies.extend(page["studies"])
        if not page.get("nextPageToken"):
            return studies
        params["pageToken"] = page["nextPageToken"]


def headline(study: dict) -> str:
    p = study["protocolSection"]
    ident, cond = p["identificationModule"], p.get("conditionsModule", {})
    parts = [ident.get("briefTitle", ""), ident.get("officialTitle", "")]
    parts += cond.get("conditions", []) + cond.get("keywords", [])
    return " | ".join(parts).lower()


def cancer_type(study: dict) -> str:
    text = headline(study)
    for name, pattern in TYPE_RULES:
        if re.search(pattern, text):
            return name
    return "no type named"


def study_type(study: dict) -> str:
    return study["protocolSection"]["designModule"].get("studyType", "UNKNOWN")


def is_men_only(study: dict) -> bool:
    return study["protocolSection"]["eligibilityModule"].get("sex") == "MALE"


def nct_id(study: dict) -> str:
    return study["protocolSection"]["identificationModule"]["nctId"]


def pick(studies: list[dict]) -> list[tuple[str, dict]]:
    """Return (group, study) pairs following QUOTAS. Same download + same seed = same pick."""
    rng = random.Random(SEED)
    studies = sorted(studies, key=nct_id)  # Fixed order before sampling.
    picked = [("men only", s) for s in studies if is_men_only(s)]
    rest = [s for s in studies if not is_men_only(s)]
    for (group, stype), count in QUOTAS.items():
        pool = [s for s in rest if cancer_type(s) == group and study_type(s) == stype]
        if len(pool) < count:
            print(f"Warning: only {len(pool)} trials for {group} / {stype}, wanted {count}.", file=sys.stderr)
        picked += [(group, s) for s in rng.sample(pool, min(count, len(pool)))]
    return picked


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.out.exists():
        sys.exit(f"{args.out} already exists. Snapshots are never overwritten; use --out for a new file.")

    studies = download_all()
    picked = pick(studies)
    snapshot = {
        "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": {"url": API_URL, "params": SEARCH_PARAMS},
        "matching_trials_at_download": len(studies),
        "selection": {"seed": SEED, "quotas": {f"{g} / {t}": n for (g, t), n in QUOTAS.items()},
                      "always_kept": "men-only trials"},
        # protocolSection is kept exactly as the registry sent it.
        "trials": [{"nct_id": nct_id(s), "picked_as": group, "study_type": study_type(s),
                    "study": s["protocolSection"]} for group, s in picked],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(snapshot, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved {len(picked)} of {len(studies)} trials to {args.out}")


if __name__ == "__main__":
    main()
