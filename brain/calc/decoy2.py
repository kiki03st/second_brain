"""Decoy variants for the answer/abstain decision, second run (docs/bench/decoy2_criteria.md).

The first run's decoys (`brain.calc.decoy`, here V0) are the visible store's own tokens, permuted
per store snapshot, and carry the real episodes' time stamps and important flags. This module
builds three fixed variants of that decoy store; every builder returns a snapshot in the format of
`decoy.decoy_snapshot` (episodes, ids, runs, important, texts, tokens; position i the decoy of
real position i), which `decoy.with_groups` turns into a store the chain can score.

- VT: V0's tokens, with the (time stamp, important flag) pairs permuted among the decoys of the
  snapshot by `numpy.random.default_rng(SEED).permutation(n)`.
- VC: other-corpus decoys. Decoy i is the episode text `other[perm[i % len(other)]]` of another
  corpus (perm = `default_rng(SEED).permutation(len(other))`, one permutation for every snapshot,
  cycled when the store holds more), with its tokens analysed by the same analyser (passed in
  analysed); stamps permuted as in VT.
- VQ: V0's tokens for one query: every drawn token that is one of the query's tokens is replaced
  by a uniform draw from the pool without the query's tokens (the same generator, after the
  permutation); stamps permuted as in VT. One store per query.

The decision rules (D1, D2) are those of `brain.calc.decoy`. Pure functions: tokens are passed
in, there is no IO and no clock.
"""

import numpy as np

from brain.calc import combo as C
from brain.calc import decoy as D
from brain.calc import nx_contrast

SEED = D.SEED
VARIANTS = ("V0", "VT", "VC", "VQ")
CANDIDATES = ("VT", "VC", "VQ")  # choice order on ties; V0 is not a candidate


def _snapshot(real, toks, texts, runs, important):
    eps = [{"id": D.DECOY_PREFIX + e["id"], "run": r, "text": t, "important": bool(i)}
           for e, t, r, i in zip(real, texts, runs, important)]
    return {
        "episodes": eps,
        "ids": [e["id"] for e in eps],
        "runs": [e["run"] for e in eps],
        "important": [e["important"] for e in eps],
        "texts": [e["text"] for e in eps],
        "tokens": toks,
    }


def stamp_permutation(n, seed=SEED):
    """The permutation of (time stamp, important flag) pairs among n decoys."""
    return [int(k) for k in np.random.default_rng(seed).permutation(n)] if n else []


def permuted_stamps(runs, important, seed=SEED):
    """(runs, important) with the pairs permuted among the positions (decoy i takes pair perm[i])."""
    perm = stamp_permutation(len(runs), seed)
    return [runs[k] for k in perm], [bool(important[k]) for k in perm]


def with_permuted_stamps(snapshot, seed=SEED):
    """`snapshot` with its time stamps and important flags permuted among its decoys."""
    runs, imp = permuted_stamps(snapshot["runs"], snapshot["important"], seed)
    real = [{"id": i[len(D.DECOY_PREFIX):]} for i in snapshot["ids"]]
    return _snapshot(real, snapshot["tokens"], snapshot["texts"], runs, imp)


def v0_snapshot(store, now, seed=SEED):
    """The first run's decoys (unchanged)."""
    return D.decoy_snapshot(store, now, seed)


def vt_snapshot(store, now, seed=SEED):
    """V0's tokens and texts; time stamps and important flags permuted among the decoys."""
    return with_permuted_stamps(D.decoy_snapshot(store, now, seed), seed)


def other_order(n_other, seed=SEED):
    """The seeded order in which the other corpus's episodes become decoys."""
    return [int(k) for k in np.random.default_rng(seed).permutation(n_other)]


def vc_snapshot(store, now, other_texts, other_tokens, seed=SEED):
    """Other-corpus decoys: decoy i is other episode order[i % len(other)] (text and its tokens
    from the same analyser); stamps and flags of the visible real episodes permuted among them."""
    if not other_texts:
        raise ValueError("empty other corpus")
    nv = C.visible_count(store["runs"], now)
    order = other_order(len(other_texts), seed)
    pick = [order[i % len(order)] for i in range(nv)]
    runs, imp = permuted_stamps(store["runs"][:nv], store["important"][:nv], seed)
    return _snapshot(store["episodes"][:nv], [list(other_tokens[k]) for k in pick],
                     [other_texts[k] for k in pick], runs, imp)


def query_free_tokens(token_lists, query_tokens, seed=SEED):
    """V0's decoy token lists (same permutation) with every token of `query_tokens` replaced by a
    uniform draw from the pool without the query's tokens. If the whole pool is query tokens they
    are dropped."""
    q = set(query_tokens)
    pool = [t for toks in token_lists for t in toks]
    rng = np.random.default_rng(seed)
    perm = rng.permutation(len(pool)) if pool else []
    shuffled = [pool[k] for k in perm]
    rest = [t for t in pool if t not in q]
    hit = [k for k, t in enumerate(shuffled) if t in q]
    if hit and rest:
        for k, j in zip(hit, rng.integers(0, len(rest), size=len(hit))):
            shuffled[k] = rest[int(j)]
    elif hit:
        shuffled = [t for t in shuffled if t not in q]
    out, k = [], 0
    for toks in token_lists:
        out.append(shuffled[k:k + len(toks)])
        k += len(toks)
    return out


def vq_snapshot(store, now, query_tokens, seed=SEED):
    """V0's decoys for one query with the query's tokens drawn out; stamps as in VT."""
    nv = C.visible_count(store["runs"], now)
    toks = query_free_tokens(store["tokens"][:nv], query_tokens, seed)
    runs, imp = permuted_stamps(store["runs"][:nv], store["important"][:nv], seed)
    return _snapshot(store["episodes"][:nv], toks, [" ".join(t) for t in toks], runs, imp)


# ---------------------------------------------------------------- grouping many similar stores

def memo_contrast(memo):
    """The S1 contrast rule (`combo._rule_contrast`) with its merge decision remembered per pair of
    texts in `memo` (a dict the caller owns and clears). The decision reads only the two texts, so
    the groups are those of the plain rule; VQ's stores of one snapshot share most texts."""

    def rule(texts, kiwi, sim):
        toks = {}
        s = sim or nx_contrast.kiwi_similarity(kiwi)

        def tok(t):
            if t not in toks:
                toks[t] = nx_contrast.tokens(t, kiwi)
            return toks[t]

        def merges(i, j):
            k = (texts[i], texts[j])
            v = memo.get(k)
            if v is None:
                v = memo[k] = nx_contrast.decide_tokens(tok(texts[i]), tok(texts[j]), s)["action"] \
                    == nx_contrast.MERGED
            return v

        return merges

    return rule
