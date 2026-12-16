import pytest

from brain.calc.ddm import (
    accumulate,
    char_bigrams,
    decide_text,
    similarity,
    simulate_trial,
    single_run_argmax,
)


def test_char_bigrams_ignores_whitespace():
    assert char_bigrams("배포 해") == {"배포", "포해"}
    assert char_bigrams("a") == {"a"}
    assert char_bigrams("  ") == frozenset()


def test_similarity_is_jaccard():
    assert similarity("캐시를", "캐시를") == 1.0
    assert similarity("캐시", "서버") == 0.0
    # {캐시, 시를} vs {캐시, 시가}: 1 shared of 3
    assert similarity("캐시를", "캐시가") == pytest.approx(1 / 3)


def test_accumulate_stops_at_threshold():
    d = accumulate([(0.2, 0.0), (0.2, 0.0), (0.2, 0.0)], theta=0.3)
    assert d.choice == "A" and d.reached and d.steps == 2
    assert d.difference == pytest.approx(0.4)


def test_accumulate_forced_by_sign_and_tie_is_none():
    d = accumulate([(0.0, 0.1)], theta=1.0)
    assert d.choice == "B" and not d.reached and d.steps == 1
    assert accumulate([(0.1, 0.1)], theta=1.0).choice is None
    with pytest.raises(ValueError):
        accumulate([], theta=0)


def test_simulate_trial_is_deterministic_per_seed():
    a = simulate_trial(0.1, 1.0, 4, seed=7)
    b = simulate_trial(0.1, 1.0, 4, seed=7)
    assert a == b
    assert a.reached and abs(a.difference) >= 4


def test_strong_drift_chooses_a():
    d = simulate_trial(5.0, 0.01, 1, seed=0)
    assert d.choice == "A" and d.steps == 1


def test_decide_text_and_baseline():
    runs = ["캐시 값이 오래됨", "캐시 만료 안 됨"]
    assert decide_text(runs, "캐시를 비운다", "서버를 늘린다", 0.3).choice == "A"
    assert single_run_argmax("서버 다운", "캐시를 비운다", "서버를 늘린다") == "B"
    assert single_run_argmax("무관한 말", "캐시", "서버") is None
