import pytest

from brain.calc import hs_temporal as ht


@pytest.mark.parametrize("text,window", [
    ("실행 12", (12, 12)),
    ("실행12에서", (12, 12)),
    ("실행 3~7", (3, 7)),
    ("실행 7 ~ 3", (3, 7)),
    ("10번째부터 12번째 실행", (10, 12)),
    ("최근 3번", (38, 40)),
    ("처음 5번", (1, 5)),
    ("지난 실행", (40, 40)),
    ("직전 실행에서", (40, 40)),
    ("그저께", None),
    ("실행 권한 오류", None),
    ("최근 변경된 설정", None),
])
def test_parse_window(text, window):
    assert ht.parse_window(text, 41) == window


def test_proximity():
    assert ht.proximity(5, (5, 5)) == 1.0
    assert ht.proximity(None, (5, 5)) == 0.5
    # window length 1: half is 0.5, so one run outside is already 0
    assert ht.proximity(6, (5, 5)) == 0.0
    # window length 4: half is 2
    assert ht.proximity(11, (5, 8)) == 0.0
    assert ht.proximity(9, (5, 8)) == pytest.approx(0.5)
    assert ht.proximity(4, (5, 8)) == pytest.approx(0.5)


def test_temporal_weight():
    assert ht.temporal_weight(0) == 1.0
    assert ht.temporal_weight(1) == pytest.approx(2 / 3)
    assert ht.temporal_weight(2) == pytest.approx(1 / 3)


EPS = [
    {"id": "a", "run": 1, "caused_by": []},
    {"id": "b", "run": 2, "caused_by": []},
    {"id": "c", "run": 10, "caused_by": ["a"]},
    {"id": "d", "run": 20, "caused_by": []},
    {"id": "n", "run": None, "caused_by": []},
]


def test_build_links():
    links = ht.build_links(EPS)
    assert ("b", pytest.approx(2 / 3), 1.0) in links["a"]
    assert ("a", 1.0, 2.0) in links["c"]
    # causal links run towards the cause only
    assert all(nb != "c" for nb, _, _ in links["a"])
    assert links["n"] == [] and links["d"] == []


def test_arm_spreads_to_cause_and_neighbours():
    order = ht.temporal_arm(EPS, (10, 10), {})
    # c in window (1.0), a its cause: 1.0 * 1.0 * 2.0 * 0.7 = 1.4, b: 1.4 * 2/3 * 0.7
    assert order[:2] == ["a", "c"]
    assert "b" in order and "n" in order and "d" not in order


def test_arm_without_spread_is_entry_points():
    assert ht.temporal_arm(EPS, (10, 10), {}, spread=False) == ["c", "n"]


def test_arm_without_window_is_empty():
    assert ht.temporal_arm(EPS, None, {"a": 3.0}) == []


def test_entry_ties_broken_by_bm25_then_id():
    eps = [{"id": x, "run": 5, "caused_by": []} for x in ("x", "y", "z")]
    assert ht.temporal_arm(eps, (5, 5), {"z": 2.0}, spread=False) == ["z", "x", "y"]


def test_entry_points_capped_at_ten():
    eps = [{"id": f"e{i:02d}", "run": 5, "caused_by": []} for i in range(15)]
    assert len(ht.temporal_arm(eps, (5, 5), {}, spread=False)) == 10


def test_rrf_and_fused_order():
    fused = ht.rrf([["a", "b"], ["b"]])
    assert fused["a"] == pytest.approx(1 / 61)
    assert fused["b"] == pytest.approx(1 / 62 + 1 / 61)
    assert ht.fused_order(["a", "b", "c"], [["a", "b"], ["b"]]) == ["b", "a", "c"]
    # no arm: the BM25 order is kept
    assert ht.fused_order(["a", "b", "c"], [["c", "a"], []]) == ["c", "a", "b"]


def test_bm25_ranking_drops_zero():
    assert ht.bm25_ranking(["a", "b", "c"], [0.0, 2.0, 2.0]) == ["b", "c"]
