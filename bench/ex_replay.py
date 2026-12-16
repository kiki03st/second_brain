"""Benchmark: Mattar-Daw prioritized replay against prioritized sweeping, uniform replay and no
replay in Sutton's Dyna maze with a goal move (ex-replay).

Run from the repo root: python bench/ex_replay.py
Criteria: docs/bench/ex_criteria.md, branch ex-replay.
"""

import json
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from brain.calc import ex_replay as m  # noqa: E402

METHODS = ("md", "ps", "uniform", "none")
NAMES = {"md": "(a) Mattar-Daw gain x need", "ps": "(b) prioritized sweeping",
         "uniform": "(c) uniform (Dyna-Q)", "none": "(d) no replay"}
TIMING_REPEATS = 5


def load():
    with open(os.path.join(ROOT, "bench", "data", "replay_maze.json"), encoding="utf-8") as f:
        return json.load(f)


def setup(data):
    mz = data["maze"]
    maze = m.make_maze(mz["rows"], mz["cols"], mz["walls"], mz["start"], mz["actions"],
                       mz["action_order"])
    phases = [(p["goal"][0] * mz["cols"] + p["goal"][1], p["episodes"]) for p in data["phases"]]
    return maze, phases


def kwargs(data):
    ag, mz = data["agent"], data["maze"]
    return {"alpha": ag["alpha"], "gamma": ag["gamma"], "beta": ag["inverse_temperature"],
            "n_replay": ag["replay_per_step"], "ps_threshold": ag["ps_threshold"],
            "reward_goal": mz["reward_goal"], "reward_step": mz["reward_step"]}


def verdict(ok):
    return "met" if ok else "lower than expected"


