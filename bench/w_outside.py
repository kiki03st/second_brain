"""The finished harness on LongMemEval, chats this project had no part in (docs/bench/w4_criteria.md).
Nothing is chosen on it.

    python -m bench.w_outside --scratch DIR --finals FILE --measure lme_01 lme_02     # and the other sets
    python -m bench.w_outside --scratch DIR --finals FILE --report --out FILE
    python -m bench.w_outside --scratch DIR --finals FILE --placed --out FILE         # after the fact: `placed`
    python -m bench.w_outside --scratch DIR --finals FILE --why --out FILE            # after the fact: `placed`, `arms`

With `--kept NAME` a measurement lies in a folder of its own; `--beside FILE NAME` takes an earlier one along with it.

Two numbers per question: `first`, whether the first memory is a right one (the ranking alone, questions
with an answer only), and `right`, whether the harness is right after deciding to answer or to refuse. The
decision is the one fitted on LoCoMo (bench/w_data.CALIBRATE_ON), unchanged.
"""

import argparse
import collections
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

from bench import w_arms, w_data, w_decide, w_ltr, w_run, w_test

COMPARED = ("baseline", "stage 2 winner")        # what every configuration is compared with


def folder(scratch, kept="outside"):
    d = Path(scratch) / "w_cache" / kept
    d.mkdir(parents=True, exist_ok=True)
    return d


def measure(scratch, finals, names, kept="outside"):
    bench = w_run.Bench(scratch)
    for name in names:
        t0, out = time.time(), {}
        for k, cfg in enumerate(finals.values()):
            rows, said, groups, no = w_test.answers(bench, name, cfg)
            out[f"first{k}"], out[f"right{k}"] = rows["hit"], w_decide.correct(rows, no, said)
            out[f"path{k}"] = rows.get("path", np.zeros(len(no), dtype=int))
            out[f"pos{k}"] = rows["pos"]
        qs = [q for f in bench.of(name).frames for q in f.queries]
        asks = [i in f.exempt for f in bench.of(name).frames for i in range(len(f.queries))]
        tmp = folder(scratch, kept) / f"{name}.{os.getpid()}.tmp.npz"
        np.savez(tmp, finals=json.dumps(finals, sort_keys=True), groups=np.array(groups), no=no, latest=np.array(asks),
                 ids=np.array([q["id"] for q in qs]), kinds=np.array([q["kind"] for q in qs]), **out)
        os.replace(tmp, folder(scratch, kept) / f"{name}.npz")
        for held in (bench.arms, bench.kept):               # the next set does not need this one's arrays
            for key in [k for k in held if k[0] == name]:
                del held[key]
        print(f"{name}: {len(no)} questions, {time.time() - t0:.0f} s", flush=True)


def load(scratch, finals, names=w_data.LME_SETS, kept="outside"):
    parts = [np.load(folder(scratch, kept) / f"{n}.npz", allow_pickle=False) for n in names]
    for z in parts:
        assert json.loads(str(z["finals"])) == finals
    return {k: np.concatenate([z[k] for z in parts]) for k in parts[0].files if k != "finals"}


def joined(scratch, pairs, names=w_data.LME_SETS):
    """Several measurements of the same questions as one; `pairs`: [(configurations, the folder they are kept in)]."""
    out, finals = {}, {}
    for some, kept in pairs:
        z = load(scratch, some, names, kept)
        if out and not all(np.array_equal(out[k], z[k]) for k in ("ids", "no", "kinds", "latest")):
            raise SystemExit(f"{kept} holds other questions")
        out.update({k: z[k] for k in ("ids", "no", "kinds", "latest", "groups")})
        for k, (label, cfg) in enumerate(some.items()):
            if label not in finals:
                out.update({f"{what}{len(finals)}": z[f"{what}{k}"] for what in ("first", "right", "path", "pos")})
                finals[label] = cfg
    return out, finals


