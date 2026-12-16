"""nx-fsrs2 benchmark: FSRS and MemoryBank (lowest-R and due-first) vs fixed rules.

Run from the repo root:  python bench/nx_fsrs2.py
Criteria: docs/bench/nx2_criteria.md, branch nx-fsrs2.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain.calc.nx_fsrs import (  # noqa: E402
    FSRSScheduler,
    MemoryBankScheduler,
    RoundRobinScheduler,
    UniformScheduler,
    calibration_error,
    mean_recall,
    simulate,
)
from brain.calc.nx_fsrs2 import (  # noqa: E402
    FSRSDueFirstScheduler,
    MemoryBankDueFirstScheduler,
    window_reviews,
)


def verdict(ok):
    return "met" if ok else "lower than expected"


def main():
    data = json.loads((ROOT / "bench" / "data" / "review_sim2.json").read_text(encoding="utf-8"))
    first, last = data["measure_runs"]
    threshold = data["due_threshold"]
    lowest_fsrs = FSRSScheduler(desired_retention=threshold)
    lowest_fsrs.name = "(a1) fsrs lowest-R"
    due_fsrs = FSRSDueFirstScheduler(threshold)
    due_fsrs.name = "(a2) fsrs due-first"
    lowest_mb = MemoryBankScheduler()
    lowest_mb.name = "(b1) memorybank lowest-R"
    due_mb = MemoryBankDueFirstScheduler(threshold)
    due_mb.name = "(b2) memorybank due-first"
    rr = RoundRobinScheduler()
    rr.name = "round-robin"
    uni = UniformScheduler(data["uniform_seed"])
    uni.name = "uniform"
    schedulers = [lowest_fsrs, due_fsrs, lowest_mb, due_mb, rr, uni]
    results = {s.name: simulate(data, s) for s in schedulers}
    recall = {name: mean_recall(r["recall"], first, last) for name, r in results.items()}

    print(f"dataset: {len(data['items'])} items, {data['n_runs']} runs, budget {data['budget']}/run, "
          f"seed {data['seed']}; recall averaged over runs {first}..{last}; due threshold {threshold}")
    print()
    print("| scheduler | mean true recall | minus round-robin | reviews in window | reviews total "
          "| pass rate in window | calibration error in window |")
    print("|---|---|---|---|---|---|---|")
    cal = {}
    bins_by = {}
    for name, r in results.items():
        window = window_reviews(r["reviews"], first, last)
        rate = sum(1 for rv in window if rv[3]) / len(window) if window else float("nan")
        pairs = [(rv[2], rv[3]) for rv in window if rv[2] is not None]
        if pairs:
            cal[name], bins_by[name] = calibration_error(pairs)
            cal_text = f"{cal[name]:.4f}"
        else:
            cal_text = "n/a"
        print(f"| {name} | {recall[name]:.4f} | {recall[name] - recall['round-robin']:+.4f} | "
              f"{len(window)} | {len(r['reviews'])} | {rate:.3f} | {cal_text} |")
    print()

    a2 = due_fsrs.name
    print("FSRS (a2) due-first calibration bins (reviews in the window):")
    print()
    print("| predicted R bin | reviews | mean predicted | observed pass rate | abs diff |")
    print("|---|---|---|---|---|")
    for lo, n, pred, rate in bins_by[a2]:
        print(f"| {lo:.1f}-{lo + 0.1:.1f} | {n} | {pred:.3f} | {rate:.3f} | {abs(pred - rate):.3f} |")
    print()

    best_fsrs = max([lowest_fsrs.name, due_fsrs.name], key=lambda n: recall[n])
    best_mb = max([lowest_mb.name, due_mb.name], key=lambda n: recall[n])
    rr_recall = recall["round-robin"]
    sane = 0.2 <= rr_recall <= 0.9

    def against_rr(name):
        diff = recall[name] - rr_recall
        if not sane:
            return diff, "not measurable"
        return diff, verdict(diff >= 0.05)

    rows = []
    d, v = against_rr(best_fsrs)
    rows.append(("1", f"better FSRS policy [{best_fsrs}] >= round-robin + 0.05", f"{d:+.4f}", ">= +0.05", v))
    d, v = against_rr(best_mb)
    rows.append(("2", f"better MemoryBank policy [{best_mb}] >= round-robin + 0.05", f"{d:+.4f}", ">= +0.05", v))
    rows.append(("3", "FSRS (a2) calibration error <= 0.1", f"{cal[a2]:.4f}", "<= 0.1", verdict(cal[a2] <= 0.1)))
    rows.append(("4", "sanity: round-robin recall in [0.2, 0.9]", f"{rr_recall:.4f}", "0.2..0.9",
                 "met" if sane else "lower than expected"))
    print("| # | criterion | measured | target | verdict |")
    print("|---|---|---|---|---|")
    for row in rows:
        print("| " + " | ".join(row) + " |")


if __name__ == "__main__":
    main()
