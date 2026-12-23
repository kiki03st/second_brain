"""The techniques for chats with an assistant one by one on the choosing halves (docs/bench/w6_criteria.md).

    python -m bench.w_chat_run --scratch DIR --out runs/w6/singles.json
"""

import argparse
import sys
import time

import numpy as np

from bench import w_chat as C

SINGLES = {
    "nohand": [{"hand": 0}], "nodisc": [{"ask": 0}],
    "who": [{"who": f} for f in (0.0, 0.25, 0.5, 0.75)], "role": [{"role": f} for f in (0.25, 0.5, 0.75)],
    "frame": [{"frame": 1}], "words": [{"words": 1}], "len": [{"b": b} for b in (0.3, 0.75, 1.0)], "own": [{"own": 1}, {"own": 2}],
    "pair": [{"pair": 1}], "lend": [{"lend": w} for w in (0.1, 0.25, 0.5)],
    "passage": [{"mix": {a: w}} for a in ("pass50", "pass100") for w in (0.3, 0.5, 0.8)],
    "segment": [{"mix": {"segment": w}} for w in (0.1, 0.2, 0.3)], "session": [{"mix": {"session": w}} for w in (0.1, 0.2, 0.3)],
    "newest": [{"newest": 1}], "when": [{"mix": {"when": w}} for w in (0.1, 0.2, 0.3)], "fact": [{"mix": {"fact": w}} for w in (0.1, 0.3, 0.5)],
    **{"vec_" + m: [{"mix": {m: w}} for w in (0.2, 0.4, 0.6)] for m in C.SHORT},
    "back": [{"back": k} for k in (0.5, 0.8, 1.0)], "ack": [{"ack": w} for w in (0.5, 1.0)], "echoed": [{"echoed": d} for d in (0.5, 1.0)],
    "said": [{"mix": {"said": w}} for w in (0.1, 0.2, 0.4)], "twin": [{"twin": f} for f in (0.7, 0.9)],
    "wish": [{"wish": w} for w in (0.3, 0.5, 0.7)], "askfor": [{"askfor": 1}], "change": [{"change": w} for w in (0.2, 0.35, 0.5)],
    "carry": [{"carry": w} for w in (0.1, 0.25, 0.5)], "fresh": [{"fresh": t} for t in (0.5, 0.7, 0.9)]}
READERS = {f"read_{m}": [{"read": {m: w}} for w in (0.3, 0.5, 0.7, 0.9)] for m in ("hs", "ms", "lupe", "a8m", "hsa", "hsb")}
OURS = ("back", "ack", "echoed", "said", "twin", "wish", "askfor", "change", "carry", "fresh")


def aside(half, cfg, pos):
    """The measures on the side: a right memory among the first five, the first one said by the assistant, and for LongMemEval
    the first one holding the words of the answer."""
    five, says, holds = np.zeros(len(pos), bool), np.zeros(len(pos), bool), np.zeros(len(pos), bool)
    for k, (q, p) in enumerate(zip(half.qs, pos)):
        five[k] = 0 < C.rank(q, C.score(q, cfg), p) <= 5
        says[k] = p >= 0 and bool(q.reply[p])
        holds[k] = p >= 0 and bool(q.row("holds")[p])
    can = np.array([bool(q.ask("answer_known")) for q in half.qs]) & ~half.no
    out = {"five": half.by_source(five), "assistant": half.by_source(says)}
    if "longmemeval" in half.half:
        out["holds"] = float(holds[can].mean())
    return out


def nested(half, oks):
    """`first` when the setting is chosen on the other folds: `oks` {setting: right or not}."""
    out = np.zeros(len(half.no), dtype=bool)
    for f in range(C.w_decide.FOLDS):
        rest = ~half.no & (half.fold != f)
        best = max(oks, key=lambda s: half.c3(oks[s], rest))
        out[half.fold == f] = oks[best][half.fold == f]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--readers", nargs="*", default=[], help="hs ms lupe a8m: those whose readings are there")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    t0 = time.time()
    half = C.Half(a.scratch)
    C.teach(half, C.LEARNED)
    C.reads(half, a.readers)
    pos, _ = half.firsts({})
    base = half.hits(pos)
    out = {"baseline": {"c3": half.c3(base), "by": half.by_source(base), **aside(half, {}, pos)}}
    print(f"{len(half.qs)} questions, read in {time.time() - t0:.0f} s; baseline {out['baseline']}")
    for label, k in list(C.KNOWN.items())[1:]:
        f = C.known(half, k)["first"]
        out[label] = {**C.compare(half, f, base), "now": half.by_source(f)}
        print(C.line(label, out[label]))
    for name, cfgs in {**SINGLES, **{f"read_{m}": READERS[f"read_{m}"] for m in a.readers}}.items():
        if a.only and name not in a.only:
            continue
        got = {str(c): half.firsts(c)[0] for c in cfgs}
        oks = {s: half.hits(p) for s, p in got.items()}
        best = max(oks, key=lambda s: half.c3(oks[s]))
        cfg = next(c for c in cfgs if str(c) == best)
        r = C.compare(half, oks[best], base)
        r.update(cfg=cfg, nested=half.c3(nested(half, oks)) - half.c3(base), settings={s: half.c3(o) - half.c3(base) for s, o in oks.items()},
                 **aside(half, cfg, got[best]))
        out[name] = r
        print(C.line(f"{name} {best}", r), f"| nested {r['nested']:+.4f} | assistant first " + " ".join(f"{v:.2f}" for v in r["assistant"].values()), flush=True)
    if a.out:
        C.dump(a.out, out)
    print(f"{time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
