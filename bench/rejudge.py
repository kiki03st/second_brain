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
    """The criteria's three verdicts; a criterion the original value already passes on the judge
    half is reported as "not failed on the judge half" (a case the criteria do not name)."""
    if not computable:
        return "inconclusive"
    if original_pass:
        return "not failed on the judge half"
    return "masked" if refit_pass else "intrinsic"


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

# ---------------------------------------------------------------- monitoring streams


def stream_stats(streams, alarms_by_id):
    """Detection rate of jumps >= 0.3, false alarms per 1000 steps (all, no-change streams)."""
    from brain.calc import nx_bocpd as m
    big = det = false_all = false_nc = steps = steps_nc = 0
    for s in streams:
        cps = [c["t"] for c in s["changes"]]
        sc = m.score(alarms_by_id[s["id"]], cps, window=m.WINDOW)
        steps += len(s["flags"])
        false_all += len(sc["false"])
        if not cps:
            steps_nc += len(s["flags"])
            false_nc += len(sc["false"])
        for c in s["changes"]:
            if c["magnitude"] >= 0.3 - 1e-12:
                big += 1
                det += c["t"] in sc["detected"]
    return {"rate": det / big if big else None, "det": det, "big": big,
            "fa": 1000 * false_all / steps, "fa_nc": 1000 * false_nc / steps_nc if steps_nc else None,
            "n_false": false_all, "n_nc_streams": sum(1 for s in streams if not s["changes"])}


def stream_split():
    data = load_json("streams.json")
    by = {s["id"]: s for s in data["streams"]}
    fit_ids, judge_ids = split_half(list(by))
    return [by[i] for i in fit_ids], [by[i] for i in judge_ids], fit_ids, judge_ids


BOCPD_GRID = [5, 10, 15, 20, 25, 30, 40, 50, 60]


def bocpd_short_masses(flags, shorts):
    """P(r_t < k) for every k in shorts, from one pass of the module's own recursion step
    (the same as nx_bocpd.bocpd_short_mass called once per k)."""
    from brain.calc import nx_bocpd as m
    probs, ones = [1.0], [0]
    out = {k: [] for k in shorts}
    for x in flags:
        probs, ones = m._step(probs, ones, int(x), m.HAZARD, m.MAX_RUN, 1.0, 1.0)
        for k in shorts:
            out[k].append(sum(probs[:k]))
    return out


def rejudge_nx_bocpd():
    from brain.calc import nx_bocpd as m
    fit_s, judge_s, fit_ids, judge_ids = stream_split()
    masses = {s["id"]: bocpd_short_masses(s["flags"], BOCPD_GRID) for s in fit_s + judge_s}
    first = fit_s[0]
    assert masses[first["id"]][m.SHORT] == m.bocpd_short_mass(first["flags"])

    def alarms(streams, k):
        return {s["id"]: m.threshold_alarms(masses[s["id"]][k], m.THRESHOLD,
                                            refractory=m.REFRACTORY, start=k, strict=True)
                for s in streams}
    assert alarms([first], m.SHORT)[first["id"]] == m.bocpd_alarms(first["flags"])
    fit_stats = {k: stream_stats(fit_s, alarms(fit_s, k)) for k in BOCPD_GRID}
    rep = Report("nx-bocpd-1", "calc-nx-bocpd", "1: detection rate, jumps >= 0.3, >= 0.9",
                 "alarm cutoff k in P(r < k) > 0.5 (brain/calc/nx_bocpd.py SHORT)", m.SHORT,
                 BOCPD_GRID, f"100 streams; fit {len(fit_ids)} ids {sorted(fit_ids)}; judge "
                 f"{len(judge_ids)} ({stream_stats(judge_s, alarms(judge_s, 10))['n_nc_streams']} "
                 "no-change)")
    value, rows = fit(BOCPD_GRID, m.SHORT, lambda k: fit_stats[k]["rate"],
                      lambda k: (fit_stats[k]["fa"] <= 0.5 + 1e-12, -fit_stats[k]["fa"]))
    rep.value = value
    rep.lines.append(grid_line(rows, "fit detection rate ((x) = false alarms per 1000 > 0.5)"))
    rep.lines.append("fit false alarms per 1000: " + ", ".join(
        f"{k}={fit_stats[k]['fa']:.3f}" for k in BOCPD_GRID))
    o, r = stream_stats(judge_s, alarms(judge_s, m.SHORT)), stream_stats(judge_s, alarms(judge_s, value))
    rep.add(f"detection rate ({o['big']} jumps)", f"{o['rate']:.3f} ({o['det']}/{o['big']})",
            o["rate"] >= 0.9 - 1e-12, f"{r['rate']:.3f} ({r['det']}/{r['big']})",
            r["rate"] >= 0.9 - 1e-12, o["big"] > 0)
    rep.lines.append(f"side (criterion 2 on the judge half): false alarms per 1000 original "
                     f"{o['fa']:.3f}, refit {r['fa']:.3f} (bar 0.5)")
    return rep


