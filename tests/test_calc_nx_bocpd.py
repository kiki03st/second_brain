import math
import random

from brain.calc import nx_bocpd as m


def test_posterior_sums_to_one_and_length_is_capped():
    flags = "0110" * 200
    post = m.bocpd_run_length(flags, max_run=50)
    assert len(post) == 51
    assert math.isclose(sum(post), 1.0)


def test_first_step_matches_hand_computation():
    # P(r_0 = 0) = 1; predictive of x_1 = 1 under Beta(1,1) is 1/2 for both branches, so the
    # posterior is (H, 1 - H) over r_1 in {0, 1}.
    post = m.bocpd_run_length("1", hazard=0.1)
    assert math.isclose(post[0], 0.1)
    assert math.isclose(post[1], 0.9)


def test_second_step_matches_hand_computation():
    h = 0.1
    # After "1": P(r=0)=h, P(r=1)=1-h, ones = [0, 1]. Second flag 1:
    # pred r=0 -> 1/2, pred r=1 -> (1+1)/(2+1) = 2/3.
    j0, j1 = h * 0.5, (1 - h) * 2 / 3
    want = [h * (j0 + j1), (1 - h) * j0, (1 - h) * j1]
    z = sum(want)
    post = m.bocpd_run_length("11", hazard=h)
    for a, b in zip(post, want):
        assert math.isclose(a, b / z)


def test_zero_hazard_keeps_the_full_run():
    post = m.bocpd_run_length("0101101", hazard=0.0)
    assert post.index(max(post)) == 7
    assert math.isclose(post[7], 1.0)


def test_bocpd_alarms_after_a_clear_jump_and_not_before():
    rng = random.Random(1)
    flags = "".join("1" if rng.random() < (0.05 if t < 300 else 0.9) else "0"
                    for t in range(400))
    alarms = m.bocpd_alarms(flags)
    assert alarms and all(a >= 300 for a in alarms)
    assert alarms[0] - 300 <= 15


def test_no_alarm_in_warm_up():
    # The run length is below 10 by construction for the first steps; those are not alarms.
    mass = m.bocpd_short_mass("0" * 60)
    assert all(math.isclose(v, 1.0) for v in mass[:9])
    assert m.bocpd_alarms("0" * 60) == []


def test_threshold_alarms_refractory():
    vals = [1.0] * 50
    assert m.threshold_alarms(vals, 0.5, refractory=20) == [0, 21, 42]
    assert m.threshold_alarms(vals, 0.5, refractory=20, start=5) == [5, 26, 47]
    assert m.threshold_alarms([0.5], 0.5) == []
    assert m.threshold_alarms([0.5], 0.5, strict=False) == [0]


def test_two_window_diffs_and_alarm():
    flags = "0" * 100 + "1" * 30
    d = m.two_window_diffs(flags)
    assert d[128] is None and math.isclose(d[129], 1.0)
    # Exactly 0.2: 6 of the last 30 are 1, none of the previous 100.
    flags = "0" * 124 + "1" * 6
    assert math.isclose(m.two_window_diffs(flags)[129], 0.2)
    assert m.two_window_alarms(flags) == [129]
    assert m.two_window_alarms("0" * 129 + "1") == []


def test_score_matches_windows():
    sc = m.score([5, 110, 120, 151, 400], [100, 300], window=50)
    assert sc["detected"] == {100: 10}
    assert sc["extra"] == [120]
    assert sc["false"] == [5, 151, 400]
