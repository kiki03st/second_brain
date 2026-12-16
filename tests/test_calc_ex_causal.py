import numpy as np
import pytest

pytest.importorskip("pgmpy")

from brain.calc import ex_causal as m  # noqa: E402


def _sample(cpts, order, n, seed):
    rng = np.random.default_rng(seed)
    cols = {}
    for v in order:
        ps = cpts[v]["parents"]
        p1 = np.array([cpts[v]["p1"]["".join(str(cols[q][i]) for q in ps)] for i in range(n)])
        cols[v] = (rng.random(n) < p1).astype(int)
    return cols


CONF = {  # Z -> X, Z -> Y, X -> Y
    "Z": {"parents": [], "p1": {"": 0.5}},
    "X": {"parents": ["Z"], "p1": {"0": 0.2, "1": 0.8}},
    "Y": {"parents": ["Z", "X"], "p1": {"00": 0.1, "01": 0.3, "10": 0.6, "11": 0.8}},
}


def test_identify_backdoor_frontdoor_and_refusal():
    assert m.identify([("Z", "X"), ("Z", "Y"), ("X", "Y")], [], "X", "Y") == (m.BACKDOOR, ("Z",))
    assert m.identify([("X", "M"), ("M", "Y")], [], "X", "Y") == (m.BACKDOOR, ())
    front = [("U", "X"), ("U", "Y"), ("X", "M"), ("M", "Y")]
    assert m.identify(front, ["U"], "X", "Y") == (m.FRONTDOOR, ("M",))
    hidden = [("U", "X"), ("U", "Y"), ("X", "Y")]
    assert m.identify(hidden, ["U"], "X", "Y") == (m.NOT_IDENTIFIABLE, None)


def test_isolated_outcome_is_allowed():
    assert m.identify([("C", "X")], [], "X", "Y", nodes=["Y"]) == (m.BACKDOOR, ())


def test_exact_ate_of_confounded_model():
    # P(Y|do(X=1)) - P(Y|do(X=0)) = 0.5 * (0.3 - 0.1) + 0.5 * (0.8 - 0.6) = 0.2
    assert abs(m.exact_ate(CONF, "X", "Y") - 0.2) < 1e-12


def test_backdoor_removes_confounding_and_naive_does_not():
    cols = _sample(CONF, ["Z", "X", "Y"], 20000, 1)
    names = ["Z", "X", "Y"]
    rows = np.column_stack([cols[c] for c in names]).tolist()
    res = m.causal_effect([("Z", "X"), ("Z", "Y"), ("X", "Y")], [], rows, names, "X", "Y")
    assert abs(res["ate"] - 0.2) < 0.02
    assert m.naive_difference(rows, names, "X", "Y") > 0.35  # biased upward by Z


def test_not_identifiable_gives_no_number():
    rows = [[0, 0], [1, 1], [1, 0], [0, 1]]
    res = m.causal_effect([("U", "X"), ("U", "Y"), ("X", "Y")], ["U"], rows, ["X", "Y"], "X", "Y")
    assert res == {"kind": m.NOT_IDENTIFIABLE, "set": None, "ate": None}


def test_frontdoor_formula_on_small_table():
    # X, M, Y rows; formula computed by hand:
    # P(M=1|X=1)=1, P(M=1|X=0)=0; P(Y=1|M=1,X=1)=1, P(Y=1|M=0,X=0)=0, P(x')=1/2 each,
    # cells (M=1,X=0) and (M=0,X=1) empty -> dropped and renormalised.
    rows = [[1, 1, 1], [1, 1, 1], [0, 0, 0], [0, 0, 0]]
    hi, dropped = m.frontdoor_mean(rows, ["X", "M", "Y"], "X", "Y", ["M"], 1)
    lo, _ = m.frontdoor_mean(rows, ["X", "M", "Y"], "X", "Y", ["M"], 0)
    assert (hi, lo, dropped) == (1.0, 0.0, 1)


def test_backdoor_drops_empty_strata():
    rows = [[0, 1, 1], [0, 0, 0], [1, 1, 1]]  # Z=1 has no X=0 sample
    val, dropped = m.backdoor_mean(rows, ["Z", "X", "Y"], "X", "Y", ["Z"], 0)
    assert (val, dropped) == (0.0, 1)


def test_bootstrap_is_seeded():
    rows = [[0, 1], [1, 1], [1, 0], [0, 0], [1, 1]] * 10
    f = lambda r, c: m.naive_difference(r, c, "X", "Y")  # noqa: E731
    se = m.bootstrap_se(rows, ["X", "Y"], f, 20, 3)
    assert se > 0 and se == m.bootstrap_se(rows, ["X", "Y"], f, 20, 3)


def test_pc_recovers_a_collider():
    cpts = {
        "A": {"parents": [], "p1": {"": 0.5}},
        "B": {"parents": [], "p1": {"": 0.5}},
        "C": {"parents": ["A", "B"], "p1": {"00": 0.1, "01": 0.7, "10": 0.7, "11": 0.9}},
    }
    cols = _sample(cpts, ["A", "B", "C"], 3000, 2)
    rows = np.column_stack([cols[c] for c in "ABC"]).tolist()
    pc = m.learn_pc(rows, list("ABC"), 0.01)
    assert pc["dag"] == [("A", "C"), ("B", "C")]


def test_compare_edges():
    cmp = m.compare_edges([("A", "B"), ("B", "C"), ("C", "D")], [("A", "B"), ("C", "B"), ("A", "D")])
    assert cmp == {"correct": [("A", "B")], "reversed": [("B", "C")],
                   "missing": [("C", "D")], "extra": [("A", "D")]}
