"""Run an eval and save the result. IMPLEMENTATION.md section 8.

From my-work/clinical-trials, after `source .venv/bin/activate`:
    python evals/run_eval.py reading                 Claude reads the trials (reader.py), 3 repeats,
                                                     scored against the golden set
    python evals/run_eval.py reading --from-file F   score saved readings again, without calling Claude
    python evals/run_eval.py drafts                  how Claude's draft labels compare with your review

Scores count only trials a human has reviewed on label_page.py. Unreviewed drafts are scored too,
but shown apart and marked: they are not golden. Every run is saved in evals/runs/ with the date,
model and prompt version, and compared with the previous run of the same kind.

Before reader.py exists, "reading" scores an empty reading: every answer is "missing". That is the
starting point step 6 improves on.
"""

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # So `python evals/run_eval.py` finds golden.py, questions.py, ...

from dotenv import load_dotenv  # noqa: E402

import golden  # noqa: E402
from questions import QUESTION_IDS, trial_text  # noqa: E402

from scoring import KINDS, score  # noqa: E402

RUNS = ROOT / "evals" / "runs"
HEADLINE = ["too_permissive", "missing"]
WORKERS = 5  # Trials read at the same time.  # The numbers that must not go up between runs.


# ---------------------------------------------------------------------------
# Getting readings
# ---------------------------------------------------------------------------


def readings_from_reader(trial_ids: list[str], repeats: int, model: str | None) -> tuple[list[dict], dict]:
    """Ask Claude (reader.py) to read each trial `repeats` times. Empty readings if not built yet."""
    try:
        import reader  # noqa: PLC0415  (only needed for this command)
    except ImportError:
        print("reader.py does not exist yet (build step 6): every answer counts as missing.\n")
        return [{} for _ in range(repeats)], {"reader": "not built yet"}
    snapshot = golden.load_snapshot()
    jobs = [(r, n) for r in range(repeats) for n in trial_ids]
    readings = [{} for _ in range(repeats)]
    details, failures = [], []
    started = time.monotonic()
    print(f"Reading {len(trial_ids)} trials x {repeats} repeats = {len(jobs)} calls to Claude "
          f"({model or reader.DEFAULT_MODEL}), {WORKERS} at a time...")
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(reader.read_trial, snapshot[n], model): (r, n) for r, n in jobs}
        for done, future in enumerate(as_completed(futures), start=1):
            r, n = futures[future]
            try:
                result = future.result()
            except Exception as error:  # One failed call must not stop the run; it counts as missing.
                failures.append({"repeat": r + 1, "nct_id": n, "error": f"{type(error).__name__}: {error}"[:300]})
                continue
            readings[r][n] = result["labels"]
            details.append({"repeat": r + 1, "nct_id": n, **{k: result[k] for k in
                            ("summary", "problems", "retried", "model", "usage", "cost_usd", "seconds")}})
            if done % 10 == 0 or done == len(jobs):
                print(f"   {done}/{len(jobs)} done")
    cost = sum(d["cost_usd"] for d in details)
    meta = {"reader": "reader.py", "model": model or reader.DEFAULT_MODEL, "prompt_version": reader.PROMPT_VERSION,
            "effort": reader.EFFORT, "calls": len(jobs), "failed_calls": failures,
            "retried": sum(d["retried"] for d in details),
            "still_flagged": sum(bool(d["problems"]) for d in details),
            "cost_usd": round(cost, 4), "minutes": round((time.monotonic() - started) / 60, 1),
            "tokens": {k: sum(d["usage"][k] for d in details) for k in ("input", "output", "cache_write", "cache_read")},
            "details": sorted(details, key=lambda d: (d["nct_id"], d["repeat"]))}
    print(f"\nCost ${meta['cost_usd']:.2f} in {meta['minutes']} min. Retries {meta['retried']}, still flagged "
          f"after retry {meta['still_flagged']}, failed calls {len(failures)}.\n")
    return readings, meta


def readings_from_drafts(data: dict) -> list[dict]:
    """Claude's original draft answers, as one reading."""
    return [{n: {q: {"answer": l.get("draft_answer", l["answer"]), "quote": l.get("quote", "")}
                 for q, l in e["labels"].items()} for n, e in data["trials"].items()}]


# ---------------------------------------------------------------------------
# Printing
# ---------------------------------------------------------------------------


