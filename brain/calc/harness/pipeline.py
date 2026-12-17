"""H_0: baseline B as one pipeline.

    B = contrast / bm25 / none / temporal_kr_week / additive / none / fixed

Stages, in order (each one a place where an edit may go; component tag in brackets):

  build    1. tokenizer   [tokenizer]   Kiwi analyses, remembered per text
           2. ingest order               episodes sorted by (run, id)
           3. dedup       [dedup]       an episode joins the group of the most recent earlier
                                         episode that nx_contrast merges it with
           4. index       [index]       BM25 tokens per episode (an attributed memory's author
                                         header is metadata: only its body is indexed, and the
                                         query drops the header terms of the authors it names)
  search   5. visible store              episodes with run <= now (a prefix of the ingest order)
           6. lexical     [lexical]     BM25 over Kiwi content morphemes
           7. temporal    [temporal]    a time window parsed from the query (Korean calendar
                                         words, then hindsight's run rules); 1 / rank in
                                         hindsight's temporal arm, nothing when no window
           8. graph       [graph]       a second hop: when the top group names a rare proper noun
                                         the query lacks, the group holding it with no query
                                         evidence goes first at the top score (graph.py)
                                         Question then answer: in an attributed store the
                                         next turn by another author answers a question turn
                                         and gets a share of its asked evidence (handoff)
           9. fusion      [fusion]      mean of mem0's logistic BM25 and the temporal arm over
                                         its top (an arm where the episode scores 0 adds 0)
          10. groups                     a group scores as its best member and is represented by
                                         its newest visible member; groups scoring > 0 are kept
          11. rescoring   [rescoring]   per episode, before grouping (dialogue.py): evidence
                                         only asked about in question sentences is discounted
                                         (a fully asked memory is no evidence; handoff still
                                         lifts its reply); a lexically matched memory is scaled
                                         by its query coverage ** COORD_POWER (coord factor);
                                         in an attributed store, memories by an author other
                                         than the one the query names are down-weighted. After
                                         grouping: recency among equal evidence (recency.py)
          12. order                      by score, ties by the representative's id
  decide  13. decision    [decision]    answer iff coverage (discounted when the top memory is
                                         by another author than the named one) >= a gate and the
                                         top score >= its stratum's threshold, all fitted to
                                         maximise accuracy on the calibration queries
  [config] the constants below.

Pure and deterministic: the analyser comes in with the episodes, there is no IO and no clock. The
rankings equal brain.calc.combo's for B with the temporal_kr_week arm (tests/test_rrsi.py).
"""

import functools
import math

from brain.calc import bm25, hs_temporal, hs_temporal_kr_week, nx_contrast, om_hybrid
from brain.calc.harness import dialogue, english, graph, korean, recency