CONFORMAL_GRID = [0.0001, 0.0002, 0.0005, 0.001, 0.002, 0.005, 0.01, 0.02, 0.05]


def rejudge_ex_conformal():
    from brain.calc import ex_conformal as cf
    fit_s, judge_s, fit_ids, judge_ids = stream_split()
    cal = load_json("calib_streams.json")
    fns = {"s1": cf.s1_scores, "s2": cf.s2_scores}
    calib = {k: cf.calibration_scores([f(s["flags"]) for s in cal["streams"]])
             for k, f in fns.items()}
    pv = {k: {s["id"]: cf.conformal_pvalues(f(s["flags"]), calib[k]) for s in fit_s + judge_s}
          for k, f in fns.items()}

    def stats(streams, k, alpha):
        return stream_stats(streams, {s["id"]: cf.conformal_alarms(pv[k][s["id"]], alpha)
                                      for s in streams})

    def constraint(k):
        def c(alpha):
            st = stats(fit_s, k, alpha)
            nc = 0.0 if st["fa_nc"] is None else st["fa_nc"]
            ok = st["fa"] <= 0.5 + 1e-12 and nc <= 1.0 + 1e-12
            return ok, -max(st["fa"] - 0.5, nc - 1.0)
        return c

    reps = []
    for k, crits in (("s1", ["1", "2"]), ("s2", ["4"])):
        value, rows = fit(CONFORMAL_GRID, cf.ALPHA, lambda a: stats(fit_s, k, a)["rate"],
                          constraint(k))
        label = "1: s1 detection >= 0.9; 2: s1 false alarms per 1000 <= 0.5" if k == "s1" else \
            "4: s2 detection >= 0.9"
        rep = Report(f"ex-conformal-{'1-2' if k == 's1' else '4'}", "calc-ex-conformal", label,
                     f"conformal alpha for {k} (brain/calc/ex_conformal.py ALPHA)", cf.ALPHA,
                     CONFORMAL_GRID, f"100 test streams (same split as nx-bocpd); calibration "
                     f"streams unchanged ({len(cal['streams'])})")
        rep.value = value
        rep.lines.append(grid_line(rows, f"fit {k} detection rate ((x) = false-alarm bounds "
                                         "2/3 not kept)"))
        rep.lines.append(f"fit {k} false alarms per 1000 (all / no-change): " + ", ".join(
            f"{a}={stats(fit_s, k, a)['fa']:.2f}/{fmt(stats(fit_s, k, a)['fa_nc'], 2)}"
            for a in CONFORMAL_GRID))
        o, r = stats(judge_s, k, cf.ALPHA), stats(judge_s, k, value)
        rep.add(f"{k} detection rate ({o['big']} jumps)", f"{o['rate']:.3f} ({o['det']}/{o['big']})",
                o["rate"] >= 0.9 - 1e-12, f"{r['rate']:.3f} ({r['det']}/{r['big']})",
                r["rate"] >= 0.9 - 1e-12, o["big"] > 0)
        if k == "s1":
            rep.add("s1 false alarms per 1000 (all)", f"{o['fa']:.3f}", o["fa"] <= 0.5 + 1e-12,
                    f"{r['fa']:.3f}", r["fa"] <= 0.5 + 1e-12)
        rep.lines.append(f"side (judge half): {k} false alarms per 1000 all original {o['fa']:.3f}, "
                         f"refit {r['fa']:.3f}; no-change original {fmt(o['fa_nc'])}, refit "
                         f"{fmt(r['fa_nc'])}")
        reps.append(rep)
    return reps


