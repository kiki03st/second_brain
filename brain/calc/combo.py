"""One memory-recall function chained from the tested techniques (docs/bench/combo_criteria.md).

Six slots, one option each:

  S1 consolidation   none | hash | jaccard | contrast | minhash
  S2 lexical         bigram | bm25
  S3 graph arm       none | ppr | entity
  S4 time arm        none | temporal
  S5 fusion          rrf60 | rrf1 | additive   (only when S3 or S4 adds an arm)
  S6a re-scoring     none | memscore | rerank | recency | actr
  S6b decision       always | fixed | conformal

Every technique is called from its own module, unchanged. This module only wires them together
and fixes the design details the criteria leave open (docs/bench/combo.md, "Design"):

- The store at query time is the episodes with run <= now (ingest order is (run, id)); every store
  statistic (BM25 index, concept graph, entity document frequencies, temporal links) is built over
  that visible store.
- Consolidation is sequential: an episode joins the group of the most recent earlier episode its
  S1 rule merges it with. A group is represented by its newest visible member, scores as its best
  member, and counts as returning every visible member.
- Arms score episodes; fusion is per episode; then groups; then S6a re-scores the groups with a
  positive relevance (the candidates); S6b decides on the top candidate's score.

All functions are pure: the analyser (`kiwi`) is passed in, there is no IO and no clock.
"""

import math
import re

from brain.calc import (actr, baseline, bm25, ex_conformal, hs_entity, hs_fusion, hs_rerank,
                        hs_temporal, memory_score, minhash, nx_contrast, om_dedup, om_hybrid,
                        om_recency, ppr)

S1 = ("none", "hash", "jaccard", "contrast", "minhash")
S2 = ("bigram", "bm25")
S3 = ("none", "ppr", "entity")
S4 = ("none", "temporal")
S5 = ("rrf60", "rrf1", "additive")
S6A = ("none", "memscore", "rerank", "recency", "actr")
S6B = ("always", "fixed", "conformal")

MINHASH_THRESHOLD = 0.5
CONFORMAL_ALPHA = 0.1

INITIAL = ("contrast", "bm25", "ppr", "temporal", "additive", "recency", "conformal")
BASELINE = ("none", "bigram", "none", "none", None, "none", "always")


def arm_sets(s3=S3, s4=S4, fusions=S5):
    """Every (s3, s4, s5) setting: no arm with no fusion, then each arm set with each fusion."""
    out = [("none", "none", None)]
    for a in s3:
        for t in s4:
            if a == "none" and t == "none":
                continue
            out.extend((a, t, f) for f in fusions)
    return out


def all_combinations(s1=S1, s2=S2, s3=S3, s4=S4, s5=S5, s6a=S6A, s6b=S6B):
    """Every combination as a 7-tuple (s1, s2, s3, s4, s5, s6a, s6b); s5 is None without arms."""
    return [(a, b, g, t, f, r, d)
            for a in s1 for b in s2 for (g, t, f) in arm_sets(s3, s4, s5)
            for r in s6a for d in s6b]


# ---------------------------------------------------------------- S1: consolidation at ingest

def ingest_order(episodes):
    """Episodes sorted by (run, id): the order they enter the store."""
    return sorted(episodes, key=lambda e: (e["run"], e["id"]))


def _rule_none(texts, kiwi, sim):
    return lambda i, j: False


def _rule_hash(texts, kiwi, sim):
    h = [om_dedup.text_hash(t) for t in texts]
    return lambda i, j: h[i] == h[j]


def _rule_jaccard(texts, kiwi, sim):
    toks = [om_dedup.content_tokens(t, kiwi) for t in texts]
    h = [om_dedup.text_hash(t) for t in texts]
    return lambda i, j: h[i] == h[j] or om_dedup.decide_tokens(toks[i], toks[j]) != om_dedup.KEEP


def _rule_contrast(texts, kiwi, sim):
    toks = [nx_contrast.tokens(t, kiwi) for t in texts]
    s = sim or nx_contrast.kiwi_similarity(kiwi)
    return lambda i, j: nx_contrast.decide_tokens(toks[i], toks[j], s)["action"] == nx_contrast.MERGED


