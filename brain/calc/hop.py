"""The bridge hop rule (docs/bench/hop_criteria.md).

One fixed, LLM-free rule applied after the baseline chain B has ranked its groups. When B's top
episode t covers little of the query (IDF-weighted coverage r below c) and t names entities that
the query does not and that few other episodes hold, the answer moves from t to the visible episode
that shares the most specific of those entities with t. The answer decision (answer or abstain)
stays B's: B's top score against B's fitted threshold.

Pure functions: the analyser (`kiwi`) is passed in, there is no IO and no clock.
"""

import math

from brain.calc import bm25
from brain.calc import combo as C

C_DEFAULT = 0.5
C_ALTERNATIVE = 0.35
ENTITY_TAGS = frozenset({"NNP", "SL"})
NNG_MAX_DF = 3
BRIDGE_MAX_DEG = 3


# ---------------------------------------------------------------- parts of the rule

def coverage(query_tokens, top_tokens, index):
    """r = sum of BM25 IDF over the query's distinct tokens that occur in the top episode, over
    the sum of IDF over all of them (0 when the query has no token)."""
    q = list(dict.fromkeys(query_tokens))
    total = sum(bm25.idf(index, m) for m in q)
    if total <= 0:
        return 0.0
    t = set(top_tokens)
    return sum(bm25.idf(index, m) for m in q if m in t) / total


def episode_entities(text, kiwi, df):
    """Entities of one episode: Kiwi morphemes tagged NNP or SL (SL lowercased, as BM25 tokens
    are), plus NNG morphemes whose document frequency `df` (over the visible store) is <= 3."""
    out = set()
    for t in kiwi.tokenize(text):
        if t.tag in ENTITY_TAGS:
            out.add(t.form.lower() if t.tag == "SL" else t.form)
        elif t.tag == "NNG" and df.get(t.form, 0) <= NNG_MAX_DF:
            out.add(t.form)
    return out


def degrees(entity_sets):
    """deg(x) = number of episodes whose entity set holds x."""
    deg = {}
    for ents in entity_sets:
        for x in ents:
            deg[x] = deg.get(x, 0) + 1
    return deg


def bridge_entities(top_ents, query_tokens, deg):
    """E: entities of the top episode not in the query that occur in 1 to 3 other episodes."""
    q = set(query_tokens)
    return {x for x in top_ents if x not in q and 1 <= deg.get(x, 0) - 1 <= BRIDGE_MAX_DEG}


def candidates(top, entity_sets, bridge, query_tokens, deg, scores, ids):
    """Episodes (positions) other than `top` holding an entity of `bridge`, best first, as
    (position, hop score). Hop score: sum over the entities shared with the top episode and not in
    the query of 1 / deg. Ties: higher B score, then smaller episode id."""
    q = set(query_tokens)
    shared_pool = entity_sets[top] - q
    out = []
    for p, ents in enumerate(entity_sets):
        if p == top or not (ents & bridge):
            continue
        out.append((p, sum(1.0 / deg[x] for x in ents & shared_pool)))
    out.sort(key=lambda ps: (-ps[1], -scores[ps[0]], ids[ps[0]]))
    return out


def hop(query_tokens, top, texts, toks, ids, scores, kiwi, c=C_DEFAULT, force=False):
    """The rule over the visible store (texts, BM25 tokens, ids, B's score per episode) with B's
    top episode at position `top`. Returns {r, bridge, candidates, fired, answer}: `answer` is
    the position the rule answers with when it fires, else `top`. With `force`, the coverage
    test is skipped (fires whenever the bridge set is non-empty; diagnostic only)."""
    index = bm25.bm25_index(toks)
    r = coverage(query_tokens, toks[top], index)
    ents = [episode_entities(t, kiwi, index["df"]) for t in texts]
    deg = degrees(ents)
    bridge = bridge_entities(ents[top], query_tokens, deg)
    cands = candidates(top, ents, bridge, query_tokens, deg, scores, ids) if bridge else []
    fired = bool(bridge) and bool(cands) and (force or r < c)
    return {"r": r, "bridge": bridge, "candidates": cands, "fired": fired,
            "answer": cands[0][0] if fired else top}


def reorder(ranked, root, new_top):
    """B's ranked groups [(score, root)] with the group of position `new_top` moved first (added
    with B's top score when B did not rank it)."""
    g = root[new_top]
    rest = [(s, r) for s, r in ranked if r != g]
    score = next((s for s, r in ranked if r == g), ranked[0][0] if ranked else -math.inf)
    return [(score, g)] + rest


# ---------------------------------------------------------------- the chain with the rule

def recall(combo, store, query, now, kiwi, fitted=None, arms=C.ARMS, rescore=C.RESCORE,
           c=C_DEFAULT):
    """B followed by the rule: (answer, ranking, info), as C.recall plus the rule's record.

    The answer decision uses B's top score and B's fit, so abstention is B's."""
    nv, scores = C.episode_scores(combo, store, query, now, kiwi, arms)
    root = store["root"][:nv]
    ranked = C.ranked_groups(C.group_candidates(scores, root), store, now, combo[5], rescore)
    members = {}
    for pos, g in enumerate(root):
        members.setdefault(g, []).append(store["ids"][pos])
    if not ranked:
        return None, [], None
    top_score = ranked[0][0]
    t = C.group_candidates(scores, root)[ranked[0][1]][1]
    info = hop(bm25.tokenize(query, kiwi), t, store["texts"][:nv], store["tokens"][:nv],
               store["ids"][:nv], scores, kiwi, c)
    if info["fired"]:
        ranked = reorder(ranked, root, info["answer"])
    ranking = [(s, members[g]) for s, g in ranked]
    if not C.answers(combo[6], top_score, fitted or {}):
        return None, ranking, info
    return store["ids"][info["answer"]], ranking, info
