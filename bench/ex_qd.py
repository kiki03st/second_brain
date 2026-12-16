"""Benchmark for branch ex-qd: MAP-Elites vs random search vs restarted hill climbing on an NK landscape.

Run from the repo root: python bench/ex_qd.py
"""

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain.calc.ex_qd import (  # noqa: E402
    archive_stats,
    exhaustive_cell_optima,
    hill_climb,
    map_elites,
    nk_fitness,
    random_search,
)

N_CELLS = 121


def main():
    data = json.loads((ROOT / "bench" / "data" / "nk.json").read_text(encoding="utf-8"))
    n, k, tables, budget = data["N"], data["K"], data["tables"], data["budget"]

    def fitness(x):
        return nk_fitness(x, tables, k)

    methods = [
        ("MAP-Elites", lambda s: map_elites(fitness, n, budget, s)),
        ("random", lambda s: random_search(fitness, n, budget, s)),
        ("hill-climb", lambda s: hill_climb(fitness, n, budget, s)),
    ]
    optima = exhaustive_cell_optima(tables, n, k)
    opt_qd = sum(optima.values())
    opt_max = max(optima.values())

    rows = {name: [] for name, _ in methods}
    archives = {name: [] for name, _ in methods}
    print(f"NK landscape N={n} K={k}, budget {budget} evaluations per method per seed, {len(data['run_seeds'])} seeds")
    print(f"exhaustive reference (all 2^{n} solutions): {len(optima)} feasible cells, "
          f"optimal QD-score {opt_qd:.3f}, global max {opt_max:.4f}")
    print()
    print("per seed: coverage / QD-score / max fitness")
    header = f"{'seed':>11} | " + " | ".join(f"{name:^26}" for name, _ in methods)
    print(header)
    for seed in data["run_seeds"]:
        cells = []
        for name, run in methods:
            archive, evals = run(seed)
            assert evals == budget, (name, evals)
            stats = archive_stats(archive, N_CELLS)
            rows[name].append(stats)
            archives[name].append(archive)
            cells.append(f"{stats[0]:.3f} {stats[1]:7.3f} {stats[2]:.4f}")
        print(f"{seed:>11} | " + " | ".join(f"{c:^26}" for c in cells))
    print()

    mean = {name: tuple(statistics.mean(r[i] for r in rows[name]) for i in range(3)) for name in rows}
    print(f"{'method':<11} {'coverage':>9} {'QD-score':>9} {'max fit':>8} {'QD/opt':>7} {'gap to cell opt':>16} {'hits global max':>16}")
    for name in rows:
        gaps = []
        hits = 0
        for archive in archives[name]:
            gaps.append(statistics.mean(optima[c] - f for c, (f, _) in archive.items()))
            hits += max(f for f, _ in archive.values()) >= opt_max - 1e-12
        print(f"{name:<11} {mean[name][0]:9.3f} {mean[name][1]:9.3f} {mean[name][2]:8.4f} "
              f"{mean[name][1] / opt_qd:7.3f} {statistics.mean(gaps):16.4f} {hits:>13}/{len(archives[name])}")
    print()

    # Same-cell comparison: QD-score over only the cells both archives filled (separates quality from coverage).
    print("QD-score over cells filled by both MAP-Elites and the baseline (mean over seeds):")
    for base in ("random", "hill-climb"):
        me_sum, b_sum, shared = [], [], []
        for a_me, a_b in zip(archives["MAP-Elites"], archives[base]):
            common = set(a_me) & set(a_b)
            shared.append(len(common))
            me_sum.append(sum(a_me[c][0] for c in common))
            b_sum.append(sum(a_b[c][0] for c in common))
        print(f"  vs {base:<10}: shared cells {statistics.mean(shared):6.1f}, "
              f"MAP-Elites {statistics.mean(me_sum):7.3f}, {base} {statistics.mean(b_sum):7.3f}, "
              f"ratio {statistics.mean(me_sum) / statistics.mean(b_sum):.3f}")
    print()

    me, rs, hc = mean["MAP-Elites"], mean["random"], mean["hill-climb"]
    crit = [
        ("1", "MAP-Elites QD >= 1.2 x random QD", me[1] / rs[1], ">= 1.2", me[1] >= 1.2 * rs[1]),
        ("2", "MAP-Elites QD >= 1.2 x hill-climb QD", me[1] / hc[1], ">= 1.2", me[1] >= 1.2 * hc[1]),
        ("3", "MAP-Elites max >= hill-climb max - 0.02", me[2] - hc[2], ">= -0.02", me[2] >= hc[2] - 0.02),
    ]
    print(f"{'#':<2} {'criterion':<42} {'measured':>9} {'target':>8}  verdict")
    for num, text, value, target, ok in crit:
        print(f"{num:<2} {text:<42} {value:9.4f} {target:>8}  {'met' if ok else 'lower than expected'}")


if __name__ == "__main__":
    main()
