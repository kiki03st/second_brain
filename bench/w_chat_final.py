"""The finals for chats with an assistant (docs/bench/w6_criteria.md).

    python -m bench.w_chat_final --scratch DIR --finals runs/w6/finals.json --half choose  --out runs/w6/choosing.json
    python -m bench.w_chat_final --scratch DIR --finals runs/w6/finals.json --half confirm --out runs/w6/confirming.json
    python -m bench.w_chat_final --scratch DIR --finals runs/w6/finals.json --half longer  --out runs/w6/longer.json

A final is a configuration of bench/w_chat.score ("rules") or a ranker of bench/w_chat_ltr.py ("ranker", "blocks"), and one of
the four ways of bench/w_chat_decide.py to answer or refuse. On the choosing halves everything that is fitted is fitted without the
fold it is judged on; on the other halves it is fitted on all of the choosing halves and never sees what it is judged on.
`--carry` fits on two data sets of the choosing halves and reads the third.
"""

import argparse
import copy
import itertools
import json
import sys
import time

import numpy as np

from bench import w_chat as C, w_chat_decide as D, w_chat_ltr as L, w_chats, w_decide

HALVES = {"choose": w_chats.CHOOSE, "confirm": w_chats.CONFIRM, "longer": w_chats.LONGER}
RANKERS = {"trees": L.Trees, "linear": L.Linear}


def readers_of(final):
    """The readers a final needs."""
    return [*final.get("rules", {}).get("read", {}), *(b[5:] for b in final.get("blocks", ()) if b.startswith("read_"))]


def part(half, keep):
    """The questions `keep` of a half, as a half."""
    out, at = copy.copy(half), np.nonzero(keep)[0]
    out.half = {s: v for s, v in half.half.items() if (half.source[at] == s).any()}
    out.qs = [half.qs[k] for k in at]
    for a in ("source", "sets", "no", "kind", "group", "fold"):
        setattr(out, a, getattr(half, a)[at])
    return out


def learn_prior(taught, judged):
    """The learned sign of a turn alone: for a question of `taught` without its fold, for one of `judged` from all of `taught`."""
    C.teach(taught, ("fact",))
    if judged is not taught:
        model = C.telling_model(taught, ())
        for q in judged.qs:
            q.more["fact"] = C.telling_of(model, q)


def of_rules(half, cfg):
    """(first memories, their scores, the next best score over it, whether a right memory is among the first five)."""
    pos, top, second, five = [], [], [], []
    for q in half.qs:
        s = C.score(q, cfg)
        p, v = C.first(q, s, cfg)
        rest = np.delete(s, p) if p >= 0 else s
        pos.append(p)
        top.append(v)
        second.append(rest.max(initial=0.0) / v if v > 0 else 0.0)
        five.append(0 < C.rank(q, s, p) <= 5)
    return np.array(pos), np.array(top), np.array(second), np.array(five)


def of_marks(pool, p):
    """The same from a ranker's mark per candidate; a mark that can be negative is put on 0 to 1."""
    p = 1.0 / (1.0 + np.exp(-p)) if len(p) and (p.min() < 0 or p.max() > 1) else p
    pos, n = pool.firsts(p), len(pool.begin) - 1
    top, second, five = np.zeros(n), np.zeros(n), np.zeros(n, dtype=bool)
    for k in range(n):
        at = pool.order(p, k)
        if len(at):
            top[k], second[k] = p[at[0]], p[at[1]] / p[at[0]] if len(at) > 1 and p[at[0]] > 0 else 0.0
            five[k] = pool.y[at[:5]].any()
    return pos, top, second, five


def ranked(final, taught, judged, pools):
    """((first, score, second, five) on `taught` without the own fold, the same on `judged`)."""
    if "rules" in final:
        got = of_rules(taught, final["rules"])
        return got, got if judged is taught else of_rules(judged, final["rules"])
    make = lambda: RANKERS[final["ranker"]](tuple(final["blocks"]))  # noqa: E731
    inside = of_marks(pools[0], L.cross_fitted(make, pools[0]))
    if judged is taught:
        return inside, inside
    model = make().fit(pools[0], np.ones(len(pools[0].q), dtype=bool))
    return inside, of_marks(pools[1], model.predict(pools[1], np.ones(len(pools[1].q), dtype=bool)))


def judge(finals, taught, judged):
    """{final: {"first": right or not, "right": {way: right or not}, "pos": first memories}} on `judged`. The readers of one final
    need not have read the same candidates as those of another."""
    out, pools = {}, None
    learn_prior(taught, judged)
    readers = list(dict.fromkeys(m for f in finals.values() if "blocks" in f for m in readers_of(f)))
    for name, f in finals.items():
        if "blocks" in f and pools is None:
            pools = [L.Pool(taught, readers), None if judged is taught else L.Pool(judged, readers)]
        own = readers_of(f)
        for half in (taught, judged):
            C.reads(half, own)
        inside, there = ranked(f, taught, judged, pools)
        if judged is taught:
            right = D.cross_fitted(taught, *inside[:3], own)
        else:
            said = D.answered(judged, *there[:3], D.fit(taught, *inside[:3], np.ones(len(taught.no), dtype=bool), own), own)
            right = {w: D.right(judged, there[0], said[w]) for w in D.WAYS}
        out[name] = {"first": judged.hits(there[0]), "right": right, "pos": there[0], "five": there[3]}
    return out