def report(z, finals):
    """{kind: {n, <configuration>: {first, right, and the difference to each of COMPARED}}}; "answerable" holds all
    questions with an answer, "all" every question."""
    no, out, at = z["no"], {}, {label: k for k, label in enumerate(finals)}
    kinds = {"all": np.ones(len(no), dtype=bool), "answerable": ~no, "noanswer": no,
             "asks for the latest": z["latest"] & ~no,
             **{str(k): z["kinds"] == k for k in np.unique(z["kinds"]) if k != "noanswer"}}
    for kind, use in kinds.items():
        out[kind] = {"n": int(use.sum())}
        for label, k in at.items():
            r = {"moved_by_series": int((z[f"path{k}"][use] == 1).sum()),
                 "moved_by_nametag": int((z[f"path{k}"][use] == 2).sum())}
            for what in ("first", "right"):
                some = use & ~no if what == "first" else use
                a = z[f"{what}{k}"][some]
                r[what] = {"acc": float(a.mean()) if len(a) else None}
                for to in COMPARED:
                    if len(a) and to != label:
                        b = z[f"{what}{at[to]}"][some]
                        up, down, p = w_decide.sign_test(a, b)
                        r[what]["against " + to] = {"delta": float(a.mean() - b.mean()), "up": up, "down": down, "p": p}
            out[kind][label] = r
    return out


# ---------------------------------------------------------------- which arm of stage 3 it is, looked up afterwards

def subsets(more):
    """None of the arms `more`, each alone, all but each, all."""
    return [(), *((a,) for a in more), *(tuple(b for b in more if b != a) for a in more), tuple(more)]


def columns(more, some):
    """The columns of w_ltr.candidates that hold the FEATURES and the arms `some` out of `more`."""
    every, first = (*w_ltr.ARMS, *more), len(w_ltr.FEATURES) - 2 * len(w_ltr.ARMS)
    keep = [k for k, a in enumerate(every) if a in w_ltr.ARMS or a in some]
    return [*range(first), *(first + k for k in keep), *(first + len(every) + k for k in keep)]


def place(f, i, p):
    """Where memory `p` stands to the right memories of question `i`: "right", "reply" (the turn after one), "session"
    (elsewhere in a session with one) or "elsewhere"."""
    of, gold = [m.rsplit(":", 1)[0] for m in f.ids], {int(g) for g in f.gold_reps[i]}
    if p in gold:
        return "right"
    return "elsewhere" if of[p] not in {of[g] for g in gold} else "reply" if p - 1 in gold and of[p] == of[p - 1] else "session"


def assistant(f, p):
    return f.texts[p].startswith("assistant:")


def placed(scratch, pairs, one="stage 2 winner", other="final harness"):
    """What stands first under every configuration of `pairs` (as in `joined`), from the saved positions: the share in a
    session with a right memory and the share said by the assistant. `lost`: where `one` is right first and `other` is
    not, the place, the speaker and the median length in words of what stands there instead."""
    labels, first = list(dict.fromkeys(label for some, _ in pairs for label in some)), []
    a, b = labels.index(one), labels.index(other)
    for name in w_data.LME_SETS:                        # one set at a time: all of them do not fit into the memory
        z, at = joined(scratch, pairs, (name,))[0], [(f, i) for f in w_arms.frames(name, scratch) for i in range(len(f.queries))]
        # first: per question and configuration (place, assistant, words)
        for q in np.nonzero(~z["no"])[0]:
            f, i = at[q]
            first.append([(place(f, i, p), assistant(f, p), len(f.tokens[p])) for p in (int(z[f"pos{k}"][q]) for k in range(len(labels)))])
    lost = [(r[a], r[b]) for r in first if r[a][0] == "right" != r[b][0]]
    where = collections.Counter(("assistant" if said else "user") + ", " + at for _, (at, said, _) in lost)
    return {"configurations": {label: {"session": float(np.mean([r[k][0] != "elsewhere" for r in first])),
                                       "assistant": float(np.mean([r[k][1] for r in first]))} for k, label in enumerate(labels)},
            "lost": {"questions": len(lost), "by place": dict(where.most_common()),
                     "words of the right one": float(np.median([x[2] for x, _ in lost])),
                     "words of the other": float(np.median([y[2] for _, y in lost]))}}


