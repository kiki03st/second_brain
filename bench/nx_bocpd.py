"""Benchmark: BOCPD against a two-window rate test on Bernoulli streams (nx-bocpd).

Run from the repo root: python bench/nx_bocpd.py
Criteria: docs/bench/nx_criteria.md, branch nx-bocpd.
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from brain.calc import nx_bocpd as m  # noqa: E402


def load():
    with open(os.path.join(ROOT, "bench", "data", "streams.json"), encoding="utf-8") as f:
        return json.load(f)


def evaluate(data, detector):
    """Per-change records (magnitude, delay or None) and alarm counts over all streams."""
    changes, n_false, n_extra, n_alarms, false_nochange = [], 0, 0, 0, 0
    for s in data["streams"]:
        alarms = detector(s["flags"])
        cps = [c["t"] for c in s["changes"]]
        sc = m.score(alarms, cps, window=m.WINDOW)
        n_alarms += len(alarms)
        n_false += len(sc["false"])
        n_extra += len(sc["extra"])
        if not cps:
            false_nochange += len(sc["false"])
        for c in s["changes"]:
            changes.append((s["id"], c["t"], c["magnitude"], sc["detected"].get(c["t"])))
    return {"changes": changes, "false": n_false, "extra": n_extra, "alarms": n_alarms,
            "false_nochange": false_nochange}


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    if not n:
        return float("nan")
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def main():
    data = load()
    streams = data["streams"]
    total_steps = sum(len(s["flags"]) for s in streams)
    n_nochange = sum(1 for s in streams if not s["changes"])
    nochange_steps = sum(len(s["flags"]) for s in streams if not s["changes"])

    res = {
        "BOCPD": evaluate(data, m.bocpd_alarms),
        "two-window": evaluate(data, m.two_window_alarms),
    }
    mags = data["magnitudes"]

    print(f"streams={len(streams)} steps={total_steps} no-change streams={n_nochange} "
          f"changes={len(res['BOCPD']['changes'])} seed={data['seed']}")
    print(f"BOCPD: Beta(1,1)-Bernoulli, hazard=1/{round(1 / m.HAZARD)}, max_run={m.MAX_RUN}, "
          f"alarm P(r<{m.SHORT})>{m.THRESHOLD}, refractory={m.REFRACTORY}")
    print(f"two-window: last {m.RECENT} vs previous {m.PREVIOUS}, |diff|>={m.DIFF}, "
          f"refractory={m.REFRACTORY}; detection window={m.WINDOW}")
    print()
    print("| magnitude | n | BOCPD detected | BOCPD rate | BOCPD mean delay | "
          "two-window detected | two-window rate | two-window mean delay |")
    print("|---|---|---|---|---|---|---|---|")
    groups = [(str(g), lambda x, g=g: x == g) for g in mags] + [(">=0.3", lambda x: x >= 0.3),
                                                                 ("all", lambda x: True)]
    stats = {}
    for name, pred in groups:
        row = [f"| {name}"]
        for meth in ("BOCPD", "two-window"):
            ch = [c for c in res[meth]["changes"] if pred(c[2])]
            det = [c[3] for c in ch if c[3] is not None]
            stats[(meth, name)] = (len(ch), det)
            if meth == "BOCPD":
                row.append(f"{len(ch)}")
            row.append(f"{len(det)}")
            row.append(f"{len(det) / len(ch):.3f}")
            row.append(f"{mean(det):.1f}")
        print(" | ".join(row) + " |")

    print()
    print("| method | alarms | false | false per 1000 steps | false in no-change streams "
          "(per 1000 steps there) | repeat alarms inside a detection window |")
    print("|---|---|---|---|---|---|")
    for meth in ("BOCPD", "two-window"):
        r = res[meth]
        print(f"| {meth} | {r['alarms']} | {r['false']} | {1000 * r['false'] / total_steps:.3f} | "
              f"{r['false_nochange']} ({1000 * r['false_nochange'] / nochange_steps:.3f}) | "
              f"{r['extra']} |")

    # Delay on the jumps >= 0.3 both methods detected (information).
    bo = {(c[0], c[1]): c[3] for c in res["BOCPD"]["changes"] if c[2] >= 0.3 and c[3] is not None}
    tw = {(c[0], c[1]): c[3] for c in res["two-window"]["changes"]
          if c[2] >= 0.3 and c[3] is not None}
    common = sorted(set(bo) & set(tw))
    print()
    print(f"jumps >=0.3 detected by both: {len(common)}; mean delay BOCPD "
          f"{mean([bo[k] for k in common]):.1f}, two-window {mean([tw[k] for k in common]):.1f}; "
          f"median delay (own detections) BOCPD {median(list(bo.values())):.1f}, "
          f"two-window {median(list(tw.values())):.1f}")

    # Information only: for jumps >= 0.3 that BOCPD's alarm missed, did its posterior still place
    # the change? At t = c + window, P(r_t <= window + 10) > 0.5 means most mass sits on a run
    # that began within the window (plus 10 steps of slack).
    by_id = {s["id"]: s for s in streams}
    missed = [c for c in res["BOCPD"]["changes"] if c[2] >= 0.3 and c[3] is None]
    placed = 0
    for sid, c, _, _ in missed:
        post = m.bocpd_run_length(by_id[sid]["flags"][: c + m.WINDOW + 1])
        if sum(post[: m.WINDOW + 11]) > 0.5:
            placed += 1
    print(f"BOCPD misses of jumps >=0.3: {len(missed)}; of these, at step c+{m.WINDOW} the "
          f"posterior put > 0.5 on a run that began within the last {m.WINDOW + 10} steps: "
          f"{placed}")

    n_big, det_big = stats[("BOCPD", ">=0.3")]
    rate_big = len(det_big) / n_big
    fa = 1000 * res["BOCPD"]["false"] / total_steps
    d_bo = mean(det_big)
    d_tw = mean(stats[("two-window", ">=0.3")][1])
    print()
    print("| # | criterion | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1 | BOCPD detection rate, jumps >= 0.3, >= 0.9 | {rate_big:.3f} "
          f"({len(det_big)}/{n_big}) | {'met' if rate_big >= 0.9 else 'lower than expected'} |")
    print(f"| 2 | BOCPD false alarms per 1000 steps <= 0.5 | {fa:.3f} "
          f"({res['BOCPD']['false']}/{total_steps} steps) | "
          f"{'met' if fa <= 0.5 else 'lower than expected'} |")
    print(f"| 3 | BOCPD mean delay, jumps >= 0.3 detected, <= baseline's | {d_bo:.1f} vs "
          f"{d_tw:.1f} | {'met' if d_bo <= d_tw else 'lower than expected'} |")


if __name__ == "__main__":
    main()
