"""Run fixed configurations on test sets: decisions are fitted on the whole selection set of the same
kind (bench/w_data.CALIBRATE_ON) and applied unchanged.

    python -m bench.w_test --scratch DIR --finals FILE --sets t1_kq t1_kl --out FILE

FILE is a JSON object {name: configuration}; it is committed before a fresh set is read. The baseline
(the empty configuration) is always run. Per set: accuracy, difference to the baseline, exact sign
test, and a 95% interval that resamples whole articles, documents or conversations.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from bench import w_data, w_decide, w_run


def outcome(bench, name, cfg):
    """(right or not per question, groups, answered) of a test set under one configuration."""
    fit, apply = w_run.decider(cfg)
    rows, no, _ = bench.rows(w_data.CALIBRATE_ON[name], cfg)
    model = fit(rows, no, np.arange(len(no)))
    rows, no, groups = bench.rows(name, cfg)
    said = apply(rows, model)
    return w_decide.correct(rows, no, said), groups, said, no


def table(bench, names, finals):
    out = {}
    for n in names:
        base, groups, _, no = outcome(bench, n, {})
        out[n] = {"n": len(no), "no_answer": int(no.sum()), "baseline": float(base.mean()), "finals": {}}
        for label, cfg in finals.items():
            ok, _, _, _ = outcome(bench, n, cfg)
            up, down, p = w_decide.sign_test(ok, base)
            lo, hi = w_decide.cluster_bootstrap([ok.astype(float) - base], [groups])
            out[n]["finals"][label] = {
                "acc": float(ok.mean()), "delta": float(ok.mean() - base.mean()), "up": up, "down": down, "p": p,
                "lo": lo, "hi": hi, "answerable": float(ok[~no].mean() - base[~no].mean()),
                "no_answer": float(ok[no].mean() - base[no].mean()) if no.any() else 0.0}
    return out


def show(out):
    for n, r in out.items():
        print(f"{n}: {r['n']} questions, {r['no_answer']} without an answer, baseline {r['baseline']:.4f}")
        for label, x in r["finals"].items():
            print(f"  {label:28s} {x['acc']:.4f} {x['delta']:+.4f} [{x['lo']:+.4f},{x['hi']:+.4f}] +{x['up']} -{x['down']} "
                  f"p {x['p']:.3g} | answerable {x['answerable']:+.4f} no-answer {x['no_answer']:+.4f}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--finals", required=True)
    ap.add_argument("--sets", nargs="+", required=True)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    finals = json.loads(Path(a.finals).read_text(encoding="utf-8"))
    out = table(w_run.Bench(a.scratch), a.sets, finals)
    show(out)
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
