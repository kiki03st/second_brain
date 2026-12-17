"""H_0: baseline B as one pipeline.

    B = contrast / bm25 / none / temporal_kr_week / additive / none / fixed

Stages, in order (each one a place where an edit may go; component tag in brackets):

  build    1. tokenizer   [tokenizer]   Kiwi analyses, remembered per text
           2. ingest order               episodes sorted by (run, id)
           3. dedup       [dedup]       an episode joins the group of the most recent earlier
                                         episode that nx_contrast merges it with
           4. index       [index]       BM25 tokens per episode
  search   5. visible store              episodes with run <= now (a prefix of the ingest order)
           6. lexical     [lexical]     BM25 over Kiwi content morphemes
           7. temporal    [temporal]    a time window parsed from the query (Korean calendar
                                         words, then hindsight's run rules); 1 / rank in
                                         hindsight's temporal arm, nothing when no window
           8. graph       [graph]       none in H_0
           9. fusion      [fusion]      mean of mem0's logistic BM25 and the temporal arm over
                                         its top (an arm where the episode scores 0 adds 0)
          10. groups                     a group scores as its best member and is represented by
                                         its newest visible member; groups scoring > 0 are kept
          11. rescoring   [rescoring]   none in H_0
          12. order                      by score, ties by the representative's id
  decide  13. decision    [decision]    answer iff the top score >= a threshold fitted to
                                         maximise accuracy on the calibration queries
  [config] the constants below.

Pure and deterministic: the analyser comes in with the episodes, there is no IO and no clock. The
rankings equal brain.calc.combo's for B with the temporal_kr_week arm (tests/test_rrsi.py).
"""

import functools
import math

from brain.calc import bm25, hs_temporal, hs_temporal_kr_week, nx_contrast, om_hybrid
from brain.calc import combo as _combo
from brain.calc.harness import english

# ---------------------------------------------------------------- [config]
BM25_K1 = 1.2
BM25_B = 0.75


# ---------------------------------------------------------------- 1. [tokenizer]

class Analyser:
    """The Kiwi analyser with each text's analysis remembered (Kiwi is deterministic). Kiwi's
    morpheme similarity is passed through; nx_contrast reads it."""

    def __init__(self, kiwi):
        self._kiwi = kiwi
        self._seen = {}

    def tokenize(self, text):
        if text not in self._seen:
            self._seen[text] = self._kiwi.tokenize(text)
        return self._seen[text]

    def morpheme_similarity(self, a, b):
        return self._kiwi.morpheme_similarity(a, b)


def lexical_tokens(text, analyser):
    """BM25 tokens: Kiwi content morphemes (lowercased) plus whole identifiers. Latin-script words
    (Kiwi tags them all SL) lose English function words and are Porter-stemmed (english.py)."""
    return english.normalise(bm25.tokenize(text, analyser))


# ---------------------------------------------------------------- 3. [dedup]

def dedup_roots(texts, analyser):
    """Group root (earliest member position) of each position. Position j joins the group of the
    most recent earlier position i that nx_contrast merges with j (soft match >= 0.8, no
    contrast veto); otherwise it starts its own group."""
    sim = functools.lru_cache(maxsize=None)(nx_contrast.kiwi_similarity(analyser))
    toks = [nx_contrast.tokens(t, analyser) for t in texts]
    root = []
    for j in range(len(texts)):
        r = j
        for i in range(j - 1, -1, -1):
            if nx_contrast.decide_tokens(toks[i], toks[j], sim)["action"] == nx_contrast.MERGED:
                r = root[i]
                break
        root.append(r)
    return root


# ---------------------------------------------------------------- build

def build(episodes, kiwi):
    """The memory store: episodes in ingest order with their group roots and BM25 tokens."""
    analyser = Analyser(kiwi)
    eps = sorted(episodes, key=lambda e: (e["run"], e["id"]))
    texts = [e["text"] for e in eps]
    return {
        "analyser": analyser,
        "ids": [e["id"] for e in eps],
        "runs": [e["run"] for e in eps],
        "important": [bool(e.get("important")) for e in eps],
        "texts": texts,
        "root": dedup_roots(texts, analyser),
        "tokens": [lexical_tokens(t, analyser) for t in texts],
        "bm25": {},  # BM25 index per visible-store size, built on first use
    }