# ---------------------------------------------------------------- pair decisions


def pair_split(pairs):
    return split_by_group(pairs, lambda p: p["id"], lambda p: p["label"])


def pair_rates(rows, merged):
    """rows: pairs; merged: {id: bool}. Rates per label and pooled accuracy."""
    out = {}
    for lab in ("exact", "paraphrase", "near", "unrelated"):
        rs = [r for r in rows if r["label"] == lab]
        out[lab] = sum(merged[r["id"]] for r in rs) / len(rs) if rs else None
    want = {"exact": True, "paraphrase": True, "near": False, "unrelated": False}
    out["accuracy"] = sum(merged[r["id"]] == want[r["label"]] for r in rows) / len(rows)
    return out


OM_DEDUP_GRID = [0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9]


def rejudge_om_dedup():
    from kiwipiepy import Kiwi

    from brain.calc import om_dedup
    kiwi = Kiwi()
    pairs = load_json("dupes.json")["pairs"]
    fit_ids, judge_ids = pair_split(pairs)
    fit_p = [p for p in pairs if p["id"] in fit_ids]
    judge_p = [p for p in pairs if p["id"] in judge_ids]

    def merged(rows, t):
        return {p["id"]: om_dedup.decide(p["a"], p["b"], kiwi, threshold=t) != om_dedup.KEEP
                for p in rows}
    orig = om_dedup.MERGE_THRESHOLD
    value, rows = fit(OM_DEDUP_GRID, orig, lambda t: pair_rates(fit_p, merged(fit_p, t))["accuracy"])
    rep = Report("om-dedup-2-3", "calc-om-dedup",
                 "2: near false merge rate <= 0.1; 3: paraphrase recall >= 0.5",
                 "token Jaccard merge threshold (brain/calc/om_dedup.py MERGE_THRESHOLD)", orig,
                 OM_DEDUP_GRID, f"{len(pairs)} pairs split within each label; judge "
                 f"{len(judge_p)} pairs")
    rep.value = value
    rep.lines.append(grid_line(rows, "fit pair accuracy"))
    o, r = pair_rates(judge_p, merged(judge_p, orig)), pair_rates(judge_p, merged(judge_p, value))
    n_near = sum(p["label"] == "near" for p in judge_p)
    n_para = sum(p["label"] == "paraphrase" for p in judge_p)
    rep.add(f"near false merge rate ({n_near} pairs)", fmt(o["near"]), o["near"] <= 0.1 + 1e-12,
            fmt(r["near"]), r["near"] <= 0.1 + 1e-12)
    rep.add(f"paraphrase recall ({n_para} pairs)", fmt(o["paraphrase"]),
            o["paraphrase"] >= 0.5 - 1e-12, fmt(r["paraphrase"]), r["paraphrase"] >= 0.5 - 1e-12)
    rep.lines.append(f"side (judge half): exact merged original {fmt(o['exact'])}, refit "
                     f"{fmt(r['exact'])}; unrelated merged original {fmt(o['unrelated'])}, refit "
                     f"{fmt(r['unrelated'])}")
    return rep


CONTRAST_GRID = [0.7, 0.75, 0.8, 0.85, 0.9, 0.92, 0.95, 0.97, 1.0]


