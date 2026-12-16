import math

from brain.calc import om_heat


def test_heat_formula():
    assert om_heat.heat(2, 3, 0) == 6.0
    assert math.isclose(om_heat.heat(0, 0, 24), math.exp(-1))
    assert math.isclose(om_heat.heat(1, 1, 48, tau=24), 2 + math.exp(-2))


def test_lfu_victim_lowest_access_then_oldest_then_id():
    seg = {
        5: {"access": 2, "last": 0},
        3: {"access": 1, "last": 9},
        4: {"access": 1, "last": 4},
        2: {"access": 1, "last": 4},
    }
    assert om_heat.lfu_victim(seg) == 2


def test_hottest_ties_by_topic_id():
    seg = {
        7: {"n_visit": 1, "l_inter": 1, "last": 10},
        3: {"n_visit": 0, "l_inter": 2, "last": 10},
    }
    assert om_heat.hottest(seg, 10) == (3, 3.0)
    assert om_heat.hottest({}, 0) == (None, None)


def test_short_term_delays_mid_term_entry():
    # Topic 1 enters mid-term only when its item leaves the 2-slot short-term FIFO.
    out = om_heat.simulate_memoryos([1, 2, 1, 1], capacity=5, stm_size=2, threshold=99)
    assert out["hits"] == [False, False, False, True]
    assert out["stm_hits"] == [False, False, True, True]
    assert out["final_mid"] == [1, 2]


def test_lfu_eviction_keeps_frequent_segment():
    # Short-term size 1, capacity 2. t1 pops 1 -> mid {1}; t2 hits 1 (access 1) and pops 9 ->
    # mid {1, 9}; t3 pops 1 again (L+1); t4 pops 2 into a full mid-term and evicts 9, the
    # segment with access count 0, although 9 was added after 1.
    req = [1, 9, 1, 2, 3]
    out = om_heat.simulate_memoryos(req, capacity=2, stm_size=1, threshold=99)
    assert out["hits"][2] is True
    assert out["evictions"] == [(4, 9)]
    assert out["final_mid"] == [1, 2]


def test_promotion_resets_and_records():
    out = om_heat.simulate_memoryos([4] * 8, capacity=3, stm_size=1, threshold=5)
    # t1 creates segment 4 (H 2), t2 H = 1 + 2 + 1 = 4, t3 H = 2 + 3 + 1 = 6 -> promote, reset;
    # t4 H = 1 + 1 + 1 = 3, t5 H = 2 + 2 + 1 = 5 -> promote again.
    assert out["promotions"][:2] == [(3, 4), (5, 4)]


def test_lru_and_fifo():
    req = [1, 2, 1, 3, 1, 2]
    assert om_heat.simulate_lru(req, capacity=2) == [False, False, True, False, True, False]
    assert om_heat.simulate_fifo(req, capacity=2) == [False, False, True, False, False, False]


def test_hit_rate():
    assert om_heat.hit_rate([True, False, True, True], 1, 4) == 2 / 3
    assert om_heat.hit_rate([True], 1, 1) == 0.0


def test_deterministic():
    req = [i % 7 for i in range(200)] + [i % 13 for i in range(200)]
    assert om_heat.simulate_memoryos(req) == om_heat.simulate_memoryos(req)
