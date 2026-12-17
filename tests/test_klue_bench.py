"""The harness-only accelerators of bench/klue.py give the original techniques' results."""

import functools
import json
import random
from pathlib import Path

import pytest

from bench import klue as K
from brain.calc import bm25, nx_contrast, ppr

DIR = Path(__file__).resolve().parent.parent / "bench" / "data" / "klue"


@pytest.fixture(scope="module")
def kiwi():
    kiwipiepy = pytest.importorskip("kiwipiepy")
    return kiwipiepy.Kiwi()


@pytest.fixture(scope="module")
def paragraphs():
    eps = json.loads((DIR / "episodes.json").read_text(encoding="utf-8"))
    return [e["text"] for e in eps[:60]]


def test_fast_ppr_matches_the_original(kiwi, paragraphs):
    toks = [bm25.tokenize(t, kiwi) for t in paragraphs]
    fast = K.FastPPR()
    for q in ("말라카이트에서 나온 색깔을 사용한 에디션은?", "사고 비행기의 목적지는?", "없는 낱말 zzqx"):
        qt = bm25.tokenize(q, kiwi)
        want = ppr.episode_scores(ppr.build_graph(toks), len(toks), qt)
        got = fast({"toks": toks, "qtok": qt})
        assert len(got) == len(want)
        assert all(abs(a - b) <= 1e-12 + 1e-9 * abs(b) for a, b in zip(got, want))
        order = lambda s: sorted(range(len(s)), key=lambda i: (-round(s[i], 12), i))  # noqa: E731
        assert order(got) == order(want)


def test_contrast_prefilter_only_skips_pairs_the_rule_keeps(kiwi, paragraphs):
    toks = [nx_contrast.tokens(t, kiwi) for t in paragraphs]
    skip = K.contrast_prefilter(toks, K.kiwi_can_look_up(kiwi))
    sim = functools.lru_cache(maxsize=None)(nx_contrast.kiwi_similarity(kiwi))
    pairs = [(i, j) for j in range(len(toks)) for i in range(j) if skip(i, j)]
    assert len(pairs) > 0.9 * len(toks) * (len(toks) - 1) / 2
    for i, j in random.Random(7).sample(pairs, 25):
        assert nx_contrast.decide_tokens(toks[i], toks[j], sim)["action"] == nx_contrast.KEPT


def test_contrast_prefilter_never_skips_a_merge(kiwi):
    a = "서울 회사가 2020년에 새 모델을 출시했다."
    texts = [a, a, "서울 회사가 2021년에 새 모델을 출시했다.", "서울 회사가 새 모델을 출시하지 않았다."]
    toks = [nx_contrast.tokens(t, kiwi) for t in texts]
    skip = K.contrast_prefilter(toks, K.kiwi_can_look_up(kiwi))
    sim = nx_contrast.kiwi_similarity(kiwi)
    assert nx_contrast.decide_tokens(toks[0], toks[1], sim)["action"] == nx_contrast.MERGED
    assert not skip(0, 1)
    assert skip(0, 3)  # negation on one side only


def test_swaps_and_full_set_chains():
    sw = K.swaps()
    assert len(sw) == 18 and K.BASE not in sw
    assert all(sum(a != b for a, b in zip(c, K.BASE)) in (1, 2) for c in sw)
    chosen = K.full_set_chains(K.B2.options(K.C2.kept_options()))
    assert chosen[:2] == [K.BASE, K.PLAIN]
    assert set(K.COMBO2_TOP10) <= set(chosen) and set(K.LOCOMO_TOP10) <= set(chosen)