def rejudge_nx_contrast():
    from kiwipiepy import Kiwi

    from brain.calc import nx_contrast as nc
    kiwi = Kiwi()
    sim = nc.kiwi_similarity(kiwi)
    pairs = load_json("dupes2.json")["pairs"]
    toks = {p["id"]: (nc.tokens(p["a"], kiwi), nc.tokens(p["b"], kiwi)) for p in pairs}
    syn_base = {p["id"]: nc.baseline_decide(p["a"], p["b"], kiwi) != "keep"
                for p in pairs if p.get("sub") == "synonym"}
    fit_ids, judge_ids = pair_split(pairs)
    fit_p = [p for p in pairs if p["id"] in fit_ids]
    judge_p = [p for p in pairs if p["id"] in judge_ids]
    cache = {}

    def merged(rows, t):
        out = {}
        for p in rows:
            key = (p["id"], t)
            if key not in cache:
                ta, tb = toks[p["id"]]
                cache[key] = nc.decide_tokens(ta, tb, sim, merge=t)["action"] == nc.MERGED
            out[p["id"]] = cache[key]
        return out

    def syn(rows, m):
        rs = [p for p in rows if p.get("sub") == "synonym"]
        return (sum(m[p["id"]] for p in rs) / len(rs),
                sum(syn_base[p["id"]] for p in rs) / len(rs))

    def constraint(t):
        m = merged(fit_p, t)
        r = pair_rates(fit_p, m)
        sr, sb = syn(fit_p, m)
        c2, c3 = r["paraphrase"] - 0.6, sr - sb - 0.3
        return c2 >= -1e-12 and c3 >= -1e-12, min(c2, c3)
    orig = nc.MERGE
    value, rows = fit(CONTRAST_GRID, orig, lambda t: pair_rates(fit_p, merged(fit_p, t))["accuracy"])
    rep = Report("nx-contrast-1", "calc-nx-contrast", "1: near false merge rate <= 0.1",
                 "soft-score merge threshold (brain/calc/nx_contrast.py MERGE)", orig,
                 CONTRAST_GRID, f"{len(pairs)} dupes2 pairs split within each label; judge "
                 f"{len(judge_p)} pairs")
    rep.value = value
    rep.lines.append(grid_line(rows, "fit pair accuracy"))
    rep.lines.append("fit-half check of criteria 2/3 (information, not a constraint in the plan): " +
                     ", ".join(f"{t}={'kept' if constraint(t)[0] else 'not kept'}"
                               for t in CONTRAST_GRID))
    mo, mr = merged(judge_p, orig), merged(judge_p, value)
    o, r = pair_rates(judge_p, mo), pair_rates(judge_p, mr)
    n_near = sum(p["label"] == "near" for p in judge_p)
    rep.add(f"near false merge rate ({n_near} pairs)", fmt(o["near"]), o["near"] <= 0.1 + 1e-12,
            fmt(r["near"]), r["near"] <= 0.1 + 1e-12)
    (so, sb), (sr, _) = syn(judge_p, mo), syn(judge_p, mr)
    rep.lines.append(f"side (judge half): paraphrase recall original {fmt(o['paraphrase'])}, refit "
                     f"{fmt(r['paraphrase'])} (bar 0.6); synonym recall original {fmt(so)}, refit "
                     f"{fmt(sr)}, baseline {fmt(sb)} (bar baseline + 0.3)")
    return rep


RESOLVE_PRE_GRID = [0.0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5]
RESOLVE_THR_GRID = [0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8]


