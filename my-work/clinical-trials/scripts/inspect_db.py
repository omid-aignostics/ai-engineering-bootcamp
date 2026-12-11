"""Look inside the live database, read-only. Uses DATABASE_URL from .env (the External URL).

Run from my-work/clinical-trials after `source .venv/bin/activate`:
    python scripts/inspect_db.py                          overview: tables and row counts
    python scripts/inspect_db.py trial_reads              newest 5 readings (summary, cost, when)
    python scripts/inspect_db.py trial_reads NCT07173751  one trial's full reading, with every answer
    python scripts/inspect_db.py profiles                 newest 10 saved searches (answers only)

The session is opened read-only: the database refuses any change, even by mistake.
Codes are never in the database, only their scrambled form (profiles.code_hash).
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

import profiles  # noqa: E402


def main() -> None:
    table = sys.argv[1] if len(sys.argv) > 1 else None
    item = sys.argv[2] if len(sys.argv) > 2 else None
    conn = profiles.connect()
    conn.read_only = True  # Set before the first statement, so every transaction is read-only.
    with conn:
        if table is None:
            for name in ["profiles", "trial_reads"]:
                n = conn.execute(f"SELECT count(*) AS n FROM {name}").fetchone()["n"]
                print(f"{name:12} {n} rows")
            print("\nMore: python scripts/inspect_db.py trial_reads | profiles")
        elif table == "trial_reads" and item:
            row = conn.execute("SELECT * FROM trial_reads WHERE nct_id = %s ORDER BY read_at DESC LIMIT 1",
                               (item,)).fetchone()
            if row is None:
                sys.exit(f"No reading stored for {item}.")
            print(f"{row['nct_id']}  read {row['read_at']:%Y-%m-%d %H:%M} by {row['model']}, prompt "
                  f"{row['prompt_version']}, registry version {row['last_update']}, ${row['cost_usd']:.3f}")
            print(f"\nSummary: {row['summary']}\n")
            for q, a in row["answers"].items():
                print(f"{q:4} {a['answer']:11} {a['quote'][:90]}")
                if a.get("note"):
                    print(f"{'':16}note: {a['note']}")
            print(f"\nProblems: {row['problems'] or 'none'}")
        elif table == "trial_reads":
            for r in conn.execute("SELECT nct_id, read_at, cost_usd, summary FROM trial_reads"
                                  " ORDER BY read_at DESC LIMIT 5"):
                print(f"{r['nct_id']}  {r['read_at']:%Y-%m-%d %H:%M}  ${r['cost_usd']:.3f}\n   {r['summary']}")
        elif table == "profiles":
            for r in conn.execute("SELECT left(code_hash, 10) AS hash, age_band, sex, city, travel, created_at,"
                                  " last_used_at FROM profiles ORDER BY created_at DESC LIMIT 10"):
                print(f"{r['hash']}...  {r['age_band']:6} {r['sex']:7} {r['city']:14} {r['travel']:20} "
                      f"saved {r['created_at']:%Y-%m-%d}, used {r['last_used_at']:%Y-%m-%d}")
        else:
            sys.exit(__doc__)


if __name__ == "__main__":
    main()
