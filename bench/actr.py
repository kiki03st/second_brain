"""ACT-R activation vs the word-overlap baseline on bench/data/wm_sequences.json.

Run from the repo root: python bench/actr.py
"""

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain.calc import actr  # noqa: E402


def main() -> None:
    data = json.loads((ROOT / "bench" / "data" / "wm_sequences.json").read_text(encoding="utf-8"))
    seqs = data["sequences"]

    rows = []
    a_ok = b_ok = n = 0
    cue_a = cue_b = n_cue = 0
    erased = 0
    max_gap = 0.0
    on_tau = strict_ok = 0
    by_kind: dict[str, list[int]] = {}
    for seq in seqs:
        items = seq["items"]
        runs = [r["inputs"] for r in seq["runs"]]
        p = seq["probe"]
        got = actr.probe(items, runs, p["goal"])
        base = actr.baseline_probe(items, p["goal"])
        erased += len(set(items) - set(got))
        for item, want in p["expected"].items():
            act, st = got[item]
            max_gap = max(max_gap, abs(act.base + act.spread - act.total))
            n += 1
            a_ok += st == want
            b_ok += base[item] == want
            k = by_kind.setdefault(seq["kind"], [0, 0, 0])
            k[0] += 1
            k[1] += st == want
            k[2] += base[item] == want
            rows.append((seq["id"], "probe", item, want, act, st, base[item]))
            if act.total == actr.TAU:
                on_tau += 1
                strict_ok += (actr.LATENT == want)
            else:
                strict_ok += st == want
        for cue in p["cues"]:
            item = cue["item"]
            act, st = actr.probe(items, runs, cue["cue"])[item]
            bst = actr.baseline_state(items[item], cue["cue"])
            n_cue += 1
            cue_a += st == actr.ACTIVE
            cue_b += bst == actr.ACTIVE
            rows.append((seq["id"], "cue:" + "+".join(cue["cue"]), item, "active", act, st, bst))

    def f(x: float) -> str:
        return "-inf" if x == -math.inf else f"{x:+.3f}"

    print(f"dataset: {len(seqs)} sequences, {n} labelled probe items, {n_cue} cue probes")
    print()
    print("| seq | probe | item | expected | base | spread | total | ACT-R | baseline |")
    print("|---|---|---|---|---|---|---|---|---|")
    for sid, kind, item, want, act, st, bst in rows:
        mark_a = "" if st == want else " x"
        mark_b = "" if bst == want else " x"
        print(f"| {sid} | {kind} | {item} | {want} | {f(act.base)} | {f(act.spread)} | "
              f"{f(act.total)} | {st}{mark_a} | {bst}{mark_b} |")
    print()
    print("| kind | items | ACT-R acc | baseline acc |")
    print("|---|---|---|---|")
    for kind, (cnt, a, b) in by_kind.items():
        print(f"| {kind} | {cnt} | {a / cnt:.3f} | {b / cnt:.3f} |")
    print()
    acc_a, acc_b = a_ok / n, b_ok / n
    react_a, react_b = cue_a / n_cue, cue_b / n_cue
    print("| measure | ACT-R | baseline |")
    print("|---|---|---|")
    print(f"| state accuracy ({n} items) | {acc_a:.3f} ({a_ok}/{n}) | {acc_b:.3f} ({b_ok}/{n}) |")
    print(f"| reactivation on cues ({n_cue}) | {react_a:.3f} ({cue_a}/{n_cue}) | "
          f"{react_b:.3f} ({cue_b}/{n_cue}) |")
    print(f"| items erased at probe | {erased} | 0 |")
    print(f"| max abs(base + spread - total) | {max_gap:.1e} | n/a |")
    print(f"| sensitivity: items with A exactly == tau | {on_tau} | n/a |")
    print(f"| sensitivity: state accuracy if active needs A > tau | {strict_ok / n:.3f} "
          f"({strict_ok}/{n}) | {acc_b:.3f} |")
    print()
    diff = acc_a - acc_b
    v1 = "met" if diff >= 0.15 else "lower than expected"
    v2 = "met" if react_a >= 0.9 and erased == 0 else "lower than expected"
    v3 = "met" if max_gap < 1e-12 else "lower than expected"
    print(f"criterion 1 (ACT-R accuracy - baseline >= 0.15): {diff:+.3f} -> {v1}")
    print(f"criterion 2 (reactivation >= 0.9, none erased): {react_a:.3f}, erased {erased} -> {v2}")
    print(f"criterion 3 (parts returned and sum to total): max gap {max_gap:.1e} -> {v3}")


if __name__ == "__main__":
    main()
