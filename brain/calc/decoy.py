"""Decoy memories for the answer/abstain decision (docs/bench/decoy_criteria.md).

The chain (`brain.calc.combo`) ranks the visible store and S6b decides whether to return the top
group. Here S6b is set without labels, in the chain's own score units: a decoy store of the same
size is built from the visible store's own tokens, scored by the same chain for the same query
and `now`, and the real top score is compared with the decoy top score.

Decoy store (one per store snapshot = the visible prefix at `now`):

- the analysed tokens (`bm25.tokenize`, as held in the store) of all visible real episodes are
  pooled in ingest order and permuted by `numpy.random.default_rng(SEED)` (a fresh generator per
  snapshot, so a snapshot's decoys do not depend on which snapshots were built before it);
- decoy episode i takes the next `len(tokens of real episode i)` permuted tokens; its text is
  those tokens joined by spaces, its store tokens are those tokens (not re-analysed), and it
  carries real episode i's run (time stamp) and importance flag; its id is DECOY_PREFIX + the
  real id, so ingest order is the real order;
- S1 groups the decoy texts with the same rule as the real store.

Decision rules (both label-free):

- D1 competition: answer iff the real top score > the decoy top score for the same query;
- D2 quantile: answer iff the real top score > the (1 - a) quantile of the decoy top scores over
  the dev queries (`quantile`: the lower empirical quantile); a is chosen on dev accuracy.

A query with no real candidate (top -inf) never answers. Pure functions: the analyser is passed
in, there is no IO and no clock.
"""

import math

import numpy as np

from brain.calc import combo as C

SEED = 7
ALPHAS = (0.05, 0.10)
DECOY_PREFIX = "decoy:"
RULES = ("d1", "d2")


# ---------------------------------------------------------------- the decoy store

def decoy_tokens(token_lists, seed=SEED):
    """Decoy token lists: the pooled tokens permuted by default_rng(seed), cut to the same
    lengths as `token_lists`, in order."""
    pool = [t for toks in token_lists for t in toks]
    perm = np.random.default_rng(seed).permutation(len(pool)) if pool else []
    shuffled = [pool[k] for k in perm]
    out, k = [], 0
    for toks in token_lists:
        out.append(shuffled[k:k + len(toks)])
        k += len(toks)
    return out


def decoy_snapshot(store, now, seed=SEED):
    """The decoy counterpart of `store`'s visible prefix at `now`, without S1 groups: episodes,
    ids, runs, important flags, texts and tokens, position i the decoy of real position i."""
    nv = C.visible_count(store["runs"], now)
    toks = decoy_tokens(store["tokens"][:nv], seed)
    real = store["episodes"][:nv]
    eps = [{"id": DECOY_PREFIX + e["id"], "run": e["run"], "text": " ".join(t),
            "important": bool(e.get("important"))} for e, t in zip(real, toks)]
    return {
        "episodes": eps,
        "ids": [e["id"] for e in eps],
        "runs": [e["run"] for e in eps],
        "important": [e["important"] for e in eps],
        "texts": [e["text"] for e in eps],
        "tokens": toks,
    }


def with_groups(snapshot, s1, kiwi, sim=None, rules=C.S1_RULES):
    """`snapshot` with S1 group roots by `rules[s1]` over its texts (a store `C.recall` reads)."""
    out = dict(snapshot)
    out["root"] = C.roots(C.parents(len(snapshot["texts"]), rules[s1](snapshot["texts"], kiwi, sim)))
    return out


def decoy_store(store, now, s1, kiwi, sim=None, rules=C.S1_RULES, seed=SEED):
    """The decoy store of `store` at `now`, grouped by S1 option `s1`."""
    return with_groups(decoy_snapshot(store, now, seed), s1, kiwi, sim, rules)


# ---------------------------------------------------------------- scores

def top_score(combo, store, query, now, kiwi, arms=C.ARMS, rescore=C.RESCORE):
    """The final score of the top group the chain `combo` ranks first (-inf: no candidate)."""
    nv, scores = C.episode_scores(combo, store, query, now, kiwi, arms)
    ranked = C.ranked_groups(C.group_candidates(scores, store["root"][:nv]), store, now,
                             combo[5], rescore)
    return ranked[0][0] if ranked else -math.inf


# ---------------------------------------------------------------- decisions

def answer_d1(real_top, decoy_top):
    """D1 competition: answer iff the real top beats the decoy top for the same query."""
    return real_top > -math.inf and real_top > decoy_top


def quantile(values, q):
    """The lower empirical q-quantile: the smallest value v with at least q of `values` <= v."""
    v = sorted(values)
    if not v:
        return -math.inf
    k = min(len(v) - 1, max(0, math.ceil(q * len(v) - 1e-12) - 1))
    return v[k]


def fit_d2(decoy_tops, a):
    """D2 threshold: the (1 - a) quantile of the decoy top scores (of the dev queries)."""
    return quantile(decoy_tops, 1 - a)


def answer_d2(real_top, threshold):
    """D2 quantile: answer iff the real top is above the decoy threshold."""
    return real_top > -math.inf and real_top > threshold


def correct(answered, hit, gold_empty):
    """A query is correct when it answers with a gold group on top, or abstains on no gold."""
    return hit if answered else gold_empty


def accuracy(answered, hits, gold_empty):
    return sum(correct(a, h, e) for a, h, e in zip(answered, hits, gold_empty)) / len(answered)


def choose_alpha(real_tops, decoy_tops, hits, gold_empty, alphas=ALPHAS):
    """(a, threshold) for D2: the a in `alphas` with the best accuracy on the given (dev) queries,
    the first in order on ties. The labels are used for this choice only."""
    best = None
    for a in alphas:
        t = fit_d2(decoy_tops, a)
        acc = accuracy([answer_d2(r, t) for r in real_tops], hits, gold_empty)
        if best is None or acc > best[0]:
            best = (acc, a, t)
    return best[1], best[2]


def decide(rule, real_top, decoy_top, threshold=None):
    """Answer under rule 'd1' (needs the query's decoy top) or 'd2' (needs the threshold)."""
    if rule == "d1":
        return answer_d1(real_top, decoy_top)
    if rule == "d2":
        return answer_d2(real_top, threshold)
    raise ValueError(rule)


# ---------------------------------------------------------------- the chain with a decoy decision

def recall(combo, store, query, now, kiwi, rule="d1", threshold=None, sim=None,
           rules=C.S1_RULES, arms=C.ARMS, rescore=C.RESCORE, seed=SEED):
    """`C.recall` with S6b replaced by the decoy decision: (answer, ranking).

    `store` is the real store from C.ingest(.., combo[0], ..); for 'd1' the decoy store of the
    query's snapshot is built and scored by the same chain; for 'd2' `threshold` (fit_d2 on dev)
    is used.
    """
    answer, ranking = C.recall(combo[:6] + ("always",), store, query, now, kiwi, None, arms, rescore)
    real_top = ranking[0][0] if ranking else -math.inf
    decoy_top = None
    if rule == "d1":
        ds = decoy_store(store, now, combo[0], kiwi, sim, rules, seed)
        decoy_top = top_score(combo, ds, query, now, kiwi, arms, rescore)
    if not decide(rule, real_top, decoy_top, threshold):
        return None, ranking
    return answer, ranking
