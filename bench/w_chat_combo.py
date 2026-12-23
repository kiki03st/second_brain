"""Every combination of the techniques that gained alone (docs/bench/w6_criteria.md), on the choosing halves.

    python -m bench.w_chat_combo --scratch DIR --singles runs/w6/singles.json --jobs 4 --out runs/w6/combos.json

A technique takes part when it gained at least GAIN alone, with its best setting. The same numbers as bench/w_chat.score gives
(tests/test_w_chat.py), computed for all mixtures and all sets of readers of a question at once. `nodisc` takes part although it
gained nothing alone: on top of `who` it does (looked up before the first sweep, docs/bench/w6.md). Shown are the ten best of all,
of those without a reader, and of those without a reader and without anything learned here. For each group the best one is also
chosen on two data sets and read on the third.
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
from brain.calc.w6 import turns

GAIN = 0.005
LEX = ("len", "lend", "ack", "echoed", "carry", "frame", "words", "own")
POST = ("nodisc", "askfor", "nohand", "back", "wish", "change", "role", "who", "twin", "newest", "fresh")


FORMS = {"read_hs", "read_hsa", "read_hsb"}          # one model, asked in three ways: at most one of them


def merged(cfgs):
    """One configuration out of several."""
    out = {}
    for c in cfgs:
        for k, v in c.items():
            out[k] = {**out.get(k, {}), **v} if isinstance(v, dict) else v
    return out


def subsets(names):
    return [s for r in range(len(names) + 1) for s in itertools.combinations(names, r)]


def plan(chosen):
    """(lexical subsets, mixture subsets, later subsets, sets of readers) of the techniques `chosen` {name: cfg}."""
    lex, post, read = [n for n in chosen if n in LEX], [n for n in chosen if n in POST], [n for n in chosen if n.startswith("read_")]
    mix = [n for n in chosen if n not in LEX and n not in POST and n not in read]
    assert all(set(chosen[n]) == {"mix"} and len(chosen[n]["mix"]) == 1 for n in mix)
    return subsets(lex), subsets(mix), subsets(post), [s for s in subsets(read) if len(FORMS & set(s)) < 2]


def labels_of(parts):
    """The combinations in the order of `tops`."""
    lexes, mixes, posts, reads = parts
    return [(*x, *z, *y, *r) for x in lexes for y in posts for z in mixes for r in reads]


def tops(q, chosen, parts):
    """The first memory of question `q` under every combination: lexical x later x mixtures x readers."""
    lexes, mixes, posts, reads = parts
    arms = [next(iter(chosen[n]["mix"].items())) for n in mixes[-1]]
    odds = np.array([[arms[k][1] / (1 - arms[k][1]) if mixes[-1][k] in m else 0.0 for k in range(len(arms))] for m in mixes])
    out = np.full((len(lexes), len(posts), len(mixes), len(reads)), -1, dtype=np.int32)
    asked, other, to, reply = q.row("share"), q.row("other"), q.row("answers"), q.reply
    temporal, held = q.row("temporal"), q.tf > 0
    asks = np.nonzero(to >= 0)[0]
    asks = asks[asked[asks] > 0]
    if other.any():
        asks = asks[~other[to[asks]]]
    rep, done = turns.repeated(held, q.idf, q.prompt), turns.outdone(held, q.reply)
    echo = np.nonzero(reply & (q.prompt >= 0) & (rep > 0))[0]
    wrong, said = C.wrong(q), {}
    for who in {chosen[n]["who"] for n in chosen if n == "who"} | {None} if len(reads) > 1 else ():
        # per set of readers what they add to the share of the score, and the sum of the odds
        w = [{m: v / (1 - v) for n in r for m, v in chosen[n]["read"].items()} for r in reads]
        said[who] = (np.array([sum((o * C.reading(q, m, who) for m, o in x.items()), np.zeros(len(q.read_at))) for x in w]),
                     np.array([sum(x.values()) for x in w]))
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
            s = fused * (1 - C.discount(q, c) * asked)
            s[:, other] *= P.ATTR_WEIGHT
            if c.get("hand", 1) and len(asks):
                np.maximum.at(s, (slice(None), to[asks]), P.HANDOFF * fused[:, asks] * asked[asks])
            if c.get("back") and len(echo):
                part = c["back"] * rep[echo]
                got = s[:, echo]
                s[:, echo] = got * (1.0 - part)
                np.maximum.at(s, (slice(None), q.prompt[echo]), part * got)
            if c.get("wish") or c.get("change"):
                s = s * C.wanted(q, c)
            if c.get("role") is not None:
                s[:, reply] *= c["role"]
            if c.get("who") is not None:
                s[:, wrong] *= c["who"]
            if c.get("twin") is not None:
                s[:, done] *= c["twin"]
            out[i, j, :, 0] = newest(q, s, c)
            if len(reads) > 1:
                part, most = s[:, q.read_at], s[:, q.read_at].max(axis=1, initial=0.0)
                part = part / np.where(most > 0, most, 1.0)[:, None]
                add, odds_ = said[c.get("who")]
                for r in range(1, len(reads)):
                    out[i, j, :, r] = newest(q, (part + add[r]) / (1 + odds_[r]), c, q.read_at)
    return out


def newest(q, s, cfg, at=None):
    """Per row of `s` the position of the first memory, -1 when nothing scores; `at`: the positions of the columns."""
    if not s.shape[1]:
        return np.full(len(s), -1)
    p = s.shape[1] - 1 - np.argmax(s[:, ::-1], axis=1)
    best = s[np.arange(len(s)), p]
    some = best > 0
    if cfg.get("fresh") and q.lasting:
        p = s.shape[1] - 1 - np.argmax((s >= cfg["fresh"] * best[:, None])[:, ::-1], axis=1)
    if q.ask("current") or cfg.get("newest"):
        full = np.zeros(q.n)
        for k in np.nonzero(some)[0]:
            full[slice(None) if at is None else at] = s[k]
            p[k] = C.first(q, full, cfg)[0]
    elif at is not None:
        p = at[p]
    return np.where(some, p, -1)


def work(args):
    scratch, chosen, some = args
    half = C.Half(scratch)
    C.teach(half, [n for n in C.LEARNED if n in chosen])
    C.reads(half, [n[5:] for n in chosen if n.startswith("read_")])
    parts, out = plan(chosen), {}
    for k in some:
        q = half.qs[k]
        gold = np.r_[q.row("gold"), False]
        out[k] = np.packbits(gold[tops(q, chosen, parts)].ravel())
    return out


def inside(half, ok, base, labels, some):
    """The combinations `some`, the best one chosen in every fold on the other four."""
    every, got, picks = ~half.no, np.zeros(len(half.no), dtype=bool), []
    for f in range(C.w_decide.FOLDS):
        rest = [every & (half.fold != f) & (half.source == s) for s in half.half]
        mean, was = np.array([ok[:, u].mean(axis=1) for u in rest]), np.array([[base[u].mean()] for u in rest])
        k = int(np.argmax(np.where(some & ((mean - was).min(axis=0) >= -0.01), mean.mean(axis=0), -1)))
        picks.append(labels[k])
        got[half.fold == f] = ok[k][half.fold == f]
    return {**C.compare(half, got, base), "picks": picks}


def carried(half, ok, base, labels, some):
    """The combinations `some`, the best one chosen on the other two data sets and read on the third."""
    every, got, picks = ~half.no, np.zeros(len(half.no), dtype=bool), {}
    for s in half.half:
        rest = [every & (half.source == o) for o in half.half if o != s]
        mean, was = np.array([ok[:, u].mean(axis=1) for u in rest]), np.array([[base[u].mean()] for u in rest])
        k = int(np.argmax(np.where(some & ((mean - was).min(axis=0) >= -0.01), mean.mean(axis=0), -1)))
        picks[s] = labels[k]
        got[half.source == s] = ok[k][half.source == s]
    return {**C.compare(half, got, base), "picks": picks}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--singles", required=True)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--show", type=int, default=10)
    ap.add_argument("--without", nargs="*", help="techniques left out")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    t0 = time.time()
    with open(a.singles, encoding="utf-8") as fh:
        singles = json.load(fh)
    chosen = {n: singles[n]["cfg"] for n in (*R.SINGLES, *R.READERS) if n in singles and (singles[n]["delta"] >= GAIN or n == "nodisc")}
    if a.without:
        chosen = {n: c for n, c in chosen.items() if n not in a.without}
    parts = plan(chosen)
    labels = labels_of(parts)
    print(f"{len(chosen)} techniques, {len(labels)} combinations: " + ", ".join(f"{n} {json.dumps(c)}" for n, c in chosen.items()), flush=True)
    half = C.Half(a.scratch)
    use = np.nonzero(~half.no)[0]
    jobs = [(a.scratch, chosen, use[k::a.jobs * 4].tolist()) for k in range(a.jobs * 4)]
    ok = np.zeros((len(labels), len(half.no)), dtype=bool)
    with multiprocessing.get_context("spawn").Pool(a.jobs) as pool:
        for got in pool.imap_unordered(work, jobs):
            for k, bits in got.items():
                ok[:, k] = np.unpackbits(bits, count=len(labels))
    print(f"measured in {time.time() - t0:.0f} s", flush=True)
    np.savez_compressed(C.T.folder(a.scratch) / "combos.npz", ok=np.packbits(ok, axis=1), labels=json.dumps(labels), chosen=json.dumps(chosen))

    def c3(use):
        return np.mean([ok[:, use & (half.source == s)].mean(axis=1) for s in half.half], axis=0)
    every = ~half.no
    by = {s: ok[:, every & (half.source == s)].mean(axis=1) for s in half.half}
    base = ok[labels.index(())]
    total, floor = c3(every), np.min([by[s] - by[s][labels.index(())] for s in by], axis=0) >= -0.01
    out = {"chosen": chosen, "combinations": len(labels), "within the floor": int(floor.sum())}
    learned, read = [set(C.LEARNED) & set(l) for l in labels], [any(n.startswith("read_") for n in l) for l in labels]
    groups = {"no reader, nothing learned": np.array([not x and not y for x, y in zip(learned, read)])}
    if any(learned):
        groups["no reader"] = ~np.array(read)
    if any(read):
        groups.update({"nothing learned": np.array([not x for x in learned]), "all": np.ones(len(labels), dtype=bool)})
    for name, some in groups.items():
        out[name] = {"combinations": int(some.sum()), "top": []}
        print(f"--- {name}: {int(some.sum())} combinations")
        for k in [k for k in np.argsort(-total, kind="stable") if floor[k] and some[k]][:a.show]:
            r = C.compare(half, ok[k], base)
            out[name]["top"].append({"what": labels[k], **r})
            print(C.line(" + ".join(labels[k]), r), flush=True)
        out[name]["nested"] = inside(half, ok, base, labels, some)
        print(C.line("chosen inside the folds", out[name]["nested"]), "\n     " + "\n     ".join(" + ".join(p) for p in out[name]["nested"]["picks"]))
        out[name]["carried"] = carried(half, ok, base, labels, some)
        print(C.line("chosen on two data sets, read on the third", out[name]["carried"]), "\n     "
              + "\n     ".join(f"{s}: " + " + ".join(p) for s, p in out[name]["carried"]["picks"].items()), flush=True)
    # how much a technique brings on average over all combinations of the others
    has = {n: np.array([n in l for l in labels]) for n in chosen}
    gain = {n: float(total[has[n]].mean() - total[~has[n]].mean()) for n in chosen}
    w = has.get("who")
    with_who = {n: float(total[has[n] & w].mean() - total[~has[n] & w].mean()) for n in chosen if n != "who"} if w is not None else {}
    print("mean gain", {n: round(v, 4) for n, v in sorted(gain.items(), key=lambda x: -x[1])})
    print("with who", {n: round(v, 4) for n, v in sorted(with_who.items(), key=lambda x: -x[1])})
    out.update(mean_gain=gain, mean_gain_with_who=with_who)
    if a.out:
        C.dump(a.out, out)
    print(f"{time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
