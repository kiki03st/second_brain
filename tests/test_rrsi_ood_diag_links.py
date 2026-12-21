"""bench.rrsi_ood_diag.lazy_build_links equals hs_temporal.build_links (measurement-only patch)."""

import copy
import random

from bench.rrsi_ood_diag import lazy_build_links
from brain.calc import hs_temporal as T


def test_lazy_links_equal_build_links():
    for seed in range(100):
        r = random.Random(seed)
        n = r.randint(0, 30)
        eps = [{"id": f"e{r.randint(0, 50)}_{i}", "run": None if r.random() < 0.2 else r.randint(1, 6)}
               for i in range(n)]
        for e in eps:
            if r.random() < 0.3:
                e["caused_by"] = [r.choice(eps)["id"] for _ in range(r.randint(1, 3))] + ["missing"]
        a, b = T.build_links(copy.deepcopy(eps)), lazy_build_links(copy.deepcopy(eps))
        assert a == b and list(a) == list(b)


def test_lazy_links_one_run_store_and_memo():
    eps = [{"id": str(i), "run": 1} for i in range(120)]
    want = T.build_links(eps)
    assert lazy_build_links(eps) == want
    assert lazy_build_links(eps) is lazy_build_links(eps)  # memoised
