import itertools
import random

from brain.calc.ex_fca import (
    average_linkage,
    concepts_add_item,
    concepts_empty,
    concepts_incremental,
    concepts_next_closure,
    jaccard,
    recovered,
    report_categories,
)

F = frozenset

# The classic small example: four items over four attributes.
CTX = {
    "a": ["장소:회사", "활동:회의"],
    "b": ["장소:회사", "활동:회의", "사람:동료"],
    "c": ["장소:집", "사람:엄마"],
    "d": ["장소:회사", "사람:동료"],
}


def brute_force(ctx, attrs=None):
    """All concepts by closing every subset of items (exponential; tiny inputs only)."""
    attrs = set(attrs) if attrs is not None else {a for v in ctx.values() for a in v}
    objs = sorted(ctx)
    out = set()
    for r in range(len(objs) + 1):
        for sub in itertools.combinations(objs, r):
            intent = set(attrs)
            for o in sub:
                intent &= set(ctx[o])
            extent = {o for o in objs if intent <= set(ctx[o])}
            out.add((F(extent), F(intent)))
    return out


def test_next_closure_matches_brute_force():
    assert concepts_next_closure(CTX) == brute_force(CTX)


def test_known_concepts_present():
    cs = concepts_next_closure(CTX)
    assert (F({"a", "b"}), F({"장소:회사", "활동:회의"})) in cs
    assert (F({"b", "d"}), F({"장소:회사", "사람:동료"})) in cs
    assert (F({"a", "b", "d"}), F({"장소:회사"})) in cs
    # Bottom: no item carries every attribute.
    assert (F(), F({"장소:회사", "활동:회의", "사람:동료", "장소:집", "사람:엄마"})) in cs


def test_random_contexts_batch_incremental_brute_agree():
    rng = random.Random(7)
    attrs = [f"k:{i}" for i in range(6)]
    for _ in range(30):
        ctx = {f"o{j}": rng.sample(attrs, rng.randint(0, 4)) for j in range(rng.randint(1, 7))}
        universe = set(attrs)
        batch = concepts_next_closure(ctx, universe)
        order = sorted(ctx)
        rng.shuffle(order)
        incr = concepts_incremental(ctx, universe, order)
        assert batch == incr == brute_force(ctx, universe)


def test_add_item_is_pure():
    s0 = concepts_empty(["x", "y"])
    s1 = concepts_add_item(s0, "o1", ["x"])
    assert s0 == {F({"x", "y"}): F()}
    assert s1 == {F({"x", "y"}): F(), F({"x"}): F({"o1"})}


def test_report_categories_filters_by_size():
    cs = {(F({"a", "b", "c"}), F({"p", "q"})), (F({"a", "b"}), F({"p", "q", "r"})),
          (F({"a", "b", "c", "d"}), F({"p"}))}
    assert report_categories(cs) == [(F({"a", "b", "c"}), F({"p", "q"}))]
    # Same extent twice: keep the larger intent.
    cs2 = {(F({"a", "b", "c"}), F({"p", "q"})), (F({"a", "b", "c"}), F({"p", "q", "r"}))}
    assert report_categories(cs2) == [(F({"a", "b", "c"}), F({"p", "q", "r"}))]


def test_average_linkage_cut():
    ctx = {"a": ["1", "2"], "b": ["1", "2"], "c": ["1", "2", "3"], "d": ["8", "9"], "e": ["8", "9"]}
    cl = average_linkage(ctx, 0.5)
    assert cl == [F({"a", "b", "c"}), F({"d", "e"})]
    # A cut below every distance but zero only merges identical sets.
    assert average_linkage(ctx, 0.1) == [F({"a", "b"}), F({"c"}), F({"d", "e"})]
    # Every item in exactly one cluster.
    assert sorted(x for c in average_linkage(ctx, 1.0) for x in c) == sorted(ctx)


def test_recovered_and_jaccard():
    assert jaccard({1, 2}, {2, 3}) == 1 / 3
    r = recovered({"t": ["a", "b", "c", "d", "e"]}, [["a", "b", "c", "d"], ["x"]])
    assert r["t"] == (0.8, True)
    r = recovered({"t": ["a", "b", "c", "d", "e"]}, [["a", "b", "c"]])
    assert r["t"][1] is False