def main():
    data = load()
    maze, phases = setup(data)
    kw = kwargs(data)
    n_a = phases[0][1]
    seeds = data["run_seeds"]

    res = {meth: [m.run(maze, phases, meth, sd, **kw) for sd in seeds] for meth in METHODS}
    cum_a = {k: [sum(r["steps"][:n_a]) for r in v] for k, v in res.items()}
    cum_b = {k: [sum(r["steps"][n_a:]) for r in v] for k, v in res.items()}
    mean_a = {k: statistics.mean(v) for k, v in cum_a.items()}
    mean_b = {k: statistics.mean(v) for k, v in cum_b.items()}

    print(f"Dyna maze {maze['rows']}x{maze['cols']}, phase A {phases[0][1]} episodes, "
          f"phase B {phases[1][1]} episodes (goal moved), {len(seeds)} seeds, "
          f"{kw['n_replay']} replay updates per real step")
    print()
    print("| method | cum. steps A (mean) | min..max over seeds | cum. steps B (mean) "
          "| min..max over seeds | backups made / slots | truncated episodes |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for k in METHODS:
        bk = sum(r["backups"] for r in res[k])
        sl = sum(r["slots"] for r in res[k])
        tr = sum(r["truncated"] for r in res[k])
        print(f"| {NAMES[k]} | {mean_a[k]:.1f} | {min(cum_a[k])}..{max(cum_a[k])} "
              f"| {mean_b[k]:.1f} | {min(cum_b[k])}..{max(cum_b[k])} | {bk}/{sl} | {tr} |")
    print()

    # steps per episode, mean over seeds, at selected episodes
    eps = [0, 1, 2, 4, 9, 19, 29, 49, 50, 51, 52, 54, 59, 69, 79]
    print("Steps per episode (mean over seeds); episodes numbered from 1, 51+ is phase B")
    print()
    print("| episode | " + " | ".join(NAMES[k] for k in METHODS) + " |")
    print("|---:|" + "---:|" * len(METHODS))
    for e in eps:
        row = [statistics.mean(r["steps"][e] for r in res[k]) for k in METHODS]
        print(f"| {e + 1} | " + " | ".join(f"{x:.1f}" for x in row) + " |")
    print()

    # per-seed comparison
    win_a_c = sum(a <= 0.8 * c for a, c in zip(cum_a["md"], cum_a["uniform"]))
    win_a_b = sum(a <= b for a, b in zip(cum_a["md"], cum_a["ps"]))
    win_b_c = sum(a <= 0.8 * c for a, c in zip(cum_b["md"], cum_b["uniform"]))
    print(f"Per seed: (a) <= 0.8 x (c) in phase A on {win_a_c}/{len(seeds)} seeds; "
          f"(a) <= (b) in phase A on {win_a_b}/{len(seeds)}; "
          f"(a) <= 0.8 x (c) in phase B on {win_b_c}/{len(seeds)}")
    print()

    # diagnostic: how converged are the values, how sharp is the policy (phase A prefixes;
    # a run over the first n episodes is exactly the prefix of the full run)
    print("Diagnostic after n phase-A episodes (mean over seeds): max |TD error| over remembered "
          "state-actions, share of them with |TD error| > 1e-4, mean over visited states of the "
          "softmax probability of the best action")
    print()
    print("| n | method | max abs TD | share abs TD > 1e-4 | mean max pi |")
    print("|---:|---|---:|---:|---:|")
    for n in (2, 5, n_a):
        for k in ("md", "ps", "uniform"):
            mx, share, pmax = [], [], []
            for sd in seeds:
                r = m.run(maze, [(phases[0][0], n)], k, sd, **kw)
                Q, mo = r["Q"], r["model"]
                known = [(int(s), int(a)) for s, a in zip(*mo["known"].nonzero())]
                td = [abs(m.backup_target(Q, mo, s, a, kw["gamma"]) - Q[s, a]) for s, a in known]
                mx.append(max(td))
                share.append(sum(x > 1e-4 for x in td) / len(td))
                visited = sorted({s for s, _ in known})
                pmax.append(float(m.softmax(Q[visited], kw["beta"]).max(axis=1).mean()))
            print(f"| {n} | {NAMES[k]} | {statistics.mean(mx):.4f} | {statistics.mean(share):.3f} "
                  f"| {statistics.mean(pmax):.3f} |")
    print()

    # timing (machine dependent): seed 0, whole sequence, repeated
    print(f"Wall time per replay decision (seed {seeds[0]}, whole sequence, median of "
          f"{TIMING_REPEATS} runs; machine dependent)")
    print()
    print("| method | per backup made (us) | per replay slot (us) |")
    print("|---|---:|---:|")
    for k in ("md", "ps"):
        per_b, per_s = [], []
        for _ in range(TIMING_REPEATS):
            r = m.run(maze, phases, k, seeds[0], clock=time.perf_counter, **kw)
            per_b.append(r["replay_time"] / max(r["backups"], 1) * 1e6)
            per_s.append(r["replay_time"] / r["slots"] * 1e6)
        print(f"| {NAMES[k]} | {statistics.median(per_b):.1f} | {statistics.median(per_s):.1f} |")
    print()

    c1 = mean_a["md"] <= 0.8 * mean_a["uniform"]
    c2 = mean_a["md"] <= mean_a["ps"]
    c3 = mean_b["md"] <= 0.8 * mean_b["uniform"]
    print("| criterion | measured | target | verdict |")
    print("|---|---:|---:|---|")
    print(f"| 1. (a) cum. steps A <= 0.8 x (c) | {mean_a['md']:.1f} "
          f"(ratio {mean_a['md'] / mean_a['uniform']:.3f}) | <= {0.8 * mean_a['uniform']:.1f} "
          f"| {verdict(c1)} |")
    print(f"| 2. (a) cum. steps A <= (b) | {mean_a['md']:.1f} "
          f"(ratio {mean_a['md'] / mean_a['ps']:.3f}) | <= {mean_a['ps']:.1f} | {verdict(c2)} |")
    print(f"| 3. (a) cum. steps B <= 0.8 x (c) | {mean_b['md']:.1f} "
          f"(ratio {mean_b['md'] / mean_b['uniform']:.3f}) | <= {0.8 * mean_b['uniform']:.1f} "
          f"| {verdict(c3)} |")


if __name__ == "__main__":
    main()
