"""nx-bandit benchmark: non-stationary Thompson sampling against stationary baselines.

Run from the repo root: python bench/nx_bandit.py
Data: bench/data/bandits.json (K = 5, T = 5000, 20 seeds per scenario S, A, D).
"""

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain.calc.nx_bandit import (  # noqa: E402
    discounted_ts, epsilon_greedy, ewa_greedy, means_abrupt, means_drift,
    means_stationary, run, sliding_window_ts, stationary_ts,
)


def mean_table(data: dict, scenario: str, inst: dict) -> list[list[float]]:
    t = data["T"]
    if scenario == "S":
        return means_stationary(inst["means"], t)
    if scenario == "A":
        return means_abrupt(inst["segment_means"], data["segment"], t)
    d = data["drift"]
    return means_drift(inst["phases"], d["center"], d["amplitude"], d["period"], t)


def verdict(ok: bool) -> str:
    return "met" if ok else "lower than expected"


def main() -> None:
    data = json.loads((ROOT / "bench" / "data" / "bandits.json").read_text(encoding="utf-8"))
    policies = {
        "dts": discounted_ts(), "swts": sliding_window_ts(), "ts": stationary_ts(),
        "eps": epsilon_greedy(), "ewa": ewa_greedy(),
    }
    regret = {}  # (scenario, key) -> list of per-seed regrets
    for scenario in ("S", "A", "D"):
        for inst in data["scenarios"][scenario]:
            table = mean_table(data, scenario, inst)
            for key, pol in policies.items():
                r = run(pol, table, inst["reward_seed"], inst["policy_seed"])
                regret.setdefault((scenario, key), []).append(r)

    m = {k: statistics.mean(v) for k, v in regret.items()}
    sd = {k: statistics.stdev(v) for k, v in regret.items()}
    n = data["n_seeds"]
    print(f"# nx-bandit benchmark (K={data['K']}, T={data['T']}, {n} seeds per scenario)")
    print()
    print("Mean dynamic regret over seeds (standard deviation across seeds in brackets)")
    print()
    print("| method | S stationary | A abrupt | D drift |")
    print("|---|---|---|---|")
    for key, pol in policies.items():
        cells = " | ".join(f"{m[(s, key)]:.1f} ({sd[(s, key)]:.1f})" for s in ("S", "A", "D"))
        print(f"| {pol.name} | {cells} |")
    print()

    rows = []
    for key in ("dts", "swts"):
        name = policies[key].name
        ratio = m[("A", key)] / m[("A", "ts")]
        rows.append((f"1. A: {name} <= 0.7 x stationary TS", f"ratio {ratio:.3f}", ratio <= 0.7))
    for key in ("dts", "swts"):
        name = policies[key].name
        a, b = m[("D", key)], m[("D", "eps")]
        rows.append((f"2. D: {name} <= epsilon-greedy", f"{a:.1f} vs {b:.1f} (ratio {a / b:.3f})", a <= b))
    for key in ("dts", "swts"):
        name = policies[key].name
        ratio = m[("S", key)] / m[("S", "ts")]
        rows.append((f"3. S: {name} <= 2.0 x stationary TS", f"ratio {ratio:.3f}", ratio <= 2.0))
    print("| criterion | number | verdict |")
    print("|---|---|---|")
    for label, number, ok in rows:
        print(f"| {label} | {number} | {verdict(ok)} |")
    print()
    print("Per-seed wins (method regret < baseline regret, same seed):")
    for s, key, base in (("A", "dts", "ts"), ("A", "swts", "ts"), ("D", "dts", "eps"),
                         ("D", "swts", "eps"), ("S", "dts", "ts"), ("S", "swts", "ts")):
        wins = sum(a < b for a, b in zip(regret[(s, key)], regret[(s, base)]))
        print(f"- {s}: {policies[key].name} vs {policies[base].name}: {wins}/{n}")


if __name__ == "__main__":
    main()
