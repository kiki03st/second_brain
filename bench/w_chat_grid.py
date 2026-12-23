"""How much a reader should count on good rules, and how many candidates it needs to read (docs/bench/w6.md, choosing halves).

    python -m bench.w_chat_grid --scratch DIR --finals runs/w6/finals.json --final rules --out runs/w6/grid.json

For the rules of a final: every reader at every weight with the best 5, 8, 10, 15 or all candidates read, then pairs of readers.
"""

import argparse
import json
import sys
import time

import numpy as np

from bench import w_chat as C

READERS = ("hs", "hsa", "hsb", "lupe", "ms", "a8m")
WEIGHTS = (0.3, 0.4, 0.5, 0.6, 0.7, 0.9)
BEST = (5, 8, 10, 15, None)                          # None: every candidate that was read


def with_reader(rules, read, best):
    return {**rules, "read": read, **({"best": best} if best else {})}


def grid(half, rules, readers=READERS):
    """{reader: C3 for every weight and number of candidates}, and pairs of the best reader with every other one."""
    c3 = lambda cfg: half.c3(half.hits(half.firsts(cfg)[0]))  # noqa: E731
    out = {"rules": rules, "without a reader": c3(rules), "weights": WEIGHTS, "best": [b or "all" for b in BEST], "alone": {}, "pairs": {}}
    for m in readers:
        out["alone"][m] = [[c3(with_reader(rules, {m: w}, b)) for b in BEST] for w in WEIGHTS]
    top = max(readers, key=lambda m: np.max(out["alone"][m]))
    w = WEIGHTS[int(np.argmax(np.max(out["alone"][top], axis=1)))]
    out["the best reader"] = [top, w]
    for m in readers:
        if m[:2] != top[:2]:
            out["pairs"][f"{top}+{m}"] = {str(v): c3(with_reader(rules, {top: w, m: v}, 10)) for v in WEIGHTS[:4]}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--finals", required=True)
    ap.add_argument("--final", required=True, help="the final whose rules are taken")
    ap.add_argument("--readers", nargs="*", default=READERS)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    t0 = time.time()
    with open(a.finals, encoding="utf-8") as fh:
        rules = {k: v for k, v in json.load(fh)[a.final]["rules"].items() if k not in ("read", "best")}
    half = C.Half(a.scratch)
    C.reads(half, a.readers)
    out = grid(half, rules, a.readers)
    print(f"without a reader {out['without a reader']:.4f}\nreader weight " + " ".join(f"{b!s:>6}" for b in out["best"]))
    for m, rows in out["alone"].items():
        for w, row in zip(WEIGHTS, rows):
            print(f"{m:6s} {w:.1f}    " + " ".join(f"{x:.4f}" for x in row))
    for k, v in out["pairs"].items():
        print(k, out["the best reader"][1], "and", {w: round(x, 4) for w, x in v.items()})
    if a.out:
        C.dump(a.out, out)
    print(f"{time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
