"""Signs that the store holds no answer, each one number per question.

`scores` is one score per memory; `match` is terms x memories (does the memory hold the term);
`parts` is terms x memories (what each term adds to the memory's score).
"""

import math
import re

import numpy as np


# ---------------------------------------------------------------- against the store's own background

def tail_log_e(scores, quantile=0.9, least=10):
    """ln E of the top score: how many memories of a store this size would reach it by chance, from an
    exponential tail fitted above the 90th percentile of the question's own scores (`_exp_tail_p` of
    RiverChenStillCompiling/price-of-scale, Chen and Wang 2026). Below 0 the top score is unusual."""
    s = np.sort(np.asarray(scores, dtype=float))
    n = len(s)
    if n <= least:
        return math.log(max(n, 1))
    u = float(np.quantile(s, quantile))
    if (s > u).sum() < least:
        u = float(s[-least - 1])
    above = s[s > u] - u
    if not len(above):
        return math.log(n)
    mean = max(float(above.mean()), 1e-6)
    return math.log(n) + math.log(len(above) / n) - max(float(s[-1]) - u, 0.0) / mean


def robust_z(scores, floor):
    """(top - median) / max(floor, 1.4826 * MAD) over the memories with a positive score (same source,
    the z gate). 0 without a positive score."""
    s = np.asarray(scores, dtype=float)
    s = s[s > 0]
    if not len(s):
        return 0.0
    mid = float(np.median(s))
    return (float(s.max()) - mid) / max(floor, 1.4826 * float(np.median(np.abs(s - mid))))


# ---------------------------------------------------------------- recognition memory

def rem_log_odds(match, df, n, c=0.7):
    """ln of REM's odds that the probe is old (Shiffrin and Steyvers 1997, eq. 3 and 4): for every trace
    the product of (c + (1 - c) p) / p over matching features and (1 - c) over missing ones, averaged
    over the traces. A feature is a question term; p, its chance of matching by accident, is the share
    of memories that hold it. Above 0 "old" is the better answer."""
    if not len(match) or n <= 0:
        return 0.0
    p = np.clip(np.asarray(df, dtype=float), 0.5, n) / n
    lam = np.where(match, np.log((c + (1 - c) * p) / p)[:, None], math.log(1 - c)).sum(axis=0)
    top = lam.max()
    return float(top + math.log(np.exp(lam - top).sum()) - math.log(n))


# ---------------------------------------------------------------- does each part of the question agree

def agreement(parts, k=10):
    """(mean overlap of the top k, share keeping the same first memory) between the whole question and
    the question without each of its terms (the sub-query agreement of Yom-Tov et al. 2005, with
    leave-one-out sub-queries). 1, 1 for a question of one term."""
    if len(parts) < 2:
        return 1.0, 1.0
    whole = parts.sum(axis=0)
    first = int(np.argmax(whole))

    def best(s):
        order = np.argsort(-s, kind="stable")[:k]
        return {int(j) for j in order if s[j] > 0}
    full = best(whole)
    if not full:
        return 0.0, 0.0
    share = same = 0.0
    for row in parts:
        rest = np.maximum(whole - row, 0.0)
        rest[rest < 1e-9] = 0.0
        share += len(full & best(rest)) / len(full)
        same += rest[first] > 0 and rest[first] >= rest.max() - 1e-9
    return share / len(parts), same / len(parts)


# ---------------------------------------------------------------- who said it

def speaker_contrast(scores, own, other):
    """Best score among the named person's turns minus the best among everybody else's."""
    a = float(scores[own].max()) if own.any() else 0.0
    b = float(scores[other].max()) if other.any() else 0.0
    return a - b


# ---------------------------------------------------------------- question against its best memory

_NEG_EN = {"not", "never", "no", "none", "nobody", "nothing", "neither", "nor", "without", "cannot"}
_NEG_KO = {"안", "못", "없", "않", "말", "아니", "아니하", "못하"}
_WORD = re.compile(r"[A-Za-z]+(?:['\u2019][A-Za-z]+)?")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def facets(text, morphs):
    """(numbers, names, negated) of a text. Names are the analyser's proper nouns and, in English,
    capitalised words that do not open a sentence. `morphs`: (form, tag, start, length)."""
    numbers = {m.group().replace(",", "") for m in _NUMBER.finditer(text)}
    names = {form for form, tag, _, _ in morphs if tag == "NNP"}
    negated = any((tag in ("MAG", "VA", "VX", "VCN", "VV") and form in _NEG_KO) for form, tag, _, _ in morphs)
    for m in _WORD.finditer(text):
        w = m.group().replace("\u2019", "'")
        before = text[:m.start()].rstrip()
        if w[0].isupper() and w != "I" and not w.startswith("I'") and before and before[-1] not in ".!?:\"\u201c":
            names.add(w.lower().removesuffix("'s"))
        low = w.lower()
        negated = negated or low in _NEG_EN or low.endswith("n't")
    return numbers, names, negated


def mismatch(question, memory):
    """(number, name, negation) marks: the question states a number (a name) the memory lacks while the
    memory states another one; exactly one of the two is negated."""
    qn, qa, qneg = question
    mn, ma, mneg = memory
    return (float(bool(qn - mn) and bool(mn - qn)), float(bool(qa - ma) and bool(ma - qa)),
            float(qneg != mneg))
