"""Post-hoc recalibration of FSRS predicted retrievability (ex-recal experiment).

Experiment only: nothing in brain/run.py, the CLI or the roles uses this module.

Three maps from a predicted probability to an observed pass rate, fitted on
(predicted, passed) pairs: isotonic regression by pool-adjacent-violators, histogram
binning, and Platt scaling fitted by Newton's method. Plus the Brier score and a
due-first FSRS scheduler that switches to a frozen recalibration map from a given run.
Pure and deterministic: no clock, no file IO, no global state, no randomness.

Design choices (the criteria leave them open):
- Isotonic prediction interpolates linearly between the fitted points (one point per
  distinct training prediction, value = its pooled block mean) and clips outside the
  training range to the end values, as the common reference implementation does.
- Platt scaling fits the plain 0/1 labels (no Platt target smoothing); R is clipped to
  [1e-6, 1 - 1e-6] before the logit.
- Histogram bins are [0, 0.1), ..., [0.9, 1.0]; a bin's value is the observed pass
  rate of the training pairs in it; an empty bin returns the raw prediction.
"""

import math

from brain.calc.nx_fsrs2 import DUE_THRESHOLD, FSRSDueFirstScheduler, due_first

EPS = 1e-6


# --- Isotonic regression (pool adjacent violators) -------------------------------------


def isotonic_fit(pairs):
    """Fit a non-decreasing map. pairs: (predicted, passed).

    Returns (xs, ys): the distinct training predictions in increasing order and the
    fitted non-decreasing value at each.
    """
    if not pairs:
        raise ValueError("isotonic_fit needs at least one pair")
    grouped = {}
    for x, y in pairs:
        s, n = grouped.get(x, (0.0, 0))
        grouped[x] = (s + float(y), n + 1)
    xs = sorted(grouped)
    # blocks: [sum, count, number of distinct xs]
    blocks = []
    for x in xs:
        s, n = grouped[x]
        blocks.append([s, n, 1])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] > blocks[-1][0] / blocks[-1][1]:
            s2, n2, k2 = blocks.pop()
            blocks[-1][0] += s2
            blocks[-1][1] += n2
            blocks[-1][2] += k2
    ys = []
    for s, n, k in blocks:
        ys.extend([s / n] * k)
    return xs, ys


def isotonic_predict(model, x):
    xs, ys = model
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    lo, hi = 0, len(xs) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if xs[mid] <= x:
            lo = mid
        else:
            hi = mid
    t = (x - xs[lo]) / (xs[hi] - xs[lo])
    return ys[lo] + t * (ys[hi] - ys[lo])


# --- Histogram binning -----------------------------------------------------------------


def _bin(x, n_bins):
    return min(max(int(x * n_bins), 0), n_bins - 1)


def histogram_fit(pairs, n_bins=10):
    """Per equal-width bin on [0, 1]: observed pass rate, or None for an empty bin."""
    sums = [0.0] * n_bins
    counts = [0] * n_bins
    for x, y in pairs:
        b = _bin(x, n_bins)
        sums[b] += float(y)
        counts[b] += 1
    return [s / c if c else None for s, c in zip(sums, counts)]


def histogram_predict(model, x):
    value = model[_bin(x, len(model))]
    return x if value is None else value


# --- Platt scaling ---------------------------------------------------------------------


def logit(p):
    p = min(max(p, EPS), 1 - EPS)
    return math.log(p / (1 - p))


def sigmoid(z):
    if z >= 0:
        return 1 / (1 + math.exp(-z))
    e = math.exp(z)
    return e / (1 + e)


def platt_fit(pairs, iterations=100, tol=1e-10):
    """(a, b) minimising log loss of sigmoid(a * logit(R) + b), by Newton's method
    with step halving when the loss does not drop. Starts at the identity (1, 0)."""
    data = [(logit(x), float(y)) for x, y in pairs]

    def loss(a, b):
        total = 0.0
        for z, y in data:
            p = min(max(sigmoid(a * z + b), 1e-15), 1 - 1e-15)
            total -= y * math.log(p) + (1 - y) * math.log(1 - p)
        return total

    a, b = 1.0, 0.0
    current = loss(a, b)
    for _ in range(iterations):
        ga = gb = haa = hab = hbb = 0.0
        for z, y in data:
            p = sigmoid(a * z + b)
            r = p - y
            w = p * (1 - p)
            ga += r * z
            gb += r
            haa += w * z * z
            hab += w * z
            hbb += w
        det = haa * hbb - hab * hab
        if abs(det) < 1e-12:
            break
        da = (hbb * ga - hab * gb) / det
        db = (haa * gb - hab * ga) / det
        step = 1.0
        while step > 1e-8:
            na, nb = a - step * da, b - step * db
            new = loss(na, nb)
            if new <= current:
                break
            step /= 2
        else:
            break
        a, b = na, nb
        done = current - new < tol
        current = new
        if done:
            break
    return a, b


def platt_predict(model, x):
    a, b = model
    return sigmoid(a * logit(x) + b)


# --- Metrics ---------------------------------------------------------------------------


def brier(pairs):
    """Mean squared difference between predicted probability and outcome (0/1)."""
    return sum((p - float(y)) ** 2 for p, y in pairs) / len(pairs)


def apply_map(predict, model, pairs):
    """Replace each pair's prediction with the map's value."""
    return [(predict(model, p), y) for p, y in pairs]


# --- Closed loop -----------------------------------------------------------------------


class RecalibratedDueFirstScheduler(FSRSDueFirstScheduler):
    """FSRS due-first; from `switch_run` on, the due rule and its ordering use the
    recalibrated retrievability map(raw R) with the same threshold. FSRS's own state
    and updates are unchanged; `predict` stays raw so the review log stays comparable.
    """

    name = "fsrs due-first recalibrated"

    def __init__(self, switch_run, predict, model, threshold=DUE_THRESHOLD):
        super().__init__(threshold)
        self.switch_run = switch_run
        self.map_predict = predict
        self.map_model = model

    def pick(self, run, candidates, k):
        raw = {i: self.predict(i, run) for i in candidates}
        if run < self.switch_run:
            return due_first(raw, k, self.threshold)
        return due_first({i: self.map_predict(self.map_model, p) for i, p in raw.items()}, k, self.threshold)
