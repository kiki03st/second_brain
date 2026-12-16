"""ex-recal benchmark: post-hoc recalibration of FSRS (a2) predicted retrievability.

Run from the repo root:  python bench/ex_recal.py
Criteria: docs/bench/ex_criteria.md, branch ex-recal.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain.calc.ex_recal import (  # noqa: E402
    RecalibratedDueFirstScheduler,
    apply_map,
    brier,
    histogram_fit,
    histogram_predict,
    isotonic_fit,
    isotonic_predict,
    platt_fit,
    platt_predict,
)
from brain.calc.nx_fsrs import calibration_error, mean_recall, simulate  # noqa: E402
from brain.calc.nx_fsrs2 import FSRSDueFirstScheduler, window_reviews  # noqa: E402

BASE_A2_RECALL = 0.4299  # nx-fsrs2's measured (a2) value, as fixed in the criteria


def verdict(ok):
    return "met" if ok else "lower than expected"


def pairs_of(reviews):
    return [(rv[2], rv[3]) for rv in reviews]


def main():
    data = json.loads((ROOT / "bench" / "data" / "review_sim2.json").read_text(encoding="utf-8"))
    threshold = data["due_threshold"]
    fit_first, fit_last = 0, 99
    eval_first, eval_last = 100, 199

    raw = simulate(data, FSRSDueFirstScheduler(threshold))
    train = pairs_of(window_reviews(raw["reviews"], fit_first, fit_last))
    test = pairs_of(window_reviews(raw["reviews"], eval_first, eval_last))

    iso = isotonic_fit(train)
    hist = histogram_fit(train)
    platt = platt_fit(train)
    methods = [
        ("raw FSRS (baseline)", None, None),
        ("(i) isotonic (PAV)", isotonic_predict, iso),
        ("(ii) histogram, 10 bins", histogram_predict, hist),
        ("(iii) Platt scaling", platt_predict, platt),
    ]

    print(f"dataset: {len(data['items'])} items, {data['n_runs']} runs, budget {data['budget']}/run, "
          f"seed {data['seed']}; scheduler (a2) FSRS due-first, threshold {threshold}")
    print(f"fit: reviews in runs {fit_first}..{fit_last} (n = {len(train)}, pass rate "
          f"{sum(y for _, y in train) / len(train):.3f}); evaluate: runs {eval_first}..{eval_last} "
          f"(n = {len(test)}, pass rate {sum(y for _, y in test) / len(test):.3f})")
    print(f"Platt fit: a = {platt[0]:.4f}, b = {platt[1]:.4f}")
    print()
    print("| method | calibration error, test (100..199) | Brier, test | "
          "calibration error, in-sample (0..99) | Brier, in-sample |")
    print("|---|---|---|---|---|")
    scores = {}
    for name, predict, model in methods:
        t = test if predict is None else apply_map(predict, model, test)
        s = train if predict is None else apply_map(predict, model, train)
        ce_t, _ = calibration_error(t)
        ce_s, _ = calibration_error(s)
        scores[name] = (ce_t, brier(t), ce_s, brier(s))
        print(f"| {name} | {ce_t:.4f} | {brier(t):.4f} | {ce_s:.4f} | {brier(s):.4f} |")
    print()

    print("Isotonic map (fitted on runs 0..99), by raw predicted R bin:")
    print()
    print("| raw R bin | train reviews | train pass rate | test reviews | test pass rate "
          "| mean mapped R on test | abs diff (test) |")
    print("|---|---|---|---|---|---|---|")
    for b in range(10):
        lo, hi = b / 10, (b + 1) / 10
        tr = [(p, y) for p, y in train if min(int(p * 10), 9) == b]
        te = [(p, y) for p, y in test if min(int(p * 10), 9) == b]
        if not tr and not te:
            continue
        tr_rate = f"{sum(y for _, y in tr) / len(tr):.3f}" if tr else "-"
        if te:
            te_rate = sum(y for _, y in te) / len(te)
            mapped = sum(isotonic_predict(iso, p) for p, _ in te) / len(te)
            te_text = f"{len(te)} | {te_rate:.3f} | {mapped:.3f} | {abs(mapped - te_rate):.3f}"
        else:
            te_text = "0 | - | - | -"
        print(f"| {lo:.1f}-{hi:.1f} | {len(tr)} | {tr_rate} | {te_text} |")
    print()

    loop = RecalibratedDueFirstScheduler(eval_first, isotonic_predict, iso, threshold)
    closed = simulate(data, loop)
    same_prefix = window_reviews(closed["reviews"], fit_first, fit_last) == window_reviews(
        raw["reviews"], fit_first, fit_last)
    raw_recall = mean_recall(raw["recall"], eval_first, eval_last)
    loop_recall = mean_recall(closed["recall"], eval_first, eval_last)
    loop_window = window_reviews(closed["reviews"], eval_first, eval_last)
    raw_window = window_reviews(raw["reviews"], eval_first, eval_last)
    loop_mapped = [(isotonic_predict(iso, p), y) for _, _, p, y in loop_window]
    loop_ce = calibration_error(loop_mapped)[0] if loop_mapped else float("nan")
    print("Closed loop (runs 0..99 raw FSRS due-first; runs 100..199 due rule on isotonic R, map frozen):")
    print()
    print("| scheduler | mean true recall 100..199 | reviews in window | pass rate in window "
          "| calibration error in window (isotonic R) |")
    print("|---|---|---|---|---|")
    print(f"| raw FSRS due-first (a2, rerun) | {raw_recall:.4f} | {len(raw_window)} | "
          f"{sum(rv[3] for rv in raw_window) / len(raw_window):.3f} | - |")
    rate = sum(rv[3] for rv in loop_window) / len(loop_window) if loop_window else float("nan")
    print(f"| recalibrated due-first | {loop_recall:.4f} | {len(loop_window)} | {rate:.3f} | {loop_ce:.4f} |")
    print(f"runs 0..99 reviews identical to raw rerun: {same_prefix}")
    print()

    raw_name = methods[0][0]
    raw_brier = scores[raw_name][1]
    rows = []
    for idx, (name, _, _) in enumerate(methods[1:], start=1):
        ce_t, br_t, _, _ = scores[name]
        tag = "" if idx == 1 else " (report)"
        num1 = "1" if idx == 1 else f"1{'-ii' if idx == 2 else '-iii'}"
        num2 = "2" if idx == 1 else f"2{'-ii' if idx == 2 else '-iii'}"
        rows.append((num1, f"{name} calibration error (test) <= 0.1{tag}", f"{ce_t:.4f}", "<= 0.1",
                     verdict(ce_t <= 0.1)))
        rows.append((num2, f"{name} Brier (test) <= raw Brier - 0.01{tag}",
                     f"{br_t:.4f} (raw {raw_brier:.4f}, diff {br_t - raw_brier:+.4f})",
                     f"<= {raw_brier - 0.01:.4f}", verdict(br_t <= raw_brier - 0.01)))
    rows.sort(key=lambda r: r[0])
    target3 = BASE_A2_RECALL - 0.01
    rows.append(("3", "closed loop: mean true recall 100..199 >= base a2 (0.4299) - 0.01",
                 f"{loop_recall:.4f}", f">= {target3:.4f}", verdict(loop_recall >= target3)))
    print("| # | criterion | measured | target | verdict |")
    print("|---|---|---|---|---|")
    for row in rows:
        print("| " + " | ".join(row) + " |")


if __name__ == "__main__":
    main()
