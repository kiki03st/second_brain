"""Selection-rule variants R0-R3 (brain/calc/rrsi_rules.py, docs/bench/rrsi_rule_criteria.md)."""

import json
from pathlib import Path

import pytest

from brain.calc import rrsi_rules as RR
from brain.calc import rrsi_select as RS

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs" / "rrsi"
DELTA = 0.0424


def m(label, S, C=1.0, v_kq=0.8, v_rt=0.8, comps=("lexical",)):
    return {"label": label, "S": S, "C": C, "v_kq": v_kq, "v_rt": v_rt,
            "edits": [{"component": c} for c in comps]}


# ---------------------------------------------------------------- R0 = the recorded rule

def recorded_rounds():
    """(round, incumbent eval, [candidate evals], S*, delta, counts, recorded outcomes)."""
    fr = json.loads((RUNS / "frontier.json").read_text(encoding="utf-8"))
    hist = [json.loads(x) for x in (RUNS / "history.jsonl").read_text(encoding="utf-8").splitlines()
            if x.strip()]
    inc = json.loads((RUNS / "h0_evolve.json").read_text(encoding="utf-8"))
    S_star, counts, out = inc["S"], {}, []
    for t in range(8):
        cands = []
        for v in "AB":
            c = json.loads((RUNS / f"r{t}" / v / "eval.json").read_text(encoding="utf-8"))
            c["label"] = v
            cands.append(c)
        rec = {r["variant"]: r["outcome"] for r in hist if r["t"] == t}
        out.append((t, inc, cands, S_star, fr["delta"], dict(counts), rec))
        win = next(c for c in cands if rec[c["label"]] == "ACCEPTED")
        for r in hist:
            if r["t"] == t and r["accepted"]:
                counts[r["component"]] = counts.get(r["component"], 0) + 1
        inc, S_star = win, max(S_star, win["S"])
    return fr, out


def test_r0_reproduces_the_recorded_decisions():
    fr, rounds = recorded_rounds()
    assert abs(fr["delta"] - DELTA) < 1e-4
    state = RR.start("R0", json.loads((RUNS / "h0_evolve.json").read_text(encoding="utf-8")),
                     fr["delta"])
    for t, inc, cands, S_star, delta, counts, rec in rounds:
        win, ds = RR.select("R0", cands, inc, S_star, delta, counts)
        w0, d0 = RS.select_round(cands, inc, S_star, delta, counts)
        assert win == w0
        for d, e in zip(ds, d0):
            assert (d.admissible, d.reason, d.S, d.delta_S) == (e.admissible, e.reason, e.S,
                                                                e.delta_S)
            outcome = ("ACCEPTED" if cands[ds.index(d)]["label"] == cands[win]["label"]
                       else ("LOST" if d.admissible else "REJECTED"))
            assert outcome == rec[d.variant]
        state, sw, _ = RR.step(state, cands)
        assert sw == win and state["counts"] == {
            **counts, **{c: counts.get(c, 0) + RS.components_of(cands[win]).count(c)
                         for c in set(RS.components_of(cands[win]))}}
        assert state["incumbent"]["S"] == fr["trajectory"][t + 1]["S"]
    assert state["S_star"] == fr["S_star"]


# ---------------------------------------------------------------- R1-R3

def test_pooled_and_rule_S():
    x = m("x", 0.6, v_kq=0.9, v_rt=0.3)
    assert RR.pooled(x) == pytest.approx(0.6)
    assert RR.rule_S("R0", x) == RR.rule_S("R1", x) == 0.6
    assert RR.rule_S("R2", m("y", 0.3, v_kq=0.9, v_rt=0.9)) == pytest.approx(0.7)
    with pytest.raises(ValueError):
        RR.rule_S("R9", x)


def test_r1_adds_a_validation_floor_to_r0():
    inc = m("inc", 0.50, v_kq=0.80, v_rt=0.80)
    ok = m("ok", 0.52, v_kq=0.796, v_rt=0.80)       # -0.004: inside the floor
    low = m("low", 0.53, v_kq=0.80, v_rt=0.794)     # -0.006 on V_rt
    for c in (ok, low):
        assert RR.judge("R0", c, inc, 0.5, DELTA, {}).admissible
    assert RR.judge("R1", ok, inc, 0.5, DELTA, {}).admissible
    d = RR.judge("R1", low, inc, 0.5, DELTA, {})
    assert not d.admissible and d.reason.startswith("validation floor") and "v_rt" in d.reason
    # R1 picks by evolve S among its admissible: the lower-S candidate that holds the floor
    win, _ = RR.select("R1", [low, ok], inc, 0.5, DELTA, {})
    assert win == 1
    assert RR.select("R0", [low, ok], inc, 0.5, DELTA, {})[0] == 0
    # and keeps R0's own reasons first: a cost-rule failure is reported as such
    bad = m("bad", 0.49, C=2.0, v_kq=0.7)
    assert RR.judge("R1", bad, inc, 0.5, DELTA, {}).reason.startswith("cost rule failed")


