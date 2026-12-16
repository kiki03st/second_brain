import math

import pytest

from brain.calc import actr


def test_base_level_single_use():
    assert actr.base_level([1], 2) == pytest.approx(0.0)
    assert actr.base_level([1], 5) == pytest.approx(math.log(4 ** -0.5))


def test_base_level_sums_uses():
    assert actr.base_level([1, 3], 5) == pytest.approx(math.log(4 ** -0.5 + 2 ** -0.5))


def test_base_level_no_use_is_minus_infinity():
    assert actr.base_level([], 3) == -math.inf


def test_base_level_rejects_future_use():
    with pytest.raises(ValueError):
        actr.base_level([3], 3)


def test_spread_splits_w_over_distinct_goal_words():
    assert actr.spread(["배포", "로그"], ["배포", "분석"]) == pytest.approx(0.5)
    assert actr.spread(["배포", "로그"], ["배포", "배포", "로그"]) == pytest.approx(1.0)
    assert actr.spread(["배포"], []) == 0.0


def test_parts_sum_to_total():
    act = actr.activation([1, 2, 4], 6, ["에러", "로그"], ["에러", "분석", "보고"])
    assert act.base + act.spread == pytest.approx(act.total)


def test_threshold_is_inclusive():
    assert actr.state(actr.Activation(0.0, 0.0, 0.0)) == actr.ACTIVE
    assert actr.state(actr.Activation(-0.1, 0.0, -0.1)) == actr.LATENT


def test_probe_keeps_latent_items_and_a_cue_lifts_them():
    items = {"A": ["배포", "스크립트"], "B": ["테스트", "결과"]}
    runs = [["A"], ["B"]]
    states = actr.probe(items, runs, ["보고서"])
    assert set(states) == {"A", "B"}
    assert states["A"][1] == actr.LATENT
    assert states["B"][1] == actr.ACTIVE
    assert actr.probe(items, runs, ["스크립트"])["A"][1] == actr.ACTIVE


def test_baseline_is_word_overlap():
    assert actr.baseline_probe({"A": ["배포"], "B": ["로그"]}, ["배포"]) == {
        "A": actr.ACTIVE, "B": actr.LATENT}