def _rule_minhash(texts, kiwi, sim):
    perms = minhash.permutations()
    sigs = [minhash.signature(baseline.char_bigrams(t), perms) for t in texts]
    return lambda i, j: minhash.decide(minhash.estimate(sigs[i], sigs[j]),
                                       MINHASH_THRESHOLD) != "distinct"


# S1 rules: (texts, kiwi, sim) -> merges(i, j) over positions (i older than j).
# hash: om_dedup.text_hash equal. jaccard: om_dedup.decide is not keep (duplicate, supersede or
# merge). contrast: nx_contrast.decide_tokens action is merge. minhash: the MinHash estimate of
# the 2-gram Jaccard passes minhash.decide at 0.5 (identical or separate). Pairwise, no LSH.
S1_RULES = {"none": _rule_none, "hash": _rule_hash, "jaccard": _rule_jaccard,
            "contrast": _rule_contrast, "minhash": _rule_minhash}


def parents(n, merges):
    """parent[j] = the most recent earlier position i with merges(i, j), else None."""
    out = []
    for j in range(n):
        p = None
        for i in range(j - 1, -1, -1):
            if merges(i, j):
                p = i
                break
        out.append(p)
    return out


def roots(parent):
    """The earliest member (group key) of each position's group."""
    out = []
    for j, p in enumerate(parent):
        out.append(j if p is None else out[p])
    return out


def ingest(episodes, s1, kiwi, sim=None, rules=S1_RULES):
    """The store: episodes in ingest order, their tokens and S1 group roots."""
    eps = ingest_order(episodes)
    texts = [e["text"] for e in eps]
    root = roots(parents(len(eps), rules[s1](texts, kiwi, sim)))
    return {
        "episodes": eps,
        "ids": [e["id"] for e in eps],
        "runs": [e["run"] for e in eps],
        "important": [bool(e.get("important")) for e in eps],
        "texts": texts,
        "tokens": [bm25.tokenize(t, kiwi) for t in texts],
        "root": root,
    }


def visible_count(runs, now):
    """Number of store positions with run <= now (a prefix of the ingest order)."""
    n = 0
    for r in runs:
        if r > now:
            break
        n += 1
    return n


# ---------------------------------------------------------------- S2: lexical retrieval

def lexical_scores(s2, query, query_tokens, texts, doc_tokens):
    """One score per visible episode: 2-gram Jaccard, or BM25 over Kiwi morphemes."""
    if s2 == "bigram":
        return baseline.bigram_jaccard_scores(query, texts)
    if s2 == "bm25":
        return bm25.bm25_scores(bm25.bm25_index(doc_tokens), query_tokens)
    raise ValueError(s2)


# ---------------------------------------------------------------- S3 / S4: arms
# An arm takes the query context `ctx` (query, now, qtok, texts, toks, ids, episodes, lex, kiwi;
# all over the visible store) and returns one score per visible episode (0 = not in the arm).

def ppr_arm(ctx):
    """PPR score per visible episode over the term-episode graph, seeded by the query's tokens."""
    toks = ctx["toks"]
    return ppr.episode_scores(ppr.build_graph(toks), len(toks), ctx["qtok"])


def entity_arm(ctx):
    """Entity spreading from the S2 top-3 seeds: 1.0 for a seed, tanh(0.5 * shared) for an
    expanded episode, 0 otherwise."""
    lex, texts = ctx["lex"], ctx["texts"]
    ents = hs_entity.episode_entities(texts, ctx["kiwi"])
    order, exp = hs_entity.entity_rank(lex, ents, hs_entity.entity_index(ents), ctx["ids"])
    seeds = [i for i in order[:3] if lex[i] > 0]
    out = [0.0] * len(texts)
    for j, v in exp.items():
        out[j] = v
    for i in seeds:
        out[i] = 1.0
    return out


