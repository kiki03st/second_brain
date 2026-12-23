"""How likely a dialogue turn is to answer anything at all, judged without the question.

"Learning What Not to Forget" (LRE, arXiv 2606.20954, appendix B.1) fits an L2-regularised logistic
regression on turns that some question needed. Its signs that carry no vocabulary are kept: position
in the session, how late the session is, length, digits, a question mark or question word, and
capitalised words. The word (TF-IDF) part is left out: it would tie the prior to one conversation.
"""

import math
import re

import numpy as np

from brain.calc.w1 import decision

_WH = re.compile(r"\b(?:who|whom|whose|what|when|where|which|why|how)\b", re.I)
_CAP = re.compile(r"(?<![.!?:]\s)(?<!^)\b[A-Z][a-z]+")


def shape(body, place, lateness):
    """The six signs of one turn; `place` and `lateness` are in [0, 1]."""
    words = body.split()
    return [place, lateness, math.log1p(len(words)), float(sum(c.isdigit() for c in body)),
            float("?" in body or bool(_WH.search(body))), float(len(_CAP.findall(body)))]


def fit(x, needed):
    """The model of `decision.fit_logistic`, or None when the labels are all equal."""
    y = np.asarray(needed, dtype=float)
    return decision.fit_logistic(np.asarray(x, dtype=float), y) if 0 < y.sum() < len(y) else None


def probability(model, x):
    if model is None:
        return np.zeros(len(x))
    return 1.0 / (1.0 + np.exp(-np.clip(decision.log_odds(model, np.asarray(x, dtype=float)), -35, 35)))
