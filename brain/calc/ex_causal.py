"""Causal effect estimation with a causal graph (experiment ex-causal, kept off the main path).

Given a DAG over binary variables (latent variables marked) and observational samples, decide how
the effect of an intervention on X can be computed from the samples:

1. a back-door adjustment set (smallest valid one), else
2. a front-door set (smallest valid one), else
3. "not identifiable", with no number. This is not the complete ID algorithm: a case that only the
   full do-calculus could identify is also reported as not identifiable.

Then estimate ATE = P(Y=1|do(X=1)) - P(Y=1|do(X=0)) from the samples by the adjustment formula.
Identification and the PC structure learner come from pgmpy (no torch); the estimators are numpy.

Samples are passed as a list of rows (0/1 values) plus the column names. Everything here is pure:
no file IO, no global state, no clock; the bootstrap takes an explicit seed.
"""

import warnings
from itertools import product

import numpy as np

with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    import pandas as pd
    from pgmpy.base import DAG
    from pgmpy.estimators import PC
    from pgmpy.inference import CausalInference

NOT_IDENTIFIABLE = "not identifiable"
BACKDOOR = "backdoor"
FRONTDOOR = "frontdoor"


def _pick(sets):
    """Deterministic choice among valid sets: smallest, then by sorted names."""
    return sorted((tuple(sorted(s)) for s in sets), key=lambda s: (len(s), s))[0]


def identify(edges, latents, x, y, nodes=()):
    """Return (kind, variables) where kind is backdoor / frontdoor / not identifiable.

    `edges` are (parent, child) pairs; `latents` are variables absent from the data; `nodes` adds
    isolated variables (a learned graph can leave the outcome with no edges).
    """
    g = DAG([tuple(e) for e in edges], latents=set(latents))
    g.add_nodes_from([x, y, *nodes])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ci = CausalInference(g)
        if ci.is_valid_backdoor_adjustment_set(x, y, Z=[]):
            return BACKDOOR, ()
        try:
            return BACKDOOR, _pick(ci.get_all_backdoor_adjustment_sets(x, y))
        except ValueError:
            pass
        front = ci.get_all_frontdoor_adjustment_sets(x, y)
    if front:
        return FRONTDOOR, _pick(front)
    return NOT_IDENTIFIABLE, None


def _cols(rows, columns):
    arr = np.asarray(rows, dtype=int)
    return {c: arr[:, i] for i, c in enumerate(columns)}


def _configs(data, names):
    """Each sample's joint value of `names` as an int code; also the number of codes."""
    code = np.zeros(len(next(iter(data.values()))), dtype=int)
    for name in names:
        code = code * 2 + data[name]
    return code, 2 ** len(names)


def naive_difference(rows, columns, x, y):
    """Baseline: P(Y=1|X=1) - P(Y=1|X=0)."""
    d = _cols(rows, columns)
    return float(d[y][d[x] == 1].mean() - d[y][d[x] == 0].mean())


def backdoor_mean(rows, columns, x, y, z, x_value):
    """P(Y=1|do(X=x)) = sum_z P(Y=1|X=x,z) P(z). Strata with no X=x sample are dropped and the
    remaining weights renormalised; returns (value, number of dropped strata)."""
    d = _cols(rows, columns)
    code, k = _configs(d, z)
    total = weight = 0.0
    dropped = 0
    for c in range(k):
        in_z = code == c
        pz = in_z.mean()
        if pz == 0:
            continue
        cell = in_z & (d[x] == x_value)
        if not cell.any():
            dropped += 1
            continue
        total += pz * d[y][cell].mean()
        weight += pz
    return total / weight, dropped


