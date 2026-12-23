"""Every combination of the techniques that gained alone (docs/bench/w6_criteria.md), on the choosing halves.

    python -m bench.w_chat_combo --scratch DIR --singles runs/w6/singles.json --jobs 4 --out runs/w6/combos.json

A technique takes part when it gained at least GAIN alone, with its best setting. The same numbers as bench/w_chat.score gives
(tests/test_w_chat.py), computed for all mixtures of a question at once. `nodisc` takes part although it gained nothing alone:
on top of `who` it does (looked up before this sweep, docs/bench/w6.md).
"""

import argparse
import itertools
import json
import multiprocessing
import sys
import time

import numpy as np

from bench import w_chat as C, w_chat_run as R
from brain.calc.harness import pipeline as P
from brain.calc.w6 import turns, whose

GAIN = 0.005
LEX, POST = ("len", "lend", "ack", "echoed", "frame", "words", "own"), ("nodisc", "nohand", "back", "role", "who", "twin", "newest")


def merged(cfgs):
    out = {}
    for c in cfgs:
        out.update({k: v for k, v in c.items() if k != "mix"})
        if "mix" in c:
            out["mix"] = {**out.get("mix", {}), **c["mix"]}
    return out


def subsets(names):
    return [s for r in range(len(names) + 1) for s in itertools.combinations(names, r)]


def plan(chosen):
    """(lexical subsets, mixture subsets, later subsets) of the techniques `chosen` {name: cfg}."""
    lex, post = [n for n in chosen if n in LEX], [n for n in chosen if n in POST]
    mix = [n for n in chosen if n not in LEX and n not in POST]
    assert all(set(chosen[n]) == {"mix"} and len(chosen[n]["mix"]) == 1 for n in mix)
    return subsets(lex), subsets(mix), subsets(post)


def tops(q, chosen, parts):
    """The first memory of question `q` under every combination: lexical x later x mixtures."""
    lexes, mixes, posts = parts
    arms = [next(iter(chosen[n]["mix"].items())) for n in mixes[-1]]
    odds = np.array([[arms[k][1] / (1 - arms[k][1]) if mixes[-1][k] in m else 0.0 for k in range(len(arms))] for m in mixes])
    out = np.full((len(lexes), len(posts), len(mixes)), -1, dtype=np.int32)
    asked, other, to, reply = q.row("share"), q.row("other"), q.row("answers"), q.reply
    temporal, held = q.row("temporal"), q.tf > 0
    asks = np.nonzero(to >= 0)[0]
    asks = asks[asked[asks] > 0]
    if other.any():
        asks = asks[~other[to[asks]]]
    rep, done = turns.repeated(held, q.idf, q.prompt), turns.outdone(held, q.reply)
    echo = np.nonzero(reply & (q.prompt >= 0) & (rep > 0))[0]
    wrong = reply != (q.whose == whose.ASSISTANT) if q.whose != whose.BOTH else np.zeros(q.n, dtype=bool)
    s_, m_ = float(q.ask("s")), float(q.ask("m"))
    for i, ls in enumerate(lexes):
        lex, top = C.lexical(q, merged([chosen[n] for n in ls]))
        base = lex / top
        x = base[None] if not arms else (base[None] + odds @ np.stack([C.share(q, a, lex, top) for a, _ in arms])) / (1 + odds.sum(axis=1, keepdims=True))
        x = top * x
        fused = np.where(x > 0, 1.0 / (1.0 + np.exp(-s_ * (x - m_))), 0.0)
        if temporal.max() > 0:
            fused = (fused + np.where(temporal > 0, temporal / temporal.max(), 0.0)) / 2
        for j, ps in enumerate(posts):
            c = merged([chosen[n] for n in ps])
            s = fused * (1 - (P.Q_DISCOUNT if c.get("ask", 1) else 0.0) * asked)
            s[:, other] *= P.ATTR_WEIGHT
            if c.get("hand", 1) and len(asks):
                np.maximum.at(s, (slice(None), to[asks]), P.HANDOFF * fused[:, asks] * asked[asks])
            if c.get("back") and len(echo):
                part = c["back"] * rep[echo]
                got = s[:, echo]
                s[:, echo] = got * (1.0 - part)
                np.maximum.at(s, (slice(None), q.prompt[echo]), part * got)
            if c.get("role") is not None:
                s[:, reply] *= c["role"]
            if c.get("who") is not None:
                s[:, wrong] *= c["who"]
            if c.get("twin") is not None:
                s[:, done] *= c["twin"]
            p = q.n - 1 - np.argmax(s[:, ::-1], axis=1)
            some = s[np.arange(len(s)), p] > 0
            if q.ask("current") or c.get("newest"):
                for k in np.nonzero(some)[0]:
                    p[k] = C.first(q, s[k], c)[0]
            out[i, j] = np.where(some, p, -1)
    return out


