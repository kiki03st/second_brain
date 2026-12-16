"""Re-judge failed criteria with a refit decision parameter (docs/bench/rejudge_criteria.md).

    python -m bench.rejudge [item ...]

For every D item of docs/bench/rejudge.md: split the bench's evaluation items into a fit half and
a judge half (seed 7), refit only the named parameter on the fit half over a grid of at most 9
values that holds the original, then judge the original criterion, with its original pass bar, on
the judge half for the original value and the refit value. The techniques' modules, benches and
data are used as they are on their branches; nothing here changes their logic. Deterministic:
timings are not measured.
"""

import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DATA = ROOT / "bench" / "data"
SEED = 7
MAX_GRID = 9


# ---------------------------------------------------------------- split and fit


def split_half(ids, seed=SEED):
    """Ids in id order, shuffled with random.Random(seed); (first n // 2, rest)."""
    order = sorted(ids)
    random.Random(seed).shuffle(order)
    k = len(order) // 2
    return order[:k], order[k:]


def split_by_group(items, key_id, key_group, seed=SEED):
    """Split within each group (sorted by group name); returns (fit ids, judge ids) as sets."""
    groups = {}
    for it in items:
        groups.setdefault(key_group(it), []).append(key_id(it))
    fit, judge = set(), set()
    for g in sorted(groups):
        a, b = split_half(groups[g], seed)
        fit.update(a)
        judge.update(b)
    return fit, judge


def check_grid(grid, original):
    if len(grid) > MAX_GRID:
        raise ValueError(f"grid has {len(grid)} values, at most {MAX_GRID}")
    if original not in grid:
        raise ValueError(f"grid {grid} does not hold the original {original}")


def fit(grid, original, objective, constraint=None):
    """Best grid value by objective (higher is better, None is worst).

    constraint(v) -> (ok, slack): only values with ok are eligible; if none is, the value with the
    largest slack is taken. Ties go to the value closest to the original, then to the smaller.
    Returns (value, rows) with rows = [(v, objective, ok)].
    """
    check_grid(grid, original)
    rows = []
    for v in grid:
        obj = objective(v)
        ok, slack = constraint(v) if constraint else (True, 0.0)
        rows.append((v, obj, ok, slack))

    def tie(r):
        return (abs(r[0] - original), r[0])

    eligible = [r for r in rows if r[2]]
    if eligible:
        best = max(eligible, key=lambda r: (-math.inf if r[1] is None else r[1],
                                             -tie(r)[0], -tie(r)[1]))
    else:
        best = max(rows, key=lambda r: (r[3], -tie(r)[0], -tie(r)[1]))
    return best[0], [(v, o, ok) for v, o, ok, _ in rows]


def verdict(refit_pass, original_pass, computable=True):
    if not computable:
        return "inconclusive"
    if refit_pass and not original_pass:
        return "masked"
    if not refit_pass:
        return "intrinsic"
    return "not failed on the judge half"


def fmt(x, nd=3):
    if x is None:
        return "undefined"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


class Report:
    def __init__(self, key, branch, criterion, param, original, grid, split_desc):
        self.key, self.branch, self.criterion = key, branch, criterion
        self.param, self.original, self.grid, self.split_desc = param, original, grid, split_desc
        self.lines = []
        self.results = []   # (criterion label, original stat, original pass, refit stat, refit pass)
        self.value = None

    def add(self, label, orig_stat, orig_pass, refit_stat, refit_pass, computable=True):
        self.results.append((label, orig_stat, orig_pass, refit_stat, refit_pass, computable))

    def verdicts(self):
        return [verdict(r[4], r[2], r[5]) for r in self.results]

    def print(self):
        print(f"## {self.key} ({self.branch}, criterion {self.criterion})")
        print(f"parameter: {self.param}, original {self.original}; grid {self.grid}")
        print(f"split: {self.split_desc}")
        for line in self.lines:
            print(line)
        print(f"refit value: {self.value}")
        for (label, os_, op, rs, rp, comp), v in zip(self.results, self.verdicts()):
            print(f"judge half | {label} | original {os_} -> {'pass' if op else 'fail'} | "
                  f"refit {rs} -> {'pass' if rp else 'fail'} | verdict {v}")
        print()


