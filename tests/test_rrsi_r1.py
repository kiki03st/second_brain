"""bench/rrsi_r1.py: R1's line seeded from the replay, R1 judging and the proposer context."""

import json

import pytest

from bench import rrsi_r1 as X
from brain.calc import rrsi_rules as RR
from brain.calc import rrsi_select as RS

INC = "21317b7fdd4847d012136c2867d6ab806c24eb73"


@pytest.fixture
def seeded(tmp_path):
    fr, recs = X.seed(X.read(X.RULE / "R1.json"), X.read(X.REC / "frontier.json"))
    X.write(tmp_path / "frontier.json", fr)
    h = RS.History(tmp_path / "history.jsonl")
    for r in recs:
        h.append(r)
    return fr, h


def test_seed_starts_at_21317b7_after_round_4(seeded):
    fr, h = seeded
    assert fr["incumbent"]["commit"] == INC and fr["incumbent"]["t"] == 5
    assert len(fr["trajectory"]) == 6
    assert [x["label"] for x in fr["trajectory"]] == ["H_0", "r0A", "r1A", "r2A", "r3B", "r4B"]
    assert fr["S_star"] == pytest.approx(0.5946960486322188)
    assert fr["incumbent"]["v_kq"] == pytest.approx(0.8992197659297789)
    assert {r["t"] for r in h.records()} == {0, 1, 2, 3, 4}
    acc = {(r["t"], r["variant"]) for r in h.records() if r["accepted"]}
    assert acc == {(0, "r0A"), (1, "r1A"), (2, "r2A"), (3, "r3B"), (4, "r4B")}
    # r1B had no validation measurement but its evolve dS is kept for the yield
    r1b = [r for r in h.records() if r["variant"] == "r1B"]
    assert r1b and all(r["delta_S"] is not None and r["v_kq"] is None for r in r1b)


def _cand(label, S, C, kq, rt, comps=("rescoring",)):
    return {"label": label, "commit": None, "S": S, "C": C, "v_kq": kq, "v_rt": rt,
            "edits": [{"component": c, "hypothesis": "h"} for c in comps]}


def test_judge_applies_the_validation_floor(seeded):
    fr, h = seeded
    inc = fr["incumbent"]
    better_but_hurts_kq = _cand("A", inc["S"] + 0.02, inc["C"], inc["v_kq"] - 0.01, inc["v_rt"])
    smaller_gain_safe = _cand("B", inc["S"] + 0.01, inc["C"], inc["v_kq"] - 0.004, inc["v_rt"])
    new, ds, win = X.judge_round(fr, h, 5, [better_but_hurts_kq, smaller_gain_safe])
    assert win == 1 and not ds[0].admissible and ds[0].reason.startswith("validation floor")
    assert new["incumbent"]["label"] == "B" and new["incumbent"]["t"] == 6
    assert new["S_star"] == pytest.approx(inc["S"] + 0.01)
    assert len(new["trajectory"]) == 7
    outs = {r["variant"]: r["outcome"] for r in h.records() if r["t"] == 5}
    assert outs == {"A": "REJECTED", "B": "ACCEPTED"}
    # the same decisions as the rule itself
    w2, ds2 = RR.select("R1", [better_but_hurts_kq, smaller_gain_safe], inc, fr["S_star"],
                        fr["delta"], RS.History(h.path).incumbent_component_counts())
    assert w2 == 1
    with pytest.raises(SystemExit):
        X.judge_round(fr, h, 5, [smaller_gain_safe])


def test_judge_without_winner_keeps_the_incumbent(seeded):
    fr, h = seeded
    inc = fr["incumbent"]
    gate = {"label": "A", "edits": [{"component": "lexical"}], "gate_failure": "critic_reject",
            "S": None}
    worse = _cand("B", inc["S"] - 0.01, inc["C"], inc["v_kq"], inc["v_rt"])
    new, ds, win = X.judge_round(fr, h, 5, [gate, worse])
    assert win is None and new["incumbent"]["commit"] == INC
    assert new["trajectory"][-1]["t"] == 6 and new["trajectory"][-1]["commit"] == INC
    outs = {r["variant"]: r["outcome"] for r in h.records() if r["t"] == 5}
    assert outs == {"A": "critic_reject", "B": "REJECTED"}


def test_context_adds_rule_and_validation_numbers(seeded, tmp_path):
    fr, h = seeded
    (tmp_path / "heldout.jsonl").write_text('{"t": 5, "S": 0.123456}\n')
    ctx = X.context(fr, h, 5)
    assert ctx["b_t"] == 2 and ctx["rule"]["name"] == "R1" and "0.005" in ctx["rule"]["text"]
    assert ctx["incumbent"]["v_rt"] == pytest.approx(0.8506493506493507)
    r2b = next(c for c in ctx["candidates"] if c["candidate"] == "r2B")
    assert r2b["verdict"] == "REJECTED" and r2b["v_kq"] == pytest.approx(0.517988729952319)
    assert all("v_kq" in r and "v_rt" in r for r in ctx["history"])
    text = json.dumps(ctx)
    assert "0.123456" not in text and "heldout" not in text


def test_measurement_marks_gate_failures():
    m = X.measurement({"label": "A", "edits": [], "gate_failure": "critic_reject",
                       "detail": "x"})
    assert m["S"] is None and m["gate_failure"] == "critic_reject"


def test_fresh_cost_needs_the_same_S(seeded):
    fr, _ = seeded
    ev = {"S": fr["incumbent"]["S"], "C": 0.5, "commit": INC, "harness_digest": "d"}
    new = X.with_fresh_cost(fr, ev, "p.json")
    assert new["incumbent"]["C"] == 0.5 and new["incumbent"]["C_replay"] == fr["incumbent"]["C"]
    assert new["trajectory"][-1]["C"] == 0.5 and fr["incumbent"]["C"] != 0.5
    with pytest.raises(SystemExit):
        X.with_fresh_cost(fr, {**ev, "S": 0.1}, "p.json")