def temporal_arm_with(parse_window):
    """A temporal arm using `parse_window(text, now)`: 1 / rank in hindsight's temporal arm
    (hs_temporal.temporal_arm with spreading, BM25 tie-break replaced by the S2 score), empty
    when no window is parsed."""

    def arm(ctx):
        episodes, lex = ctx["episodes"], ctx["lex"]
        window = parse_window(ctx["query"], ctx["now"])
        out = [0.0] * len(episodes)
        if window is None:
            return out
        eps = [{"id": e["id"], "run": e["run"], "caused_by": []} for e in episodes]
        by_id = {e["id"]: v for e, v in zip(episodes, lex)}
        pos = {e["id"]: k for k, e in enumerate(episodes)}
        for r, i in enumerate(hs_temporal.temporal_arm(eps, window, by_id), 1):
            out[pos[i]] = 1.0 / r
        return out

    return arm


ARMS = {"ppr": ppr_arm, "entity": entity_arm,
        "temporal": temporal_arm_with(hs_temporal.parse_window)}


# ---------------------------------------------------------------- S5: fusion

def _scaled(scores):
    top = max(scores) if scores else 0.0
    return [s / top if s > 0 and top > 0 else 0.0 for s in scores]


def fuse(s5, s2, s2_scores, arms, ids, n_query_tokens):
    """Fused score per visible episode. `arms` is the list of S3/S4 arm score lists (non-empty).

    rrf60: hs_fusion.rrf_scores (k = 60); rrf1: om_hybrid.rrf0_scores (graphiti); additive: mem0,
    the mean over all arms of the normalised scores (BM25 through mem0's logistic, 2-gram Jaccard
    and every other arm divided by its top), an arm where the episode scores 0 adding 0. With BM25
    and PPR alone this is exactly om_hybrid.mem0_scores.
    """
    every = [s2_scores] + list(arms)
    if s5 in ("rrf60", "rrf1"):
        mod = hs_fusion if s5 == "rrf60" else om_hybrid
        rankings = [mod.arm_ranking(a, ids) for a in every]
        fused = hs_fusion.rrf_scores(rankings) if s5 == "rrf60" else om_hybrid.rrf0_scores(rankings)
        return [fused.get(i, 0.0) for i in ids]
    if s5 == "additive":
        if s2 == "bm25":
            first = [om_hybrid.mem0_bm25_norm(b, n_query_tokens) if b > 0 else 0.0 for b in s2_scores]
        else:
            first = _scaled(s2_scores)
        parts = [first] + [_scaled(a) for a in arms]
        return [sum(p[k] for p in parts) / len(parts) for k in range(len(ids))]
    raise ValueError(s5)


# ---------------------------------------------------------------- groups and S6a

def group_candidates(scores, root):
    """{group root: (best member score, newest member position)} for groups scoring > 0."""
    best, rep = {}, {}
    for pos, s in enumerate(scores):
        g = root[pos]
        if s > best.get(g, -math.inf):
            best[g] = s
        rep[g] = pos
    return {g: (best[g], rep[g]) for g in best if best[g] > 0}


def _rescore_none(rel, runs, important, now):
    return list(rel)


def _rescore_memscore(rel, runs, important, now):
    rec = [memory_score.recency(now, r) for r in runs]
    imp = [1.0 if i else 0.0 for i in important]
    return [p["total"] for p in memory_score.combined_scores(rel, rec, imp)]


def _rescore_rerank(rel, runs, important, now):
    rec = [hs_rerank.recency(now, r) for r in runs]
    ev = [hs_rerank.evidence(i) for i in important]
    return hs_rerank.rerank_scores(rel, rec, ev)


def _rescore_recency(rel, runs, important, now):
    w = [om_recency.weight(i) for i in important]
    rec = [om_recency.recency(now, r) for r in runs]
    return om_recency.recall_scores(rel, w, rec)


def _rescore_actr(rel, runs, important, now):
    top = max(rel)
    return [(v / top if top > 0 else 0.0) + actr.base_level([r], now + 1) for v, r in zip(rel, runs)]


