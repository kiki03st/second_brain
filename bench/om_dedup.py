"""Benchmark: exact-hash + Kiwi token Jaccard dedup against character 2-gram Jaccard.

Run from the repo root: python bench/om_dedup.py
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kiwipiepy import Kiwi  # noqa: E402

from brain.calc import baseline, om_dedup  # noqa: E402

LABELS = ["exact", "paraphrase", "near", "unrelated"]


def load():
    with open(os.path.join(ROOT, "bench", "data", "dupes.json"), encoding="utf-8") as f:
        return json.load(f)["pairs"]


def rate(rows, pred):
    return sum(1 for r in rows if pred(r)) / len(rows) if rows else 0.0


def verdict(ok):
    return "met" if ok else "lower than expected"


def main():
    pairs = load()
    kiwi = Kiwi()
    rows = []
    for p in pairs:
        ta, tb = om_dedup.content_tokens(p["a"], kiwi), om_dedup.content_tokens(p["b"], kiwi)
        rows.append({
            "id": p["id"], "label": p["label"], "note": p["note"],
            "act": om_dedup.decide(p["a"], p["b"], kiwi),
            "jac": om_dedup.token_jaccard(ta, tb),
            "base": om_dedup.baseline_decide(p["a"], p["b"]),
            "bjac": baseline.jaccard(baseline.char_bigrams(p["a"]), baseline.char_bigrams(p["b"])),
        })
    by = {lab: [r for r in rows if r["label"] == lab] for lab in LABELS}

    print(f"pairs={len(rows)} " + " ".join(f"{lab}={len(by[lab])}" for lab in LABELS))
    print()
    print("| label | n | duplicate | supersede | merge | keep | any merge | base merge "
          "| mean token J | mean 2-gram J |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for lab in LABELS:
        rs = by[lab]
        c = {a: sum(1 for r in rs if r["act"] == a) for a in
             (om_dedup.DUPLICATE, om_dedup.SUPERSEDE, om_dedup.MERGE, om_dedup.KEEP)}
        print(f"| {lab} | {len(rs)} | {c['duplicate']} | {c['supersede']} | {c['merge']} "
              f"| {c['keep']} | {rate(rs, lambda r: r['act'] != 'keep'):.3f} "
              f"| {rate(rs, lambda r: r['base'] == 'merge'):.3f} "
              f"| {sum(r['jac'] for r in rs) / len(rs):.3f} "
              f"| {sum(r['bjac'] for r in rs) / len(rs):.3f} |")
    print()

    pred_dup = [r for r in rows if r["act"] == om_dedup.DUPLICATE]
    tp = sum(1 for r in pred_dup if r["label"] == "exact")
    prec = tp / len(pred_dup) if pred_dup else 0.0
    rec = tp / len(by["exact"])
    near_fm = rate(by["near"], lambda r: r["act"] != om_dedup.KEEP)
    para_rec = rate(by["paraphrase"], lambda r: r["act"] != om_dedup.KEEP)
    base_near_fm = rate(by["near"], lambda r: r["base"] == om_dedup.MERGE)
    unrel_fm = rate(by["unrelated"], lambda r: r["act"] != om_dedup.KEEP)
    base_para = rate(by["paraphrase"], lambda r: r["base"] == om_dedup.MERGE)

    print("| criterion | expected | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1. exact duplicates precision / recall | 1.0 / 1.0 | {prec:.3f} / {rec:.3f} "
          f"| {verdict(prec == 1.0 and rec == 1.0)} |")
    print(f"| 2. near-but-different false merge rate | <= 0.1 | {near_fm:.3f} "
          f"| {verdict(near_fm <= 0.1)} |")
    print(f"| 3. paraphrase recall (merge or supersede) | >= 0.5 | {para_rec:.3f} "
          f"| {verdict(para_rec >= 0.5)} |")
    print(f"| 4. baseline false merge rate on near | >= 0.3 | {base_near_fm:.3f} "
          f"| {verdict(base_near_fm >= 0.3)} |")
    print()
    print(f"extra (no criterion): unrelated false merge rate {unrel_fm:.3f}; "
          f"baseline paraphrase recall {base_para:.3f}")
    print()

    print("near pairs merged by the method (id, action, token J, note):")
    for r in by["near"]:
        if r["act"] != om_dedup.KEEP:
            print(f"  {r['id']} {r['act']} {r['jac']:.3f} {r['note']}")
    print()
    print("near pairs merged by the baseline (id, 2-gram J, note):")
    for r in by["near"]:
        if r["base"] == om_dedup.MERGE:
            print(f"  {r['id']} {r['bjac']:.3f} {r['note']}")
    print()
    print("paraphrases kept apart by the method (id, token J, note):")
    for r in by["paraphrase"]:
        if r["act"] == om_dedup.KEEP:
            print(f"  {r['id']} {r['jac']:.3f} {r['note']}")
    print()
    print("unrelated pairs merged by either (id, action, base):")
    for r in by["unrelated"]:
        if r["act"] != om_dedup.KEEP or r["base"] == om_dedup.MERGE:
            print(f"  {r['id']} {r['act']} {r['base']} {r['note']}")


if __name__ == "__main__":
    main()