def rejudge_hs_resolve():
    from brain.calc import hs_resolve as hr
    mentions = load_json("mentions.json")["mentions"]
    deg = hr.degrees(mentions)
    by = {m["id"]: m for m in mentions}
    fit_ids, judge_ids = split_half(list(by))
    fit_m, judge_m = [by[i] for i in fit_ids], [by[i] for i in judge_ids]
    tri, sc = {}, {}

    def decide(pre, thr):
        # The module's same_entity with its two constants as arguments:
        # pre-filter on trigram_jaccard, then round(score, 6) >= threshold.
        def d(a, b):
            key = (a["id"], b["id"])
            if key not in tri:
                tri[key] = hr.trigram_jaccard(a["text"], b["text"])
            if tri[key] < pre:
                return False
            if key not in sc:
                sc[key] = round(hr.score(a, b, deg), 6)
            return sc[key] >= thr
        return d
    assert all(decide(hr.PREFILTER, hr.THRESHOLD)(a, b) == hr.same_entity(a, b, deg)
               for a in fit_m[:30] for b in fit_m[:30] if a is not b)

    reps = []
    for crit, grid, orig in (("1", RESOLVE_PRE_GRID, hr.PREFILTER),
                             ("2", RESOLVE_THR_GRID, hr.THRESHOLD)):
        def mk(v):
            return decide(v, hr.THRESHOLD) if crit == "1" else decide(hr.PREFILTER, v)
        value, rows = fit(grid, orig, lambda v: hr.pair_metrics(fit_m, mk(v))["f1"])
        if crit == "1":
            rep = Report("hs-resolve-1", "calc-hs-resolve", "1: F1 >= baseline F1 + 0.3",
                         "3-gram pre-filter (brain/calc/hs_resolve.py PREFILTER)", orig, grid,
                         f"{len(mentions)} mentions, pairs within each half; judge "
                         f"{len(judge_m)} mentions")
        else:
            rep = Report("hs-resolve-2", "calc-hs-resolve", "2: precision >= 0.9",
                         "merge threshold (brain/calc/hs_resolve.py THRESHOLD)", orig, grid,
                         f"same split as hs-resolve-1")
        rep.value = value
        rep.lines.append(grid_line(rows, "fit pairwise F1"))
        o, r = hr.pair_metrics(judge_m, mk(orig)), hr.pair_metrics(judge_m, mk(value))
        base = hr.pair_metrics(judge_m, hr.baseline_same)
        if crit == "1":
            bar = base["f1"] + 0.3
            rep.add(f"F1 (baseline {base['f1']:.4f}, bar {bar:.4f})", f"{o['f1']:.4f}",
                    o["f1"] >= bar - 1e-12, f"{r['f1']:.4f}", r["f1"] >= bar - 1e-12)
        else:
            rep.add(f"precision ({o['tp'] + o['fp']} / {r['tp'] + r['fp']} predicted pairs)",
                    f"{o['precision']:.4f}", o["precision"] >= 0.9 - 1e-12,
                    f"{r['precision']:.4f}", r["precision"] >= 0.9 - 1e-12,
                    r["tp"] + r["fp"] > 0 and o["tp"] + o["fp"] > 0)
        rep.lines.append(f"side (judge half): original P/R/F1 {o['precision']:.3f}/{o['recall']:.3f}/"
                         f"{o['f1']:.3f}; refit {r['precision']:.3f}/{r['recall']:.3f}/{r['f1']:.3f};"
                         f" baseline {base['precision']:.3f}/{base['recall']:.3f}/{base['f1']:.3f}")
        reps.append(rep)
    return reps


# ---------------------------------------------------------------- om-heat

HEAT_GRID = [3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 10.0, 12.0, 15.0]


def rejudge_om_heat():
    from brain.calc import om_heat
    data = load_json("access.json")
    req, phases, cap = data["requests"], data["phases"], data["capacity"]
    fit_t, judge_t = split_half(list(set(req)))
    fit_t, judge_t = set(fit_t), set(judge_t)
    lru = om_heat.simulate_lru(req, capacity=cap)
    runs = {}

    def sim(h):
        if h not in runs:
            runs[h] = om_heat.simulate_memoryos(req, capacity=cap, threshold=h)
        return runs[h]

    def share(h, topics):
        n = n_in = 0
        for t, k in sim(h)["promotions"]:
            if k not in topics:
                continue
            p = next(p for p in phases if p["start"] <= t < p["end"])
            n += 1
            n_in += k in set(p["top20"])
        return (n_in / n if n else None), n_in, n

    def stationary(h, topics):
        p = phases[0]
        idx = [t for t in range(p["start"], p["end"]) if req[t] in topics]
        hits = sim(h)["hits"]
        return sum(hits[t] for t in idx) / len(idx), sum(lru[t] for t in idx) / len(idx)

    def constraint(h):
        mos, l = stationary(h, fit_t)
        return mos >= l + 0.05 - 1e-12, mos - l - 0.05
    orig = om_heat.THRESHOLD
    value, rows = fit(HEAT_GRID, orig, lambda h: share(h, fit_t)[0], constraint)
    rep = Report("om-heat-3", "calc-om-heat", "3: promoted segments in phase top-20 >= 0.8 (events)",
                 "promotion threshold H (brain/calc/om_heat.py THRESHOLD)", orig, HEAT_GRID,
                 f"{len(fit_t) + len(judge_t)} requested topics; promotion events and requests "
                 f"split by topic ({len(fit_t)} fit, {len(judge_t)} judge)")
    rep.value = value
    rep.lines.append(grid_line(rows, "fit event share ((x) = criterion 1 not kept)"))
    rep.lines.append("fit events (in top-20 / all): " + ", ".join(
        f"{h}={share(h, fit_t)[1]}/{share(h, fit_t)[2]}" for h in HEAT_GRID))
    o, r = share(orig, judge_t), share(value, judge_t)
    rep.add("event share", f"{fmt(o[0])} ({o[1]}/{o[2]})", o[0] is not None and o[0] >= 0.8 - 1e-12,
            f"{fmt(r[0])} ({r[1]}/{r[2]})", r[0] is not None and r[0] >= 0.8 - 1e-12,
            o[2] > 0 and r[2] > 0)
    mo, lo = stationary(value, judge_t)
    rep.lines.append(f"side (criterion 1 on judge topics at refit): stationary hit {mo:.3f} vs LRU "
                     f"{lo:.3f} + 0.05")
    return rep