# ---------------------------------------------------------------- 5. visible store

def visible_count(runs, now):
    """Number of positions with run <= now (runs are in ingest order)."""
    n = 0
    for r in runs:
        if r > now:
            break
        n += 1
    return n


# ---------------------------------------------------------------- 6. [lexical]

def lexical_scores(store, nv, query_tokens):
    """BM25 score of each visible episode."""
    if nv not in store["bm25"]:
        store["bm25"][nv] = bm25.bm25_index(store["tokens"][:nv], BM25_K1, BM25_B)
    return bm25.bm25_scores(store["bm25"][nv], query_tokens)


# ---------------------------------------------------------------- 7. [temporal]

def temporal_scores(store, nv, query, now, lex):
    """1 / rank in hindsight's temporal arm (with spreading; ties by the lexical score, then id)
    for the window the query names; all 0 when it names none."""
    out = [0.0] * nv
    window = hs_temporal_kr_week.parse_window(query, now)
    if window is None:
        return out
    ids = store["ids"][:nv]
    eps = [{"id": i, "run": r, "caused_by": []} for i, r in zip(ids, store["runs"][:nv])]
    by_id = dict(zip(ids, lex))
    pos = {i: k for k, i in enumerate(ids)}
    for rank, i in enumerate(hs_temporal.temporal_arm(eps, window, by_id), 1):
        out[pos[i]] = 1.0 / rank
    return out


# ---------------------------------------------------------------- 9. [fusion]

def scaled(scores):
    """Each score over the top score; 0 where the score is 0."""
    top = max(scores) if scores else 0.0
    return [s / top if s > 0 and top > 0 else 0.0 for s in scores]


def fuse(lex, arms, n_query_tokens):
    """mem0's additive fusion: the mean of BM25 through mem0's logistic curve and each arm over
    its top; an arm where the episode scores 0 adds 0. An arm that is empty for the whole query
    (e.g. the temporal arm when the query names no window) is left out of the mean, so a query
    without a window is not capped at 1 / (number of arms)."""
    first = [om_hybrid.mem0_bm25_norm(b, n_query_tokens) if b > 0 else 0.0 for b in lex]
    parts = [first] + [scaled(a) for a in arms if any(x > 0 for x in a)]
    return [sum(p[k] for p in parts) / len(parts) for k in range(len(lex))]


# ---------------------------------------------------------------- 10-12. groups, [rescoring], order

def rescore(scores, positions, store, now):
    """H_0: no re-scoring."""
    return list(scores)


def search(store, query, now):
    """[(score, [visible member ids in ingest order])] for every group scoring > 0, best first."""
    analyser = store["analyser"]
    nv = visible_count(store["runs"], now)
    qtok = lexical_tokens(query, analyser)
    lex = lexical_scores(store, nv, qtok)
    arms = [temporal_scores(store, nv, query, now, lex)]
    scores = fuse(lex, arms, len(qtok))

    root = store["root"][:nv]
    best, rep, members = {}, {}, {}
    for pos, s in enumerate(scores):
        g = root[pos]
        if s > best.get(g, -math.inf):
            best[g] = s
        rep[g] = pos
        members.setdefault(g, []).append(store["ids"][pos])
    groups = sorted(g for g in best if best[g] > 0)
    final = rescore([best[g] for g in groups], [rep[g] for g in groups], store, now)
    order = sorted(range(len(groups)), key=lambda k: (-final[k], store["ids"][rep[groups[k]]]))
    return [(final[k], members[groups[k]]) for k in order]


# ---------------------------------------------------------------- 13. [decision]

def top_score(ranking):
    return ranking[0][0] if ranking else -math.inf


def calibrate(rankings, correct_if_answered, no_answer):
    """The threshold on the top score that maximises calibration accuracy (answer iff top >=
    threshold; an abstention is right exactly when the query has no answer)."""
    tops = [top_score(r) for r in rankings]
    return {"threshold": _combo.fit_fixed(tops, correct_if_answered, no_answer)}


def decide(ranking, params):
    """True to return the top group, False to abstain."""
    top = top_score(ranking)
    return top != -math.inf and top >= params["threshold"]
