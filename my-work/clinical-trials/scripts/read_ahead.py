"""Read all recruiting breast cancer trials in Germany ahead of time, so searches stay fast.

Run from my-work/clinical-trials after `source .venv/bin/activate` (needs DATABASE_URL and
ANTHROPIC_API_KEY in .env):
    python scripts/read_ahead.py --dry-run   how many trials need reading, and the rough cost
    python scripts/read_ahead.py             read and store them (about 2 cents per trial with Sonnet)

Only trials without a stored reading for their current registry version and the current
PROMPT_VERSION are read, so running it again later costs only the new or updated trials.
Searches still read up to 10 missing trials themselves (main.py), e.g. for trials abroad.
"""

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

import reader  # noqa: E402
import trial_reads  # noqa: E402
import trials  # noqa: E402

COST_PER_TRIAL = 0.02  # Measured with Sonnet 5.5, prompt v1 (first eval run, 2026-12-03).


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="only count and estimate, call nothing")
    args = parser.parse_args()

    trial_reads.init_db()
    studies = trials.fetch_studies(trials.registry_params("Germany", (0.0, 0.0), "whole_country"))
    have = trial_reads.lookup(studies)
    todo = [s for s in studies if s["identificationModule"]["nctId"] not in have]
    print(f"{len(studies)} recruiting trials in Germany, {len(have)} already read, {len(todo)} to read "
          f"with {reader.DEFAULT_MODEL} (prompt {reader.PROMPT_VERSION}): about ${len(todo) * COST_PER_TRIAL:.2f}.")
    if args.dry_run or not todo:
        return

    start = time.monotonic()
    new = trial_reads.read_missing(todo)
    cost = sum(r["cost_usd"] for r in new.values())
    hidden = sorted(n for n, r in new.items() if r["answers"]["q0"]["answer"] == "ruled_out")
    flagged = sorted(n for n, r in new.items() if r["problems"])
    print(f"Read {len(new)} of {len(todo)} in {(time.monotonic() - start) / 60:.1f} min for ${cost:.2f}.")
    print(f"Not for breast cancer (hidden in searches): {hidden or 'none'}")
    print(f"Still flagged after retry (a quote or word problem): {flagged or 'none'}")
    if len(new) < len(todo):
        print(f"{len(todo) - len(new)} failed; run the script again to retry them.")


if __name__ == "__main__":
    main()