# ---------------------------------------------------------------- ex-causal

CAUSAL_GRID = [0.001, 0.005, 0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3]


def rejudge_ex_causal():
    from brain.calc import ex_causal as m
    a = load_json("causal.json")["cases"]["A"]
    rows, cols, x, y = a["samples"], a["columns"], a["treatment"], a["outcome"]
    fit_i, judge_i = split_half(list(range(len(rows))))
    fit_r, judge_r = [rows[i] for i in fit_i], [rows[i] for i in judge_i]
    ate = a["ate"]

    def run(rs, alpha):
        pc = m.learn_pc(rs, cols, alpha)
        res = m.causal_effect(pc["dag"], [], rs, cols, x, y, cols)
        est = res["ate"]
        return est, (None if est is None else abs(est - ate)), pc["dag"]
    fits = {al: run(fit_r, al) for al in CAUSAL_GRID}
    value, rws = fit(CAUSAL_GRID, 0.01, lambda al: None if fits[al][1] is None else -fits[al][1])
    rep = Report("ex-causal-5", "calc-ex-causal", "5: A, PC-learned DAG |estimate - ATE| <= 0.05",
                 "PC significance level (bench/ex_causal.py, brain/calc/ex_causal.py learn_pc)",
                 0.01, CAUSAL_GRID, f"case A's {len(rows)} samples by row index; fit "
                 f"{len(fit_r)}, judge {len(judge_r)}; true ATE {ate}")
    rep.value = value
    rep.lines.append(grid_line(rws, "fit -|error|"))
    o, r = run(judge_r, 0.01), run(judge_r, value)
    rep.add("abs(estimate - ATE)", f"{fmt(o[1], 4)} (estimate {fmt(o[0], 4)})",
            o[1] is not None and o[1] <= 0.05 + 1e-12,
            f"{fmt(r[1], 4)} (estimate {fmt(r[0], 4)})", r[1] is not None and r[1] <= 0.05 + 1e-12)
    rep.lines.append(f"judge-half learned DAG at refit: {r[2]}")
    rep.lines.append(f"judge-half learned DAG at original: {o[2]}")
    return rep


# ---------------------------------------------------------------- ex-recal

RECAL_GRID = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95]


def per_item_recall(data, reviews):
    """Each item's true recall at the start of every run, rebuilt from a simulation's review log
    with the module's own true model (nx_fsrs.true_recall / true_update)."""
    from brain.calc.nx_fsrs import true_recall, true_update
    model, items = data["true_model"], data["items"]
    by_run = {}
    for run, i, _, passed in reviews:
        by_run.setdefault(run, []).append((i, passed))
    stab, last = {}, {}
    out = []
    for run in range(data["n_runs"]):
        out.append({i: true_recall(run - last[i], stab[i]) for i in sorted(stab)})
        for it in items:
            if it["intro_run"] == run:
                stab[it["id"]] = model["initial_stability"][it["difficulty"]]
                last[it["id"]] = run
        for i, passed in by_run.get(run, []):
            stab[i] = true_update(stab[i], items[i]["difficulty"], passed, model)
            last[i] = run
    return out


