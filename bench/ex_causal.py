"""Benchmark: causal-graph adjustment against the naive conditional difference (ex-causal).

Run from the repo root: python bench/ex_causal.py
Criteria: docs/bench/ex_criteria.md, branch ex-causal.
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from brain.calc import ex_causal as m  # noqa: E402

N_BOOT = 200
BOOT_SEED = 7


def load():
    with open(os.path.join(ROOT, "bench", "data", "causal.json"), encoding="utf-8") as f:
        return json.load(f)


def fmt(v):
    return "-" if v is None else f"{v:+.4f}"


def run_case(case, edges, latents, nodes=()):
    x, y, rows, cols = case["treatment"], case["outcome"], case["samples"], case["columns"]
    res = m.causal_effect(edges, latents, rows, cols, x, y, nodes)
    naive = m.naive_difference(rows, cols, x, y)
    se = se_naive = None
    if res["ate"] is not None:
        se = m.bootstrap_se(rows, cols, lambda r, c: m.estimate_ate(r, c, x, y, res["kind"],
                                                                    res["set"]), N_BOOT, BOOT_SEED)
    se_naive = m.bootstrap_se(rows, cols, lambda r, c: m.naive_difference(r, c, x, y),
                              N_BOOT, BOOT_SEED)
    return {"kind": res["kind"], "set": res["set"], "est": res["ate"], "naive": naive,
            "se": se, "se_naive": se_naive}


def verdict(ok):
    return "met" if ok else "lower than expected"


def main():
    data = load()["cases"]
    for c in data.values():  # the stored ATE must match the CPTs
        assert abs(m.exact_ate(c["cpts"], c["treatment"], c["outcome"]) - c["ate"]) < 1e-5

    results = {k: run_case(c, c["edges"], c["latents"]) for k, c in data.items()}
    a = data["A"]
    pc = m.learn_pc(a["samples"], a["columns"], 0.01)
    results["A-PC"] = run_case(a, pc["dag"], [], nodes=a["columns"])

    print("ex-causal: n = 5000 samples per case; ATE exact from the CPTs; SE = bootstrap "
          f"({N_BOOT} resamples, seed {BOOT_SEED})")
    print()
    print("| case | graph | identification | set | ATE | method | method err | method SE "
          "| naive | naive err | naive SE |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for key in ("A", "B", "C", "D", "A-PC"):
        c = data[key.split("-")[0]]
        r = results[key]
        err = None if r["est"] is None else abs(r["est"] - c["ate"])
        r["err"] = err
        r["naive_err"] = abs(r["naive"] - c["ate"])
        graph = "PC-learned" if key == "A-PC" else "true"
        sset = "-" if r["set"] is None else "{" + ", ".join(r["set"]) + "}"
        print(f"| {key[0]} | {graph} | {r['kind']} | {sset} | {c['ate']:+.4f} | {fmt(r['est'])} "
              f"| {'-' if err is None else f'{err:.4f}'} | "
              f"{'-' if r['se'] is None else f'{r['se']:.4f}'} | {r['naive']:+.4f} | "
              f"{r['naive_err']:.4f} | {r['se_naive']:.4f} |")

    print()
    print("PC on case A (chi-square, significance 0.01, variant orig):")
    print(f"  skeleton:          {pc['skeleton']}")
    print(f"  PDAG directed:     {pc['directed']}")
    print(f"  PDAG undirected:   {pc['undirected']}")
    print(f"  DAG used:          {pc['dag']}")
    cmp = m.compare_edges(a["edges"], pc["dag"])
    print(f"  vs true DAG ({len(a['edges'])} edges): correct {len(cmp['correct'])}, "
          f"reversed {len(cmp['reversed'])}, missing {len(cmp['missing'])}, "
          f"extra {len(cmp['extra'])}")
    print(f"  missing: {cmp['missing']}")

    rA, rB, rC, rD, rP = (results[k] for k in ("A", "B", "C", "D", "A-PC"))
    crit = [
        ("1. A true DAG: err <= 0.03 and <= naive err / 2",
         f"err {rA['err']:.4f}, naive err / 2 {rA['naive_err'] / 2:.4f}",
         rA["err"] <= 0.03 and rA["err"] <= rA["naive_err"] / 2),
        ("2. C: err <= 0.04", f"err {rC['err']:.4f}", rC["err"] <= 0.04),
        ("3. B: reports not identifiable", f"reported: {rB['kind']}",
         rB["kind"] == m.NOT_IDENTIFIABLE and rB["est"] is None),
        ("4. D: method and naive err <= 0.03",
         f"method {rD['err']:.4f}, naive {rD['naive_err']:.4f}",
         rD["err"] <= 0.03 and rD["naive_err"] <= 0.03),
        ("5. A PC-learned DAG: err <= 0.05",
         "not identifiable" if rP["err"] is None else f"err {rP['err']:.4f}",
         rP["err"] is not None and rP["err"] <= 0.05),
    ]
    print()
    print("| criterion | number | verdict |")
    print("|---|---|---|")
    for name, num, ok in crit:
        print(f"| {name} | {num} | {verdict(ok)} |")


if __name__ == "__main__":
    main()
