import math

import pytest

from brain.calc import hs_entity

kiwipiepy = pytest.importorskip("kiwipiepy")


@pytest.fixture(scope="module")
def kiwi():
    return kiwipiepy.Kiwi()


def test_raw_entities_kinds(kiwi):
    ents, nng = hs_entity.raw_entities("민수 님이 batch-02 디스크 90% 경고를 Slack 에 올렸다", kiwi)
    assert "민수" in ents            # NNP
    assert "batch-02" in ents        # identifier
    assert "slack" in ents           # SL, lowercased
    assert "90%" in ents             # number + unit
    assert "디스크" in nng and "디스크" not in ents


def test_identifier_needs_three_chars(kiwi):
    ents, _ = hs_entity.raw_entities("ab 와 abc", kiwi)
    assert "abc" in ents


def test_common_nng_dropped(kiwi):
    texts = ["서버 점검", "서버 재시작", "서버 교체", "서버 증설", "드라이브 권한"]
    ents = hs_entity.episode_entities(texts, kiwi)
    assert all("서버" not in e for e in ents)   # in 4 > 3 episodes
    assert "드라이브" in ents[4]


def test_entity_index_cap():
    idx = hs_entity.entity_index([{"x"}, {"x"}, {"x"}], cap=2)
    assert idx["x"] == [0, 1]


def test_expand_counts_distinct_shared_entities():
    ents = [{"a", "b"}, {"a", "b", "c"}, {"c"}, {"b"}]
    idx = hs_entity.entity_index(ents)
    exp = hs_entity.expand([0], ents, idx)
    assert exp == {1: math.tanh(1.0), 3: math.tanh(0.5)}
    assert 2 not in exp            # shares only with a non-seed


def test_entity_rank_order():
    ents = [{"a"}, {"z"}, {"a", "b"}, {"q"}, {"a"}]
    idx = hs_entity.entity_index(ents)
    scores = [0.0, 3.0, 0.0, 0.0, 0.5]
    ids = ["e0", "e1", "e2", "e3", "e4"]
    order, exp = hs_entity.entity_rank(scores, ents, idx, ids, n_seeds=3)
    # seeds: e1, e4 (positive only); expanded via "a": e0 and e2 tie at tanh(0.5), by id
    assert order == [1, 4, 0, 2, 3]
    assert set(exp) == {0, 2}


def test_no_positive_seed_keeps_bm25_order():
    ents = [{"a"}, {"a"}]
    idx = hs_entity.entity_index(ents)
    order, exp = hs_entity.entity_rank([0.0, 0.0], ents, idx, ["e0", "e1"])
    assert order == [0, 1] and exp == {}
