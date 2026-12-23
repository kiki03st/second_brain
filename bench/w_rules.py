"""Two rules of stage 3 that look at the finished ranking and may put another memory first
(brain/calc/w3/series.py, nametag.py; docs/bench/w3_criteria.md). Both act on few questions and leave the
score of the first place as it was: the evidence that the store knows the topic does not change.

    {"series": share}            a question for the latest of several memories on one topic gets the newest one
    {"series": [share, floor]}   round 2: only memories with at least `floor` of the topic are members, and a
                                 question that names a date of its own is left alone
    {"nametag": True}            a first memory that only says what somebody is called leads on to one that uses
                                 the name; left out for a question the series rule is meant for
    {"nametag": "after"}         round 2: also tried on what the series rule put first

rows["path"] tells how a question's first memory got there: RANKING, SERIES or NAMETAG.
"""

import numpy as np

from bench import w_new
from brain.calc.harness import english, pipeline as P, recency
from brain.calc.w1 import calendar
from brain.calc.w3 import expect, nametag, series

RANKING, SERIES, NAMETAG = 0, 1, 2

_CUES = recency.KOREAN_CUES | recency.KOREAN_CHANGE | {"마지막"} | set(english.normalise(
    "now nowadays currently current latest newest recent recently days last time".split()))


def forms(f, i):
    return [m[0] for m in f.morph[f.queries[i]["text"]]]


def wants_last(f, i):
    """The question asks for the newest of a series, and the memories come from more than one day."""
    return w_new.dated(f) and (i in f.exempt or series.asks_for_last(f.queries[i]["text"], forms(f, i)))


def names_a_date(f, i):
    """"recently, in May 2022" means then and not now."""
    return bool(f.window[i]) or bool(f.epoch and calendar.find(f.queries[i]["text"], f.epoch, max(f.runs)))


def topic(f, arms, j, i):
    """{token: weight}: the question's words without its cue and its predicates, each worth its idf corrected
    by how much it is expected in a memory."""
    predicate = {m[0] for m in f.morph[f.queries[i]["text"]] if m[1] in recency.PREDICATE_TAGS}
    terms = {t: x for t, x in f.cov_terms[i].items() if t not in _CUES and t not in predicate}
    rate = arms.rates()[j][i]
    w = expect.relevance_weight(list(terms.values()), [rate.get(t, 0.5) for t in terms])
    return dict(zip(terms, map(float, w))) if w.sum() > 0 else terms


def holds(token, have):
    """A word is in a memory as itself or as the beginning of a longer one, or the reverse (세차 / 세차장)."""
    return token in have or (len(token) > 1 and any(len(h) > 1 and (h.startswith(token) or token.startswith(h))
                                                    for h in have))


def latest(f, arms, j, i, share, floor=0.0):
    """Position of the memory that ends the series question `i` asks about, or None. A member holds at least
    `share` of what the best memory holds of the topic, and `floor` of the whole topic."""
    words, nv = topic(f, arms, j, i), f.nv[i]
    mass = sum(words.values())
    if mass <= 0:
        return None
    cover = np.zeros(nv)
    for d in np.nonzero(~f.other[i, :nv])[0]:
        have = set(f.tokens[d])
        cover[d] = sum(x for t, x in words.items() if holds(t, have)) / mass
    return series.newest(np.where(cover >= floor, cover, 0.0), f.runs, f.lex[i], share)


def follow(f, i, d):
    """(position, coverage together with the name tag) of the memory that the name in memory `d` leads to, or
    None: among those that hold the name, the one BM25 finds best for the name and the words `d` lacks."""
    text = f.queries[i]["text"]
    if nametag.asks_for_name(text, forms(f, i)):
        return None
    names = [t for n in nametag.tag(f.texts[d], f.morph[f.texts[d]], len(f.tokens[d])) for t in english.normalise([n.lower()])]
    names = [t for t in names if t not in f.cov_terms[i]]
    if not names:
        return None
    nv, own = f.nv[i], set(f.tokens[d])
    said = np.array([p != d and f.root[p] != f.root[d] and any(holds(n, set(f.tokens[p])) for n in names)
                     for p in range(nv)])
    if not said.any():
        return None
    rest = [t for t in dict.fromkeys(f.qtok[i]) if t not in own]
    score = np.where(said, f.post[nv].bm25([*names, *rest]) + 1e-9, 0.0)
    to = int(nv - 1 - np.argmax(score[::-1]))
    return to, P.coverage(f.cov_terms[i], [*f.tokens[d], *f.tokens[to]])


def put_first(f, rows, at, i, d, path, cov=None):
    """Memory `d`'s group becomes the first one for question `i` (row `at`), by the rule `path`."""
    members = [p for p in f.members.get(f.root[d], [d]) if f.vis[i, p]]
    right = max(members) in set(map(int, f.gold_reps[i]))
    rows["rank"][at] = 1 if right else 0 if rows["rank"][at] == 0 else max(int(rows["rank"][at]), 2)
    rows["hit"][at], rows["pos"][at], rows["other"][at], rows["path"][at] = right, d, f.other[i, d], path
    rows["cov"][at] = max(float(f.cov[i, p]) for p in members) if cov is None else cov


def apply(rows, arms, cfg):
    """The rows of a whole set (its stores in order) after the rules a configuration asks for."""
    if not (cfg.get("series") or cfg.get("nametag")):
        return rows
    rows = {k: v.copy() if k in ("rank", "hit", "pos", "other", "cov") else v for k, v in rows.items()}
    rows["path"] = np.full(len(rows["pos"]), RANKING)
    share, floor = cfg["series"] if isinstance(cfg.get("series"), (list, tuple)) else (cfg.get("series"), None)
    at = 0
    for j, f in enumerate(arms.frames):
        for i in range(len(f.queries)):
            d = int(rows["pos"][at + i])
            if d < 0:
                continue
            last = bool(share) and wants_last(f, i)
            if last and (floor is None or not names_a_date(f, i)):
                to = latest(f, arms, j, i, share, floor or 0.0)
                if to is not None and to != d:
                    put_first(f, rows, at + i, i, to, SERIES)
                    d = to
            if cfg.get("nametag") and (not last or cfg["nametag"] == "after"):
                to = follow(f, i, d)
                if to is not None:
                    put_first(f, rows, at + i, i, to[0], NAMETAG, to[1])
        at += len(f.queries)
    return rows