def test_r2_judges_the_pooled_score():
    inc = m("inc", 0.50, v_kq=0.80, v_rt=0.80)
    # evolve up 0.03, validation down 0.06 each: pooled -0.03
    c = m("c", 0.53, v_kq=0.74, v_rt=0.74)
    assert RR.judge("R0", c, inc, 0.5, DELTA, {}).admissible
    d = RR.judge("R2", c, inc, RR.pooled(inc), DELTA, {})
    assert not d.admissible and d.delta_S == pytest.approx(-0.03)
    # evolve down 0.01, validation up 0.03 each: pooled +0.0167
    e = m("e", 0.49, v_kq=0.83, v_rt=0.83)
    assert not RR.judge("R0", e, inc, 0.5, DELTA, {}).admissible
    d = RR.judge("R2", e, inc, RR.pooled(inc), DELTA, {})
    assert d.admissible and d.S == pytest.approx(RR.pooled(e))
    # the floor is on pooled S* (S* 0.80, pooled 0.7167 < 0.80 - 0.0424)
    assert RR.judge("R2", e, inc, 0.80, DELTA, {}).reason.startswith("below noise-adjusted floor")


def test_r3_cost_rule_reads_the_worst_gain():
    inc = m("inc", 0.50, v_kq=0.80, v_rt=0.80)
    # pooled +0.01 but V_rt -0.02: shaped 200 * -0.02 < 0
    c = m("c", 0.53, v_kq=0.82, v_rt=0.78)
    assert RR.judge("R2", c, inc, RR.pooled(inc), DELTA, {}).admissible
    d = RR.judge("R3", c, inc, RR.pooled(inc), DELTA, {})
    assert not d.admissible and d.delta_S == pytest.approx(-0.02)
    assert d.gains == pytest.approx({"S": 0.03, "v_kq": 0.02, "v_rt": -0.02})
    # every set up: admissible, compared on pooled S
    up = m("up", 0.51, v_kq=0.81, v_rt=0.805)
    d = RR.judge("R3", up, inc, RR.pooled(inc), DELTA, {})
    assert d.admissible and d.delta_S == pytest.approx(0.005) and d.S == pytest.approx(
        RR.pooled(up))
    # the gain branch needs the worst gain above delta
    big = m("big", 0.60, C=2.0, v_kq=0.90, v_rt=0.85)
    assert RR.rule_dS("R3", big, inc) == pytest.approx(0.05)
    assert "budget" in RR.judge("R3", big, inc, RR.pooled(inc), DELTA, {}).reason


def test_unevaluated_and_unmeasured_candidates():
    inc = m("inc", 0.5)
    drop = {"label": "x", "edits": [], "gate_failure": "diff_does_not_apply"}
    for r in RR.RULES:
        d = RR.judge(r, drop, inc, 0.5, DELTA, {})
        assert not d.admissible and d.reason == "diff_does_not_apply"
    nov = {"label": "y", "S": 0.6, "C": 1.0, "edits": []}
    assert RR.judge("R0", nov, inc, 0.5, DELTA, {}).admissible
    assert RR.judge("R2", nov, inc, 0.5, DELTA, {}).reason.startswith("no validation")


def test_step_tracks_s_star_counts_and_keeps_the_state():
    h0 = m("H_0", 0.5, v_kq=0.9, v_rt=0.6)
    st = RR.start("R2", h0, DELTA)
    assert st["S_star"] == pytest.approx(RR.pooled(h0))
    a = m("A", 0.52, v_kq=0.9, v_rt=0.6, comps=("new_arm", "lexical"))
    new, win, _ = RR.step(st, [a])
    assert win == 0 and new["incumbent"]["label"] == "A" and st["incumbent"]["label"] == "H_0"
    assert new["counts"] == {"new_arm": 1, "lexical": 1} and st["counts"] == {}
    assert new["S_star"] == pytest.approx(RR.pooled(a))
    # nothing admissible: the incumbent stays, S* unchanged
    worse = m("B", 0.40, v_kq=0.9, v_rt=0.6)
    again, win, _ = RR.step(new, [worse])
    assert win is None and again["incumbent"]["label"] == "A"
    assert again["trajectory"][-1] == {"winner": None, "incumbent": "A",
                                       "S_star": new["S_star"]}


# ---------------------------------------------------------------- replay pool and sign test

def test_replay_pool_is_the_criteria_pool():
    import shutil
    if shutil.which("git") is None:
        pytest.skip("git")
    from bench import rrsi_rule_replay as RP
    try:
        P = RP.pool()
    except RuntimeError:
        pytest.skip("pool commits not in this clone")
    assert sorted(P) == list(range(8))
    assert [c["label"] for c in P[3]] == ["r3A", "r3B", "r3V0"]
    assert [c["label"] for c in P[6]] == ["r6A", "r6B", "r6Bc", "r6Bq"]
    assert all(len(P[t]) == 2 for t in (0, 1, 2, 4, 5, 7))
    # every candidate of a round was made on that round's recorded incumbent
    assert len({c["base"] for c in P[6]}) == 1
    assert [e["component"] for e in P[3][2]["edits"]] == ["tokenizer", "rescoring"]
    assert len(P[6][2]["edits"]) == len(P[6][3]["edits"]) == 1


def test_sign_test_exact_two_sided():
    from bench.rrsi_rule_test import sign
    assert sign([1, 1, 0], [1, 1, 0]) == (0, 0, 1.0)
    b, c, p = sign([1] * 6 + [0] * 4, [0] * 6 + [0] * 4)
    assert (b, c) == (6, 0) and p == pytest.approx(2 / 64)
    assert sign([1, 0], [0, 1])[2] == 1.0


def test_log10_p_matches_p_and_survives_underflow():
    import math
    from bench.rrsi_rule_test import log10_p, sign
    _, _, p = sign([1] * 51 + [0] * 32, [0] * 51 + [1] * 32)
    assert log10_p(51, 32) == pytest.approx(math.log10(p))
    assert log10_p(4477, 104) < -1000 and log10_p(0, 0) == 0.0
