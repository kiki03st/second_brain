"""Benchmark: Kiwi soft-match similarity with a contrast veto against token Jaccard >= 0.75.

Run from the repo root: python bench/nx_contrast.py
Criteria are judged on bench/data/dupes2.json (held out); the base's dupes.json is also reported.
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kiwipiepy import Kiwi  # noqa: E402

from brain.calc import nx_contrast  # noqa: E402

LABELS = ["exact", "paraphrase", "near", "unrelated"]


def load(name):
    with open(os.path.join(ROOT, "bench", "data", name), encoding="utf-8") as f:
        return json.load(f)["pairs"]


def rate(rows, pred):
    return sum(1 for r in rows if pred(r)) / len(rows) if rows else 0.0


def verdict(ok):
    return "met" if ok else "lower than expected"


def evaluate(pairs, kiwi, sim):
    rows = []
    for p in pairs:
        res = nx_contrast.decide(p["a"], p["b"], kiwi, sim)
        rows.append({
            "id": p["id"], "label": p["label"], "sub": p.get("sub", ""), "note": p["note"],
            "score": res["score"], "veto": res["veto"],
            "act": res["action"] == nx_contrast.MERGED,
            "soft": nx_contrast.soft_only_action(res) == nx_contrast.MERGED,
            "base": nx_contrast.baseline_decide(p["a"], p["b"], kiwi) != "keep",
        })
    return rows


def groups(rows):
    out = [(lab, [r for r in rows if r["label"] == lab]) for lab in LABELS]
    subs = sorted({(r["label"], r["sub"]) for r in rows if r["sub"] and r["sub"] != r["label"]})
    out += [(f"{lab}/{sub}", [r for r in rows if r["label"] == lab and r["sub"] == sub])
            for lab, sub in subs]
    return out


def table(rows):
    print("| group | n | method merge | soft only merge | baseline merge | vetoed "
          "| mean soft score |")
    print("|---|---|---|---|---|---|---|")
    for name, rs in groups(rows):
        if not rs:
            continue
        print(f"| {name} | {len(rs)} | {rate(rs, lambda r: r['act']):.3f} "
              f"| {rate(rs, lambda r: r['soft']):.3f} | {rate(rs, lambda r: r['base']):.3f} "
              f"| {sum(1 for r in rs if r['veto'])} "
              f"| {sum(r['score'] for r in rs) / len(rs):.3f} |")


def main():
    kiwi = Kiwi()
    sim = nx_contrast.kiwi_similarity(kiwi)

    rows = evaluate(load("dupes2.json"), kiwi, sim)
    print(f"dupes2.json (held out): pairs={len(rows)} "
          + " ".join(f"{lab}={sum(1 for r in rows if r['label'] == lab)}" for lab in LABELS))
    print()
    table(rows)
    print()

    near = [r for r in rows if r["label"] == "near"]
    para = [r for r in rows if r["label"] == "paraphrase"]
    syn = [r for r in para if r["sub"] == "synonym"]
    near_fm = rate(near, lambda r: r["act"])
    para_rec = rate(para, lambda r: r["act"])
    syn_rec = rate(syn, lambda r: r["act"])
    syn_base = rate(syn, lambda r: r["base"])

    print("| criterion | expected | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1. near-but-different false merge rate | <= 0.1 | {near_fm:.3f} "
          f"| {verdict(near_fm <= 0.1)} |")
    print(f"| 2. paraphrase recall | >= 0.6 | {para_rec:.3f} | {verdict(para_rec >= 0.6)} |")
    print(f"| 3. synonym-paraphrase recall | >= baseline + 0.3 = {syn_base + 0.3:.3f} "
          f"| {syn_rec:.3f} (baseline {syn_base:.3f}) | {verdict(syn_rec >= syn_base + 0.3)} |")
    print()
    print(f"extra (no criterion): exact recall {rate([r for r in rows if r['label'] == 'exact'], lambda r: r['act']):.3f}; "
          f"unrelated false merge {rate([r for r in rows if r['label'] == 'unrelated'], lambda r: r['act']):.3f}; "
          f"baseline near false merge {rate(near, lambda r: r['base']):.3f}; "
          f"baseline paraphrase recall {rate(para, lambda r: r['base']):.3f}")
    print()

    print("near pairs merged by the method (id, sub, soft score, note):")
    for r in near:
        if r["act"]:
            print(f"  {r['id']} {r['sub']} {r['score']:.3f} {r['note']}")
    print()
    print("near pairs saved by the veto (score >= 0.8) (id, veto, note):")
    for r in near:
        if r["soft"] and r["veto"]:
            print(f"  {r['id']} {r['veto']} {r['score']:.3f} {r['note']}")
    print()
    print("paraphrases kept apart by the method (id, sub, soft score, veto, note):")
    for r in para:
        if not r["act"]:
            print(f"  {r['id']} {r['sub']} {r['score']:.3f} {r['veto']} {r['note']}")
    print()
    print("other pairs merged wrongly or kept apart (id, label, soft score, veto):")
    for r in rows:
        if (r["label"] == "unrelated" and r["act"]) or (r["label"] == "exact" and not r["act"]):
            print(f"  {r['id']} {r['label']} {r['score']:.3f} {r['veto']} {r['note']}")
    print()

    old = evaluate(load("dupes.json"), kiwi, sim)
    print(f"dupes.json (base set, not held out): pairs={len(old)}")
    print()
    table(old)


if __name__ == "__main__":
    main()