def side(half, got):
    """What is watched on the side: who says the first memory, and in LongMemEval, for the questions some memory holds the words of
    the answer of, whether the first memory holds them, whoever says it, and whether it does or is right by the labels."""
    says = np.array([p >= 0 and bool(q.reply[p]) for q, p in zip(half.qs, got["pos"])])
    out = {"assistant first": half.by_source(says)}
    if "longmemeval" in half.half:
        can = np.array([bool(q.ask("answer_known")) and bool(q.row("holds").any()) for q in half.qs]) & ~half.no & (half.source == "longmemeval")
        holds = np.array([p >= 0 and bool(q.row("holds")[p]) for q, p in zip(half.qs, got["pos"])])
        out.update({"holds the answer": float(holds[can].mean()), "right or holds the answer": float((holds | half.hits(got["pos"]))[can].mean()),
                    "of": int(can.sum())})
    return out


def versus(half, a, b, use=None):
    r = C.compare(half, a, b, use)
    return {k: r[k] for k in ("c3", "delta", "by", "interval", "up", "down", "p")}


def show(label, r):
    return (f"{label:46s} {r['c3']:.4f} {r['delta']:+.4f} [{r['interval'][0]:+.4f} {r['interval'][1]:+.4f}] +{r['up']} -{r['down']} p {r['p']:.1e} | "
            + " ".join(f"{s[:4]} {d:+.4f}" for s, d in r["by"].items()))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--finals", required=True)
    ap.add_argument("--half", choices=HALVES, required=True)
    ap.add_argument("--carry", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    t0 = time.time()
    with open(a.finals, encoding="utf-8") as fh:
        finals = json.load(fh)
    taught = C.Half(a.scratch)
    judged = taught if a.half == "choose" else C.Half(a.scratch, HALVES[a.half])
    out = {"half": a.half, "questions": {s: int((judged.source == s).sum()) for s in judged.half}, "carry": a.carry}
    if a.carry:
        no = np.zeros(len(judged.no), dtype=bool)
        got = {n: {"first": no.copy(), "right": {w: no.copy() for w in D.WAYS}, "pos": np.full(len(no), -1), "five": no.copy()} for n in finals}
        for s in judged.half:
            there = judged.source == s
            for n, x in judge(finals, part(taught, taught.source != s), part(judged, there)).items():
                for w in ("first", "pos", "five"):
                    got[n][w][there] = x[w]
                for w in D.WAYS:
                    got[n]["right"][w][there] = x["right"][w]
    else:
        got = judge(finals, taught, judged)
    every = np.ones(len(judged.no), dtype=bool)
    old = {k: C.known(judged, w) for k, w in C.KNOWN.items()}
    print(f"{len(judged.qs)} questions, {time.time() - t0:.0f} s")
    x = of_rules(judged, {})                         # the baseline's first five; of the other two only the first memory is kept
    assert np.array_equal(x[0], old["baseline"]["pos"])
    out["baseline, among the first five"] = judged.by_source(x[3])
    for k, x in old.items():
        out[k] = {"first": judged.by_source(x["first"]), "right": judged.by_source(x["right"], every), **side(judged, x)}
        print(f"{k:16s} first {judged.c3(x['first']):.4f} {out[k]['first']} right {judged.c3(x['right'], every):.4f} {out[k]['right']}")
    for n, x in got.items():
        way = finals[n].get("way", "always")
        r = out[n] = {"way": way, "first": judged.by_source(x["first"]), "among the first five": judged.by_source(x["five"]), "right": {w: judged.by_source(v, every) for w, v in x["right"].items()}, **side(judged, x)}
        print(f"\n{n}: {json.dumps({k: v for k, v in finals[n].items()})[:400]}")
        print(f"   first {r['first']}  among the first five {r['among the first five']}  right " + " ".join(f"{w} {judged.c3(v, every):.4f}" for w, v in x["right"].items()))
        for k, o in old.items():
            r[f"first against {k}"] = versus(judged, x["first"], o["first"])
            r[f"right against {k}"] = versus(judged, x["right"][way], o["right"], every)
            print(show(f"   first against {k}", r[f"first against {k}"]))
            print(show(f"   right ({way}) against {k}", r[f"right against {k}"]), flush=True)
        r["kinds"] = {f"{s}: {k}": [int(u.sum()), *(float(v[u].mean()) for v in (old["baseline"]["first"], old["stage 2 winner"]["first"], x["first"]))]
                      for s in judged.half for k in sorted(set(judged.kind[judged.source == s]))
                      for u in [(judged.source == s) & (judged.kind == k) & ~judged.no] if u.any()}
    out["one another"] = {}
    for x, y in itertools.combinations(got, 2):
        for what in ("first", "right"):
            u, v = (g[what] if what == "first" else g[what][finals[n].get("way", "always")] for n, g in ((y, got[y]), (x, got[x])))
            r = out["one another"][f"{what}: {y} against {x}"] = versus(judged, u, v, None if what == "first" else every)
            print(show(f"{what}: {y} against {x}", r))
    if a.out:
        C.dump(a.out, out)
    print(f"{time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
