"""Add one-line table descriptions (at most 70 characters) to the stored trials (trial_reads.line_de/en).

Run from my-work/clinical-trials after `source .venv/bin/activate` (needs DATABASE_URL and
ANTHROPIC_API_KEY in .env):
    python scripts/describe_trials.py --dry-run   how many trials still need a line
    python scripts/describe_trials.py             write them (about 1 cent per 10 trials)
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

import profiles  # noqa: E402
import reader  # noqa: E402
import short_lines  # noqa: E402
from design_sample import SAMPLE  # noqa: E402
import trial_reads  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="only count, call nothing")
    parser.add_argument("--all", action="store_true", help="redo every trial (e.g. after changing the prompt)")
    parser.add_argument("--sample", action="store_true", help="only the 5 example trials in design_sample.py")
    args = parser.parse_args()
    trial_reads.init_db()  # Adds the line columns if they are missing.
    with profiles.connect() as conn:
        rows = conn.execute("SELECT nct_id, summary FROM trial_reads WHERE (line_de IS NULL OR %s) AND prompt_version = %s",
                            (args.all, reader.PROMPT_VERSION)).fetchall()
    if args.sample:
        rows = [r for r in rows if r["nct_id"] in SAMPLE]
    print(f"{len(rows)} trials without a one-line description.")
    if args.dry_run or not rows:
        return
    lines, cost, problems = short_lines.describe({r["nct_id"]: r["summary"] for r in rows})
    trial_reads.save_lines(lines)
    print(f"Wrote {len(lines)} for ${cost:.3f}.")
    print("Problems:", *problems, sep="\n  ") if problems else print("Problems: none")


if __name__ == "__main__":
    main()
