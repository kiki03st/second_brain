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
          11. rescoring   [rescoring]   per episode, before grouping (dialogue.py): evidence
                                         only asked about in question sentences is discounted;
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
from brain.calc.harness import dialogue, english, recency

# ---------------------------------------------------------------- [config]
BM25_K1 = 1.2
# BM25 length normalisation, half of the Robertson / Lucene default 0.75. That default assumes
# long documents are mostly verbose (the same topic in more words). A memory is one short note or
# one dialogue turn; a longer one says more things (Robertson's "scope" case), and full
# normalisation lets a three-word turn that repeats one common query word outrank the turn that
# holds the rare one.
BM25_B = 0.5
# [rescoring] Share of an episode's score lost when all its evidence is asked. A question about a
# topic says that the asker lacks the fact; at 0.5 a turn that only asks still outranked most turns
# that state a query term once.
Q_DISCOUNT = 0.7
ATTR_WEIGHT = 0.8   # [rescoring] score factor of a memory by an author the query does not name
# [graph] Share of a question turn's asked evidence passed to its reply. The reply is where the
# asked fact is stated, so it inherits the question's asked evidence in full (still never above
# the question's own fused score); 0.8 left the reply below other turns that merely share a word.
HANDOFF = 1.0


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
    contrast veto); otherwise it starts its own group.

    The same decisions as nx_contrast.decide_tokens, reached with less work (merges_with):
    Kiwi's CoNg lookup fails for a form it cannot resolve (unknown or ambiguous: every Latin
    word, number and many short Hangul forms), so such a token only ever matches an equal form.
    A pair whose soft score cannot reach MERGE even if every other matchable token matched at
    1.0 is kept without building the score matrix, and the alignment for the contrast veto is
    built only for pairs whose soft score passes."""
    sim = functools.lru_cache(maxsize=None)(nx_contrast.kiwi_similarity(analyser))
    toks = [nx_contrast.tokens(t, analyser) for t in texts]
    resolvable = {}
    for ta in toks:
        for f, _ in ta:
            if f not in resolvable:
                resolvable[f] = sim(f, f) is not None
    shape = [_dedup_shape(ta, resolvable) for ta in toks]
    root = []
    for j in range(len(texts)):
        r = j
        for i in range(j - 1, -1, -1):
            if merges_with(toks[i], toks[j], shape[i], shape[j], sim):
                r = root[i]
                break
        root.append(r)
    return root


def _dedup_shape(ta, resolvable):
    """(form set, resolvable flag per token, any token resolvable, has a negation word)."""
    res = [resolvable[f] for f, _ in ta]
    return (frozenset(f for f, _ in ta), res, any(res),
            any(f in nx_contrast.NEGATIONS for f, _ in ta))


def _match_bound(ta, res_a, forms_b, soft_b):
    """Upper bound on the mean best-match score of the tokens of `ta` against a list with form
    set `forms_b` (`soft_b`: it holds a resolvable form): a token scores > 0 only on an equal
    form, or on a different form when both are resolvable; never above 1."""
    n = sum(1 for (f, _), r in zip(ta, res_a) if f in forms_b or (r and soft_b))
    return n / len(ta)


def merges_with(ta, tb, sa, sb, sim):
    """nx_contrast.decide_tokens(ta, tb, sim)["action"] == MERGED, computed lazily."""
    if not ta or not tb:
        return False  # soft score 0
    forms_a, res_a, soft_a, neg_a = sa
    forms_b, res_b, soft_b, neg_b = sb
    if neg_a != neg_b:
        return False  # negation veto
    bound = (_match_bound(ta, res_a, forms_b, soft_b) + _match_bound(tb, res_b, forms_a, soft_a)) / 2
    if bound < nx_contrast.MERGE - 1e-9:
        return False
    m = nx_contrast.score_matrix(ta, tb, sim)
    if nx_contrast.soft_score_from_matrix(m) < nx_contrast.MERGE:
        return False
    return nx_contrast.contrast(ta, tb, nx_contrast.align(ta, tb, m)) is None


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


# [decision] Calendar words: English month and weekday names (stemmed like every Latin token).
CALENDAR_WORDS = frozenset(english.normalise([
    "january", "february", "march", "april", "may", "june", "july", "august", "september",
    "october", "november", "december", "monday", "tuesday", "wednesday", "thursday", "friday",
    "saturday", "sunday"]))


def is_calendar(term):
    """A number (with an ordinal suffix or not) or a month / weekday name."""
    t = term.rstrip(".")
    if t[:-2].isdigit() and t[-2:] in ("st", "nd", "rd", "th"):
        return True
    return t.isdigit() or t in CALENDAR_WORDS


def undated_calendar(term, window, store, nv):
    """True for a calendar term the visible store never holds, in a query with no time window:
    the date says when something happened, which memory text rarely spells out, so its absence
    is no evidence that the memory lacks the answer. Kept out of the coverage mass."""
    return not window and is_calendar(term) and store["bm25"][nv]["df"].get(term, 0) == 0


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
    does not name (attributed stores only) is scaled by ATTR_WEIGHT. Others are unchanged."""
    index = store["bm25"][nv]
    out = list(scores)
    for pos, s in enumerate(scores):
        if s <= 0:
            continue
        share = dialogue.asked_share(index, terms, store["stated"][pos], pos)
        if share > 0:
            s *= 1 - Q_DISCOUNT * share
        if dialogue.by_other_author(store["author"][pos], named):
            s *= ATTR_WEIGHT
        out[pos] = s
    return out


