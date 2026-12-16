import hashlib

import pytest

from brain.calc import om_dedup

kiwipiepy = pytest.importorskip("kiwipiepy")


@pytest.fixture(scope="module")
def kiwi():
    return kiwipiepy.Kiwi()


def test_normalize_strips_lowercases_and_collapses_whitespace():
    assert om_dedup.normalize("  API  응답\t시간\n") == "api 응답 시간"


def test_text_hash_is_md5_of_normalized_text():
    want = hashlib.md5("api 응답 시간".encode("utf-8")).hexdigest()
    assert om_dedup.text_hash(" API 응답   시간 ") == want


def test_exact_duplicate_only_for_same_normalized_text():
    assert om_dedup.is_exact_duplicate("Redis 한도", "redis  한도 ")
    assert not om_dedup.is_exact_duplicate("Redis 한도", "Redis한도")


def test_content_tokens_keep_only_the_named_tags(kiwi):
    toks = om_dedup.content_tokens("지수가 API를 3번 호출했다", kiwi)
    assert {"지수", "api", "3", "호출"} <= toks
    assert "가" not in toks and "를" not in toks and "다" not in toks


def test_decide_tokens_merge_supersede_keep():
    a = {"a", "b", "c", "d"}
    assert om_dedup.decide_tokens(a, {"a", "b", "c", "e"}) == om_dedup.KEEP  # 3/5 = 0.6
    assert om_dedup.decide_tokens(a, {"a", "b", "c", "d", "e"}) == om_dedup.SUPERSEDE  # subset
    assert om_dedup.decide_tokens(a, set(a)) == om_dedup.SUPERSEDE
    big = set("abcdefgh")
    other = set("abcdefgx")  # 7/9 = 0.778, neither a subset
    assert om_dedup.decide_tokens(big, other) == om_dedup.MERGE
    assert om_dedup.decide_tokens(set(), set()) == om_dedup.KEEP


def test_decide_threshold_is_inclusive():
    a, b = set("abc"), set("abcd")  # 0.75, subset
    assert om_dedup.decide_tokens(a, b) == om_dedup.SUPERSEDE
    assert om_dedup.decide_tokens(a, b, threshold=0.76) == om_dedup.KEEP


def test_decide_on_text(kiwi):
    assert om_dedup.decide("운영 서버", " 운영  서버", kiwi) == om_dedup.DUPLICATE
    got = om_dedup.decide("운영 서버에 새 버전을 배포했다", "새 버전을 운영 서버에 배포했다", kiwi)
    assert got == om_dedup.SUPERSEDE
    assert om_dedup.decide("지수는 고양이를 키운다", "서버를 재시작했다", kiwi) == om_dedup.KEEP


def test_baseline_decide_uses_bigram_threshold():
    assert om_dedup.baseline_decide("3월 매출 보고서", "3월 매출 보고서") == om_dedup.MERGE
    assert om_dedup.baseline_decide("고양이", "서버실") == om_dedup.KEEP