def grid_line(rows, name="fit objective"):
    return f"{name} by value: " + ", ".join(
        f"{v}={fmt(o, 4)}{'' if ok else '(x)'}" for v, o, ok in rows)


def load_json(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- actr and om-scheduler

ACTR_GRID = [-1.0, -0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0]


def actr_eval(seqs, tau):
    from brain.calc import actr
    n = ok = base_ok = n_cue = cue_ok = erased = 0
    for seq in seqs:
        items = seq["items"]
        runs = [r["inputs"] for r in seq["runs"]]
        p = seq["probe"]
        got = actr.probe(items, runs, p["goal"], tau=tau)
        base = actr.baseline_probe(items, p["goal"])
        erased += len(set(items) - set(got))
        for item, want in p["expected"].items():
            n += 1
            ok += got[item][1] == want
            base_ok += base[item] == want
        for cue in p["cues"]:
            n_cue += 1
            cue_ok += actr.probe(items, runs, cue["cue"], tau=tau)[cue["item"]][1] == actr.ACTIVE
    return {"n": n, "acc": ok / n, "base_acc": base_ok / n, "n_cue": n_cue,
            "react": cue_ok / n_cue if n_cue else None, "erased": erased,
            "pooled": (ok + cue_ok) / (n + n_cue)}


def wm_split():
    seqs = load_json("wm_sequences.json")["sequences"]
    fit_ids, judge_ids = split_half([s["id"] for s in seqs])
    by = {s["id"]: s for s in seqs}
    return [by[i] for i in fit_ids], [by[i] for i in judge_ids], fit_ids, judge_ids


def rejudge_actr():
    fit_s, judge_s, fit_ids, judge_ids = wm_split()
    rep = Report("actr-2", "calc-actr", "2: reactivation on cues >= 0.9, none erased",
                 "tau (brain/calc/actr.py TAU)", 0.0, ACTR_GRID,
                 f"14 sequences; fit {fit_ids}; judge {judge_ids}")
    value, rows = fit(ACTR_GRID, 0.0, lambda t: actr_eval(fit_s, t)["pooled"])
    rep.value = value
    rep.lines.append(grid_line(rows, "fit pooled accuracy"))
    o, r = actr_eval(judge_s, 0.0), actr_eval(judge_s, value)

    def ok(e):
        return e["react"] >= 0.9 and e["erased"] == 0
    rep.add(f"reactivation ({o['n_cue']} cues)", f"{o['react']:.3f} erased {o['erased']}", ok(o),
            f"{r['react']:.3f} erased {r['erased']}", ok(r), o["n_cue"] > 0)
    rep.lines.append(f"side (criterion 1 on the judge half, not re-judged): ACT-R - baseline "
                     f"accuracy original {o['acc'] - o['base_acc']:+.3f}, refit "
                     f"{r['acc'] - r['base_acc']:+.3f} (bar +0.15)")
    return rep


SCHED_GRID = [0, 1, 2, 3, 4, 5, 6, 8, 10]


def sched_eval(seqs, keep, kw):
    from brain.calc import om_scheduler as om
    n = ok = n_cue = cue_ok = 0
    for seq in seqs:
        items = seq["items"]
        texts = {i: " ".join(w) for i, w in items.items()}
        runs = [(r["inputs"], kw(tuple(r["goal"]))) for r in seq["runs"]]
        before = om.run(runs, texts, keep=keep)
        p = seq["probe"]
        got = om.states(om.step(before, [], kw(tuple(p["goal"])), texts, keep=keep), items)
        for item, want in p["expected"].items():
            n += 1
            ok += got[item] == want
        for cue in p["cues"]:
            n_cue += 1
            after = om.step(before, [], kw(tuple(cue["cue"])), texts, keep=keep)
            cue_ok += om.states(after, [cue["item"]])[cue["item"]] == om.ACTIVE
    return {"acc": ok / n, "react": cue_ok / n_cue if n_cue else None,
            "pooled": (ok + cue_ok) / (n + n_cue)}


def rejudge_om_scheduler():
    from functools import lru_cache

    from kiwipiepy import Kiwi

    from brain.calc import om_scheduler as om
    kiwi = Kiwi()

    @lru_cache(maxsize=None)
    def kw(words):
        return om.goal_keywords(list(words), lambda t: [(x.form, x.tag) for x in kiwi.tokenize(t)])

    fit_s, judge_s, fit_ids, judge_ids = wm_split()
    rep = Report("om-scheduler-2", "calc-om-scheduler", "2: state accuracy >= ACT-R - 0.05",
                 "keep-unretrieved cutoff (brain/calc/om_scheduler.py KEEP_UNRETRIEVED)", 3,
                 SCHED_GRID, f"14 sequences; fit {fit_ids}; judge {judge_ids}")
    value, rows = fit(SCHED_GRID, 3, lambda k: sched_eval(fit_s, k, kw)["pooled"])
    tau, trows = fit(ACTR_GRID, 0.0, lambda t: actr_eval(fit_s, t)["pooled"])
    rep.value = value
    rep.lines.append(grid_line(rows, "fit pooled accuracy (scheduler)"))
    rep.lines.append(grid_line(trows, "fit pooled accuracy (ACT-R comparison, tau)"))
    rep.lines.append(f"ACT-R comparison tau refit: {tau}")
    so, sr = sched_eval(judge_s, 3, kw), sched_eval(judge_s, value, kw)
    ao, ar = actr_eval(judge_s, 0.0), actr_eval(judge_s, tau)
    do, dr = so["acc"] - ao["acc"], sr["acc"] - ar["acc"]
    rep.add("scheduler - ACT-R state accuracy",
            f"{so['acc']:.3f} - {ao['acc']:.3f} = {do:+.3f}", do >= -0.05 - 1e-12,
            f"{sr['acc']:.3f} - {ar['acc']:.3f} = {dr:+.3f}", dr >= -0.05 - 1e-12)
    rep.lines.append(f"side (criteria 1, 3 on the judge half): baseline accuracy "
                     f"{ao['base_acc']:.3f}; reactivation original {fmt(so['react'])}, refit "
                     f"{fmt(sr['react'])}")
    return rep


# ---------------------------------------------------------------- ddm and conflict

DDM_GRID = [0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0, 2.0]


def ddm_eval(items, theta):
    from brain.calc.ddm import decide_text, single_run_argmax
    acc = sum(decide_text(it["runs"], it["A"], it["B"], theta).choice == it["choice"]
              for it in items) / len(items)
    first = sum(single_run_argmax(it["runs"][0], it["A"], it["B"]) == it["choice"]
                for it in items) / len(items)
    return acc, first


def rejudge_ddm():
    o = load_json("options.json")
    by = {it["id"]: it for it in o["items"]}
    fit_ids, judge_ids = split_half(list(by))
    fit_i, judge_i = [by[i] for i in fit_ids], [by[i] for i in judge_ids]
    orig = o["theta"]
    rep = Report("ddm-3", "calc-ddm", "3: accumulated >= 0.70 and >= first-run argmax + 0.1",
                 "decision bound theta (bench/data/options.json)", orig, DDM_GRID,
                 f"{len(by)} items; fit {fit_ids}; judge {judge_ids}")
    value, rows = fit(DDM_GRID, orig, lambda t: ddm_eval(fit_i, t)[0])
    rep.value = value
    rep.lines.append(grid_line(rows, "fit accumulated accuracy"))

    def judge(t):
        acc, first = ddm_eval(judge_i, t)
        return f"{acc:.3f} (first-run {first:.3f})", acc >= 0.70 - 1e-12 and acc - first >= 0.1 - 1e-12
    os_, op = judge(orig)
    rs, rp = judge(value)
    rep.add(f"accumulated accuracy ({len(judge_i)} items)", os_, op, rs, rp)
    return rep


CONFLICT_GRID = [0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5]


def conflict_rho(cases, evc, grid, c):
    from brain.calc.conflict import evc_raise, spearman
    from brain.calc.ddm import similarity
    stakes, raises = [], []
    for case in cases:
        diffs = [similarity(r, case["A"]) - similarity(r, case["B"]) for r in case["runs"]]
        delta, _ = evc_raise(diffs, case["stakes"], evc["theta0"], c, grid, evc["s_floor"])
        stakes.append(case["stakes"])
        raises.append(delta)
    return spearman(stakes, raises), raises


def rejudge_conflict():
    d = load_json("conflict_cases.json")
    evc = d["evc"]
    g = evc["delta_grid"]
    n_grid = int(round((g["stop"] - g["start"]) / g["step"]))
    dgrid = [round(g["start"] + k * g["step"], 10) for k in range(n_grid + 1)]
    by = {c["id"]: c for c in d["cases"]}
    fit_ids, judge_ids = split_half(list(by))
    fit_c, judge_c = [by[i] for i in fit_ids], [by[i] for i in judge_ids]
    orig = evc["c"]
    rep = Report("conflict-3", "calc-conflict", "3: Spearman rho(stakes, EVC raise) > 0.5",
                 "EVC cost per step c (bench/data/conflict_cases.json evc.c)", orig,
                 CONFLICT_GRID, f"{len(by)} cases; fit {fit_ids}; judge {judge_ids}")
    value, rows = fit(CONFLICT_GRID, orig, lambda c: conflict_rho(fit_c, evc, dgrid, c)[0])
    rep.value = value
    rep.lines.append(grid_line(rows, "fit rho"))
    ro, _ = conflict_rho(judge_c, evc, dgrid, orig)
    rr, raises = conflict_rho(judge_c, evc, dgrid, value)
    rep.lines.append(f"judge-half raises at refit: {raises}")
    rep.add(f"rho ({len(judge_c)} cases)", fmt(ro), ro is not None and ro > 0.5,
            fmt(rr), rr is not None and rr > 0.5)
    return rep


# ---------------------------------------------------------------- hs-entity

ENTITY_GRID = [1, 2, 3, 4, 5, 6, 7, 8, 10]


def rejudge_hs_entity():
    from kiwipiepy import Kiwi

    from brain.calc import bm25, hs_entity
    eps = load_json("episodes.json")["episodes"]
    queries = load_json("queries.json")["queries"]
    ids = [e["id"] for e in eps]
    texts = [e["text"] for e in eps]
    pos = {e: i for i, e in enumerate(ids)}
    kiwi = Kiwi()
    index = bm25.bm25_index([bm25.tokenize(t, kiwi) for t in texts])
    ents = hs_entity.episode_entities(texts, kiwi)
    eidx = hs_entity.entity_index(ents)
    scores = {q["id"]: bm25.bm25_scores(index, bm25.tokenize(q["text"], kiwi)) for q in queries}
    targets = {q["id"]: {pos[t] for t in q["targets"]} for q in queries}
    cat = {q["id"]: q["category"] for q in queries}
    bm25_rank = {qid: bm25.first_hit_rank(bm25.rank(s), targets[qid]) for qid, s in scores.items()}
    fit_ids, judge_ids = split_by_group(queries, lambda q: q["id"], lambda q: q["category"])

    def ranks(qids, k):
        return {qid: bm25.first_hit_rank(
            hs_entity.entity_rank(scores[qid], ents, eidx, ids, n_seeds=k)[0], targets[qid])
            for qid in qids}

    def stats(qids, k):
        rk = ranks(qids, k)
        out = {}
        for c in ["morph", "exact", "synonym", "multihop", "distractor"]:
            e = [rk[q] for q in qids if cat[q] == c]
            b = [bm25_rank[q] for q in qids if cat[q] == c]
            out[c] = {"r3": bm25.recall_at(e, 3), "mrr": bm25.mrr(e),
                      "b_r3": bm25.recall_at(b, 3), "b_mrr": bm25.mrr(b), "n": len(e)}
        return out

    def constraint(k):
        s = stats(fit_ids, k)
        c1 = s["multihop"]["r3"] - s["multihop"]["b_r3"] - 0.2
        c3 = min(s[c]["mrr"] - s[c]["b_mrr"] + 0.02 for c in s if c != "multihop")
        return c1 >= -1e-12 and c3 >= -1e-12, min(c1, c3)

    rep = Report("hs-entity-2", "calc-hs-entity", "2: multihop R@3 >= 0.700 - 0.1",
                 "seed cutoff n_seeds (brain/calc/hs_entity.py entity_rank)", 3, ENTITY_GRID,
                 "50 queries split within each category; judge multihop "
                 f"{sorted(q for q in judge_ids if cat[q] == 'multihop')}")
    value, rows = fit(ENTITY_GRID, 3, lambda k: stats(fit_ids, k)["multihop"]["r3"], constraint)
    rep.value = value
    rep.lines.append(grid_line(rows, "fit multihop R@3 ((x) = criteria 1/3 not kept)"))
    so, sr = stats(judge_ids, 3), stats(judge_ids, value)
    n = so["multihop"]["n"]
    rep.add(f"multihop R@3 ({n} queries)", fmt(so["multihop"]["r3"]),
            so["multihop"]["r3"] >= 0.6 - 1e-12, fmt(sr["multihop"]["r3"]),
            sr["multihop"]["r3"] >= 0.6 - 1e-12, n > 0)
    worst = min((sr[c]["mrr"] - sr[c]["b_mrr"], c) for c in sr if c != "multihop")
    rep.lines.append(f"side (criterion 3 at refit on the judge half): worst non-multihop MRR - "
                     f"BM25 {worst[0]:+.4f} ({worst[1]})")
    return rep


GRIDS = [
    (ACTR_GRID, 0.0),
    (SCHED_GRID, 3),
    (DDM_GRID, 0.3),
    (CONFLICT_GRID, 0.01),
    (ENTITY_GRID, 3),
]

ITEMS = {
    "actr-2": rejudge_actr,
    "ddm-3": rejudge_ddm,
    "conflict-3": rejudge_conflict,
    "hs-entity-2": rejudge_hs_entity,
    "om-scheduler-2": rejudge_om_scheduler,
}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    keys = argv or list(ITEMS)
    reports = []
    for key in keys:
        rep = ITEMS[key]()
        rep.print()
        reports.append(rep)
    print("## Summary")
    print("| item | parameter | original | refit | criterion | original on judge half | "
          "refit on judge half | verdict |")
    print("|---|---|---|---|---|---|---|---|")
    counts = {}
    for rep in reports:
        for (label, os_, op, rs, rp, comp), v in zip(rep.results, rep.verdicts()):
            counts[v] = counts.get(v, 0) + 1
            print(f"| {rep.key} | {rep.param.split(' (')[0]} | {rep.original} | {rep.value} | "
                  f"{label} | {os_} {'pass' if op else 'fail'} | {rs} {'pass' if rp else 'fail'} "
                  f"| {v} |")
    print()
    print("verdict counts: " + ", ".join(f"{k} {counts[k]}" for k in sorted(counts)))


if __name__ == "__main__":
    main()