def rejudge_ex_recal():
    from brain.calc.ex_recal import RecalibratedDueFirstScheduler, isotonic_fit, isotonic_predict
    from brain.calc.nx_fsrs import mean_recall, simulate
    from brain.calc.nx_fsrs2 import FSRSDueFirstScheduler, window_reviews

    data = load_json("review_sim2.json")
    orig = data["due_threshold"]
    switch, first, last_run = 100, 100, 199

    # Harness only: the threshold attribute is set per run, so that the original threshold holds
    # before run 100 and the refit one from run 100 on; pick() itself is the module's.
    class Recal(RecalibratedDueFirstScheduler):
        def __init__(self, model, post):
            super().__init__(switch, isotonic_predict, model, orig)
            self.post = post

        def pick(self, run, candidates, k):
            self.threshold = orig if run < switch else self.post
            return super().pick(run, candidates, k)

    class Raw(FSRSDueFirstScheduler):
        def __init__(self, post):
            super().__init__(orig)
            self.post = post

        def pick(self, run, candidates, k):
            self.threshold = orig if run < switch else self.post
            return super().pick(run, candidates, k)

    raw = simulate(data, FSRSDueFirstScheduler(orig))
    iso = isotonic_fit([(rv[2], rv[3]) for rv in window_reviews(raw["reviews"], 0, 99)])
    sims = {}

    def sim(kind, t):
        if (kind, t) not in sims:
            sched = Recal(iso, t) if kind == "recal" else Raw(t)
            res = simulate(data, sched)
            per = per_item_recall(data, res["reviews"])
            for run in (first, last_run):
                assert abs(sum(per[run].values()) / len(per[run]) - res["recall"][run]) < 1e-9
            sims[(kind, t)] = (res, per)
        return sims[(kind, t)]

    loop_orig = sim("recal", orig)[0]
    assert loop_orig["recall"] == simulate(data, RecalibratedDueFirstScheduler(
        switch, isotonic_predict, iso, orig))["recall"]
    assert sim("raw", orig)[0]["recall"] == raw["recall"]

    ids = [it["id"] for it in data["items"]]
    fit_ids, judge_ids = split_half(ids)

    def half_recall(kind, t, half):
        per = sim(kind, t)[1]
        return sum(sum(per[r][i] for i in half) / len(half)
                   for r in range(first, last_run + 1)) / (last_run - first + 1)

    value, rows = fit(RECAL_GRID, orig, lambda t: half_recall("recal", t, fit_ids))
    base_t, brows = fit(RECAL_GRID, orig, lambda t: half_recall("raw", t, fit_ids))
    rep = Report("ex-recal-3", "calc-ex-recal",
                 "3: closed-loop mean true recall 100..199 >= a2 - 0.01",
                 "due threshold from run 100 on, recalibrated scale (brain/calc/nx_fsrs2.py "
                 "DUE_THRESHOLD)", orig, RECAL_GRID,
                 f"{len(ids)} items (recall averaged over the half's items); fit {len(fit_ids)}, "
                 f"judge {len(judge_ids)}; whole-set closed loop at 0.9 "
                 f"{mean_recall(loop_orig['recall'], first, last_run):.4f}, a2 "
                 f"{mean_recall(raw['recall'], first, last_run):.4f}")
    rep.value = value
    rep.lines.append(grid_line(rows, "fit recall (recalibrated loop)"))
    rep.lines.append(grid_line(brows, "fit recall (a2 baseline, threshold from run 100)"))
    rep.lines.append(f"a2 baseline threshold refit: {base_t}")
    lo, bo = half_recall("recal", orig, judge_ids), half_recall("raw", orig, judge_ids)
    lr, br = half_recall("recal", value, judge_ids), half_recall("raw", base_t, judge_ids)
    rep.add("loop recall vs a2 - 0.01", f"{lo:.4f} vs {bo - 0.01:.4f}", lo >= bo - 0.01 - 1e-12,
            f"{lr:.4f} vs {br - 0.01:.4f}", lr >= br - 0.01 - 1e-12)
    rep.lines.append(f"side: whole-set recall at refit, loop "
                     f"{mean_recall(sim('recal', value)[0]['recall'], first, last_run):.4f}, a2 "
                     f"{mean_recall(sim('raw', base_t)[0]['recall'], first, last_run):.4f}")
    return rep


# ---------------------------------------------------------------- minhash

MINHASH_GRID = [0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7]


