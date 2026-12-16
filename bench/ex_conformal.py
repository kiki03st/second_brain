"""Benchmark: conformal alarm thresholds against the base's fixed-threshold rules (ex-conformal).

Run from the repo root: python bench/ex_conformal.py
Criteria: docs/bench/ex_criteria.md, branch ex-conformal.
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from brain.calc import ex_conformal as cf  # noqa: E402
from brain.calc import nx_bocpd as m  # noqa: E402


def load(name):
    with open(os.path.join(ROOT, "bench", "data", name), encoding="utf-8") as f:
        return json.load(f)


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def evaluate(streams, alarms_by_id):
    """Per-change records (magnitude, delay or None) and false alarms per stream."""
    changes, false_by, extra, n_alarms = [], {}, 0, 0
    for s in streams:
        alarms = alarms_by_id[s["id"]]
        cps = [c["t"] for c in s["changes"]]
        sc = m.score(alarms, cps, window=m.WINDOW)
        n_alarms += len(alarms)
        false_by[s["id"]] = len(sc["false"])
        extra += len(sc["extra"])
        for c in s["changes"]:
            changes.append((s["id"], c["t"], c["magnitude"], sc["detected"].get(c["t"])))
    return {"changes": changes, "false_by": false_by, "extra": extra, "alarms": n_alarms}


def main():
    test = load("streams.json")
    cal = load("calib_streams.json")
    streams = test["streams"]
    total_steps = sum(len(s["flags"]) for s in streams)
    nochange = [s for s in streams if not s["changes"]]
    nochange_steps = sum(len(s["flags"]) for s in nochange)

    score_fns = {"s1": cf.s1_scores, "s2": cf.s2_scores}
    calib = {k: cf.calibration_scores([f(s["flags"]) for s in cal["streams"]])
             for k, f in score_fns.items()}
    test_scores = {k: {s["id"]: f(s["flags"]) for s in streams} for k, f in score_fns.items()}

    alarms = {
        "conformal s1": {i: cf.conformal_alarms(cf.conformal_pvalues(sc, calib["s1"]))
                         for i, sc in test_scores["s1"].items()},
        "conformal s2": {i: cf.conformal_alarms(cf.conformal_pvalues(sc, calib["s2"]))
                         for i, sc in test_scores["s2"].items()},
        "base two-window": {s["id"]: m.two_window_alarms(s["flags"]) for s in streams},
        "base BOCPD": {s["id"]: m.bocpd_alarms(s["flags"]) for s in streams},
    }
    methods = list(alarms)
    res = {k: evaluate(streams, v) for k, v in alarms.items()}

    print(f"test: streams={len(streams)} steps={total_steps} no-change streams={len(nochange)} "
          f"changes={len(res['conformal s1']['changes'])} seed={test['seed']}")
    print(f"calibration: streams={len(cal['streams'])} (no change) seed={cal['seed']}; "
          f"n_cal s1={len(calib['s1'])}, s2={len(calib['s2'])}")
    print(f"conformal: p=(1+#{{cal>=score}})/(1+n_cal), alarm p<={cf.ALPHA}, refractory="
          f"{cf.REFRACTORY}; detection window={m.WINDOW}")
    for k in ("s1", "s2"):
        thr = cf.score_threshold(calib[k])
        print(f"equivalent fixed threshold {k}: score >= {thr} "
              f"(base rule: {'|diff|>=0.2' if k == 's1' else 'P(r<10)>0.5'})")
    print()

    mags = test["magnitudes"]
    groups = [(str(g), lambda x, g=g: x == g) for g in mags] + [(">=0.3", lambda x: x >= 0.3),
                                                                 ("all", lambda x: True)]
    print("| magnitude | n | " + " | ".join(f"{k} rate | {k} mean delay" for k in methods) + " |")
    print("|---|---|" + "---|---|" * len(methods))
    stats = {}
    for name, pred in groups:
        row = [f"| {name}"]
        for meth in methods:
            ch = [c for c in res[meth]["changes"] if pred(c[2])]
            det = [c[3] for c in ch if c[3] is not None]
            stats[(meth, name)] = (len(ch), det)
            if meth == methods[0]:
                row.append(f"{len(ch)}")
            row.append(f"{len(det) / len(ch):.3f} ({len(det)})")
            row.append(f"{mean(det):.1f}")
        print(" | ".join(row) + " |")

    print()
    print("| method | alarms | false | false per 1000 steps | false in no-change streams "
          "(per 1000 steps there) | repeat alarms inside a detection window |")
    print("|---|---|---|---|---|---|")
    fa_all, fa_nc = {}, {}
    for meth in methods:
        r = res[meth]
        nf = sum(r["false_by"].values())
        nfc = sum(r["false_by"][s["id"]] for s in nochange)
        fa_all[meth] = (nf, 1000 * nf / total_steps)
        fa_nc[meth] = (nfc, 1000 * nfc / nochange_steps)
        print(f"| {meth} | {r['alarms']} | {nf} | {fa_all[meth][1]:.3f} | "
              f"{nfc} ({fa_nc[meth][1]:.3f}) | {r['extra']} |")

    # False alarms by base-rate tercile (stream's initial rate; terciles of the 100 test streams).
    order = sorted(streams, key=lambda s: (s["base_rate"], s["id"]))
    n = len(order)
    terciles = [order[: n // 3], order[n // 3: 2 * n // 3], order[2 * n // 3:]]
    print()
    print("False alarms by base-rate tercile (all test streams; no-change streams in brackets)")
    print("| tercile | base rate range | streams (no-change) | "
          + " | ".join(f"{k} false (no-change)" for k in methods) + " |")
    print("|---|---|---|" + "---|" * len(methods))
    for i, tr in enumerate(terciles):
        nc_ids = {s["id"] for s in tr if not s["changes"]}
        row = [f"| {i + 1}", f"{tr[0]['base_rate']:.3f}-{tr[-1]['base_rate']:.3f}",
               f"{len(tr)} ({len(nc_ids)})"]
        for meth in methods:
            fb = res[meth]["false_by"]
            row.append(f"{sum(fb[s['id']] for s in tr)} ({sum(fb[j] for j in nc_ids)})")
        print(" | ".join(row) + " |")

    # Where the false alarms fall: within 130 steps after a true change (past the 50-step window,
    # while the two-window statistic still spans the change) or elsewhere. Information only.
    print()
    print("| method | false alarms 51-130 steps after a true change | elsewhere |")
    print("|---|---|---|")
    for meth in methods:
        near = far = 0
        for s in streams:
            cps = [c["t"] for c in s["changes"]]
            for a in m.score(alarms[meth][s["id"]], cps, window=m.WINDOW)["false"]:
                if any(c + m.WINDOW < a <= c + m.RECENT + m.PREVIOUS for c in cps):
                    near += 1
                else:
                    far += 1
        print(f"| {meth} | {near} | {far} |")

    # Calibration-set validity check in-sample (leave-in): alarms on the calibration streams.
    cal_steps = sum(len(s["flags"]) for s in cal["streams"])
    print()
    for k, f in score_fns.items():
        tot = sum(len(cf.conformal_alarms(cf.conformal_pvalues(f(s["flags"]), calib[k])))
                  for s in cal["streams"])
        print(f"in-sample check: conformal {k} alarms on the calibration streams themselves: "
              f"{tot} ({1000 * tot / cal_steps:.3f} per 1000 steps)")

    def rate(meth):
        nn, det = stats[(meth, ">=0.3")]
        return len(det) / nn, len(det), nn

    def v(ok):
        return "met" if ok else "lower than expected"

    r1, d1, n1 = rate("conformal s1")
    r2, d2, n2 = rate("conformal s2")
    print()
    print("| # | criterion | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1 | conformal s1 detection rate, jumps >= 0.3, >= 0.9 | {r1:.3f} ({d1}/{n1}) | "
          f"{v(r1 >= 0.9)} |")
    nf, x = fa_all["conformal s1"]
    print(f"| 2 | conformal s1 false alarms per 1000 steps (all) <= 0.5 | {x:.3f} "
          f"({nf}/{total_steps}) | {v(x <= 0.5)} |")
    nf, x = fa_nc["conformal s1"]
    print(f"| 3 | conformal s1 false alarms per 1000 steps (no-change streams) <= 1.0 | {x:.3f} "
          f"({nf}/{nochange_steps}) | {v(x <= 1.0)} |")
    print(f"| 4 | conformal s2 detection rate, jumps >= 0.3, >= 0.9 | {r2:.3f} ({d2}/{n2}) | "
          f"{v(r2 >= 0.9)} |")
    nf, x = fa_all["conformal s2"]
    print(f"| (2 for s2) | conformal s2 false alarms per 1000 steps (all) <= 0.5 | {x:.3f} "
          f"({nf}/{total_steps}) | {v(x <= 0.5)} |")
    nf, x = fa_nc["conformal s2"]
    print(f"| (3 for s2) | conformal s2 false alarms per 1000 steps (no-change) <= 1.0 | {x:.3f} "
          f"({nf}/{nochange_steps}) | {v(x <= 1.0)} |")
    print(f"| info | mean delay, jumps >= 0.3 detected: conformal s1 / s2 | "
          f"{mean(stats[('conformal s1', '>=0.3')][1]):.1f} / "
          f"{mean(stats[('conformal s2', '>=0.3')][1]):.1f} | - |")


if __name__ == "__main__":
    main()
