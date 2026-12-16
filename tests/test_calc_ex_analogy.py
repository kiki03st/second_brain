from brain.calc import ex_analogy as ex

SOLAR = {
    "f1": ["끌어당기다", "태양", "행성"],
    "f2": ["더무겁다", "태양", "행성"],
    "f3": ["공전하다", "행성", "태양"],
    "f4": ["그리고", "f1", "f2"],
    "f5": ["원인", "f4", "f3"],
    "f6": ["뜨겁다", "태양"],
}
ATOM = {
    "a": ["공전하다", "전자", "핵"],
    "b": ["끌어당기다", "핵", "전자"],
    "c": ["더무겁다", "핵", "전자"],
    "d": ["그리고", "b", "c"],
    "e": ["원인", "d", "a"],
    "g": ["뜨겁다", "전자"],
}


def test_entities_and_attributes():
    assert ex.entities(SOLAR) == ["태양", "행성"]
    assert ex.attributes(SOLAR) == {"태양": {"뜨겁다"}}


def test_structure_beats_a_shared_attribute():
    m = ex.sme(SOLAR, ATOM)
    # The attribute 뜨겁다 alone would map 태양 to 전자; the causal structure wins.
    assert m["entities"] == {"태양": "핵", "행성": "전자"}
    assert m["facts"]["f5"] == "e"


def test_higher_order_match_needs_matching_arguments():
    base = {"f1": ["원인", "f2", "f3"], "f2": ["a", "x"], "f3": ["b", "x"]}
    target = {"g1": ["원인", "g2", "g3"], "g2": ["a", "y"], "g3": ["c", "y"]}
    children = ex.match_hypotheses(base, target)
    assert ("f", "f1", "g1") not in children
    assert ("f", "f2", "g2") in children


def test_inconsistent_mh_is_not_used():
    # One fact would map x to both y and z: not structurally consistent.
    base = {"f1": ["r", "x", "x"]}
    target = {"g1": ["r", "y", "z"]}
    assert ex.sme(base, target)["entities"] == {}


def test_trickle_down_scores():
    base = {"f1": ["원인", "f2", "f2"], "f2": ["a", "x"]}
    target = {"g1": ["원인", "g2", "g2"], "g2": ["a", "y"]}
    children = ex.match_hypotheses(base, target)
    s = ex.scores(base, target, children)
    assert s[("f", "f1", "g1")] == ex.SELF_SCORE
    # The child gets its own score plus trickle from both argument slots, clipped.
    assert s[("f", "f2", "g2")] == ex.CLAMP
    assert s[("e", "x", "y")] == ex.TRICKLE * ex.CLAMP


def test_different_relation_names_do_not_match():
    base = {"f1": ["일으키다", "a", "b"]}
    target = {"g1": ["원인이다", "c", "d"]}
    assert ex.sme(base, target) == {"score": 0, "entities": {}, "facts": {}, "kernels": 0}


def test_symmetric_structure_reports_tied_mappings():
    base = {"f1": ["짝", "p", "q"], "f2": ["짝", "q", "p"]}
    target = {"g1": ["짝", "r", "s"], "g2": ["짝", "s", "r"]}
    maps = {tuple(sorted(m["entities"].items())) for m in ex.sme_tied(base, target)}
    assert maps == {(("p", "r"), ("q", "s")), (("p", "s"), ("q", "r"))}


def test_attribute_only_variant():
    base = {"f1": ["작다", "x"], "f2": ["원인", "f1", "f1"]}
    target = {"g1": ["작다", "y"], "g2": ["작다", "z"]}
    assert ex.sme(base, target, match_attributes=False)["entities"] == {}
    assert ex.sme(base, target)["entities"] in ({"x": "y"}, {"x": "z"})


def test_surface_baseline():
    base = {"f1": ["r", "여왕벌", "일벌"], "f2": ["작다", "일벌"]}
    target = {"g1": ["s", "여왕", "백성"], "g2": ["작다", "개미"]}
    m = ex.surface_correspondence(base, target)
    assert m == {"여왕벌": "여왕", "일벌": "개미"}
    assert ex.surface_retrieval_score(target, base) == 1  # the attribute 작다


def test_measures():
    gold = {"a": "x", "b": "y", "c": "z"}
    assert ex.correspondence_hits({"a": "x", "b": "z"}, gold) == 1
    # b and c are free on both sides, two each: each gold pair hit with p = 1/2.
    assert ex.expected_hits_random_fill({"a": "x"}, gold, "abc", "xyz") == 2.0
    assert ex.top1_credit({"p": 1.0, "q": 1.0, "r": 0.5}, "p") == 0.5
    assert ex.top1_credit({"p": 1.0, "q": 2.0}, "p") == 0.0


def test_deterministic():
    assert ex.sme(SOLAR, ATOM) == ex.sme(SOLAR, ATOM)
