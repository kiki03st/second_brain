"""Behaviour of the W-TinyLFU and ARC caches on small cases (nx-tinylfu)."""

import random

from brain.calc import nx_tinylfu as nx
from brain.calc import om_heat


def test_sizes_for_capacity_20():
    assert nx.wtinylfu_sizes(20) == (1, 15, 4)
    assert nx.wtinylfu_sizes(1000) == (10, 792, 198)


def test_sketch_counts_saturates_and_halves():
    s = nx.sketch_new()
    assert nx.sketch_estimate(s, 7) == 0
    for _ in range(3):
        nx.sketch_add(s, 7)
    assert nx.sketch_estimate(s, 7) >= 3
    for _ in range(40):
        nx.sketch_add(s, 7)
    assert nx.sketch_estimate(s, 7) == nx.COUNTER_MAX
    nx.sketch_halve(s)
    assert nx.sketch_estimate(s, 7) == nx.COUNTER_MAX // 2


def test_sketch_is_deterministic_and_seeded():
    a, b = nx.sketch_new(seed=3), nx.sketch_new(seed=3)
    for k in ["가", "나", 5, 9]:
        nx.sketch_add(a, k)
        nx.sketch_add(b, k)
    assert a["table"] == b["table"]
    assert nx.sketch_new(seed=3)["hashes"] != nx.sketch_new(seed=4)["hashes"]


def test_wtinylfu_hits_on_repeats_and_never_exceeds_capacity():
    rng = random.Random(1)
    req = [rng.randrange(50) for _ in range(2000)]
    out = nx.simulate_wtinylfu(req, capacity=10)
    assert len(out["hits"]) == len(req)
    assert len(out["final"]) <= 10
    assert nx.simulate_wtinylfu([1, 1, 2, 2], capacity=4)["hits"] == [False, True, False, True]


def test_wtinylfu_rejects_one_off_keys_against_a_frequent_set():
    hot = list(range(5))
    req = hot * 20 + list(range(100, 140)) + hot
    out = nx.simulate_wtinylfu(req, capacity=6)
    # After the scan of one-off keys the hot set is still cached.
    assert all(out["hits"][-5:])
    assert out["rejected"] > 0
    lru = om_heat.simulate_lru(req, capacity=6)
    assert not any(lru[-5:])


def test_wtinylfu_admits_a_newly_frequent_key():
    req = list(range(5)) * 10 + [99] * 30
    out = nx.simulate_wtinylfu(req, capacity=6)
    assert 99 in out["final"]


def test_arc_basic_hits_and_invariants():
    assert nx.simulate_arc([1, 1, 2, 1], capacity=2)["hits"] == [False, True, False, True]
    rng = random.Random(2)
    req = [rng.randrange(40) for _ in range(3000)]
    out = nx.simulate_arc(req, capacity=8)
    assert len(out["final"]) <= 8
    assert all(0.0 <= p <= 8 for p in out["p"])


def test_arc_resists_a_scan_after_a_reused_set():
    hot = list(range(4))
    req = hot * 10 + list(range(100, 130)) + hot
    arc = nx.simulate_arc(req, capacity=6)["hits"]
    lru = om_heat.simulate_lru(req, capacity=6)
    assert all(arc[-4:])
    assert not any(lru[-4:])


def test_arc_raises_p_on_b1_ghost_hits():
    # 0 goes to T2; 1..4 fill T1 and push 1 into B1; asking for 1 again is a B1 ghost hit.
    req = [0, 0, 1, 2, 3, 4, 1]
    out = nx.simulate_arc(req, capacity=4)
    assert out["p"][:-1] == [0.0] * 6
    assert out["p"][-1] == 1.0
    assert out["hits"][-1] is False and 1 in out["final"]


def test_arc_matches_lru_on_single_use_stream():
    req = list(range(50))
    assert nx.simulate_arc(req, capacity=5)["hits"] == [False] * 50
