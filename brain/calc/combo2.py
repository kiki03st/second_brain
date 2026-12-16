"""The memory-recall chain, second run (docs/bench/combo2_criteria.md).

The chain itself is `brain.calc.combo` unchanged (slots, techniques, groups, re-scoring, the
answer decision). This module adds what the second run changes or needs beside it:

- per-tier answer decisions for routed candidates: one S6b fit per tier, and `routed_recall`, which
  routes a query and answers with that tier's combination and that tier's fit;
- the implementation tables with the kept repair variants of this run (`REPAIRS`, empty until a
  repair is kept; each kept variant is an extra option of its slot, beside the original);
- a router with the calendar expressions of the second data set and an update-word switch.

Pure functions: the analyser is passed in, there is no IO and no clock.
"""

import re

from brain.calc import combo as C
from brain.calc import hs_temporal_kr, hs_temporal_kr_week

SLOTS = ("s1", "s2", "s3", "s4", "s5", "s6a", "s6b")

# ---------------------------------------------------------------- kept repairs of this run
# Each kept repair: name, slot, the original option, the variant option, the table that holds it
# ("rules", "arms" or "rescore") and its implementation. Filled in attempt order as repairs are
# kept (docs/bench/combo2.md, "Repair log").
REPAIRS = (
    {"name": "A1 temporal calendar parser", "slot": "s4", "original": "temporal",
     "variant": "temporal_kr", "table": "arms",
     "impl": C.temporal_arm_with(hs_temporal_kr.parse_window)},
    {"name": "A6 calendar parser: this week, last weekend", "slot": "s4",
     "original": "temporal_kr", "variant": "temporal_kr_week", "table": "arms",
     "impl": C.temporal_arm_with(hs_temporal_kr_week.parse_window)},
)


def tables(repairs=REPAIRS):
    """The implementation tables (S1 rules, arms, re-scorers) with the kept variants added."""
    t = {"rules": dict(C.S1_RULES), "arms": dict(C.ARMS), "rescore": dict(C.RESCORE)}
    for r in repairs:
        t[r["table"]][r["variant"]] = r["impl"]
    return t


def kept_options(repairs=REPAIRS):
    """{slot: [variant options]} added by kept repairs."""
    out = {}
    for r in repairs:
        out.setdefault(r["slot"], []).append(r["variant"])
    return out


def with_variants(combo, repairs=REPAIRS):
    """`combo` with each kept variant in place of the original it repairs (in attempt order)."""
    c = list(combo)
    for r in repairs:
        i = SLOTS.index(r["slot"])
        if c[i] == r["original"]:
            c[i] = r["variant"]
    return tuple(c)


# ---------------------------------------------------------------- S6b fits

def fit(s6b, tops, hits, gold_empty):
    """S6b parameters fitted on the given (dev) queries: their top scores, whether the top group
    holds a gold id, and whether the gold is empty. fixed: C.fit_fixed; conformal: the tops of the
    no-answer queries as calibration; always: nothing."""
    if s6b == "fixed":
        return {"threshold": C.fit_fixed(tops, hits, gold_empty)}
    if s6b == "conformal":
        return {"calibration": C.conformal_calibration([t for t, e in zip(tops, gold_empty) if e])}
    return {}


# ---------------------------------------------------------------- router
# Rule-based, on query and store features only (never the tier label); fitted on dev by
# exhaustive search over router_grid(). Word lists: the calendar expressions of the data's meta
# (어제, 그저께, N일 전, 지난주, 지난 주말, 이번 주, 지난달, N월) plus the first run's; recency and
# update words written after reading dev queries only.

TIME_WORDS = re.compile(r"오늘|어제|그저께|그제|이틀\s*전|사흘\s*전|나흘\s*전|닷새\s*전|일주일\s*전"
                        r"|\d+\s*일\s*전|지난\s*주|지난\s*달|이번\s*주|주말|\d+\s*월")
RECENT_WORDS = re.compile(r"최근|마지막|지난번|요즘")
UPDATE_WORDS = re.compile(r"바뀌|바뀐|최신|지금|현재")


def route_features(query, ctx):
    """The first run's features (C.route_features) plus an update-word flag; `time` uses the
    extended calendar list."""
    f = C.route_features(query, ctx)
    f["time"] = bool(TIME_WORDS.search(query))
    f["recent"] = bool(RECENT_WORDS.search(query))
    f["update"] = bool(UPDATE_WORDS.search(query))
    return f


def router_grid():
    """Parameter sets tried when fitting the router, in a fixed order (128)."""
    return [{"use_time": ut, "use_update": uu, "use_recent": ur, "t1_min": a, "t1_second_max": b,
             "t2_shared": c}
            for ut in (True, False) for uu in (True, False) for ur in (True, False)
            for a in (2, 3) for b in (0, 1) for c in (1, 2, 3, 4)]


def route(f, p):
    """T3 on a time word; T3 on an update word; T2 on a recency word; T1 when one episode holds
    >= t1_min query words verbatim and no other holds more than t1_second_max; T2 when some
    episode shares >= t2_shared BM25 tokens; else T3."""
    if p["use_time"] and f["time"]:
        return "T3"
    if p.get("use_update") and f["update"]:
        return "T3"
    if p["use_recent"] and f["recent"]:
        return "T2"
    if f["surface1"] >= p["t1_min"] and f["surface2"] <= p["t1_second_max"]:
        return "T1"
    if f["shared"] >= p["t2_shared"]:
        return "T2"
    return "T3"


def routed_recall(by_tier, stores, fits, router, query, now, kiwi, tabs=None):
    """A routed candidate: (tier, answer, ranking). `by_tier` maps T1/T2/T3 to a combination,
    `stores` maps an S1 option to its ingested store, `fits[tier]` is that tier's S6b fit (fitted
    on that tier's dev queries), `router` the fitted router parameters."""
    tabs = tabs or tables()
    ctx = C.query_context(stores["none"], query, now, kiwi)
    tier = route(route_features(query, ctx), router)
    combo = by_tier[tier]
    answer, ranking = C.recall(combo, stores[combo[0]], query, now, kiwi, fits[tier],
                               tabs["arms"], tabs["rescore"])
    return tier, answer, ranking
