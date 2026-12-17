"""The evolvable retrieval harness (docs/bench/rrsi_criteria.md).

H_0 is baseline B (contrast/bm25/none/temporal_kr_week/additive/none/fixed) written out as one
readable pipeline in `pipeline.py`. The RRSI loop edits only this package; the technique modules
under brain/calc stay unchanged.

The evaluator (bench/rrsi_eval.py) calls exactly these four functions:

    store   = build(episodes, kiwi)              # once per memory store
    ranking = search(store, query, now)          # per query: [(score, [member ids])], best first
    params  = calibrate(rankings, correct_if_answered, no_answer)   # once per data set
    answer  = decide(ranking, params)            # True: return ranking[0]; False: abstain

`episodes` are dicts with id, run, text and important only; `kiwi` is a kiwipiepy.Kiwi. The
answer-decision calibration is the only place outcomes enter: the evaluator passes, for the
calibration queries it chooses, whether the top group would be correct and whether the query has
no answer, as booleans. The harness never sees anything else about a query than its text and now.
"""

from brain.calc.harness.pipeline import build, calibrate, decide, search

__all__ = ["build", "search", "calibrate", "decide"]
