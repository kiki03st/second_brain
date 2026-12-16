"""Benchmark for branch nx-hopfield: modern Hopfield and HDC recall of traces vs field counting.

Run from the repo root: python bench/nx_hopfield.py
Data: bench/data/traces.json. Criteria: docs/bench/nx_criteria.md (branch nx-hopfield).
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from brain.calc.nx_hopfield import (  # noqa: E402
    baseline_recall,
    dots,
    hdc_codebook,
    hdc_encode,
    hdc_recall,
    hdc_store_recover,
    hdc_superpose,
    hdc_trace_ids,
    hopfield_encode,
    hopfield_recall,
    softmax,
    top2_gap,
)

DIM = 10000
CODEBOOK_SEED = 1
TRACE_ID_SEED = 2
STORE_NS = (10, 25, 50, 100, 200)
BLEND_GAP = 0.05


def main():
    data = json.loads((ROOT / "bench" / "data" / "traces.json").read_text(encoding="utf-8"))
    fields, vocab = data["fields"], data["vocab"]
    stored = [tuple(t[f] for f in fields) for t in data["stored"]]
    patterns = [hopfield_encode(dict(zip(fields, t)), vocab, fields) for t in stored]
    book = hdc_codebook(vocab, fields, DIM, CODEBOOK_SEED)
    memory = [hdc_encode(dict(zip(fields, t)), book, fields) for t in stored]

    methods = {
        "baseline (count)": lambda cue: baseline_recall(stored, cue, fields),
        "Hopfield beta 8": lambda cue: hopfield_recall(patterns, hopfield_encode(cue, vocab, fields), 8)[0],
        "Hopfield beta 1": lambda cue: hopfield_recall(patterns, hopfield_encode(cue, vocab, fields), 1)[0],
        "HDC item memory": lambda cue: hdc_recall(memory, hdc_encode(cue, book, fields), DIM),
    }
    sets = ["partial", "noisy", "ambiguous"]
    acc = {}
    noisy_by = {}
    for name, recall in methods.items():
        for s in sets:
            hits = [recall(q["cue"]) in q["answer"] for q in data[s]]
            acc[name, s] = sum(hits) / len(hits)
            if s == "noisy":
                for label in ("unique", "tied", "lost"):
                    sub = [h for h, q in zip(hits, data[s]) if q["difficulty"] == label]
                    noisy_by[name, label] = (sum(sub), len(sub))

    print(f"Dataset: {len(stored)} stored traces; cues: "
          + ", ".join(f"{len(data[s])} {s}" for s in sets) + f". HDC D = {DIM}.")
    print()
    print("Accuracy (answer is the source trace; ambiguous: either trace of the pair)")
    print()
    print("| method | partial | noisy | ambiguous |")
    print("|---|---|---|---|")
    for name in methods:
        print(f"| {name} | " + " | ".join(f"{acc[name, s]:.3f}" for s in sets) + " |")
    print()
    print("Noisy cues by difficulty label (correct / count)")
    print()
    print("| method | unique | tied | lost |")
    print("|---|---|---|---|")
    for name in methods:
        print(f"| {name} | " + " | ".join(
            f"{noisy_by[name, lab][0]}/{noisy_by[name, lab][1]}" for lab in ("unique", "tied", "lost")) + " |")
    print()

    ids = hdc_trace_ids(len(stored), DIM, TRACE_ID_SEED)
    region = fields.index("region")
    store_acc = {}
    for n in STORE_NS:
        store = hdc_superpose(memory[:n], ids[:n])
        ok = sum(hdc_store_recover(store, ids[i], "region", book, vocab) == stored[i][region] for i in range(n))
        store_acc[n] = ok / n
    print("Single-vector HDC store: region recovered after unbinding trace id and field")
    print()
    print("| N | " + " | ".join(str(n) for n in STORE_NS) + " |")
    print("|---|" + "---|" * len(STORE_NS))
    print("| accuracy | " + " | ".join(f"{store_acc[n]:.3f}" for n in STORE_NS) + " |")
    print()

    blend = {}
    for beta in (1, 8):
        gaps = [top2_gap(patterns, hopfield_recall(patterns, hopfield_encode(q["cue"], vocab, fields), beta)[1])
                for q in data["ambiguous"]]
        blend[beta] = sum(g < BLEND_GAP for g in gaps) / len(gaps)
    print("Supplementary (not a criterion): Hopfield beta 8 accuracy after 1, 2, 3 update steps, and the")
    print("mean softmax weight on the source trace at the first step")
    print()
    print("| set | 1 step | 2 steps | 3 steps | mean first-step weight on source |")
    print("|---|---|---|---|---|")
    for s in ("partial", "noisy"):
        row = []
        for it in (1, 2, 3):
            hits = [hopfield_recall(patterns, hopfield_encode(q["cue"], vocab, fields), 8, it)[0] in q["answer"]
                    for q in data[s]]
            row.append(f"{sum(hits) / len(hits):.3f}")
        weights = [softmax(dots(patterns, hopfield_encode(q["cue"], vocab, fields)), 8)[q["answer"][0]]
                   for q in data[s]]
        print(f"| {s} | " + " | ".join(row) + f" | {sum(weights) / len(weights):.3f} |")
    print()

    print(f"Ambiguous cues: share of final Hopfield states whose top-2 dot products differ by < {BLEND_GAP}")
    print()
    print(f"| beta 1 | {blend[1]:.3f} |")
    print(f"| beta 8 | {blend[8]:.3f} |")
    print()

    base_p, base_n = acc["baseline (count)", "partial"], acc["baseline (count)", "noisy"]
    hop_p, hop_n = acc["Hopfield beta 8", "partial"], acc["Hopfield beta 8", "noisy"]
    hdc_p = acc["HDC item memory", "partial"]

    def verdict(ok):
        return "met" if ok else "lower than expected"

    print("Verdicts")
    print()
    c1 = all(a >= 0.95 and a >= base_p - 0.02 for a in (hop_p, hdc_p))
    print(f"1. partial cues: Hopfield beta 8 {hop_p:.3f}, HDC {hdc_p:.3f}; need each >= 0.95 and "
          f">= baseline {base_p:.3f} - 0.02 = {base_p - 0.02:.3f}: {verdict(c1)}")
    c2 = hop_n >= base_n - 0.02
    print(f"2. noisy cues: Hopfield beta 8 {hop_n:.3f}; need >= baseline {base_n:.3f} - 0.02 = "
          f"{base_n - 0.02:.3f}: {verdict(c2)}")
    c3 = store_acc[50] >= 0.9
    print(f"3. single-vector HDC store at N = 50: {store_acc[50]:.3f}; need >= 0.9: {verdict(c3)}")
    print(f"4. ambiguous cues, beta 1: blend share {blend[1]:.3f}; predicted >= 0.5, report only: "
          + ("prediction held (weakness confirmed)" if blend[1] >= 0.5 else "prediction did not hold"))


if __name__ == "__main__":
    main()
