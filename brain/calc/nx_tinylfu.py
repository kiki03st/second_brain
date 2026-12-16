"""W-TinyLFU and ARC segment caches (nx-tinylfu, docs/bench/nx_criteria.md).

Re-implemented from the descriptions in the criteria (W-TinyLFU after Einziger, Friedman & Manes;
ARC after Megiddo & Modha 2003); no library code. Pure functions: no file IO, no global state, no
clock. The only randomness is the hash seed of the frequency sketch, passed explicitly.

Baselines live in brain/calc/om_heat.py (LRU, FIFO, MemoryOS) and are not changed.
"""

import random
import zlib
from collections import OrderedDict

# Count-min sketch shape and aging (criteria, nx-tinylfu).
SKETCH_ROWS = 4
SKETCH_WIDTH = 64
COUNTER_MAX = 15  # 4-bit saturating counter
SKETCH_SEED = 0  # design: the criteria say "seeded hashes" without naming a seed
_PRIME = (1 << 61) - 1


def sketch_new(rows=SKETCH_ROWS, width=SKETCH_WIDTH, seed=SKETCH_SEED):
    """A fresh count-min sketch: zeroed counters and one (a, b) hash pair per row from `seed`."""
    rng = random.Random(seed)
    hashes = [(rng.randrange(1, _PRIME), rng.randrange(0, _PRIME)) for _ in range(rows)]
    return {"width": width, "hashes": hashes, "table": [[0] * width for _ in range(rows)]}


def _key_int(key):
    """Stable integer for a key: ints as is, anything else by CRC-32 of its repr (not hash(),
    which is salted per process for strings)."""
    if isinstance(key, int):
        return key
    return zlib.crc32(repr(key).encode("utf-8"))


def _cells(sketch, key):
    w, k = sketch["width"], _key_int(key)
    return [((a * k + b) % _PRIME) % w for a, b in sketch["hashes"]]


def sketch_add(sketch, key, cap=COUNTER_MAX):
    """Increment the key's counter in every row, saturating at `cap` (in place)."""
    for row, c in zip(sketch["table"], _cells(sketch, key)):
        if row[c] < cap:
            row[c] += 1


def sketch_estimate(sketch, key):
    """Count-min estimate: the smallest of the key's counters."""
    return min(row[c] for row, c in zip(sketch["table"], _cells(sketch, key)))


def sketch_halve(sketch):
    """Aging: halve every counter (integer division, in place)."""
    for row in sketch["table"]:
        for i in range(len(row)):
            row[i] >>= 1


def wtinylfu_sizes(capacity):
    """(window, protected, probation) sizes: window 1% (at least 1), main split 80/20."""
    window = max(1, capacity // 100)
    main = capacity - window
    protected = int(main * 0.8)
    return window, protected, main - protected


def simulate_wtinylfu(requests, capacity=20, seed=SKETCH_SEED, sample_factor=10):
    """Run the stream through W-TinyLFU. Returns a dict with per-request hits and counters.

    Per request x: the sketch counts x (every `sample_factor * capacity` requests all counters are
    halved). Hit if x is in the window, probation or protected segment. Window hit: move to window
    MRU. Probation hit: move to protected MRU; if protected is over its size its LRU goes to
    probation MRU. Protected hit: move to protected MRU. Miss: x enters the window MRU; if the window
    is over its size its LRU is the candidate. If main has room the candidate enters probation;
    otherwise the victim is the probation LRU (protected LRU if probation is empty) and the candidate
    replaces it only if its estimated frequency is strictly higher, else the candidate is dropped.
    """
    w_size, prot_size, _ = wtinylfu_sizes(capacity)
    main_size = capacity - w_size
    sketch = sketch_new(seed=seed)
    window, probation, protected = OrderedDict(), OrderedDict(), OrderedDict()
    hits = []
    admitted = rejected = 0
    period = sample_factor * capacity
    for n, x in enumerate(requests, 1):
        sketch_add(sketch, x)
        if x in window:
            hits.append(True)
            window.move_to_end(x)
        elif x in protected:
            hits.append(True)
            protected.move_to_end(x)
        elif x in probation:
            hits.append(True)
            del probation[x]
            protected[x] = True
            if len(protected) > prot_size:
                y, _ = protected.popitem(last=False)
                probation[y] = True
        else:
            hits.append(False)
            window[x] = True
            if len(window) > w_size:
                cand, _ = window.popitem(last=False)
                if len(probation) + len(protected) < main_size:
                    probation[cand] = True
                else:
                    seg = probation if probation else protected
                    victim = next(iter(seg))
                    if sketch_estimate(sketch, cand) > sketch_estimate(sketch, victim):
                        del seg[victim]
                        probation[cand] = True
                        admitted += 1
                    else:
                        rejected += 1
        if n % period == 0:
            sketch_halve(sketch)
    return {"hits": hits, "admitted": admitted, "rejected": rejected,
            "final": sorted(list(window) + list(probation) + list(protected))}


def simulate_arc(requests, capacity=20):
    """Run the stream through ARC (Megiddo & Modha 2003, Fig. 4). Returns hits and the p trace.

    T1/T2 hold cached keys (seen once recently / at least twice); B1/B2 are their ghost lists.
    p is the adaptive target size of T1. Only T1 and T2 hits count as hits.
    """
    c = capacity
    t1, t2, b1, b2 = OrderedDict(), OrderedDict(), OrderedDict(), OrderedDict()
    p = 0.0
    hits, ps = [], []

    def replace(x):
        if t1 and ((x in b2 and len(t1) == p) or len(t1) > p):
            y, _ = t1.popitem(last=False)
            b1[y] = True
        else:
            y, _ = t2.popitem(last=False)
            b2[y] = True

    for x in requests:
        if x in t1 or x in t2:  # Case I
            hits.append(True)
            if x in t1:
                del t1[x]
            else:
                del t2[x]
            t2[x] = True
        elif x in b1:  # Case II
            hits.append(False)
            p = min(float(c), p + max(len(b2) / len(b1), 1.0))
            replace(x)
            del b1[x]
            t2[x] = True
        elif x in b2:  # Case III
            hits.append(False)
            p = max(0.0, p - max(len(b1) / len(b2), 1.0))
            replace(x)
            del b2[x]
            t2[x] = True
        else:  # Case IV
            hits.append(False)
            l1 = len(t1) + len(b1)
            total = l1 + len(t2) + len(b2)
            if l1 == c:
                if len(t1) < c:
                    b1.popitem(last=False)
                    replace(x)
                else:
                    t1.popitem(last=False)
            elif total >= c:
                if total == 2 * c:
                    b2.popitem(last=False)
                replace(x)
            t1[x] = True
        ps.append(p)
    return {"hits": hits, "p": ps, "final": sorted(list(t1) + list(t2))}
