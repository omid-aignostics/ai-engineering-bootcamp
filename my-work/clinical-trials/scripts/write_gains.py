"""Write what taking part in each trial concretely offers (trial_reads.gains), from the trial's own text.

Run from my-work/clinical-trials after `source .venv/bin/activate` (needs DATABASE_URL and
ANTHROPIC_API_KEY in .env):
    python scripts/write_gains.py --dry-run   how many trials still need it
    python scripts/write_gains.py             write them (about 1 cent per trial)

Every point is checked: quote found word for word in the trial text, no promised outcomes (gains.py).
"""

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

import gains  # noqa: E402
from design_sample import SAMPLE  # noqa: E402
import profiles  # noqa: E402
import reader  # noqa: E402
import trial_reads  # noqa: E402
import trials  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="only count, call nothing")
    parser.add_argument("--all", action="store_true", help="redo every trial (e.g. after changing the prompt)")
    parser.add_argument("--sample", action="store_true", help="only the 5 example trials in design_sample.py")
    args = parser.parse_args()
    trial_reads.init_db()
    with profiles.connect() as conn:
        todo = {r["nct_id"] for r in conn.execute(
            "SELECT nct_id FROM trial_reads WHERE (gains IS NULL OR %s) AND prompt_version = %s",
            (args.all, reader.PROMPT_VERSION))}
    studies = {s["identificationModule"]["nctId"]: s
               for s in trials.fetch_studies(trials.registry_params("Germany", (0.0, 0.0), "whole_country"))}
    todo = sorted(n for n in todo if n in studies)
    if args.sample:
        todo = [n for n in todo if n in SAMPLE]
    print(f"{len(todo)} trials without gains.")
    if args.dry_run or not todo:
        return

    def one(nct_id: str) -> tuple[str, dict | None]:
        try:
            return nct_id, gains.gains_for(studies[nct_id])
        except Exception as error:  # Skip this trial; run again later.
            print(f"  {nct_id}: {type(error).__name__}")
            return nct_id, None

    cost, empty, dropped = 0.0, 0, 0
    with ThreadPoolExecutor(max_workers=5) as pool:
        for nct_id, result in pool.map(one, todo):
            if result is None:
                continue
            trial_reads.save_gains(nct_id, result["gains"])
            cost += result["cost_usd"]
            empty += not result["gains"]["benefits"]
            dropped += len(result["dropped"])
    print(f"Done for ${cost:.2f}. Trials without a stated benefit: {empty}. Points dropped by the check: {dropped}.")


if __name__ == "__main__":
    main()
