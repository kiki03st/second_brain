"""Deterministic generator for bench/data/causal.json (branch ex-causal).

Four structural causal models over binary variables with Korean names. For each: the true DAG
(latent variables marked), the CPTs (P(var = 1 | parents)), treatment and outcome, the exact
ATE = P(Y=1|do(X=1)) - P(Y=1|do(X=0)) computed by enumeration from the CPTs, and n = 5000
observational samples of the observed variables (latents are not in the samples).

CPT entries are drawn uniformly in [0.1, 0.9]. Case A must have
|exact naive difference - ATE| >= 0.08 (the confounder must change the naive estimate); if a draw
fails, the CPTs are re-drawn from the next seed, and every attempt is recorded in the file.

Run from the repo root: python bench/data/gen_causal.py
"""

import itertools
import json
import pathlib

import numpy as np

SEED = 20261216
N_SAMPLES = 5000
CPT_LOW, CPT_HIGH = 0.1, 0.9
A_MIN_GAP = 0.08

# name: (edges, latents, treatment, outcome, seed offset)
CASES = {
    "A": {
        "description": "observed confounding (back door through 스트레스)",
        "edges": [["스트레스", "수면"], ["스트레스", "실수"], ["수면", "피로"],
                  ["피로", "실수"], ["카페인", "수면"]],
        "latents": [],
        "offset": 0,
    },
    "B": {
        "description": "hidden confounder U, not identifiable",
        "edges": [["U", "수면"], ["U", "실수"], ["수면", "실수"]],
        "latents": ["U"],
        "offset": 1000,
    },
    "C": {
        "description": "front door through 피로, hidden confounder U",
        "edges": [["U", "수면"], ["U", "실수"], ["수면", "피로"], ["피로", "실수"]],
        "latents": ["U"],
        "offset": 2000,
    },
    "D": {
        "description": "no confounding (control)",
        "edges": [["수면", "피로"], ["피로", "실수"], ["카페인", "피로"]],
        "latents": [],
        "offset": 3000,
    },
}
TREATMENT, OUTCOME = "수면", "실수"


def topo_order(edges):
    nodes = []
    for a, b in edges:
        for v in (a, b):
            if v not in nodes:
                nodes.append(v)
    parents = {v: [a for a, b in edges if b == v] for v in nodes}
    order = []
    while len(order) < len(nodes):
        for v in nodes:
            if v not in order and all(p in order for p in parents[v]):
                order.append(v)
    return order, parents


def draw_cpts(order, parents, rng):
    cpts = {}
    for v in order:
        table = {}
        for vals in itertools.product((0, 1), repeat=len(parents[v])):
            key = "".join(str(x) for x in vals)
            table[key] = round(float(rng.uniform(CPT_LOW, CPT_HIGH)), 4)
        cpts[v] = {"parents": parents[v], "p1": table}
    return cpts


def joint(order, cpts, do=None):
    """Exact joint distribution as {assignment tuple (in order): prob}."""
    do = do or {}
    out = {}
    for vals in itertools.product((0, 1), repeat=len(order)):
        a = dict(zip(order, vals))
        if any(a[k] != v for k, v in do.items()):
            continue
        p = 1.0
        for v in order:
            if v in do:
                continue
            key = "".join(str(a[q]) for q in cpts[v]["parents"])
            p1 = cpts[v]["p1"][key]
            p *= p1 if a[v] == 1 else 1 - p1
        out[vals] = p
    return out


def prob(dist, order, event, given=None):
    given = given or {}
    num = den = 0.0
    for vals, p in dist.items():
        a = dict(zip(order, vals))
        if all(a[k] == v for k, v in given.items()):
            den += p
            if all(a[k] == v for k, v in event.items()):
                num += p
    return num / den


def exact_effects(order, cpts):
    y1 = prob(joint(order, cpts, {TREATMENT: 1}), order, {OUTCOME: 1})
    y0 = prob(joint(order, cpts, {TREATMENT: 0}), order, {OUTCOME: 1})
    obs = joint(order, cpts)
    n1 = prob(obs, order, {OUTCOME: 1}, {TREATMENT: 1})
    n0 = prob(obs, order, {OUTCOME: 1}, {TREATMENT: 0})
    return y1 - y0, n1 - n0


def sample(order, cpts, n, rng):
    cols = {}
    for v in order:
        ps = cpts[v]["parents"]
        p1 = np.empty(n)
        if ps:
            keys = ["".join(str(int(cols[q][i])) for q in ps) for i in range(n)]
            p1[:] = [cpts[v]["p1"][k] for k in keys]
        else:
            p1[:] = cpts[v]["p1"][""]
        cols[v] = (rng.random(n) < p1).astype(int)
    return cols


def build_case(name, spec):
    order, parents = topo_order(spec["edges"])
    attempts = []
    seed = SEED + spec["offset"]
    while True:
        rng = np.random.default_rng(seed)
        cpts = draw_cpts(order, parents, rng)
        ate, naive = exact_effects(order, cpts)
        gap = abs(naive - ate)
        attempts.append({"seed": seed, "exact_naive_minus_ate": round(naive - ate, 6)})
        if name != "A" or gap >= A_MIN_GAP:
            break
        seed += 1
    cols = sample(order, cpts, N_SAMPLES, rng)
    observed = [v for v in order if v not in spec["latents"]]
    rows = [[int(cols[v][i]) for v in observed] for i in range(N_SAMPLES)]
    return {
        "description": spec["description"],
        "edges": spec["edges"],
        "latents": spec["latents"],
        "treatment": TREATMENT,
        "outcome": OUTCOME,
        "cpts": cpts,
        "cpt_seed": seed,
        "cpt_attempts": attempts,
        "ate": round(ate, 6),
        "exact_naive_difference": round(naive, 6),
        "n": N_SAMPLES,
        "columns": observed,
        "samples": rows,
    }


def main():
    data = {
        "generator": "bench/data/gen_causal.py",
        "seed": SEED,
        "note": ("Samples are drawn with numpy.random.default_rng(cpt_seed), continuing the same "
                 "generator after the CPT draw. Case A re-draw rule: |exact naive - ATE| >= 0.08."),
        "cases": {name: build_case(name, spec) for name, spec in CASES.items()},
    }
    path = pathlib.Path(__file__).with_name("causal.json")
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    # one sample row per line keeps diffs readable
    text = text.replace("],[", "],\n[")
    path.write_text(text + "\n", encoding="utf-8")
    for name, case in data["cases"].items():
        print(name, "ATE", case["ate"], "naive", case["exact_naive_difference"],
              "attempts", len(case["cpt_attempts"]))


if __name__ == "__main__":
    main()
