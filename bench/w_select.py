"""Measure techniques and judge them without choosing on the numbers that are reported.

    python -m bench.w_select --scratch DIR --measure v_kq [--stage 1]     # rows of every setting, one set
    python -m bench.w_select --scratch DIR --report [--stage 1]           # nested choice, table, JSON

Every question is scored by a decision fitted without it, and, for a technique with several settings,
with the setting chosen without it: for each of the five folds the setting with the best mean over
the selection sets on the other four folds is taken, where those four are themselves scored with
decisions fitted on the remaining three. A fold holds whole conversations, articles or documents.
"""

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

from bench import w_data, w_decide, w_dense, w_run

K = w_decide.FOLDS


def key(cfg):
    return hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:16]


def rank_part(cfg):
    """The part of a configuration that fixes the ranking (and, with "signs", asks for the signs)."""
    out, models = {k: v for k, v in cfg.items() if k != "refuse"}, w_dense.asked_for(cfg.get("refuse"))
    return {**out, "signs": [len(w_run.COLUMNS), *models]} if cfg.get("refuse") else out


class Rows:
    """Scored rows on disk: <scratch>/w_cache/rows/<set>/<hash of the ranking part>.npz."""

    def __init__(self, scratch):
        self.scratch, self.dir, self.bench, self.mem = scratch, Path(scratch) / "w_cache" / "rows", None, {}

    def path(self, name, cfg):
        return self.dir / name / f"{key(rank_part(cfg))}.npz"

    def measure(self, name, cfg):
        p = self.path(name, cfg)
        if not p.exists():
            if self.bench is None:
                self.bench = w_run.Bench(self.scratch, (name,))
            rows, no, groups = self.bench.rows(name, cfg)
            self.bench.kept.clear()
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(f".{os.getpid()}.tmp.npz")
            np.savez(tmp, no=no, groups=np.array(groups, dtype=str), **rows)
            os.replace(tmp, p)
        return p

    def get(self, name, cfg):
        """(rows, no_answer, groups, folds)."""
        p = self.path(name, cfg)
        if p not in self.mem:
            with np.load(p, allow_pickle=False) as z:
                rows = {k: z[k] for k in z.files if k not in ("no", "groups")}
                groups = [str(g) for g in z["groups"]]
                self.mem[p] = rows, z["no"], groups, w_decide.folds_of(groups)
        return self.mem[p]


def judged(rows, no, folds, cfg):
    """(outer, inner): `outer` right-or-not with the decision fitted on the other four folds; `inner[k]`
    the same for every question outside fold k, fitted without fold k and without its own fold."""
    fit, apply = w_run.decider(cfg)
    outer, inner = np.zeros(len(no), dtype=bool), np.zeros((K, len(no)), dtype=bool)

    def right(without):
        m = fit(rows, no, np.nonzero(~np.isin(folds, without))[0])
        return w_decide.correct(rows, no, apply(rows, m))
    for k in range(K):
        outer[folds == k] = right([k])[folds == k]
        for j in range(k):
            ok = right([j, k])
            inner[k][folds == j] = ok[folds == j]
            inner[j][folds == k] = ok[folds == k]
    return outer, inner


class Judge:
    def __init__(self, scratch, names=w_data.SELECTION):
        self.rows, self.names, self.done = Rows(scratch), names, {}
        self.base = {n: self.of(n, {})[0] for n in names}
        self.groups = {n: self.rows.get(n, {})[2] for n in names}

    def of(self, name, cfg):
        k = name, key(cfg)
        if k not in self.done:
            rows, no, _, folds = self.rows.get(name, cfg)
            self.done[k] = judged(rows, no, folds, cfg)
        return self.done[k]

    def mean(self, cfg):
        """The plain cross-fitted mean over the sets of one setting (chosen after the fact)."""
        return float(np.mean([self.of(n, cfg)[0].mean() for n in self.names]))

    def nested(self, settings):
        """({set: right or not}, the setting chosen for each fold)."""
        ok, picks = {n: np.zeros(len(self.base[n]), dtype=bool) for n in self.names}, []
        for k in range(K):
            score = [np.mean([self.of(n, c)[1][k][self.rows.get(n, c)[3] != k].mean() for n in self.names])
                     for c in settings]
            pick = int(np.argmax(score))
            picks.append(pick)
            for n in self.names:
                f = self.rows.get(n, settings[pick])[3] == k
                ok[n][f] = self.of(n, settings[pick])[0][f]
        return ok, picks

    def technique(self, settings):
        """The nested result of a technique, the best setting on all folds and every setting's mean."""
        ok, picks = self.nested(settings)
        r = w_run.compare(ok, self.base, self.groups)
        each = [self.mean(c) for c in settings]
        return {"sets": r, "picks": picks, "each": each, "setting": settings[int(np.argmax(each))]}


def verdict(r):
    """pass: the interval of the mean difference lies above 0 and no set loses more than 0.005;
    candidate: the mean gains at least 0.001 under the same floor; else fail."""
    m = r["sets"]["mean"]
    floor = min(x["delta"] for n, x in r["sets"].items() if n != "mean") >= -0.005
    return "pass" if floor and m["lo"] > 0 else "candidate" if floor and m["delta"] >= 0.001 else "fail"


def stage(n):
    from bench import w_techniques
    return getattr(w_techniques, f"STAGE{n}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--stage", type=int, default=1)
    ap.add_argument("--measure")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    techniques = stage(a.stage)
    if a.measure:
        rows, t0 = Rows(a.scratch), time.time()
        todo = {key(rank_part(c)): c for _, settings in techniques.values() for c in [{}, *settings]}
        for c in todo.values():
            rows.measure(a.measure, c)
        print(f"{a.measure}: {len(todo)} rankings, {time.time() - t0:.0f} s")
    if a.report:
        j = Judge(a.scratch)
        base = w_run.compare(j.base, j.base, j.groups)
        print(w_run.line("baseline", base))
        out = {"baseline": base}
        for name, (slot, settings) in techniques.items():
            r = j.technique(settings)
            r["verdict"], r["slot"] = verdict(r), slot
            out[name] = r
            print(w_run.line(f"{r['verdict']:9s} {name}", r["sets"]), "| picks", r["picks"],
                  "| each", " ".join(f"{x:.4f}" for x in r["each"]), flush=True)
        if a.out:
            Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
