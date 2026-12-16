import random

import pytest

from brain.calc import om_resurface as om


def test_threshold_values_and_clamp():
    assert [om.threshold(p) for p in range(6)] == [3, 7, 14, 28, 56, 112]
    assert om.threshold(None) == om.threshold(2) == 14
    assert om.threshold(-3) == 3
    assert om.threshold(25) == om.threshold(20)


def test_stale_boundary_and_weight():
    assert not om.is_stale(now=9, last_access=3, p=1)  # 6 runs < T(1)=7
    assert om.is_stale(now=10, last_access=3, p=1)
    assert om.weight(10, 3, 1) == 0.5 * 0.5  # stale_runs 0 -> floor 0.5
    assert om.weight(14, 3, 1) == 4 * 0.5
    assert om.weight(20, 0, None) == 6 * 0.25  # missing p counts as 2


def test_weighted_sample_no_replacement_and_seeded():
    w = [("a", 1.0), ("b", 1.0), ("c", 1.0), ("z", 0.0)]
    got = om.weighted_sample(w, 5, random.Random(1))
    assert sorted(got) == ["a", "b", "c"]
    assert got == om.weighted_sample(w, 5, random.Random(1))


def test_weighted_sample_prefers_heavy():
    w = [("heavy", 100.0), ("light", 1.0)]
    firsts = [om.weighted_sample(w, 1, random.Random(s))[0] for s in range(200)]
    assert firsts.count("heavy") > 180


def test_review_session_only_stale_and_inputs_unchanged():
    last = {"x": 0, "y": 9}
    pri = {"x": 0, "y": 0}
    before = dict(last)
    assert om.review_session(10, last, pri, 5, random.Random(0)) == ["x"]
    assert last == before


def test_simulate_updates_last_access():
    sched = om.simulate({"x": 0}, {"x": 0}, runs=7, r=1, seed=0)
    # stale at run 3, reviewed, stale again at run 6
    assert sched == [[], [], ["x"], [], [], ["x"], []]


def test_simulate_uniform_is_seeded():
    ids = [f"i{n}" for n in range(10)]
    a = om.simulate_uniform(ids, 3, 5, 7)
    assert a == om.simulate_uniform(ids, 3, 5, 7)
    assert all(len(set(run)) == 5 for run in a)


def test_edit_rollback_delete_chain():
    s = om.create({}, "k", "v1", "a")
    s = om.edit(s, "k", "v2", "b")
    assert om.active(s, "k") == "v2"
    assert s["v1"].deprecated and s["v1"].migrated_to == "v2"
    s = om.edit(s, "k", "v3", "c")
    s = om.rollback(s, "v1")
    assert om.active(s, "k") == "v1"
    assert s["v3"].migrated_to == "v1" and s["v1"].migrated_to is None
    assert om.resolve(s, "v2") == "v1"  # v2 -> v3 -> v1
    s = om.delete(s, "v3")
    assert "v3" not in s and s["v2"].migrated_to == "v1"
    assert om.active(s, "k") == "v1"


def test_rollback_to_active_is_noop_and_refusals():
    s = om.create({}, "k", "v1", "a")
    assert om.rollback(s, "v1") == s
    with pytest.raises(ValueError):
        om.delete(s, "v1")  # active
    with pytest.raises(ValueError):
        om.rollback(s, "nope")
    with pytest.raises(ValueError):
        om.edit(s, "k", "v1", "dup")
    with pytest.raises(ValueError):
        om.create(s, "k", "v9", "second active")


def test_functions_do_not_mutate_store():
    s = om.create({}, "k", "v1", "a")
    snap = dict(s)
    om.edit(s, "k", "v2", "b")
    assert s == snap
