"""Change-point detection on Bernoulli streams (nx-bocpd, docs/bench/nx_criteria.md).

Pure functions, standard library only, no state between calls.

- `bocpd_run_length`: Bayesian online change-point detection (Adams & MacKay 2007) with a
  Beta(1,1)-Bernoulli predictive and a constant hazard. Follows the paper's recursion: the
  predictive of x_t is evaluated under each run length r_{t-1}; growth r_t = r_{t-1} + 1 with
  weight (1 - H), change r_t = 0 with weight H summed over all r_{t-1}; the r_t = 0 branch keeps
  the prior's statistics (x_t not in it). P(r_0 = 0) = 1. Run lengths above `max_run` are dropped
  and the rest renormalised (truncation; design).
- `bocpd_alarms`: alarm when P(r_t < `short`) > `threshold`, then a refractory period. For
  t < `short` the run length is below `short` by construction, so no alarm is raised there
  (warm-up; design).
- `two_window_alarms`: baseline. Failure rate of the last `recent` steps against the `previous`
  steps before them; alarm when |diff| >= `diff`, then a refractory period. It needs
  recent + previous steps of history before its first check.
- `score`: match alarms to true change points (an alarm at a with c <= a <= c + window detects c;
  every alarm in no window is false).
"""

HAZARD = 1.0 / 200
MAX_RUN = 500
SHORT = 10
THRESHOLD = 0.5
REFRACTORY = 20
RECENT, PREVIOUS, DIFF = 30, 100, 0.2
WINDOW = 50


def bocpd_run_length(flags, hazard=HAZARD, max_run=MAX_RUN, a0=1.0, b0=1.0):
    """Run-length posterior P(r_T = r | x_{1:T}) after the last flag, as a list indexed by r."""
    probs = [1.0]
    ones = [0]
    for x in flags:
        probs, ones = _step(probs, ones, int(x), hazard, max_run, a0, b0)
    return probs


def _step(probs, ones, x, hazard, max_run, a0, b0):
    """One step of the recursion. probs[r] = P(r_{t-1} = r | x_{1:t-1}); ones[r] = count of 1s in
    the last r observations. Returns the posterior over r_t and the updated counts."""
    keep = 1.0 - hazard
    grow = [0.0] * (len(probs) + 1)
    cp = 0.0
    for r, p in enumerate(probs):
        if p == 0.0:
            continue
        n1 = ones[r]
        pred = (a0 + n1) / (a0 + b0 + r) if x else (b0 + r - n1) / (a0 + b0 + r)
        joint = p * pred
        cp += joint
        grow[r + 1] = joint * keep
    grow[0] = cp * hazard
    new_ones = [0] + [n + x for n in ones]
    if len(grow) > max_run + 1:
        grow = grow[: max_run + 1]
        new_ones = new_ones[: max_run + 1]
    total = sum(grow)
    return [g / total for g in grow], new_ones


def bocpd_short_mass(flags, short=SHORT, hazard=HAZARD, max_run=MAX_RUN, a0=1.0, b0=1.0):
    """List of P(r_t < short | x_{1:t}) for every step t (0-based, after observing flags[t])."""
    probs = [1.0]
    ones = [0]
    out = []
    for x in flags:
        probs, ones = _step(probs, ones, int(x), hazard, max_run, a0, b0)
        out.append(sum(probs[:short]))
    return out


def threshold_alarms(values, threshold, refractory=REFRACTORY, start=0, strict=True):
    """Steps t >= start where values[t] crosses the threshold (> if strict, else >=), each alarm
    suppressing the next `refractory` steps."""
    alarms = []
    next_ok = start
    for t in range(start, len(values)):
        v = values[t]
        hit = v > threshold if strict else v >= threshold
        if hit and t >= next_ok:
            alarms.append(t)
            next_ok = t + refractory + 1
    return alarms


def bocpd_alarms(flags, short=SHORT, threshold=THRESHOLD, refractory=REFRACTORY,
                 hazard=HAZARD, max_run=MAX_RUN):
    mass = bocpd_short_mass(flags, short=short, hazard=hazard, max_run=max_run)
    return threshold_alarms(mass, threshold, refractory=refractory, start=short, strict=True)


def two_window_diffs(flags, recent=RECENT, previous=PREVIOUS):
    """|rate(last `recent`) - rate(the `previous` before them)| at each step t, or None while
    there is not enough history (t + 1 < recent + previous)."""
    xs = [int(x) for x in flags]
    pre = [0]
    for x in xs:
        pre.append(pre[-1] + x)
    out = []
    for t in range(len(xs)):
        end = t + 1
        if end < recent + previous:
            out.append(None)
            continue
        r = (pre[end] - pre[end - recent]) / recent
        p = (pre[end - recent] - pre[end - recent - previous]) / previous
        out.append(abs(r - p))
    return out


def two_window_alarms(flags, recent=RECENT, previous=PREVIOUS, diff=DIFF, refractory=REFRACTORY):
    d = two_window_diffs(flags, recent=recent, previous=previous)
    start = recent + previous - 1
    vals = [(-1.0 if v is None else v) for v in d]
    # Rates are multiples of 1/recent and 1/previous; a small tolerance makes a difference of
    # exactly `diff` count as >= diff despite float rounding.
    return threshold_alarms(vals, diff - 1e-9, refractory=refractory, start=start, strict=False)


def score(alarms, changes, window=WINDOW):
    """Match alarms to change points.

    changes: list of change steps. Returns dict with
      detected: {change step: delay of the first alarm in [c, c + window]}
      false: alarms in no change's window
      extra: alarms in a window after its first (neither detection nor false)
    """
    detected, false, extra = {}, [], []
    for a in alarms:
        owner = None
        for c in changes:
            if c <= a <= c + window:
                owner = c
                break
        if owner is None:
            false.append(a)
        elif owner in detected:
            extra.append(a)
        else:
            detected[owner] = a - owner
    return {"detected": detected, "false": false, "extra": extra}