# S6a: (relevances, representative runs, important flags, now) -> final score per candidate.
# memscore: memory_score.combined_scores, recency 0.995 ** (now - run), importance 0/1, min-max
# over the candidates. rerank: hs_rerank.rerank_scores. recency: om_recency.recall_scores.
# actr: relevance over its top plus actr.base_level with one use at the episode's run, evaluated
# at now + 1 (the query comes after the run's episodes are stored, so the age is at least 1).
RESCORE = {"none": _rescore_none, "memscore": _rescore_memscore, "rerank": _rescore_rerank,
           "recency": _rescore_recency, "actr": _rescore_actr}


def ranked_groups(cands, store, now, s6a, rescore=RESCORE):
    """[(final score, root)] best first; ties by the representative's id."""
    roots_ = sorted(cands)
    if not roots_:
        return []
    rel = [cands[g][0] for g in roots_]
    reps = [cands[g][1] for g in roots_]
    final = rescore[s6a](rel, [store["runs"][p] for p in reps],
                    [store["important"][p] for p in reps], now)
    ids = store["ids"]
    order = sorted(range(len(roots_)), key=lambda k: (-final[k], ids[reps[k]]))
    return [(final[k], roots_[k]) for k in order]


# ---------------------------------------------------------------- S6b: answer decision

def fit_fixed(tops, correct_if_answered, gold_empty):
    """The threshold on the top score that maximises accuracy: answer iff top >= t.

    Candidates are -inf and every observed top; ties go to the smallest threshold.
    """
    best_t, best = -math.inf, -1
    for t in [-math.inf] + sorted(set(x for x in tops if x > -math.inf)):
        acc = sum((c if top >= t else e) for top, c, e in zip(tops, correct_if_answered, gold_empty))
        if acc > best:
            best_t, best = t, acc
    return best_t


def conformal_calibration(tops_no_answer):
    """Sorted top scores of the no-answer calibration queries (no candidate counts as -inf)."""
    return sorted(tops_no_answer)


def answers(s6b, top, fitted):
    """True when the top candidate is returned. `fitted` holds 'threshold' or 'calibration'."""
    if top == -math.inf:
        return False
    if s6b == "always":
        return True
    if s6b == "fixed":
        return top >= fitted["threshold"]
    if s6b == "conformal":
        return ex_conformal.conformal_pvalue(top, fitted["calibration"]) <= CONFORMAL_ALPHA
    raise ValueError(s6b)


# ---------------------------------------------------------------- the chain

def query_context(store, query, now, kiwi):
    """The visible store and the query's tokens (everything S2 and the arms read)."""
    nv = visible_count(store["runs"], now)
    return {"query": query, "now": now, "kiwi": kiwi, "nv": nv,
            "qtok": bm25.tokenize(query, kiwi),
            "texts": store["texts"][:nv], "toks": store["tokens"][:nv],
            "ids": store["ids"][:nv], "episodes": store["episodes"][:nv]}


def episode_scores(combo, store, query, now, kiwi, arms=ARMS):
    """(visible count, fused score per visible episode) for S2..S5 of `combo`."""
    _, s2, s3, s4, s5, _, _ = combo
    ctx = query_context(store, query, now, kiwi)
    ctx["lex"] = lex = lexical_scores(s2, query, ctx["qtok"], ctx["texts"], ctx["toks"])
    used = [arms[a](ctx) for a in (s3, s4) if a != "none"]
    if not used:
        return ctx["nv"], lex
    return ctx["nv"], fuse(s5, s2, lex, used, ctx["ids"], len(ctx["qtok"]))


