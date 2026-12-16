import os
import sys

import pytest

pytest.importorskip("datasketch")

from brain.calc import minhash as mh  # noqa: E402

PERMS = mh.permutations(128, 1)


def sig(text):
    return mh.signature(mh.char_bigrams(text), PERMS)


def test_identical_texts_estimate_one():
    assert mh.estimate(sig("배포가 실패했다"), sig("배포가  실패했다")) == 1.0


def test_signature_is_deterministic():
    assert list(sig("로그 파일 압축").hashvalues) == list(sig("로그 파일 압축").hashvalues)


def test_estimate_is_close_to_exact():
    a, b = "스테이징 서버 배포가 실패했다: 디스크 부족", "프로덕션 서버 배포가 실패했다: 디스크 부족"
    exact = mh.jaccard(mh.char_bigrams(a), mh.char_bigrams(b))
    assert abs(mh.estimate(sig(a), sig(b)) - exact) < 0.15


def test_decide():
    assert mh.decide(1.0) == "identical"
    assert mh.decide(0.5) == "separate"
    assert mh.decide(0.49) == "distinct"


def test_lsh_finds_near_duplicate_and_checks_exactly():
    texts = ["영어 자막 파일의 싱크가 2초 늦다", "일본어 자막 파일의 싱크가 2초 늦다", "점심 메뉴는 김밥"]
    sets = [mh.char_bigrams(t) for t in texts]
    sigs = [mh.signature(s, PERMS) for s in sets]
    lsh = mh.build_lsh(sigs)
    assert mh.lsh_near_duplicates(lsh, sigs[0], sets, sets[0], exclude=0) == [1]
    assert mh.exact_near_duplicates(sets, sets[0], exclude=0) == [1]


def test_generator_is_deterministic():
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bench", "data"))
    from gen_large import generate, probes
    texts = ["a b c 1", "가 나 다 2"]
    assert generate(texts, 50) == generate(texts, 50)
    assert len(set(probes(1000))) == 100
