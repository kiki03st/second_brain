"""Benchmark for calc-conflict. Run from the repo root: python bench/conflict.py"""

import json
import pathlib
import sys
from statistics import mean

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain.calc.conflict import (  # noqa: E402
    baseline_detected,
    case_activations,
    conflict_score,
    detected,
    evc_raise,
    next_theta_fixed,
    roc_auc,
    spearman,
)
from brain.calc.ddm import similarity, simulate_trial  # noqa: E402

DATA = ROOT / "bench" / "data"


def verdict(ok):
    return "met" if ok else "lower than expected"


def fmt(x):
    return "undefined" if x is None else f"{x:.3f}"


def main():
    d = json.loads((DATA / "conflict_cases.json").read_text(encoding="utf-8"))
    cases = d["cases"]
    sim = d["simulation"]
    evc = d["evc"]
    g = evc["delta_grid"]
    n_grid = int(round((g["stop"] - g["start"]) / g["step"]))
    grid = [round(g["start"] + k * g["step"], 10) for k in range(n_grid + 1)]

    print("## Cases")
    print(f"{len(cases)} cases ({sum(c['label'] == 'close' for c in cases)} close)")
    print()
    print("| id | label | stakes | act A | act B | conflict | detected | v | EVC raise |")
    print("|---|---|---|---|---|---|---|---|---|")
    scores, labels, stakes, raises, det = [], [], [], [], []
    for c in cases:
        a, b = case_activations(c["runs"], c["A"], c["B"])
        sc = conflict_score(a, b)
        diffs = [similarity(r, c["A"]) - similarity(r, c["B"]) for r in c["runs"]]
        delta, _ = evc_raise(diffs, c["stakes"], evc["theta0"], evc["c"], grid, evc["s_floor"])
        v = abs(sum(diffs) / len(diffs))
        scores.append(sc)
        labels.append(c["label"] == "close")
        stakes.append(c["stakes"])
        raises.append(delta)
        det.append(detected(sc))
        print(
            f"| {c['id']} | {c['label']} | {c['stakes']} | {a:.3f} | {b:.3f} | {sc:.3f} | "
            f"{detected(sc)} | {v:.3f} | {delta:.2f} |"
        )
    print()
    auc = roc_auc(scores, labels)
    auc_base = roc_auc([1.0 if baseline_detected(False) else 0.0 for _ in cases], labels)
    tp = sum(x and y for x, y in zip(det, labels))
    fp = sum(x and not y for x, y in zip(det, labels))
    print(f"ROC AUC conflict score: {fmt(auc)}; baseline (human mark only, none given): {fmt(auc_base)}")
    print(f"At threshold 0.25: {tp}/{sum(labels)} close detected, {fp}/{len(labels) - sum(labels)} clear detected")
    print()

    print("## Simulated pairs")
    rows = {"hard": [], "easy": []}
    for i in range(sim["pairs"]):
        kind = "hard" if i % 2 == 0 else "easy"
        v = sim[f"{kind}_drift"]
        probe = simulate_trial(v, sim["sigma"], sim["base_theta"], 2 * i, sim["max_steps"], sim["base_input"])
        sc = conflict_score(probe.total_a, probe.total_b)
        hit = detected(sc)
        plain = simulate_trial(v, sim["sigma"], sim["base_theta"], 2 * i + 1, sim["max_steps"], sim["base_input"])
        th = next_theta_fixed(sim["base_theta"], sim["fixed_raise"], hit)
        adj = simulate_trial(v, sim["sigma"], th, 2 * i + 1, sim["max_steps"], sim["base_input"])
        rows[kind].append((sc, hit, plain, adj))
    print()
    print("| drift | pairs | mean probe conflict | detected | follow acc no adj | follow acc adj | steps no adj | steps adj |")
    print("|---|---|---|---|---|---|---|---|")
    allhit = []
    for kind in ("hard", "easy"):
        rs = rows[kind]
        hits = [r for r in rs if r[1]]
        allhit += hits
        if hits:
            a0 = mean(r[2].choice == "A" for r in hits)
            a1 = mean(r[3].choice == "A" for r in hits)
            s0 = mean(r[2].steps for r in hits)
            s1 = mean(r[3].steps for r in hits)
            nums = f"{a0:.4f} | {a1:.4f} | {s0:.2f} | {s1:.2f}"
        else:
            nums = "- | - | - | -"
        print(
            f"| {sim[kind + '_drift']} | {len(rs)} | {mean(r[0] for r in rs):.3f} | {len(hits)} | {nums} |"
        )
    if allhit:
        acc0 = mean(r[2].choice == "A" for r in allhit)
        acc1 = mean(r[3].choice == "A" for r in allhit)
        st0 = mean(r[2].steps for r in allhit)
        st1 = mean(r[3].steps for r in allhit)
        print(f"| all detected | | | {len(allhit)} | {acc0:.4f} | {acc1:.4f} | {st0:.2f} | {st1:.2f} |")
    print()

    rho = spearman(stakes, raises)
    dz = [i for i, x in enumerate(det) if x]
    rho_det = spearman([stakes[i] for i in dz], [raises[i] for i in dz])
    rho_fixed = spearman(stakes, [sim["fixed_raise"]] * len(stakes))
    print("## EVC")
    print(f"Spearman rho(stakes, EVC raise), all {len(cases)} cases: {fmt(rho)}")
    print(f"Spearman rho, detected cases only ({len(dz)}): {fmt(rho_det)}")
    print(f"Spearman rho, fixed raise: {fmt(rho_fixed)} (constant raise; 0 by construction)")
    print()

    c1 = auc is not None and auc >= 0.8
    c2 = bool(allhit) and acc1 - acc0 >= 0.05 and st1 > st0
    c3 = rho is not None and rho > 0.5
    print("## Criteria")
    print()
    print("| # | criterion | number | verdict |")
    print("|---|---|---|---|")
    print(f"| 1 | ROC AUC close vs clear >= 0.8 | {fmt(auc)} (baseline {fmt(auc_base)}) | {verdict(c1)} |")
    if allhit:
        print(
            f"| 2 | after detected conflict: accuracy +0.05 vs no adjustment, more steps | "
            f"{acc1:.4f} - {acc0:.4f} = {acc1 - acc0:+.4f}; steps {st0:.2f} -> {st1:.2f} | {verdict(c2)} |"
        )
    else:
        print("| 2 | after detected conflict | no conflict detected | not measurable |")
    print(f"| 3 | EVC: Spearman rho(stakes, raise) > 0.5 | {fmt(rho)} | {verdict(c3)} |")


if __name__ == "__main__":
    main()
