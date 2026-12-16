"""calc-td benchmark: TD(0) against Rescorla-Wagner on the chains of bench/data/td_chains.json.

Run from the repo root: python bench/td.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain.calc.td import ALPHA, GAMMA, train  # noqa: E402


def load() -> dict[str, dict]:
    data = json.loads((ROOT / "bench" / "data" / "td_chains.json").read_text(encoding="utf-8"))
    return {c["name"]: c for c in data["chains"]}


def verdict(ok: bool) -> str:
    return "met" if ok else "lower than expected"


def main() -> None:
    chains = load()
    runs = {}
    for name, chain in chains.items():
        cues = [c["id"] for c in chain["cues"]]
        runs[name] = {rule: train(rule, cues, chain["rewards"]) for rule in ("td", "rw")}

    print(f"# calc-td benchmark (alpha={ALPHA}, gamma={GAMMA}, terminal V=0)")
    print()
    print("## Values after the last repetition")
    print()
    print("| chain | reps | rule | " + "values |")
    print("|---|---|---|---|")
    for name, chain in chains.items():
        cues = [c["id"] for c in chain["cues"]]
        for rule in ("td", "rw"):
            v = runs[name][rule][-1].values
            vals = ", ".join(f"{c}={v[c]:.6f}" for c in cues)
            print(f"| {name} | {len(chain['rewards'])} | {rule} | {vals} |")
    print()

    # Learning curve of V(A) and the reward-step error on the reward chain.
    reward_td = runs["reward"]["td"]
    reward_rw = runs["reward"]["rw"]
    print("## reward chain: V(A) and reward-step delta by repetition (TD)")
    print()
    print("| rep | TD V(A) | TD V(B) | TD V(C) | RW V(A) | RW V(C) | TD delta at reward |")
    print("|---|---|---|---|---|---|---|")
    for i in (1, 2, 3, 5, 10, 15, 20, 25, 30, 40, 50):
        t, r = reward_td[i - 1], reward_rw[i - 1]
        print(f"| {i} | {t.values['A']:.4f} | {t.values['B']:.4f} | {t.values['C']:.4f} | "
              f"{r.values['A']:.4f} | {r.values['C']:.4f} | {t.deltas[-1]:.6f} |")
    first_a = next((i + 1 for i, s in enumerate(reward_td) if s.values["A"] > 0.5), None)
    print()
    print(f"first repetition with TD V(A) > 0.5: {first_a}")
    print()

    # Extinction: the last cue of the extinction chain plays the role of C.
    ext = chains["extinction"]
    last = ext["cues"][-1]["id"]
    removal = ext["rewards"].index(0.0)  # index of the first unrewarded repetition
    ext_td = runs["extinction"]["td"]
    print(f"## extinction chain: TD V({last}) after reward removal (removed from rep {removal + 1})")
    print()
    first = ext["cues"][0]["id"]
    print(f"| reps after removal | TD V({last}) | RW V({last}) | TD V({first}) |")
    print("|---|---|---|---|")
    for k in range(0, 11):
        t, r = ext_td[removal - 1 + k], runs["extinction"]["rw"][removal - 1 + k]
        print(f"| {k} | {t.values[last]:.6f} | {r.values[last]:.6f} | {t.values[first]:.6f} |")
    below = next((k for k in range(1, len(ext_td) - removal + 1)
                  if ext_td[removal - 1 + k].values[last] < 0.1), None)
    print()
    print(f"repetitions after removal until TD V({last}) < 0.1: {below}")
    below_first = next((k for k in range(1, len(ext_td) - removal + 1)
                        if ext_td[removal - 1 + k].values[first] < 0.1), None)
    print(f"repetitions after removal until TD V({first}) < 0.1: {below_first}")
    print()

    # Criteria.
    td_a = reward_td[49].values["A"]
    rw_a = reward_rw[49].values["A"]
    c1 = td_a > 0.5 and rw_a == 0.0
    ctrl_max = max(abs(v) for rule in ("td", "rw") for s in runs["control"][rule] for v in s.values.values())
    c2 = ctrl_max == 0.0
    c3 = below is not None and below <= 10
    last5 = [abs(s.deltas[-1]) for s in reward_td[-5:]]
    mean5 = sum(last5) / len(last5)
    first5 = sum(abs(s.deltas[-1]) for s in reward_td[:5]) / 5
    c4 = mean5 < 0.05 and mean5 < first5
    single_same = all(t.values == r.values for t, r in zip(runs["single"]["td"], runs["single"]["rw"]))

    print("## Criteria")
    print()
    print("| # | criterion | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1 | after 50 reps TD V(A) > 0.5 and RW V(A) == 0 | TD V(A)={td_a:.6f}, RW V(A)={rw_a:.6f} | {verdict(c1)} |")
    print(f"| 2 | control chain stays at V = 0 under both | max abs(V) over all reps, both rules = {ctrl_max:.6f} | {verdict(c2)} |")
    print(f"| 3 | after removal TD V({last}) < 0.1 within 10 reps | {below} reps | {verdict(c3)} |")
    print(f"| 4 | reward-step abs(delta) shrinks, last 5 mean < 0.05 | first 5 mean={first5:.6f}, last 5 mean={mean5:.2e} | {verdict(c4)} |")
    print()
    print(f"extra (no criterion): single-cue chain, TD values equal RW values at every rep: {single_same}")


if __name__ == "__main__":
    main()