def rejudge_minhash():
    import importlib.util

    from brain.calc import minhash as mh
    spec = importlib.util.spec_from_file_location("gen_large", DATA / "gen_large.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    num_perm, seed, true_thr = 128, 1, 0.5   # bench/minhash.py NUM_PERM, SEED, THRESHOLD
    texts = [e["text"] for e in load_json("episodes.json")["episodes"]]
    items = gen.generate(texts)
    probe_ids = gen.probes(len(items))
    perms = mh.permutations(num_perm, seed)
    sets = [mh.char_bigrams(t) for t in items]
    sigs = [mh.signature(st, perms, num_perm, seed) for st in sets]
    truth = {p: set(mh.exact_near_duplicates(sets, sets[p], true_thr, exclude=p)) for p in probe_ids}
    fit_p, judge_p = split_half(probe_ids)
    res = {}
    for thr in MINHASH_GRID:
        lsh = mh.build_lsh(sigs, thr, num_perm)
        res[thr] = {p: (set(mh.lsh_near_duplicates(lsh, sigs[p], sets, sets[p], true_thr, exclude=p)),
                        len(lsh.query(sigs[p])) - 1) for p in probe_ids}

    def recall(thr, ps):
        hit = sum(len(res[thr][p][0] & truth[p]) for p in ps)
        tot = sum(len(truth[p]) for p in ps)
        return hit / tot, hit, tot

    def cand(thr, ps):
        return sum(res[thr][p][1] for p in ps) / len(ps)

    limit = len(items) / 10
    value, rows = fit(MINHASH_GRID, true_thr, lambda t: recall(t, fit_p)[0],
                      lambda t: (cand(t, fit_p) <= limit, limit - cand(t, fit_p)))
    rep = Report("minhash-3r", "calc-minhash", "3 (recall part): recall of true >= 0.5 pairs >= 0.9",
                 "LSH index threshold (bench/minhash.py THRESHOLD passed to build_lsh)", true_thr,
                 MINHASH_GRID, f"{len(probe_ids)} probes over {len(items)} generated episodes; fit "
                 f"{len(fit_p)}, judge {len(judge_p)}; the true-pair bar 0.5 is not refit")
    rep.value = value
    rep.lines.append(grid_line(rows, f"fit recall ((x) = mean candidates per probe > {limit:.0f})"))
    rep.lines.append("fit mean LSH candidates per probe: " + ", ".join(
        f"{t}={cand(t, fit_p):.0f}" for t in MINHASH_GRID))
    o, r = recall(true_thr, judge_p), recall(value, judge_p)
    rep.add(f"recall ({o[2]} true pairs)", f"{o[0]:.4f} ({o[1]}/{o[2]})", o[0] >= 0.9 - 1e-12,
            f"{r[0]:.4f} ({r[1]}/{r[2]})", r[0] >= 0.9 - 1e-12)
    rep.lines.append(f"side (judge half): mean candidates per probe original "
                     f"{cand(true_thr, judge_p):.0f}, refit {cand(value, judge_p):.0f} "
                     f"(brute force compares {len(items) - 1}); the speed part of criterion 3 is "
                     f"class I and is not re-judged")
    return rep


GRIDS = [
    (ACTR_GRID, 0.0),
    (SCHED_GRID, 3),
    (DDM_GRID, 0.3),
    (CONFLICT_GRID, 0.01),
    (ENTITY_GRID, 3),
    (BOCPD_GRID, 10),
    (CONFORMAL_GRID, 0.0005),
    (OM_DEDUP_GRID, 0.75),
    (CONTRAST_GRID, 0.8),
    (RESOLVE_PRE_GRID, 0.3),
    (RESOLVE_THR_GRID, 0.6),
    (HEAT_GRID, 5.0),
    (CAUSAL_GRID, 0.01),
    (RECAL_GRID, 0.9),
    (MINHASH_GRID, 0.5),
]

ITEMS = {
    "actr-2": rejudge_actr,
    "ddm-3": rejudge_ddm,
    "conflict-3": rejudge_conflict,
    "hs-entity-2": rejudge_hs_entity,
    "om-scheduler-2": rejudge_om_scheduler,
    "nx-bocpd-1": rejudge_nx_bocpd,
    "ex-conformal": rejudge_ex_conformal,
    "hs-resolve": rejudge_hs_resolve,
    "nx-contrast-1": rejudge_nx_contrast,
    "om-dedup-2-3": rejudge_om_dedup,
    "om-heat-3": rejudge_om_heat,
    "ex-causal-5": rejudge_ex_causal,
    "ex-recal-3": rejudge_ex_recal,
    "minhash-3r": rejudge_minhash,
}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    keys = argv or list(ITEMS)
    reports = []
    for key in keys:
        out = ITEMS[key]()
        for rep in out if isinstance(out, list) else [out]:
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
