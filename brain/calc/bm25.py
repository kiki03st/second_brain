"""Kiwi morpheme tokens plus BM25 (k1=1.2, b=0.75), implemented by hand.

The analyser is passed in (`kiwi`, a `kiwipiepy.Kiwi`) so no module keeps state.
"""

import math
import re

# Content tags: common/proper nouns, numerals, verb and adjective stems, roots,
# foreign words, Chinese characters, numbers, and Kiwi's serial/hashtag/URL/email tokens.
CONTENT_TAGS = frozenset({
    "NNG", "NNP", "NR", "VV", "VA", "XR", "SL", "SH", "SN",
    "W_SERIAL", "W_HASHTAG", "W_URL", "W_EMAIL",
})
# Light verbs that carry no content of their own when Kiwi tags them as VV.
LIGHT_VERBS = frozenset({"하", "되", "있"})
# An identifier: an ASCII word that holds a digit or one of _ . / - # : (file names, codes, keys).
_IDENT = re.compile(r"[A-Za-z0-9_./#:\-]+")
_IDENT_MARK = re.compile(r"[0-9_./#:\-]")


def identifiers(text):
    """Whole identifiers in `text`, lowercased, without trailing punctuation."""
    out = []
    for m in _IDENT.findall(text):
        m = m.strip(".:-/")
        if m and re.search(r"[A-Za-z0-9]", m) and _IDENT_MARK.search(m) and not m.isdigit():
            out.append(m.lower())
    return out


def tokenize(text, kiwi):
    """Content morphemes of `text` (lowercased foreign words) plus whole identifiers."""
    toks = []
    for t in kiwi.tokenize(text):
        if t.tag not in CONTENT_TAGS:
            continue
        if t.tag == "VV" and t.form in LIGHT_VERBS:
            continue
        toks.append(t.form.lower())
    toks.extend(identifiers(text))
    return toks


def bm25_index(docs, k1=1.2, b=0.75):
    """An index over tokenised documents (a list of token lists)."""
    n = len(docs)
    df = {}
    for d in docs:
        for term in set(d):
            df[term] = df.get(term, 0) + 1
    tfs = []
    for d in docs:
        tf = {}
        for term in d:
            tf[term] = tf.get(term, 0) + 1
        tfs.append(tf)
    avgdl = sum(len(d) for d in docs) / n if n else 0.0
    return {"n": n, "df": df, "tf": tfs, "len": [len(d) for d in docs],
            "avgdl": avgdl, "k1": k1, "b": b}


def idf(index, term):
    """BM25 idf, ln((N - n + 0.5) / (n + 0.5) + 1), never negative."""
    n = index["df"].get(term, 0)
    return math.log((index["n"] - n + 0.5) / (n + 0.5) + 1.0)


def bm25_scores(index, query_tokens):
    """One BM25 score per document. Each distinct query term counts once."""
    k1, b, avgdl = index["k1"], index["b"], index["avgdl"]
    terms = list(dict.fromkeys(query_tokens))
    weights = {t: idf(index, t) for t in terms if t in index["df"]}
    scores = []
    for tf, dl in zip(index["tf"], index["len"]):
        s = 0.0
        norm = k1 * (1 - b + b * dl / avgdl) if avgdl else k1
        for t, w in weights.items():
            f = tf.get(t, 0)
            if f:
                s += w * f * (k1 + 1) / (f + norm)
        scores.append(s)
    return scores


def rank(scores):
    """Indices ordered by score, highest first; ties keep their original order."""
    return sorted(range(len(scores)), key=lambda i: (-scores[i], i))


def first_hit_rank(order, targets):
    """1-based rank of the first index in `targets`, or None when absent."""
    for pos, i in enumerate(order, 1):
        if i in targets:
            return pos
    return None


def recall_at(ranks, k):
    """Share of queries whose first correct hit is within the top k."""
    return sum(1 for r in ranks if r is not None and r <= k) / len(ranks) if ranks else 0.0


def mrr(ranks):
    """Mean reciprocal rank; a miss counts as 0."""
    return sum(1 / r for r in ranks if r) / len(ranks) if ranks else 0.0
