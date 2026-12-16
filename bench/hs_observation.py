"""Benchmark: rule-based fact consolidation into observations against raw facts.

Run from the repo root: python bench/hs_observation.py
Data: bench/data/facts.json (from bench/data/gen_facts.py), bench/data/episodes.json and
bench/data/dedup_pairs.json. Criteria: docs/bench/hs_criteria.md, branch hs-observation.
"""

import json
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from brain.calc import hs_observation as ho  # noqa: E402


def load(name):
    with open(os.path.join(ROOT, "bench", "data", name), encoding="utf-8") as f:
        return json.load(f)


def verdict(ok):
    return "met" if ok else "lower than expected"


def main():
    data = load("facts.json")
    facts = data["facts"]  # true run order
    by_id = {f["id"]: f for f in facts}
    shuffled = [by_id[i] for i in data["shuffled_arrival"]]
    expected = {(o["subject"], o["attribute"]): o for o in data["observations"]}

    # 1. per-fact effect in run order
    _, effects = ho.consolidate(facts)
    ok1 = [e == f["expected_effect"] for e, f in zip(effects, facts)]
    acc1 = sum(ok1) / len(ok1)
    per_effect = Counter()
    per_effect_ok = Counter()
    for e, f in zip(effects, facts):
        per_effect[f["expected_effect"]] += 1
        per_effect_ok[f["expected_effect"]] += e == f["expected_effect"]

    # 2. current value on the shuffled arrival, against the raw-fact baseline
    obs_shuf, effects_shuf = ho.consolidate(shuffled)
    obs_run, _ = ho.consolidate(facts)
    keys = sorted(expected)
    cur_ok = sum(ho.current_value(obs_shuf, *k) == expected[k]["value"] for k in keys)
    base_ok = sum(ho.baseline_current_value(shuffled, *k) == expected[k]["value"] for k in keys)
    acc_cur = cur_ok / len(keys)
    acc_base = base_ok / len(keys)
    base_run_ok = sum(ho.baseline_current_value(facts, *k) == expected[k]["value"] for k in keys)

    # extras, no criterion: whole observation equal to the generator's, and order independence
    fields = ("value", "ended", "ended_run", "proof_count", "first_run", "last_run", "history")
    v_shuf, v_run = ho.views(obs_shuf), ho.views(obs_run)
    full_ok = sum(all(v_shuf[k][f] == expected[k][f] for f in fields) for k in keys)
    ended_ok = sum(v_shuf[k]["ended"] == expected[k]["ended"] for k in keys)
    same_views = v_shuf == v_run
    shuf_effect_agree = sum(e == by_id[f["id"]]["expected_effect"]
                            for e, f in zip(effects_shuf, shuffled)) / len(shuffled)

    # 3. stored items
    ratio = len(obs_shuf) / len(shuffled)

    # 4. text dedup over all pairs of the 60 episodes
    eps = load("episodes.json")["episodes"]
    texts = {e["id"]: e["text"] for e in eps}
    truth = [tuple(p) for p in load("dedup_pairs.json")["positive_pairs"]]
    pred = ho.duplicate_pairs(texts, 0.6)
    prec, rec = ho.precision_recall(pred, truth)
    n_pairs = len(texts) * (len(texts) - 1) // 2
    pair_j = {tuple(p): ho.jaccard(ho.char_bigrams(texts[p[0]]), ho.char_bigrams(texts[p[1]]))
              for p in truth}
    fp = sorted(set(pred) - {tuple(sorted(p)) for p in truth})

    print(f"facts {len(facts)}, keys {len(keys)}, episodes {len(texts)} ({n_pairs} pairs)")
    print()
    print("| measure | value |")
    print("|---|---|")
    print(f"| effect accuracy, run order | {acc1:.4f} ({sum(ok1)}/{len(ok1)}) |")
    for e in ho.EFFECTS:
        print(f"|   {e} | {per_effect_ok[e]}/{per_effect[e]} |")
    print(f"| effect labels on shuffled arrival equal to run-order labels (no criterion) "
          f"| {shuf_effect_agree:.4f} |")
    print(f"| current value, shuffled arrival: observations | {acc_cur:.4f} ({cur_ok}/{len(keys)}) |")
    print(f"| current value, shuffled arrival: baseline (2-gram best fact) "
          f"| {acc_base:.4f} ({base_ok}/{len(keys)}) |")
    print(f"| current value, run-order arrival: baseline (no criterion) "
          f"| {base_run_ok / len(keys):.4f} ({base_run_ok}/{len(keys)}) |")
    print(f"| ended flag, shuffled arrival (no criterion) | {ended_ok}/{len(keys)} |")
    print(f"| whole observation equal to expected (no criterion) | {full_ok}/{len(keys)} |")
    print(f"| observations equal for run-order and shuffled arrival | {same_views} |")
    print(f"| stored items: observations / raw facts | {len(obs_shuf)}/{len(shuffled)} = {ratio:.4f} |")
    print(f"| text dedup predicted pairs | {len(pred)} |")
    print(f"| text dedup precision | {prec:.4f} |")
    print(f"| text dedup recall | {rec:.4f} |")
    for p in truth:
        print(f"|   Jaccard {p[0]}-{p[1]} | {pair_j[p]:.4f} |")
    for p in fp:
        j = ho.jaccard(ho.char_bigrams(texts[p[0]]), ho.char_bigrams(texts[p[1]]))
        print(f"|   false positive {p[0]}-{p[1]} | {j:.4f} |")
    print()
    c1 = acc1 >= 0.95
    c2 = acc_cur >= acc_base + 0.3 and acc_cur >= 0.95
    c3 = ratio <= 0.30
    c4 = prec >= 0.9 and rec >= 0.8
    print("| criterion | number | verdict |")
    print("|---|---|---|")
    print(f"| 1. effect accuracy >= 0.95, run order | {acc1:.4f} | {verdict(c1)} |")
    print(f"| 2. current value >= baseline + 0.3 and >= 0.95, shuffled | "
          f"{acc_cur:.4f} vs {acc_base:.4f} | {verdict(c2)} |")
    print(f"| 3. observations <= 30% of raw facts | {ratio:.4f} | {verdict(c3)} |")
    print(f"| 4. dedup precision >= 0.9 and recall >= 0.8 | P {prec:.4f} R {rec:.4f} | {verdict(c4)} |")


if __name__ == "__main__":
    main()
