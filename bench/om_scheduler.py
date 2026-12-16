"""MemOS working-memory monitor vs ACT-R and the word-overlap baseline on wm_sequences.json.

Run from the repo root: python bench/om_scheduler.py

Mapping: each run's inputs, in order, are that run's retrieved list; the run's goal words give the
goal keywords (Kiwi nouns). The probe is one more monitor step with an empty retrieved list and the
probe goal (or, for a cue probe, the cue words) as keywords; active = in the monitor after it.
"""

import json
import sys
from pathlib import Path

from kiwipiepy import Kiwi

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain.calc import actr  # noqa: E402
from brain.calc import om_scheduler as om  # noqa: E402


def main() -> None:
    data = json.loads((ROOT / "bench" / "data" / "wm_sequences.json").read_text(encoding="utf-8"))
    seqs = data["sequences"]
    kiwi = Kiwi()

    def tokenize(text: str):
        return [(t.form, t.tag) for t in kiwi.tokenize(text)]

    def kw(words):
        return om.goal_keywords(words, tokenize)

    rows = []
    n = s_ok = a_ok = b_ok = nostep_ok = 0
    n_cue = cue_s = cue_a = cue_b = 0
    by_kind: dict[str, list[int]] = {}
    no_kw_goals = []
    for seq in seqs:
        items = seq["items"]
        texts = {i: " ".join(w) for i, w in items.items()}
        runs = [(r["inputs"], kw(r["goal"])) for r in seq["runs"]]
        before = om.run(runs, texts)
        p = seq["probe"]
        pk = kw(p["goal"])
        if not pk:
            no_kw_goals.append((seq["id"], "probe", p["goal"]))
        after = om.step(before, [], pk, texts)
        got = om.states(after, items)
        nostep = om.states(before, items)
        act = actr.probe(items, [r["inputs"] for r in seq["runs"]], p["goal"])
        base = actr.baseline_probe(items, p["goal"])
        for item, want in p["expected"].items():
            n += 1
            s_ok += got[item] == want
            a_ok += act[item][1] == want
            b_ok += base[item] == want
            nostep_ok += nostep[item] == want
            k = by_kind.setdefault(seq["kind"], [0, 0, 0, 0])
            k[0] += 1
            k[1] += got[item] == want
            k[2] += act[item][1] == want
            k[3] += base[item] == want
            imp = om.importance(before[item]) if item in before else None
            rows.append((seq["id"], "probe", item, want, imp, got[item], act[item][1], base[item]))
        for cue in p["cues"]:
            item = cue["item"]
            ck = kw(cue["cue"])
            if not ck:
                no_kw_goals.append((seq["id"], "cue", cue["cue"]))
            st = om.states(om.step(before, [], ck, texts), [item])[item]
            ast = actr.probe(items, [r["inputs"] for r in seq["runs"]], cue["cue"])[item][1]
            bst = actr.baseline_state(items[item], cue["cue"])
            n_cue += 1
            cue_s += st == om.ACTIVE
            cue_a += ast == actr.ACTIVE
            cue_b += bst == actr.ACTIVE
            imp = om.importance(before[item]) if item in before else None
            rows.append((seq["id"], "cue:" + "+".join(cue["cue"]), item, "active", imp, st, ast,
                         bst))

    def mark(got, want):
        return got if got == want else got + " x"

    print(f"dataset: {len(seqs)} sequences, {n} labelled probe items "
          f"({sum(1 for r in rows if r[1] == 'probe' and r[3] == 'active')} active), "
          f"{n_cue} cue probes")
    print()
    print("| seq | probe | item | expected | importance before probe | scheduler | ACT-R | "
          "baseline |")
    print("|---|---|---|---|---|---|---|---|")
    for sid, kind, item, want, imp, st, ast, bst in rows:
        i = "absent" if imp is None else f"{imp:.4f}"
        print(f"| {sid} | {kind} | {item} | {want} | {i} | {mark(st, want)} | "
              f"{mark(ast, want)} | {mark(bst, want)} |")
    print()
    print("| kind | items | scheduler acc | ACT-R acc | baseline acc |")
    print("|---|---|---|---|---|")
    for kind, (cnt, s, a, b) in by_kind.items():
        print(f"| {kind} | {cnt} | {s / cnt:.3f} | {a / cnt:.3f} | {b / cnt:.3f} |")
    print()
    acc_s, acc_a, acc_b = s_ok / n, a_ok / n, b_ok / n
    r_s, r_a, r_b = cue_s / n_cue, cue_a / n_cue, cue_b / n_cue
    n_active = sum(1 for r in rows if r[1] == "probe" and r[3] == "active")
    print("| measure | scheduler | ACT-R (re-run) | baseline (re-run) |")
    print("|---|---|---|---|")
    print(f"| state accuracy ({n} items) | {acc_s:.3f} ({s_ok}/{n}) | {acc_a:.3f} ({a_ok}/{n}) | "
          f"{acc_b:.3f} ({b_ok}/{n}) |")
    print(f"| reactivation on cues ({n_cue}) | {r_s:.3f} ({cue_s}/{n_cue}) | "
          f"{r_a:.3f} ({cue_a}/{n_cue}) | {r_b:.3f} ({cue_b}/{n_cue}) |")
    print(f"| reference: call every item active | {n_active / n:.3f} ({n_active}/{n}) | | |")
    print(f"| sensitivity: no probe step (monitor after last run) | "
          f"{nostep_ok / n:.3f} ({nostep_ok}/{n}) | | |")
    print(f"| goals/cues with no Kiwi noun | {len(no_kw_goals)}: "
          f"{'; '.join(f'{s} {k} {g}' for s, k, g in no_kw_goals) or '-'} | | |")
    print()
    d1 = acc_s - acc_b
    d2 = acc_s - acc_a
    v1 = "met" if d1 >= 0.15 else "lower than expected"
    v2 = "met" if d2 >= -0.05 else "lower than expected"
    v3 = "met" if r_s >= 0.9 else "lower than expected"
    print(f"criterion 1 (accuracy >= baseline + 0.15): {acc_s:.3f} vs {acc_b:.3f}, "
          f"{d1:+.3f} -> {v1}")
    print(f"criterion 2 (accuracy >= ACT-R - 0.05): {acc_s:.3f} vs {acc_a:.3f}, {d2:+.3f} -> {v2}")
    print(f"criterion 3 (reactivation on cues >= 0.9): {r_s:.3f} -> {v3}")


if __name__ == "__main__":
    main()