def frontdoor_mean(rows, columns, x, y, m, x_value):
    """P(Y=1|do(X=x)) = sum_m P(m|X=x) sum_x' P(Y=1|m,x') P(x'). Empty (m, x') cells are dropped
    and the P(x') weights renormalised; returns (value, number of dropped cells)."""
    d = _cols(rows, columns)
    code, k = _configs(d, m)
    is_x = d[x] == x_value
    total = 0.0
    dropped = 0
    for c in range(k):
        pm = (code[is_x] == c).mean()
        if pm == 0:
            continue
        inner = weight = 0.0
        for xp in (0, 1):
            cell = (code == c) & (d[x] == xp)
            if not cell.any():
                dropped += 1
                continue
            pxp = (d[x] == xp).mean()
            inner += pxp * d[y][cell].mean()
            weight += pxp
        total += pm * inner / weight
    return total, dropped


def estimate_ate(rows, columns, x, y, kind, variables):
    """ATE by the adjustment formula for an identified effect; None if not identifiable."""
    if kind == NOT_IDENTIFIABLE:
        return None
    fn = backdoor_mean if kind == BACKDOOR else frontdoor_mean
    hi, _ = fn(rows, columns, x, y, list(variables), 1)
    lo, _ = fn(rows, columns, x, y, list(variables), 0)
    return float(hi - lo)


def causal_effect(edges, latents, rows, columns, x, y, nodes=()):
    """Identify, then estimate. Returns {"kind", "set", "ate"} (ate None if not identifiable)."""
    kind, variables = identify(edges, latents, x, y, nodes)
    return {"kind": kind, "set": variables,
            "ate": estimate_ate(rows, columns, x, y, kind, variables)}


def bootstrap_se(rows, columns, fn, n_boot, seed):
    """Standard deviation of fn(resampled rows, columns) over n_boot seeded resamples."""
    arr = np.asarray(rows, dtype=int)
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(arr), len(arr))
        vals.append(fn(arr[idx].tolist(), columns))
    return float(np.std(vals, ddof=1))


def learn_pc(rows, columns, significance=0.01):
    """PC (original variant) with chi-square tests. Returns a dict with the skeleton, the PDAG's
    directed and undirected edges, and one DAG extension of the PDAG (pgmpy's to_dag)."""
    df = pd.DataFrame(np.asarray(rows, dtype=int), columns=list(columns))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        est = PC(df)
        skeleton, _ = est.build_skeleton(ci_test="chi_square", significance_level=significance,
                                         variant="orig", show_progress=False)
        pdag = est.estimate(variant="orig", ci_test="chi_square", return_type="pdag",
                            significance_level=significance, show_progress=False, n_jobs=1)
        dag = pdag.to_dag()
    return {
        "skeleton": sorted(tuple(sorted(e)) for e in skeleton.edges()),
        "directed": sorted(pdag.directed_edges),
        "undirected": sorted(tuple(sorted(e)) for e in pdag.undirected_edges),
        "dag": sorted(dag.edges()),
    }


def compare_edges(true_edges, learned_edges):
    """Directed-edge comparison: correct, reversed, missing (in truth, absent either way), extra."""
    t = {tuple(e) for e in true_edges}
    l_ = {tuple(e) for e in learned_edges}
    rev = {e for e in t if (e[1], e[0]) in l_}
    return {
        "correct": sorted(t & l_),
        "reversed": sorted(rev),
        "missing": sorted(e for e in t if e not in l_ and e not in rev),
        "extra": sorted(e for e in l_ if e not in t and (e[1], e[0]) not in t),
    }


def exact_ate(cpts, x, y):
    """Exact ATE from CPTs ({var: {"parents": [...], "p1": {parent bits: P(var=1)}}}),
    by enumeration over all assignments (variables in a topological order)."""
    order = []
    while len(order) < len(cpts):
        for v, spec in cpts.items():
            if v not in order and all(p in order for p in spec["parents"]):
                order.append(v)

    def p_y(x_value):
        total = 0.0
        for vals in product((0, 1), repeat=len(order)):
            a = dict(zip(order, vals))
            if a[x] != x_value or a[y] != 1:
                continue
            p = 1.0
            for v in order:
                if v == x:
                    continue
                p1 = cpts[v]["p1"]["".join(str(a[q]) for q in cpts[v]["parents"])]
                p *= p1 if a[v] == 1 else 1 - p1
            total += p
        return total

    return p_y(1) - p_y(0)
