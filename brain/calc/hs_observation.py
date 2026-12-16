"""Rule-based consolidation of structured facts into observations (after hindsight).

A fact is a mapping with `subject`, `attribute`, `value`, `run`, `ended` (bool) and, optionally,
`id`. Facts with the same key (subject, attribute) consolidate into one observation:

- no observation for the key yet          -> "create"
- the fact says the key ended             -> "ends"    (the observation keeps its value)
- same value as the observation's current -> "repeats" (one more piece of evidence)
- a different value                       -> "changes" (the later run's value wins)

An observation keeps every fact it has seen; everything else (current value, ended, proof_count,
time bounds, history) is derived from that set, so the result does not depend on arrival order.
Only the effect label reported for each arriving fact depends on what arrived before it.

Also here: the baselines (raw facts answered by 2-gram Jaccard) and a character-2-gram text
dedup test. Pure functions: no file IO, no global state, no clock.
"""

EFFECTS = ("create", "repeats", "changes", "ends")


# --- facts and observations -------------------------------------------------------------------

def fact_key(fact):
    """The consolidation key of a fact: (subject, attribute)."""
    return (fact["subject"], fact["attribute"])


def _fact_id(fact):
    if fact.get("id") is not None:
        return fact["id"]
    return (fact["subject"], fact["attribute"], fact["value"], fact["run"], bool(fact["ended"]))


def _order(fact):
    return (fact["run"], str(_fact_id(fact)))


def observation_view(facts):
    """The observation derived from a key's facts (any order).

    Returns a dict: value, ended, ended_run, proof_count, first_run, last_run, history
    (a list of {value, from_run, to_run} segments of consecutive equal values, in run order).
    The value is the one of the latest-run fact that is not an end; an end only marks the
    observation ended if no value fact comes after it. proof_count counts the distinct
    non-end facts that carry the current value.
    """
    unique = {}
    for f in facts:
        unique.setdefault(_fact_id(f), f)
    ordered = sorted(unique.values(), key=_order)
    if not ordered:
        raise ValueError("an observation needs at least one fact")
    values = [f for f in ordered if not f["ended"]]
    ends = [f for f in ordered if f["ended"]]
    if values:
        current = values[-1]["value"]
        last_value_run = values[-1]["run"]
    else:  # only ends seen so far: keep the value they carry
        current = ends[-1]["value"]
        last_value_run = None
    later_ends = [f["run"] for f in ends if last_value_run is None or f["run"] >= last_value_run]
    history = []
    for f in values:
        if history and history[-1]["value"] == f["value"]:
            history[-1]["to_run"] = f["run"]
        else:
            history.append({"value": f["value"], "from_run": f["run"], "to_run": f["run"]})
    return {
        "value": current,
        "ended": bool(later_ends),
        "ended_run": max(later_ends) if later_ends else None,
        "proof_count": sum(1 for f in values if f["value"] == current),
        "first_run": ordered[0]["run"],
        "last_run": ordered[-1]["run"],
        "history": history,
    }


def classify(observations, fact):
    """The effect `fact` has on `observations` (a dict key -> tuple of facts), before adding it."""
    seen = observations.get(fact_key(fact))
    if not seen:
        return "create"
    if fact["ended"]:
        return "ends"
    if fact["value"] == observation_view(seen)["value"]:
        return "repeats"
    return "changes"


def add_fact(observations, fact):
    """Return (new observations, effect). `observations` is not modified."""
    effect = classify(observations, fact)
    key = fact_key(fact)
    new = dict(observations)
    new[key] = tuple(observations.get(key, ())) + (fact,)
    return new, effect


def consolidate(facts):
    """Feed `facts` in the given order. Returns (observations, effects), one effect per fact."""
    observations = {}
    effects = []
    for f in facts:
        observations, effect = add_fact(observations, f)
        effects.append(effect)
    return observations, effects


def views(observations):
    """Every observation's derived view, keyed by (subject, attribute)."""
    return {key: observation_view(fs) for key, fs in observations.items()}


def current_value(observations, subject, attribute):
    """The current value of (subject, attribute), or None when there is no observation."""
    fs = observations.get((subject, attribute))
    return observation_view(fs)["value"] if fs else None


# --- baseline and text dedup --------------------------------------------------------------------

def char_bigrams(text):
    """The set of character 2-grams of `text`, lowercased, with whitespace removed."""
    s = "".join(text.lower().split())
    if len(s) < 2:
        return {s} if s else set()
    return {s[i:i + 2] for i in range(len(s) - 1)}


def jaccard(a, b):
    """Jaccard similarity of two sets; 0.0 when both are empty."""
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def baseline_current_value(facts, subject, attribute):
    """Baseline: the value of the raw fact whose `text` best matches "subject attribute".

    Score = character 2-gram Jaccard; ties go to the earliest fact in `facts` (arrival order).
    Returns None for an empty list.
    """
    q = char_bigrams(f"{subject} {attribute}")
    best, best_score = None, -1.0
    for f in facts:
        s = jaccard(q, char_bigrams(f["text"]))
        if s > best_score:
            best, best_score = f, s
    return best["value"] if best else None


def duplicate_pairs(texts, threshold=0.6):
    """Pairs of ids whose texts' character 2-gram Jaccard is >= threshold ("repeats").

    `texts` maps id -> text. Each pair is a tuple sorted by id; the result is a sorted list.
    """
    ids = sorted(texts)
    grams = {i: char_bigrams(texts[i]) for i in ids}
    out = []
    for n, a in enumerate(ids):
        for b in ids[n + 1:]:
            if jaccard(grams[a], grams[b]) >= threshold:
                out.append((a, b))
    return out


def precision_recall(predicted, truth):
    """(precision, recall) of a predicted pair set against a true pair set.

    Pairs are compared unordered. Precision is 1.0 when nothing is predicted.
    """
    p = {tuple(sorted(x)) for x in predicted}
    t = {tuple(sorted(x)) for x in truth}
    hit = len(p & t)
    precision = hit / len(p) if p else 1.0
    recall = hit / len(t) if t else 1.0
    return precision, recall