# ---------------------------------------------------------------- [config]
BM25_K1 = 1.2
BM25_B = 0.75
Q_DISCOUNT = 1.0    # [rescoring] share of an episode's score lost when all its evidence is asked
COORD_POWER = 0.5   # [rescoring] exponent of the coverage (coord) factor on lexically matched scores
ATTR_WEIGHT = 0.8   # [rescoring] score factor of a memory by an author the query does not name
ASKED_WEAK = 0.5    # [rescoring] asked share from which a memory is not a version for recency
HANDOFF = 0.8       # [graph] share of a question turn's asked evidence passed to its reply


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
    (Kiwi tags them all SL) lose English function words and are Porter-stemmed (english.py);
    Hangul function-like morphemes are dropped (korean.py)."""
    return korean.normalise(english.normalise(bm25.tokenize(text, analyser)))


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
    author, author_terms = dialogue.attribution(texts, lambda t: lexical_tokens(t, analyser))
    ids = [e["id"] for e in eps]
    runs = [e["run"] for e in eps]
    # [index] An attributed memory's author header is metadata, not text: only its body is indexed.
    indexed = [dialogue.body(t) if a is not None else t for t, a in zip(texts, author)]
    return {
        "analyser": analyser,
        "ids": ids,
        "runs": runs,
        "important": [bool(e.get("important")) for e in eps],
        "texts": texts,
        "root": dedup_roots(texts, analyser),
        "tokens": [lexical_tokens(t, analyser) for t in indexed],
        "stated": [dialogue.stated_terms(t, analyser) for t in texts],
        "author": author,
        "author_terms": author_terms,
        "next_turn": dialogue.next_turns(ids, runs, author),
        "proper": graph.proper_forms(texts, analyser),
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

class Ranking(list):
    """[(score, [member ids])], best first, carrying what the decision reads about the query:
    `window` (the query names a time window) and `coverage` (the share of the query's IDF mass
    that the top group's best-covering member contains). A plain list to every other reader."""

    window = False
    coverage = 1.0
    other_author = False


def query_terms(store, nv, qtok):
    """{distinct query term: idf}; a term the visible store never saw gets the largest idf
    (df = 0), so a query naming something absent from memory has low coverage."""
    index = store["bm25"][nv]
    return {t: bm25.idf(index, t) for t in dict.fromkeys(qtok)}


def coverage(terms, tokens):
    """Share of the query's IDF mass present in `tokens`; 1 when the query has no terms."""
    total = sum(terms.values())
    if total <= 0:
        return 1.0
    present = set(tokens)
    return sum(w for t, w in terms.items() if t in present) / total


def evidence_form(scores, store, nv, terms, named):
    """[rescoring] Per episode: a memory whose evidence sits in its questions loses up to
    Q_DISCOUNT of its score (in proportion to the asked share); a memory by an author the query
    does not name (attributed stores only) is scaled by ATTR_WEIGHT. Others are unchanged.
    Returns (scores, weak): `weak` holds the positions that were discounted as evidence of the
    wrong kind (mostly asked, or by another author); recency never promotes them."""
    index = store["bm25"][nv]
    out = list(scores)
    weak = set()
    for pos, s in enumerate(scores):
        if s <= 0:
            continue
        share = dialogue.asked_share(index, terms, store["stated"][pos], pos)
        if share > 0:
            s *= 1 - Q_DISCOUNT * share
            if share >= ASKED_WEAK:
                weak.add(pos)
        if dialogue.by_other_author(store["author"][pos], named):
            s *= ATTR_WEIGHT
            weak.add(pos)
        out[pos] = s
    return out, weak


def handoff(scores, fused, weak, store, nv, terms, named):
    """[graph] Question then answer. In an attributed store a turn whose evidence sits in its
    questions asks someone about the topic; the reply is the next turn by another author
    (dialogue.next_turns). The reply gets at least HANDOFF x the question's fused score x its
    asked share, if the query names no author or names the reply's (so it is never weak by
    attribution, and a lifted reply is not weak evidence: its evidence is the question's, which
    it answers). Returns (scores, weak, {reply: question}) for the replies lifted this way. A
    store that is not attributed is unchanged."""
    nxt = store["next_turn"]
    if not nxt:
        return scores, weak, {}
    index = store["bm25"][nv]
    out, via, weak = list(scores), {}, set(weak)
    for p, q in nxt.items():
        if q >= nv or fused[p] <= 0 or (named and store["author"][q] not in named):
            continue
        share = dialogue.asked_share(index, terms, store["stated"][p], p)
        lift = HANDOFF * fused[p] * share
        if lift > out[q]:
            out[q] = lift
            via[q] = p
            weak.discard(q)
    return out, weak, via


def coord(scores, lex, store, terms, via):
    """[rescoring] Lucene's classic coord factor: a lexically matched memory's score is scaled by
    its own IDF coverage of the query to the power COORD_POWER, so a turn holding more of what
    the query asks about beats a shorter one that BM25's length normalisation favours. Coverage
    counts a lifted reply's evidence (its question's terms). A memory matched only by the time
    window (no lexical evidence) is unchanged: its evidence is when, not what."""
    out = list(scores)
    for p, s in enumerate(scores):
        if s > 0 and (lex[p] > 0 or p in via):
            out[p] = s * coverage(terms, evidence_tokens(store, p, via)) ** COORD_POWER
    return out


def evidence_tokens(store, pos, via):
    """The lexical tokens that are a memory's evidence: its own, plus its question's when it is a
    reply lifted by handoff."""
    toks = store["tokens"][pos]
    return list(toks) + list(store["tokens"][via[pos]]) if pos in via else toks


def rescore(order, groups, final, best_pos, rep, store, terms, current, weak=frozenset(),
            via=None):
    """Recency among versions of one fact. When the query asks for the current state
    (recency.py), the newest group whose best member matches at least half of the IDF mass of the
    query terms the top group's best member matches goes first, with the top score: those are
    versions of what the top group is about (the query terms they differ on are the ones asking
    what happened, which each version answers differently), and BM25's length and frequency
    terms should not outweigh recency between them. A group whose best member is weak evidence
    (mostly asks, or is by an author the query does not name; `weak`) is not a version: recency
    must not undo those discounts. Otherwise unchanged."""
    if not current or not order:
        return order, final
    via = via or {}
    matched = lambda g: set(terms) & set(evidence_tokens(store, best_pos[g], via))  # noqa: E731
    top = groups[order[0]]
    need = matched(top)
    if not need:
        return order, final
    mass = lambda ts: sum(terms[t] for t in ts)  # noqa: E731
    cohort = [k for k in order if best_pos[groups[k]] not in weak
              and 2 * mass(need & matched(groups[k])) >= mass(need)]
    if not cohort:
        return order, final
    newest = max(cohort, key=lambda k: rep[groups[k]])
    if newest == order[0]:
        return order, final
    final = list(final)
    final[newest] = final[order[0]]
    return [newest] + [k for k in order if k != newest], final


def search(store, query, now):
    """Ranking of every group scoring > 0, best first."""
    analyser = store["analyser"]
    nv = visible_count(store["runs"], now)
    qtok = lexical_tokens(query, analyser)
    named = dialogue.named_authors(store["author_terms"], qtok)
    # [index] the named authors' header terms are metadata (attribution carries them), not text
    qtok = dialogue.without_named(qtok, store["author_terms"], named)
    lex = lexical_scores(store, nv, qtok)
    arms = [temporal_scores(store, nv, query, now, lex)]
    fused = fuse(lex, arms, len(qtok))
    terms = query_terms(store, nv, qtok)
    scores, weak = evidence_form(fused, store, nv, terms, named)
    scores, weak, via = handoff(scores, fused, weak, store, nv, terms, named)
    scores = coord(scores, lex, store, terms, via)

    root = store["root"][:nv]
    best, best_pos, rep, members = {}, {}, {}, {}
    for pos, s in enumerate(scores):
        g = root[pos]
        if s > best.get(g, -math.inf):
            best[g] = s
            best_pos[g] = pos
        rep[g] = pos
        members.setdefault(g, []).append(store["ids"][pos])
    groups = sorted(g for g in best if best[g] > 0)
    final = [best[g] for g in groups]
    # Exact ties go to the newest group (its newest visible member is later in ingest order).
    order = sorted(range(len(groups)), key=lambda k: (-final[k], -rep[groups[k]]))
    order, final = rescore(order, groups, final, best_pos, rep, store, terms,
                           recency.asks_for_current(query, analyser), weak, via)

    ranked = [(final[k], groups[k]) for k in order]
    chain = []
    if ranked and lex[best_pos[ranked[0][1]]] > 0:
        # a named author's header terms left the query, but the query still names them: they
        # are no link to a second hop
        named_terms = set(terms).union(*(store["author_terms"][h] for h in named))
        chain = second_hop(store, nv, root, best, rep, best_pos[ranked[0][1]], named_terms)
    bridge = ranked[0][1] if ranked else None
    if chain:
        ranked = [(ranked[0][0], chain[0])] + ranked
    out = Ranking((s, members[g]) for s, g in ranked)
    out.window = any(x > 0 for x in arms[0])
    if ranked:
        if chain:
            # a chain's evidence is the bridge's and the hop's together
            toks = [t for p in range(nv) if root[p] in (bridge, chain[0])
                    for t in evidence_tokens(store, p, via)]
            out.coverage = coverage(terms, toks)
        else:
            # a reply lifted by its question carries the question's terms as its evidence
            out.coverage = max(coverage(terms, evidence_tokens(store, p, via))
                               for p in range(nv) if root[p] == bridge)
        # attribution is the bridge's: the hop is reached through it, not by its own author
        out.other_author = dialogue.by_other_author(store["author"][best_pos[bridge]], named)
    return out


def second_hop(store, nv, root, best, rep, bridge_pos, terms):
    """[graph] [hop group] when the bridge (the top group's best member) links, through a rare
    proper noun the query lacks, to a group with no query evidence (graph.py); else []."""
    index = store["bm25"][nv]
    links = graph.link_terms(store["tokens"][bridge_pos], terms, store["proper"], index["df"])
    idf = lambda t: bm25.idf(index, t)  # noqa: E731
    # a bridge that tells about the thing may answer the query itself: no hop over it
    if not links or not graph.names_only(links, store["tokens"][bridge_pos], idf):
        return []
    toks = {}
    for p in range(nv):
        if best.get(root[p], 0) <= 0:
            toks.setdefault(root[p], set()).update(store["tokens"][p])
    g = graph.hop(links, [(g, t, rep[g]) for g, t in toks.items()], idf)
    return [] if g is None else [g]


# ---------------------------------------------------------------- 13. [decision]

# Coverage gates tried by the calibration (0 = no gate, the old rule).
COVERAGE_GRID = tuple(i / 10 for i in range(10))
# Factors on the coverage of a query whose top memory is by an author it does not name (1 = no
# discount, the old rule; tried first so it wins ties).
ATTRIBUTION_GRID = (1.0, 0.75, 0.5, 0.25)
# A stratum (window / no window) gets its own threshold only with this many calibration queries;
# otherwise it uses the threshold fitted on all of them.
MIN_STRATUM = 20


def top_score(ranking):
    return ranking[0][0] if ranking else -math.inf


def fit_threshold(tops, correct, empty):
    """(threshold, accuracy): answer iff top >= threshold, maximising accuracy; candidates are
    -inf and every observed finite top, ties to the smallest (as combo.fit_fixed), in n log n."""
    items = sorted((t, c, e) for t, c, e in zip(tops, correct, empty) if t > -math.inf)
    abstain_always = sum(e for t, _, e in zip(tops, correct, empty) if t == -math.inf)
    # threshold -inf: every finite top answered
    acc = abstain_always + sum(c for _, c, _ in items)
    best_t, best = -math.inf, acc
    k = 0
    while k < len(items):
        t = items[k][0]
        if acc > best:
            best_t, best = t, acc
        # raising the threshold above t turns these answers into abstentions
        while k < len(items) and items[k][0] == t:
            acc += items[k][2] - items[k][1]
            k += 1
        if k < len(items) and acc > best:
            best_t, best = items[k][0], acc
    return best_t, best


def effective_coverage(ranking, factor):
    """The ranking's coverage, times `factor` when its top memory is by an author the query does
    not name (that memory mentions the named author rather than speaking as them)."""
    cov = getattr(ranking, "coverage", 1.0)
    return cov * factor if getattr(ranking, "other_author", False) else cov


def calibrate(rankings, correct_if_answered, no_answer):
    """Answer iff effective coverage >= gate and top >= the threshold of the query's stratum
    (names a time window or not). The windowed and plain queries' fused scores live on different
    scales (a temporal-only match scores 1/2), so one threshold cannot fit both. The attribution
    factor comes from ATTRIBUTION_GRID and the gate from COVERAGE_GRID (first on ties: no
    discount, smallest gate), each stratum's threshold from its own calibration queries (all of
    them when the stratum is small). Factor 1 and gate 0 with equal thresholds is the old rule."""
    best = None
    for factor in ATTRIBUTION_GRID:
        rows = [(top_score(r), effective_coverage(r, factor), bool(getattr(r, "window", False)),
                 c, e) for r, c, e in zip(rankings, correct_if_answered, no_answer)]
        for gate in COVERAGE_GRID:
            # a query below the gate abstains whatever its top score
            passed = [(t, w, c, e) for t, cov, w, c, e in rows if cov >= gate]
            fixed = sum(e for _, cov, _, _, e in rows if cov < gate)
            pooled, _ = fit_threshold([t for t, *_ in passed], [c for *_, c, _ in passed],
                                      [e for *_, e in passed])
            thr, acc = {}, fixed
            for w in (False, True):
                part = [(t, c, e) for t, ww, c, e in passed if ww == w]
                n_all = sum(1 for row in rows if row[2] == w)
                if n_all >= MIN_STRATUM:
                    thr[w], a = fit_threshold(*zip(*part)) if part else (-math.inf, 0)
                else:
                    thr[w] = pooled
                    a = sum((c if t >= pooled else e) for t, c, e in part)
                acc += a
            if best is None or acc > best[0]:
                best = (acc, factor, gate, thr)
    _, factor, gate, thr = best
    return {"attribution": factor, "gate": gate, "threshold": thr[False],
            "threshold_window": thr[True]}


def decide(ranking, params):
    """True to return the top group, False to abstain."""
    top = top_score(ranking)
    if top == -math.inf:
        return False
    if effective_coverage(ranking, params.get("attribution", 1.0)) < params["gate"]:
        return False
    key = "threshold_window" if getattr(ranking, "window", False) else "threshold"
    return top >= params[key]
