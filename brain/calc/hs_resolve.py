"""Entity resolution score after hindsight's entity resolver, LLM-free.

score = 0.5 * SequenceMatcher ratio of the lower-cased names
      + 0.3 * weighted Jaccard of the co-mentioned entities (weight 1/sqrt(degree))
      + 0.2 * max(0, 1 - run_gap / 7)
A pair is only considered when the character 3-gram Jaccard of the lower-cased
names is >= 0.3, and merges when round(score, 6) >= 0.6.

Pure functions: no IO, no global state, no clock. A mention is a dict with
"text", "run" and "co" (a list of co-mentioned entity keys).
"""

import difflib
import math

NAME_WEIGHT = 0.5
CO_WEIGHT = 0.3
TIME_WEIGHT = 0.2
TIME_WINDOW = 7
PREFILTER = 0.3
THRESHOLD = 0.6


def trigrams(text):
    """Character 3-grams of the lower-cased text. A text shorter than 3
    characters (after lower-casing) is its own single gram; empty text has none."""
    t = text.lower()
    if not t:
        return set()
    if len(t) < 3:
        return {t}
    return {t[i:i + 3] for i in range(len(t) - 2)}


def trigram_jaccard(a, b):
    """Jaccard of the two texts' 3-gram sets (0.0 when both are empty)."""
    ga, gb = trigrams(a), trigrams(b)
    union = ga | gb
    return len(ga & gb) / len(union) if union else 0.0


def name_ratio(a, b):
    """difflib.SequenceMatcher ratio of the lower-cased texts."""
    return difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()


def degrees(mentions):
    """Degree of each co-mentioned entity: the number of mentions listing it."""
    deg = {}
    for m in mentions:
        for e in set(m["co"]):
            deg[e] = deg.get(e, 0) + 1
    return deg


def co_overlap(co_a, co_b, deg):
    """Weighted Jaccard of two co-mention sets, weight 1/sqrt(degree) (degree
    at least 1). 0.0 when both sets are empty."""
    a, b = set(co_a), set(co_b)
    union = a | b
    if not union:
        return 0.0

    def w(e):
        return 1.0 / math.sqrt(max(deg.get(e, 1), 1))

    return sum(w(e) for e in a & b) / sum(w(e) for e in union)


def time_score(run_a, run_b):
    """max(0, 1 - |run gap| / 7)."""
    return max(0.0, 1.0 - abs(run_a - run_b) / TIME_WINDOW)


def score(a, b, deg):
    """The combined resolution score of two mentions."""
    return (NAME_WEIGHT * name_ratio(a["text"], b["text"])
            + CO_WEIGHT * co_overlap(a["co"], b["co"], deg)
            + TIME_WEIGHT * time_score(a["run"], b["run"]))


def same_entity(a, b, deg):
    """True when the pair passes the 3-gram pre-filter and its score reaches the threshold."""
    if trigram_jaccard(a["text"], b["text"]) < PREFILTER:
        return False
    return round(score(a, b, deg), 6) >= THRESHOLD


def baseline_same(a, b):
    """Baseline: lower-cased texts with spaces removed are equal."""
    def norm(t):
        return "".join(t.lower().split())
    return norm(a["text"]) == norm(b["text"])


def pair_metrics(mentions, decide):
    """Pairwise precision, recall, F1 over all unordered mention pairs, with the
    truth taken from each mention's "entity". Returns a dict with tp, fp, fn too."""
    tp = fp = fn = 0
    n = len(mentions)
    for i in range(n):
        for j in range(i + 1, n):
            truth = mentions[i]["entity"] == mentions[j]["entity"]
            pred = decide(mentions[i], mentions[j])
            if pred and truth:
                tp += 1
            elif pred:
                fp += 1
            elif truth:
                fn += 1
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": r, "f1": f}


def script(text):
    """'hangul' if the text has a Hangul syllable, 'latin' if it has a Latin
    letter and no Hangul, else 'other'."""
    if any("가" <= c <= "힣" for c in text):
        return "hangul"
    if any(c.isascii() and c.isalpha() for c in text):
        return "latin"
    return "other"


def cross_script_recall(mentions, decide):
    """(recall, number of true pairs) over same-entity pairs where one text is
    Hangul and the other Latin."""
    hit = total = 0
    n = len(mentions)
    for i in range(n):
        for j in range(i + 1, n):
            a, b = mentions[i], mentions[j]
            if a["entity"] != b["entity"]:
                continue
            if {script(a["text"]), script(b["text"])} != {"hangul", "latin"}:
                continue
            total += 1
            hit += bool(decide(a, b))
    return (hit / total if total else 0.0), total
