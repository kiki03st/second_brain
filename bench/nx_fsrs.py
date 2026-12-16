"""nx-fsrs benchmark: FSRS and MemoryBank as review schedulers vs fixed rules.

Run from the repo root:  python bench/nx_fsrs.py
Criteria: docs/bench/nx_criteria.md, branch nx-fsrs.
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


def verdict(ok):
    return "met" if ok else "lower than expected"


def main():
    data = json.loads((ROOT / "bench" / "data" / "review_sim.json").read_text(encoding="utf-8"))
    first, last = data["measure_runs"]
    schedulers = [
        FSRSScheduler(),
        MemoryBankScheduler(),
        RoundRobinScheduler(),
        UniformScheduler(data["uniform_seed"]),
    ]
    results = {s.name: simulate(data, s) for s in schedulers}
    recall = {name: mean_recall(r["recall"], first, last) for name, r in results.items()}

    print(f"dataset: {len(data['items'])} items, {data['n_runs']} runs, budget {data['budget']}/run, "
          f"seed {data['seed']}; recall averaged over runs {first}..{last}")
    print()
    print("| scheduler | mean true recall | reviews in window | pass rate in window |")
    print("|---|---|---|---|")
    for name, r in results.items():
        window = [rv for rv in r["reviews"] if first <= rv[0] <= last]
        rate = sum(1 for rv in window if rv[3]) / len(window)
        print(f"| {name} | {recall[name]:.4f} | {len(window)} | {rate:.3f} |")
    print()

    pairs = [(rv[2], rv[3]) for rv in results["fsrs"]["reviews"] if first <= rv[0] <= last]
    cal, bins = calibration_error(pairs)
    print("FSRS calibration bins (reviews in the window):")
    print()
    print("| predicted R bin | reviews | mean predicted | observed pass rate | abs diff |")
    print("|---|---|---|---|---|")
    for lo, n, pred, rate in bins:
        print(f"| {lo:.1f}-{lo + 0.1:.1f} | {n} | {pred:.3f} | {rate:.3f} | {abs(pred - rate):.3f} |")
    print()

    mb_pairs = [(rv[2], rv[3]) for rv in results["memorybank"]["reviews"] if first <= rv[0] <= last]
    mb_cal, _ = calibration_error(mb_pairs)
    print(f"(for reference, MemoryBank calibration error, same rule: {mb_cal:.4f}; no criterion)")
    print()

    rows = [
        ("1", "FSRS >= round-robin + 0.05", recall["fsrs"] - recall["round-robin"], ">= 0.05",
         recall["fsrs"] >= recall["round-robin"] + 0.05),
        ("2", "FSRS >= uniform + 0.05", recall["fsrs"] - recall["uniform"], ">= 0.05",
         recall["fsrs"] >= recall["uniform"] + 0.05),
        ("3", "MemoryBank >= round-robin + 0.05", recall["memorybank"] - recall["round-robin"], ">= 0.05",
         recall["memorybank"] >= recall["round-robin"] + 0.05),
        ("4", "FSRS calibration error <= 0.1", cal, "<= 0.1", cal <= 0.1),
    ]
    print("| # | criterion | measured | target | verdict |")
    print("|---|---|---|---|---|")
    for num, text, value, target, ok in rows:
        print(f"| {num} | {text} | {value:+.4f} | {target} | {verdict(ok)} |")


if __name__ == "__main__":
    main()
