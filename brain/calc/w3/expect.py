"""Prediction error: which words of a question should its memory hold, and are they there?

"who sang the song of the film ..." holds "film" in its answer more often than "who" or the noun that names
the gap ("the name of", "인물", "시점"). A word that is hardly ever found says nothing when it is missing;
a word that is nearly always found does. `features` describes the place of every content word in its
question, `fit` learns from past questions how often such a word was in the memory found first (whether
that memory was right is not used), and `surprise` compares what was expected with what is there.
"""

import math

import numpy as np

from brain.calc import bm25
from brain.calc.harness import english
from brain.calc.w1 import decision

ASKING = frozenset("언제 며칠 몇 얼마 누구 누 어디 무엇 뭐 무슨 어느 어떤 어떻 어떠 왜".split())
_WH = frozenset("what which who whom whose when where why how".split())
_AUX = frozenset("did does do has have had is was are were will would can could should".split())
NAMES = ("NNP", "NNG", "verb", "adjective", "number", "latin", "latin name", "last", "second to last", "first",
         "closes the question", "before the question word", "after the question word", "wh phrase", "after wh",
         "short")


def words(morphs):
    """[(token, position in `morphs`)] of the content words, as the lexical index sees them."""
    out = []
    for k, (form, tag, *_) in enumerate(morphs):
        if tag not in bm25.CONTENT_TAGS or (tag == "VV" and form in bm25.LIGHT_VERBS):
            continue
        tok = english.normalise([form.lower()])
        if tok:
            out.append((tok[0], k))
    return out


def features(morphs):
    """{token: 0/1 vector over NAMES}; a word asked twice is described by its last place."""
    seq, out = words(morphs), {}
    form = [m[0].lower() for m in morphs]
    asks = [k for k, m in enumerate(morphs) if m[0] in ASKING]
    wh = next((k for k, w in enumerate(form) if w in _WH), None)
    aux = next((k for k in range(wh + 1, len(form)) if form[k] in _AUX), None) if wh is not None else None
    for n, (tok, k) in enumerate(seq):
        tag = morphs[k][1]
        rest = [m for m in morphs[k + 1:] if m[1][0] != "S"]                    # punctuation aside
        latin = tag == "SL"
        name = latin and k > 0 and morphs[k][0][:1].isupper()
        out[tok] = np.array([
            tag == "NNP", tag == "NNG", tag == "VV", tag in ("VA", "XR"), tag in ("SN", "NR"), latin and not name, name,
            n == len(seq) - 1, n == len(seq) - 2, n == 0,
            not asks and wh is None and all(m[1][0] in "JEX" for m in rest),
            any(0 < a - k <= 3 for a in asks), any(0 < k - a <= 2 for a in asks),
            wh is not None and aux is not None and wh < k < aux, wh is not None and k > wh,
            len(tok) == 1], dtype=float)
    return out


def fit(x, present, l2=1.0):
    """The logistic model of P(the word is in the memory found first)."""
    return decision.fit_logistic(x, present.astype(float), l2)


def rate(model, x, seen, found, prior=4.0):
    """Expected presence of words with the features `x`, drawn towards their own past: `found` of `seen`
    earlier questions with the same word had it in the memory found first."""
    p = 1.0 / (1.0 + np.exp(-np.clip(decision.log_odds(model, x), -35, 35)))
    return np.clip((found + prior * p) / (seen + prior), 0.02, 0.98)


def surprise(rates, there):
    """(nats of surprise at the missing words, share of the possible surprise avoided, the largest single
    surprise, z of the number of words found against the expected number). `rates` and `there`: one entry
    per word."""
    r, x = np.asarray(rates, dtype=float), np.asarray(there, dtype=bool)
    if not len(r):
        return 0.0, 1.0, 0.0, 0.0
    cost = -np.log1p(-r)
    gone = float(cost[~x].sum())
    var = float((r * (1 - r)).sum())
    return gone, 1.0 - gone / float(cost.sum()), float(cost[~x].max(initial=0.0)), \
        float(x.sum() - r.sum()) / math.sqrt(var)


def relevance_weight(idf, rates):
    """The Robertson and Sparck Jones weight of each word with its expected presence in place of 1/2:
    idf + logit(rate), at least 0."""
    r = np.asarray(rates, dtype=float)
    return np.maximum(np.asarray(idf, dtype=float) + np.log(r / (1 - r)), 0.0)
