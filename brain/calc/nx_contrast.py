"""Kiwi soft-match similarity with a contrast veto, for duplicate detection. LLM-free.

Tokens: Kiwi morphemes with tags in CONTENT_TAGS, lower-cased, in sentence order, plus the
negation words 안, 못, 않, 없 kept as their own tokens whatever their tag.

Soft match: two tokens match with score 1.0 if their forms are equal, otherwise with Kiwi's
built-in CoNg `morpheme_similarity` if it is >= SOFT_MATCH (0.7). The lookup is by form; when
Kiwi reports the form as ambiguous (several morphemes) or unknown it raises, and there is no
soft match (score 0).

Soft score: mean of the two directions' average best-match score. Merge if >= MERGE (0.8).

Contrast veto (keep apart even when the score passes): after a greedy one-to-one alignment, any
aligned pair of different tokens that are both numbers (SN), both NNP or both SL; or a negation
word on one side only.

Greedy alignment (design detail not fixed by the criteria): all cross pairs sorted by match
score (highest first), then pairs with the same tag first, then by position; each pair is taken
when both tokens are still free. Zero-score pairs are aligned too, so leftover tokens pair up
(this is what lets 30/60 or 서울/도쿄 be seen as a contrast).

Every function is pure: the Kiwi analyser is passed in, or a `sim(form_a, form_b)` callable.
Baseline: the base's token Jaccard >= 0.75 rule (`brain.calc.om_dedup.decide`).
"""

from brain.calc import om_dedup

CONTENT_TAGS = frozenset({"NNG", "NNP", "NNB", "VV", "VA", "SL", "SN", "MAG"})
NEGATIONS = frozenset({"안", "못", "않", "없"})
SOFT_MATCH = 0.7
MERGE = 0.8
CONTRAST_TAGS = frozenset({"SN", "NNP", "SL"})

MERGED, KEPT = "merge", "keep"


def tokens(text, kiwi):
    """List of (form, tag) for the content morphemes and negation words of `text`, in order."""
    out = []
    for t in kiwi.tokenize(text):
        form = t.form.lower()
        if t.tag in CONTENT_TAGS or form in NEGATIONS:
            out.append((form, t.tag))
    return out


def kiwi_similarity(kiwi):
    """A `sim(form_a, form_b)` callable over Kiwi's CoNg model; None when the lookup fails
    (form ambiguous or unknown)."""

    def sim(a, b):
        try:
            return float(kiwi.morpheme_similarity(a, b))
        except (ValueError, KeyError, RuntimeError):
            return None

    return sim


def match_score(a_form, b_form, sim, threshold=SOFT_MATCH):
    """1.0 for equal forms, sim(a, b) if it is >= threshold, else 0.0."""
    if a_form == b_form:
        return 1.0
    s = sim(a_form, b_form)
    if s is None or s < threshold:
        return 0.0
    return s


def score_matrix(ta, tb, sim, threshold=SOFT_MATCH):
    """Match scores for every (i, j) pair of tokens of `ta` and `tb` (lists of (form, tag))."""
    return [[match_score(a[0], b[0], sim, threshold) for b in tb] for a in ta]


def soft_score_from_matrix(m):
    """Mean of the two directions' average best-match score; 0.0 if either side is empty."""
    if not m or not m[0]:
        return 0.0
    rows = [max(r) for r in m]
    cols = [max(m[i][j] for i in range(len(m))) for j in range(len(m[0]))]
    return (sum(rows) / len(rows) + sum(cols) / len(cols)) / 2


def align(ta, tb, m):
    """Greedy one-to-one alignment: list of (i, j), each token used at most once."""
    pairs = sorted(
        ((i, j) for i in range(len(ta)) for j in range(len(tb))),
        key=lambda p: (-m[p[0]][p[1]], ta[p[0]][1] != tb[p[1]][1], p[0], p[1]),
    )
    used_a, used_b, out = set(), set(), []
    for i, j in pairs:
        if i in used_a or j in used_b:
            continue
        used_a.add(i)
        used_b.add(j)
        out.append((i, j))
    return sorted(out)


def contrast(ta, tb, alignment):
    """The first veto reason, or None.

    Reasons: "number" / "NNP" / "SL" for an aligned pair of different tokens that share that
    tag class; "negation" when one side has a negation word and the other has none.
    """
    neg_a = any(f in NEGATIONS for f, _ in ta)
    neg_b = any(f in NEGATIONS for f, _ in tb)
    if neg_a != neg_b:
        return "negation"
    for i, j in alignment:
        (fa, ga), (fb, gb) = ta[i], tb[j]
        if fa == fb or ga != gb or ga not in CONTRAST_TAGS:
            continue
        return "number" if ga == "SN" else ga
    return None


def decide_tokens(ta, tb, sim, soft=SOFT_MATCH, merge=MERGE):
    """dict(score, veto, action) for two token lists."""
    m = score_matrix(ta, tb, sim, soft)
    score = soft_score_from_matrix(m)
    veto = contrast(ta, tb, align(ta, tb, m)) if ta and tb else None
    action = MERGED if score >= merge and veto is None else KEPT
    return {"score": score, "veto": veto, "action": action}


def decide(a, b, kiwi, sim=None):
    """dict(score, veto, action) for two texts; `sim` defaults to Kiwi's CoNg similarity."""
    sim = sim or kiwi_similarity(kiwi)
    return decide_tokens(tokens(a, kiwi), tokens(b, kiwi), sim)


def soft_only_action(result, merge=MERGE):
    """merge / keep from the soft score alone, ignoring the veto (for the ablation row)."""
    return MERGED if result["score"] >= merge else KEPT


def baseline_decide(a, b, kiwi):
    """The base's rule: duplicate / supersede / merge (token Jaccard >= 0.75) or keep."""
    return om_dedup.decide(a, b, kiwi)