def handoff(scores, fused, store, nv, terms, named):
    """[graph] Question then answer. In an attributed store a turn whose evidence sits in its
    questions asks someone about the topic; the reply is the next turn by another author
    (dialogue.next_turns). The reply gets at least HANDOFF x the question's fused score x its
    asked share, if the query names no author or names the reply's. {reply: question} for the
    replies lifted this way. A store that is not attributed is unchanged."""
    nxt = store["next_turn"]
    if not nxt:
        return scores, {}
    index = store["bm25"][nv]
    out, via = list(scores), {}
    for p, q in nxt.items():
        if q >= nv or fused[p] <= 0 or (named and store["author"][q] not in named):
            continue
        share = dialogue.asked_share(index, terms, store["stated"][p], p)
        lift = HANDOFF * fused[p] * share
        if lift > out[q]:
            out[q] = lift
            via[q] = p
    return out, via


def rescore(order, groups, final, best_pos, rep, store, terms, current, exempt=frozenset()):
    """Recency among equal evidence. When the query asks for the current state or for a change
    (recency.py), the newest group whose best member matches every query term the top group's
    best member matches goes first, with the top score: those versions carry the same evidence,
    and BM25's length and frequency terms should not outweigh recency between them. The `exempt`
    terms (the cue words and the query's predicates, recency.version_exempt) are left out of
    that match: versions of one fact share its topic, not the words that phrase the change.
    Otherwise unchanged."""
    if not current or not order:
        return order, final
    toks = store["tokens"]
    matched = lambda g: (set(terms) - exempt) & set(toks[best_pos[g]])  # noqa: E731
    top = groups[order[0]]
    need = matched(top)
    if not need:
        return order, final
    cohort = [k for k in order if need <= matched(groups[k])]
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
    named = dialogue.actors(query, dialogue.named_authors(store["author_terms"], qtok))
    qtok = dialogue.without_named(qtok, store["author_terms"], named)
    lex = lexical_scores(store, nv, qtok)
    arms = [temporal_scores(store, nv, query, now, lex)]
    fused = fuse(lex, arms, len(qtok))
    terms = query_terms(store, nv, qtok)
    scores = evidence_form(fused, store, nv, terms, named)
    scores, via = handoff(scores, fused, store, nv, terms, named)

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
    current = recency.asks_for_current(query, analyser)
    order, final = rescore(order, groups, final, best_pos, rep, store, terms, current,
                           recency.version_exempt(query, analyser) if current else frozenset())

    out = Ranking((final[k], members[groups[k]]) for k in order)
    out.window = any(x > 0 for x in arms[0])
    if order:
        g = groups[order[0]]
        # a reply lifted by its question carries the question's terms as its evidence
        cov_terms = {t: w for t, w in terms.items()
                     if not undated_calendar(t, out.window, store, nv)}
        out.coverage = max(coverage(cov_terms, list(store["tokens"][p]) + (
            store["tokens"][via[p]] if p in via else []))
                           for p in range(nv) if root[p] == g)
        out.other_author = dialogue.by_other_author(store["author"][best_pos[g]], named)
    return out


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
