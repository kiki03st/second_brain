"""Benchmark: MinHash / MinHashLSH against exact character 2-gram Jaccard.

Run from the repo root: python bench/minhash.py
"""

import json
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "bench", "data"))

from gen_large import generate, probes  # noqa: E402

from brain.calc import minhash as mh  # noqa: E402

NUM_PERM, SEED, THRESHOLD = 128, 1, 0.5


def all_pairs_exact(texts):
    sets = [mh.char_bigrams(t) for t in texts]
    n = len(sets)
    return {(i, j): mh.decide(mh.jaccard(sets[i], sets[j]), THRESHOLD)
            for i in range(n) for j in range(i + 1, n)}


def all_pairs_minhash(texts, perms):
    sigs = [mh.signature(mh.char_bigrams(t), perms, NUM_PERM, SEED) for t in texts]
    n = len(sigs)
    return {(i, j): mh.decide(mh.estimate(sigs[i], sigs[j]), THRESHOLD)
            for i in range(n) for j in range(i + 1, n)}


def timed(fn, runs):
    out, ts = None, []
    for _ in range(runs):
        t0 = time.perf_counter()
        out = fn()
        ts.append(time.perf_counter() - t0)
    return out, statistics.median(ts)


def main():
    with open(os.path.join(ROOT, "bench", "data", "episodes.json"), encoding="utf-8") as f:
        texts = [e["text"] for e in json.load(f)["episodes"]]
    perms = mh.permutations(NUM_PERM, SEED)

    # 1 and 2: all pairs of the 60 shared episodes.
    exact, t_exact = timed(lambda: all_pairs_exact(texts), 20)
    est, t_mh = timed(lambda: all_pairs_minhash(texts, perms), 20)
    pairs = len(exact)
    agree = sum(1 for k in exact if exact[k] == est[k])
    flagged = [k for k in exact if exact[k] != "distinct" or est[k] != "distinct"]
    agree_flagged = sum(1 for k in flagged if exact[k] == est[k])
    counts_exact = {d: sum(1 for v in exact.values() if v == d) for d in ("distinct", "separate", "identical")}
    counts_est = {d: sum(1 for v in est.values() if v == d) for d in ("distinct", "separate", "identical")}
    print(f"small scale: {len(texts)} episodes, {pairs} pairs, threshold {THRESHOLD}, "
          f"{NUM_PERM} permutations, seed {SEED}")
    print()
    print("| measure | exact | minhash |")
    print("|---|---|---|")
    for d in ("distinct", "separate", "identical"):
        print(f"| pairs decided {d} | {counts_exact[d]} | {counts_est[d]} |")
    print(f"| all-pairs time, median of 20 (ms) | {t_exact * 1000:.2f} | {t_mh * 1000:.2f} |")
    print(f"agreement on all pairs: {agree}/{pairs} = {agree / pairs:.4f}")
    print(f"agreement on pairs either method flags as not distinct: {agree_flagged}/{len(flagged)}"
          f" = {agree_flagged / len(flagged) if flagged else float('nan'):.4f}")
    print()

    # 3: 20,000 generated episodes, 100 probes.
    t0 = time.perf_counter()
    items = generate(texts)
    t_gen = time.perf_counter() - t0
    probe_ids = probes(len(items))

    t0 = time.perf_counter()
    sets = [mh.char_bigrams(t) for t in items]
    t_sets = time.perf_counter() - t0

    t0 = time.perf_counter()
    truth = {p: mh.exact_near_duplicates(sets, sets[p], THRESHOLD, exclude=p) for p in probe_ids}
    t_brute = time.perf_counter() - t0

    t0 = time.perf_counter()
    sigs = [mh.signature(s, perms, NUM_PERM, SEED) for s in sets]
    t_sigs = time.perf_counter() - t0
    t0 = time.perf_counter()
    lsh = mh.build_lsh(sigs, THRESHOLD, NUM_PERM)
    t_lsh_build = time.perf_counter() - t0

    t0 = time.perf_counter()
    found = {p: mh.lsh_near_duplicates(lsh, sigs[p], sets, sets[p], THRESHOLD, exclude=p) for p in probe_ids}
    t_lsh_query = time.perf_counter() - t0
    cand = sum(len(lsh.query(sigs[p])) - 1 for p in probe_ids)

    true_pairs = sum(len(v) for v in truth.values())
    hit = sum(len(set(found[p]) & set(truth[p])) for p in probe_ids)
    recall = hit / true_pairs if true_pairs else float("nan")
    speed_query = t_brute / t_lsh_query
    lsh_total = t_sigs + t_lsh_build + t_lsh_query
    speed_total = t_brute / lsh_total
    print(f"large scale: {len(items)} generated episodes (generated in {t_gen:.2f} s), "
          f"{len(probe_ids)} probes, true pairs (exact J >= {THRESHOLD}) = {true_pairs}, "
          f"LSH candidates checked = {cand}")
    print()
    print("| step | seconds |")
    print("|---|---|")
    print(f"| 2-gram sets for all items (shared by both) | {t_sets:.3f} |")
    print(f"| brute force: exact Jaccard, 100 probes x {len(items)} | {t_brute:.3f} |")
    print(f"| MinHash signatures for all items | {t_sigs:.3f} |")
    print(f"| LSH index build | {t_lsh_build:.3f} |")
    print(f"| LSH query + exact check of candidates, 100 probes | {t_lsh_query:.3f} |")
    print(f"speedup, query phase only (brute / LSH query): {speed_query:.1f}x")
    print(f"speedup, LSH including signatures and index (brute / all LSH steps): {speed_total:.2f}x")
    print(f"recall of true pairs: {hit}/{true_pairs} = {recall:.4f}")
    print()

    def verdict(ok):
        return "met" if ok else "lower than expected"

    print("| # | criterion | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1 | agreement with exact on all pairs >= 95% | {agree / pairs:.4f} ({agree}/{pairs}) "
          f"| {verdict(agree / pairs >= 0.95)} |")
    ratio = t_exact / t_mh
    print(f"| 2 | small scale: exact within 2x of minhash or faster | exact {t_exact * 1000:.2f} ms, "
          f"minhash {t_mh * 1000:.2f} ms (exact/minhash = {ratio:.3f}) | {verdict(t_exact <= 2 * t_mh)} |")
    print(f"| 3a | large scale: LSH >= 10x faster, query phase | {speed_query:.1f}x "
          f"| {verdict(speed_query >= 10)} |")
    print(f"| 3b | large scale: LSH >= 10x faster, including signatures and index | {speed_total:.2f}x "
          f"| {verdict(speed_total >= 10)} |")
    print(f"| 3c | large scale: recall of true >= 0.5 pairs >= 0.9 | {recall:.4f} | {verdict(recall >= 0.9)} |")


if __name__ == "__main__":
    main()