def recall(combo, store, query, now, kiwi, fitted=None, arms=ARMS, rescore=RESCORE):
    """The chained function: (answer, ranking). `store` comes from ingest(.., combo[0], ..).

    answer is the id of the returned group's newest visible member, or None to abstain; ranking
    lists each candidate group as (final score, [visible member ids]) best first. `fitted` holds
    the S6b parameters fitted on dev ('threshold' for fixed, 'calibration' for conformal).
    """
    nv, scores = episode_scores(combo, store, query, now, kiwi, arms)
    root = store["root"][:nv]
    ranked = ranked_groups(group_candidates(scores, root), store, now, combo[5], rescore)
    members = {}
    for pos, g in enumerate(root):
        members.setdefault(g, []).append(store["ids"][pos])
    ranking = [(s, members[g]) for s, g in ranked]
    top = ranked[0][0] if ranked else -math.inf
    if not answers(combo[6], top, fitted or {}):
        return None, ranking
    return ranking[0][1][-1], ranking


# ---------------------------------------------------------------- kept repair variants
# Repairs that were kept (docs/bench/combo.md, "Repair log"), in attempt order. Each adds its
# variant as an extra option of its slot, beside the original: slot, the original option, the
# variant option, and the implementation table that holds it ("rules", "arms" or "rescore").
REPAIRS = ()


def kept_options(repairs=REPAIRS):
    """{slot: [variant options]} added by kept repairs."""
    out = {}
    for r in repairs:
        out.setdefault(r["slot"], []).append(r["variant"])
    return out


def with_variants(combo, repairs=REPAIRS):
    """`combo` with each kept variant in place of the original it repairs."""
    slots = ("s1", "s2", "s3", "s4", "s5", "s6a", "s6b")
    c = list(combo)
    for r in repairs:
        i = slots.index(r["slot"])
        if c[i] == r["original"]:
            c[i] = r["variant"]
    return tuple(c)


KEPT_OPTIONS = kept_options()
# The initial chain with the kept variants that apply to it.
INITIAL_KEPT = with_variants(INITIAL)


# ---------------------------------------------------------------- router (step 4b)
# Rule-based, on query and store features only (never the tier label); fitted on dev by
# exhaustive search over router_grid().

_TIME_WORDS = re.compile(r"오늘|어제|그저께|그제|이틀\s*전|사흘\s*전|닷새\s*전|일주일\s*전|\d+\s*일\s*전"
                         r"|지난\s*주|지난\s*달|\d+\s*월")
_RECENT_WORDS = re.compile(r"최근|마지막|지난번|요즘")
_STRIP = ".,?!:;\"'()[]{}~-"


def surface_words(text):
    """Whitespace words of `text` with punctuation stripped, at least 2 characters long."""
    out = []
    for w in text.split():
        w = w.strip(_STRIP)
        if len(w) >= 2:
            out.append(w)
    return list(dict.fromkeys(out))


def route_features(query, ctx):
    """time / recent words; the two highest counts of query words found verbatim in one visible
    episode; the most distinct BM25 tokens one visible episode shares with the query."""
    words = surface_words(query)
    counts = sorted((sum(1 for w in words if w in t) for t in ctx["texts"]), reverse=True)
    q = set(ctx["qtok"])
    shared = max((len(q & set(d)) for d in ctx["toks"]), default=0)
    return {
        "time": bool(_TIME_WORDS.search(query)),
        "recent": bool(_RECENT_WORDS.search(query)),
        "surface1": counts[0] if counts else 0,
        "surface2": counts[1] if len(counts) > 1 else 0,
        "shared": shared,
    }


def router_grid():
    """Parameter sets tried when fitting the router, in a fixed order."""
    return [{"use_time": ut, "use_recent": ur, "t1_min": a, "t1_second_max": b, "t2_shared": c}
            for ut in (True, False) for ur in (True, False) for a in (2, 3) for b in (0, 1)
            for c in (1, 2, 3, 4)]


def route(f, p):
    """T3 on a time word; T2 on a recency word; T1 when one episode holds >= t1_min query words
    verbatim and no other holds more than t1_second_max; T2 when some episode shares >=
    t2_shared BM25 tokens; else T3."""
    if p["use_time"] and f["time"]:
        return "T3"
    if p["use_recent"] and f["recent"]:
        return "T2"
    if f["surface1"] >= p["t1_min"] and f["surface2"] <= p["t1_second_max"]:
        return "T1"
    if f["shared"] >= p["t2_shared"]:
        return "T2"
    return "T3"