def print_scores(title: str, result: dict) -> None:
    print(f"== {title}: {result['trials']} trials x {result['repeats']} repeat(s)")
    if not result["trials"]:
        print("   (nothing to score)\n")
        return
    print(f"   {'question':9}" + "".join(f"{k:>15}" for k in KINDS))
    for q in QUESTION_IDS:
        counts = result["per_question"].get(q)
        if counts:
            print(f"   {q:9}" + "".join(f"{counts.get(k, 0):>15}" for k in KINDS))
    totals = result["totals"]
    print(f"   {'total':9}" + "".join(f"{totals.get(k, 0):>15}" for k in KINDS))
    f = result["filter"]
    print(f"   Filter: non-breast trials shown {len(f['non_breast_shown'])} {f['non_breast_shown'] or ''}"
          f"| real breast trials dropped {len(f['real_breast_dropped'])} {f['real_breast_dropped'] or ''}")
    if result["quotes"].get("checked"):
        print(f"   Quotes found word for word: {result['quotes']['found']} of {result['quotes']['checked']}")
    if result["repeats"] > 1:
        print(f"   Answers that changed between repeats: {len(result['unstable'])} {result['unstable'][:8]}")
    print()


def compare_with_previous(kind: str, current: dict, current_file: Path) -> None:
    earlier = sorted(p for p in RUNS.glob(f"*_{kind}*.json") if p != current_file)
    if not earlier:
        print("No earlier run of this kind to compare with.")
        return
    before = json.loads(earlier[-1].read_text(encoding="utf-8"))["golden"]["totals"]
    now = current["golden"]["totals"]
    print(f"Compared with {earlier[-1].name} (golden trials only):")
    for k in KINDS:
        change = now.get(k, 0) - before.get(k, 0)
        warn = "   <-- went up, do not ship" if k in HEADLINE and change > 0 else ""
        print(f"   {k:15} {before.get(k, 0):>4} -> {now.get(k, 0):>4}{warn}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="Run an eval against the golden set.")
    parser.add_argument("kind", choices=["reading", "drafts"])
    parser.add_argument("--repeats", type=int, default=3, help="readings per trial (Claude's output varies)")
    parser.add_argument("--model", help="Claude model for reader.py (default: reader.DEFAULT_MODEL)")
    parser.add_argument("--from-file", type=Path, help="score the readings saved in an earlier run file")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")  # ANTHROPIC_API_KEY for reader.py

    data = golden.load_golden()
    snapshot = golden.load_snapshot()
    texts = {n: trial_text(s) for n, s in snapshot.items()}
    reviewed = {n: e for n, e in data["trials"].items() if e.get("reviewed")}
    drafts = {n: e for n, e in data["trials"].items() if not e.get("reviewed")}
    print(f"Golden set: {len(reviewed)} trials reviewed by a human, {len(drafts)} still Claude drafts.\n")

    if args.kind == "drafts":
        readings, meta = readings_from_drafts(data), {"reader": "Claude's draft labels"}
        result = {"golden": score(reviewed, readings, texts)}
        print_scores("Claude's drafts vs. your reviewed labels", result["golden"])
        print("Each mistake here is a draft you changed. A low number can also mean anchoring: "
              "check that you really read each trial.\n")
        if not reviewed:
            print("Nothing saved: review some trials on label_page.py first.")
            return
    else:
        if args.from_file:
            saved = json.loads(args.from_file.read_text(encoding="utf-8"))
            readings, meta = saved["readings"], {**saved["meta"], "rescored_from": args.from_file.name}
        else:
            readings, meta = readings_from_reader(sorted(data["trials"]), args.repeats, args.model)
        result = {"golden": score(reviewed, readings, texts), "drafts_only": score(drafts, readings, texts)}
        print_scores("GOLDEN (reviewed by a human)", result["golden"])
        print_scores("DRAFTS ONLY (not reviewed; for orientation, not proof)", result["drafts_only"])

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ")
    out = RUNS / f"{stamp}_{args.kind}.json"
    RUNS.mkdir(parents=True, exist_ok=True)
    record = {"kind": args.kind, "run_at": stamp, "meta": meta, "golden_saved_at": data.get("saved_at"),
              "reviewed_trials": sorted(reviewed), **result}
    if args.kind == "reading":
        record["readings"] = readings
    out.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved {out.relative_to(ROOT)}")
    compare_with_previous(args.kind, result, out)


if __name__ == "__main__":
    main()
