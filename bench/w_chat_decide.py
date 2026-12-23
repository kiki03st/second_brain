"""To answer or to refuse in chats with an assistant (docs/bench/w6_criteria.md).

Four ways, each fitted without the fold it is judged on:

    always      every question that finds a memory is answered
    harness     the thresholds of the harness on score, coverage and speaker (bench/w_decide.calibrate)
    logistic    a logistic model of the same signs
    more        the same model with the kind of the question, who is asked for, the margin and the marks of the `readers` in use

Only questions whose first memory is right (answer) or that have no answer (refuse) teach the models, as in
brain/calc/w1/decision.py. Every data set counts the same.
"""

import numpy as np

from bench import w_chat as C, w_decide
from brain.calc.w1 import decision
from brain.calc.w6 import asks, whose

WAYS = ("always", "harness", "logistic", "more")


def rows_of(half, pos, top):
    """What the harness's decision reads of every question's first memory."""
    at = [(q, int(p)) for q, p in zip(half.qs, pos)]
    return {"top": np.where(pos >= 0, top, -np.inf), "hit": half.hits(pos),
            "cov": np.array([float(q.row("cov")[p]) if p >= 0 else 0.0 for q, p in at]),
            "other": np.array([p >= 0 and bool(q.row("other")[p]) for q, p in at]),
            "window": np.array([bool(q.ask("window")) for q in half.qs])}


def signs(half, rows, pos, second, readers=()):
    """(signs of the harness, those and more); `second`: the score of the next best memory over the first one's."""
    old = np.column_stack([np.where(np.isfinite(rows["top"]), rows["top"], 0.0), rows["cov"], rows["other"], rows["window"]]).astype(float)
    new = []
    for q, p in zip(half.qs, pos):
        x = [q.kind == asks.REQUEST, q.kind == asks.PAST, q.whose == whose.ASSISTANT, q.whose == whose.BOTH]
        if p >= 0:
            x += [q.row("lex")[p] / float(q.ask("A")), q.row("pass50")[p], q.row("said")[p], *(q.row("arm")[p, C.ARM[a]] for a in C.SHORT.values()),
                  np.log1p(q.row("size")[p]), q.t]
        else:
            x += [0.0] * (5 + len(C.SHORT))
        for m in readers:
            r, there = q.read[m], np.nonzero(q.read_at == p)[0]
            x += [r[there[0]] if len(there) else r.min(initial=0.0), r.max(initial=0.0), np.sort(r)[-3:].mean() if len(r) else 0.0]
        new.append(x)
    return old, np.column_stack([old, second, np.array(new, dtype=float)])


def weights(half, use):
    """Per question 1 over the number of questions of its data set in `use`."""
    n = {s: max(int((use & (half.source == s)).sum()), 1) for s in half.half}
    return np.array([1.0 / n[s] for s in half.source])


def fitted(half, x, hit, found, train):
    use = train & found & (hit | half.no)
    if not use.any() or hit[use].all() or half.no[use].all():
        return None
    return C.soft_logistic(x[use], hit[use].astype(float), weights(half, train)[use])


def says(model, x, found):
    return found.copy() if model is None else found & (decision.log_odds(model, x) >= 0)


def fit(half, pos, top, second, train, readers=()):
    """{way: what it learned} on the questions `train`."""
    rows = rows_of(half, pos, top)
    old, new = signs(half, rows, pos, second, readers)
    return {"always": None, "harness": w_decide.calibrate(rows, half.no, np.nonzero(train)[0]),
            "logistic": fitted(half, old, rows["hit"], pos >= 0, train), "more": fitted(half, new, rows["hit"], pos >= 0, train)}


def answered(half, pos, top, second, learned, readers=()):
    """{way: which questions are answered}."""
    rows, found = rows_of(half, pos, top), pos >= 0
    old, new = signs(half, rows, pos, second, readers)
    return {"always": found, "harness": w_decide.decide(rows, learned["harness"]), "logistic": says(learned["logistic"], old, found),
            "more": says(learned["more"], new, found)}


def right(half, pos, said):
    return np.where(said, half.hits(pos), half.no)


def cross_fitted(half, pos, top, second, readers=()):
    """{way: right or not per question}, fitted on the other folds."""
    out = {w: np.zeros(len(half.no), dtype=bool) for w in WAYS}
    for f in range(w_decide.FOLDS):
        test = half.fold == f
        got = answered(half, pos, top, second, fit(half, pos, top, second, ~test, readers), readers)
        for w in WAYS:
            out[w][test] = right(half, pos, got[w])[test]
    return out


def c3(half, ok):
    """The mean over the data sets of the share of `ok`, all questions."""
    return half.c3(ok, np.ones(len(ok), dtype=bool))