def work(args):
    scratch, chosen, some = args
    half = C.Half(scratch)
    C.teach(half, [n for n in C.LEARNED if n in chosen])
    parts, out = plan(chosen), {}
    for k in some:
        q = half.qs[k]
        gold = np.r_[q.row("gold"), False]
        out[k] = np.packbits(gold[tops(q, chosen, parts)].ravel())
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--singles", required=True)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--show", type=int, default=10)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    t0 = time.time()
    with open(a.singles, encoding="utf-8") as fh:
        singles = json.load(fh)
    chosen = {n: singles[n]["cfg"] for n in R.SINGLES if singles[n]["delta"] >= GAIN or n == "nodisc"}
    parts = plan(chosen)
    size = [len(p) for p in (parts[0], parts[2], parts[1])]
    labels = [(*x, *z, *y) for x in parts[0] for y in parts[2] for z in parts[1]]
    print(f"{len(chosen)} techniques, {len(labels)} combinations: " + ", ".join(f"{n} {json.dumps(c)}" for n, c in chosen.items()), flush=True)
    half = C.Half(a.scratch)
    use = np.nonzero(~half.no)[0]
    jobs = [(a.scratch, chosen, use[k::a.jobs * 4].tolist()) for k in range(a.jobs * 4)]
    ok = np.zeros((len(labels), len(half.no)), dtype=bool)
    with multiprocessing.get_context("spawn").Pool(a.jobs) as pool:
        for got in pool.imap_unordered(work, jobs):
            for k, bits in got.items():
                ok[:, k] = np.unpackbits(bits, count=int(np.prod(size)))
    print(f"measured in {time.time() - t0:.0f} s", flush=True)
    np.savez_compressed(C.T.folder(a.scratch) / "combos.npz", ok=np.packbits(ok, axis=1), labels=json.dumps(labels), chosen=json.dumps(chosen))

    def c3(use):
        return np.mean([ok[:, use & (half.source == s)].mean(axis=1) for s in half.half], axis=0)
    every = ~half.no
    by = {s: ok[:, every & (half.source == s)].mean(axis=1) for s in half.half}
    base = ok[labels.index(())]
    total, floor = c3(every), np.min([by[s] - by[s][labels.index(())] for s in by], axis=0) >= -0.01
    order = [k for k in np.argsort(-total, kind="stable") if floor[k]]
    out = {"chosen": chosen, "combinations": len(labels), "within the floor": int(floor.sum()), "top": []}
    for k in order[:a.show]:
        r = C.compare(half, ok[k], base)
        out["top"].append({"what": labels[k], **r})
        print(C.line(" + ".join(labels[k]), r))
    nested, picks = np.zeros(len(half.no), dtype=bool), []
    for f in range(C.w_decide.FOLDS):
        rest = every & (half.fold != f)
        low = np.min([(ok[:, rest & (half.source == s)].mean(axis=1) - base[rest & (half.source == s)].mean()) for s in half.half], axis=0) >= -0.01
        k = int(np.argmax(np.where(low, c3(rest), -1)))
        picks.append(labels[k])
        nested[half.fold == f] = ok[k][half.fold == f]
    r = C.compare(half, nested, base)
    print(C.line("chosen inside the folds", r))
    for p in picks:
        print("    ", " + ".join(p))
    # how much a technique brings on average over all combinations of the others
    has = {n: np.array([n in l for l in labels]) for n in chosen}
    gain = {n: float(total[has[n]].mean() - total[~has[n]].mean()) for n in chosen}
    w = has.get("who")
    with_who = {n: float(total[has[n] & w].mean() - total[~has[n] & w].mean()) for n in chosen if n != "who"} if w is not None else {}
    print("mean gain", {n: round(v, 4) for n, v in sorted(gain.items(), key=lambda x: -x[1])})
    print("with who", {n: round(v, 4) for n, v in sorted(with_who.items(), key=lambda x: -x[1])})
    out.update(nested={**r, "picks": picks}, mean_gain=gain, mean_gain_with_who=with_who)
    if a.out:
        C.dump(a.out, out)
    print(f"{time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
