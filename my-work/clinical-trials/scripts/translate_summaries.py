"""Add German versions of the stored trial summaries (column trial_reads.summary_de).

Run from my-work/clinical-trials after `source .venv/bin/activate` (needs DATABASE_URL and
ANTHROPIC_API_KEY in .env):
    python scripts/translate_summaries.py --dry-run   how many summaries still need German
    python scripts/translate_summaries.py             translate them (a few cents for ~100)

Only summaries without a German version are translated, so running it again is cheap.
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
import translate  # noqa: E402
from design_sample import SAMPLE  # noqa: E402
import trial_reads  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="only count, call nothing")
    parser.add_argument("--all", action="store_true", help="redo every trial (e.g. after changing the prompt)")
    parser.add_argument("--sample", action="store_true", help="only the 5 example trials in design_sample.py")
    args = parser.parse_args()

    trial_reads.init_db()  # Adds the summary_de column if it is missing.
    with profiles.connect() as conn:
        rows = conn.execute("SELECT nct_id, summary FROM trial_reads WHERE (summary_de IS NULL OR %s) AND prompt_version = %s",
                            (args.all, reader.PROMPT_VERSION)).fetchall()
    if args.sample:
        rows = [r for r in rows if r["nct_id"] in SAMPLE]
    print(f"{len(rows)} summaries without a German version.")
    if args.dry_run or not rows:
        return
    translations, cost, dropped = translate.to_german({r["nct_id"]: r["summary"] for r in rows})
    trial_reads.save_german(translations)
    print(f"Translated {len(translations)} for ${cost:.3f}. Dropped (forbidden word): {dropped or 'none'}.")


if __name__ == "__main__":
    main()