def arms(scratch, final, names=w_data.LME_SETS):
    """{arms the trees read: {first, session, assistant}} for the trees of the final harness without its rules, fitted
    with every one of `subsets`; the last two as in `placed`."""
    cfg = {k: v for k, v in final.items() if k not in ("ranker", "refuse", "series", "nametag")}
    more, bench = tuple(cfg["features"]), w_run.Bench(scratch)
    asked, chosen = {k: v for k, v in cfg.items() if k != "features"}, w_data.SELECTION
    cands = {n: w_ltr.candidates(bench, n, cfg) for n in chosen}
    folds = {n: w_decide.folds_of(bench.rows(n, asked)[2]) for n in chosen}
    cut = {some: columns(more, some) for some in subsets(more)}
    trees = {some: w_ltr.fit_trees({n: {**c, "x": c["x"][:, cols]} for n, c in cands.items()}, folds, ()) for some, cols in cut.items()}
    out = {some: {"first": [], "session": [], "assistant": []} for some in cut}
    for n in names:
        old, no, _ = bench.rows(n, asked)
        c, frames = w_ltr.candidates(bench, n, cfg), bench.of(n, cfg).frames
        at = [(f, i) for f in frames for i in range(len(f.queries))]
        for some, cols in cut.items():
            r = w_ltr.reorder(c, trees[some].predict_proba(c["x"][:, cols])[:, 1], old)
            for q in np.nonzero(~no)[0]:
                (f, i), p = at[q], int(r["pos"][q])
                out[some]["first"].append(bool(r["hit"][q]))
                out[some]["session"].append(place(f, i, p) != "elsewhere")
                out[some]["assistant"].append(assistant(f, p))
        for kept in (bench.arms, bench.kept):
            for key in [k for k in kept if k[0] == n]:
                del kept[key]
    return {some: {k: np.array(v) for k, v in r.items()} for some, r in out.items()}


def told(got):
    """The table of `arms`: shares, and the exact sign test of `first` against the trees with none and with all."""
    each, out = list(got), []
    for some, r in got.items():
        row = {"arms": list(some), **{k: float(v.mean()) for k, v in r.items()}}
        for name, to in (("none", each[0]), ("all", each[-1])):
            up, down, p = w_decide.sign_test(r["first"], got[to]["first"])
            row["against " + name] = {"up": up, "down": down, "p": p}
        out.append(row)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--finals", required=True)
    ap.add_argument("--measure", nargs="+")
    ap.add_argument("--kept", default="outside", help="the folder under w_cache for what is measured")
    ap.add_argument("--beside", nargs=2, action="append", default=[], metavar=("FILE", "NAME"))
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--placed", action="store_true")
    ap.add_argument("--why", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    finals = json.loads(Path(a.finals).read_text(encoding="utf-8"))
    pairs = [*((json.loads(Path(f).read_text(encoding="utf-8")), kept) for f, kept in a.beside), (finals, a.kept)]
    if a.measure:
        measure(a.scratch, finals, a.measure, a.kept)
    if a.placed or a.why:
        out = {"placed": placed(a.scratch, pairs)}
        print(json.dumps(out["placed"], indent=1))
    if a.why:
        out["arms"] = told(arms(a.scratch, finals["final harness"]))
        for r in out["arms"]:
            print(f"first {r['first']:.4f} session {r['session']:.4f} assistant {r['assistant']:.4f}", *(
                f"| against {k[8:]} +{x['up']} -{x['down']} p {x['p']:.2g}" for k, x in r.items() if k.startswith("against")),
                "|", " ".join(r["arms"]) or "none")
    if a.report:
        z, finals = joined(a.scratch, pairs)
        out = report(z, finals)
        for kind, r in out.items():
            print(f"{kind} ({r['n']})")
            for label in finals:
                x = r[label]
                print(f"  {label:44s}", " | ".join(
                    f"{what} {x[what]['acc']:.4f} " + " ".join(
                        f"{d['delta']:+.4f} (+{d['up']} -{d['down']}, p {d['p']:.2g})" for t, d in x[what].items() if t != "acc")
                    for what in ("first", "right") if x[what]["acc"] is not None),
                    f"| moved {x['moved_by_series']} {x['moved_by_nametag']}")
    if a.out and (a.placed or a.why or a.report):
        Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
