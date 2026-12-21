"""The RRSI infrastructure (docs/bench/rrsi_criteria.md): ported selection functions, the
denylist screen, and H_0 reproducing baseline B."""

import json
import math

import pytest

from brain.calc import rrsi_select as R

CFG = R.Config()


# ---------------------------------------------------------------- schedule

def test_budget_table_of_the_criteria():
    # b_t = ceil(1 + 2 * 1/2 (1 + cos(pi t / 8))): 3 while cos > 0 (t < 4), then 2; never 1 in 8
    assert R.budget_table(8, 1, 3) == [3, 3, 3, 3, 2, 2, 2, 2]


def test_budget_endpoints_and_guard():
    assert R.edit_budget(0, 8, 1, 3) == 3
    assert R.edit_budget(8, 8, 1, 3) == 1  # t = T: exactly b_min despite float error
    assert R.edit_budget(99, 8, 1, 3) == 1
    assert R.edit_budget(3, 0, 1, 3) == 3
    assert R.budget_table(40, 1, 4)[0] == 4 and R.budget_table(40, 1, 4)[-1] == 2


# ---------------------------------------------------------------- Algorithm 2

def test_cost_rule_gain_branch():
    ok, why = R.cost_rule(0.05, 0.15 + 20 * 0.05, 0, 0.04, CFG)  # at the budget: holds
    assert ok and "budget" in why
    ok, _ = R.cost_rule(0.05, 0.15 + 20 * 0.05 + 1e-6, 0, 0.04, CFG)
    assert not ok


def test_cost_rule_band_branch():
    assert R.cost_rule(0.01, 0.5, 0, 0.04, CFG)[0]          # 200*0.01 - 2*0.5 = 1 > 0
    assert not R.cost_rule(0.01, 1.0, 0, 0.04, CFG)[0]      # 2 - 2 = 0, not > 0
    assert R.cost_rule(0.0, -0.01, 0, 0.04, CFG)[0]         # same S, cheaper
    assert not R.cost_rule(0.0, 0.0, 0, 0.04, CFG)[0]       # no change at all
    assert R.cost_rule(0.0, 0.0, 1, 0.04, CFG)[0]           # novelty breaks the tie
    assert not R.cost_rule(-0.01, 0.0, 1, 0.04, CFG)[0]     # -2 + 0.5 < 0
    # dS == delta is inside the band
    assert "within" in R.cost_rule(0.04, 0.0, 0, 0.04, CFG)[1]


def test_novelty_counts_only_new_structural_components():
    assert R.novelty(["new_arm", "lexical"], {}) == 1
    assert R.novelty(["new_arm", "index", "new_arm"], {}) == 2
    assert R.novelty(["new_arm"], {"new_arm": 1}) == 0
    assert R.novelty(["lexical", "fusion"], {}) == 0


def test_floor_rejects_below_s_star_minus_delta():
    inc = {"S": 0.40, "C": 1.0}
    d = R.judge({"label": "A", "S": 0.45, "C": 1.0}, inc, S_star=0.50, delta=0.04,
                incumbent_counts={})
    assert not d.admissible and d.reason.startswith("below noise-adjusted floor")
    d = R.judge({"label": "A", "S": 0.47, "C": 1.0}, inc, S_star=0.50, delta=0.04,
                incumbent_counts={})
    assert d.admissible  # 0.47 >= 0.46 and dS 0.07 > delta with dC 0


def test_unevaluated_candidate_is_not_admissible():
    d = R.judge({"label": "B", "gate_failure": "critic_reject", "edits": [{"component": "lexical"}]},
                {"S": 0.4, "C": 1.0}, 0.4, 0.04, {})
    assert not d.admissible and d.reason == "critic_reject" and d.S is None


def test_select_round_argmax_and_keep():
    inc = {"S": 0.40, "C": 1.0}
    cands = [{"label": "A", "S": 0.46, "C": 1.0}, {"label": "B", "S": 0.48, "C": 1.0},
             {"label": "C", "S": 0.60, "C": 100.0}]  # C: gain bought with 99x cost
    win, ds = R.select_round(cands, inc, 0.40, 0.04, {})
    assert win == 1 and [d.admissible for d in ds] == [True, True, False]
    win, _ = R.select_round([{"label": "A", "S": 0.30, "C": 1.0}], inc, 0.40, 0.04, {})
    assert win is None
    win, _ = R.select_round([{"label": "A", "S": 0.46, "C": 1.0}, {"label": "B", "S": 0.46, "C": 1.0}],
                            inc, 0.40, 0.04, {})
    assert win == 0  # tie: the first listed


def test_relative_cost_change():
    assert R.relative_cost_change(1.5, 1.0) == 0.5
    assert R.relative_cost_change(None, 1.0) == 0.0


# ---------------------------------------------------------------- noise band

def test_delta_from_bootstrap():
    flat = R.delta_from_outcomes({"a": [1] * 50, "b": [0] * 70})
    assert flat["delta"] == 0.0
    out = {"a": [1, 0] * 150, "b": [1, 0, 0, 0] * 247}
    d1, d2 = R.delta_from_outcomes(out), R.delta_from_outcomes(out)
    assert d1 == d2  # seeded
    # analytic: se = 1/2 sqrt(p1 q1 / n1 + p2 q2 / n2); delta = 2 sqrt(2) se
    se = 0.5 * math.sqrt(0.25 / 300 + 0.1875 / 988)
    assert abs(d1["delta"] - 2 * math.sqrt(2) * se) < 0.15 * d1["delta"]


# ---------------------------------------------------------------- history

def test_stall_flag():
    assert R.stall_flag([0.4, 0.4, 0.4], 2, 3, 0.04) == 0          # t < w
    assert R.stall_flag([0.4, 0.41, 0.42, 0.43], 3, 3, 0.04) == 1  # moved 0.03 <= delta
    assert R.stall_flag([0.4, 0.41, 0.42, 0.45], 3, 3, 0.04) == 0  # moved 0.05
    assert R.stall_flag([0.4, 0.4], 5, 3, 0.04) == 0               # t past the trajectory


def test_exploration_text():
    e = R.exploration(1, {"lexical"}, 1)
    assert e["sigma"] == 1 and "STALL" in e["text"] and "lexical" not in e["untried"]
    assert "Not mandatory" in R.exploration(0, set(), 1)["text"]
    assert R.exploration(1, set(R.K), 1)["untried"] == []


def _rec(t, comp, dS, accepted=False):
    return {"t": t, "variant": "A", "edit_id": "E1", "component": comp, "hypothesis": "h",
            "delta_S": dS, "accepted": accepted}


def test_prune_set_and_tried(tmp_path):
    h = R.History(tmp_path / "h.jsonl")
    h.append(_rec(0, "lexical", 0.02, accepted=True))   # old gain, outside the window at t = 5
    h.append(_rec(3, "lexical", -0.01))
    h.append(_rec(4, "fusion", 0.0))
    h.append(_rec(4, "temporal", 0.03))
    h.append({"t": 4, "variant": "B", "edit_id": "E1", "component": "dedup", "delta_S": None})
    assert h.tried() == {"lexical", "fusion", "temporal"}  # dedup was never measured
    prune = {p["component"]: p for p in h.prune_set(5, 3)}
    assert set(prune) == {"lexical", "fusion"}
    assert prune["lexical"]["recent_best_gain"] == -0.01
    assert prune["lexical"]["accepted_edits_in_incumbent"][0]["t"] == 0
    # at t = 8 nothing is recent: every tried component has g = -inf and is in the prune set
    late = h.prune_set(8, 3)
    assert {p["component"] for p in late} == {"lexical", "fusion", "temporal"}
    assert all(p["recent_best_gain"] is None for p in late)
    assert h.incumbent_component_counts()["lexical"] == 1


def test_judge_round_updates_history_and_frontier(tmp_path):
    h0 = {"S": 0.40, "C": 0.01, "outcomes": {"a": [1, 0] * 10}, "harness_digest": "x"}
    fr = R.init_frontier(h0, "abc")
    fr["delta"] = 0.04
    h = R.History(tmp_path / "h.jsonl")
    cands = [{"label": "A", "S": 0.46, "C": 0.01, "commit": "c1",
              "edits": [{"component": "lexical", "hypothesis": "x"},
                        {"component": "new_arm", "hypothesis": "y"}]},
             {"label": "B", "gate_failure": "critic_reject", "edits": [{"component": "graph"}]}]
    new, ds, win = R.judge_round(fr, h, 0, h0, cands)
    assert win == 0 and new["incumbent"]["commit"] == "c1" and new["S_star"] == 0.46
    assert [x["t"] for x in new["trajectory"]] == [0, 1]
    recs = h.records()
    assert [r["outcome"] for r in recs] == ["ACCEPTED", "ACCEPTED", "critic_reject"]
    assert h.tried() == {"lexical", "new_arm"}
    with pytest.raises(SystemExit):
        R.judge_round(new, h, 0, h0, cands)  # a round is judged once
    ctx = R.context(new, h, 1)
    assert ctx["b_t"] == 3 and "graph" in ctx["untried"] and len(ctx["history"]) == 3


# ---------------------------------------------------------------- screen

def _diff(path, lines):
    return f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n" + "".join(
        f"+{x}\n" for x in lines)


TEXTS = ["Caroline went to the LGBTQ support group yesterday", "카페 알바 시급이 만 원으로 정해졌다."]


def test_screen_flags_denylist():
    bad = _diff("brain/calc/harness/pipeline.py", [
        "    if q['gold']: pass",
        "    k = q[\"kind\"]",
        "    data = open('bench/data/locomo/queries.json')",
        "    import random",
        "    x = 'went to the LGBTQ support'",
    ])
    reasons = [v["reason"] for v in R.screen(bad, TEXTS)["violations"]]
    assert any("gold" in r for r in reasons)
    assert any("kind" in r for r in reasons)
    assert any("file system" in r for r in reasons)
    assert any("dataset" in r for r in reasons)
    assert any("non-deterministic" in r for r in reasons)
    assert any("copies evolve text" in r for r in reasons)


def test_screen_flags_files_outside_harness_and_missing_packages():
    d = _diff("bench/rrsi_eval.py", ["x = 1"]) + _diff("brain/calc/harness/x.py", ["import torchx_nope"])
    reasons = [v["reason"] for v in R.screen(d, TEXTS)["violations"]]
    assert any("outside" in r for r in reasons) and any("not installed" in r for r in reasons)


def test_screen_allows_general_rules_and_comments():
    ok = _diff("brain/calc/harness/pipeline.py", [
        "    words = query.split()  # the gold split is not read here",
        "    if re.search(r'yesterday|어제', query):",
        "        window = (now - 1, now - 1)",
    ])
    res = R.screen(ok, TEXTS)
    assert res["violations"] == []


def test_screen_passes_h0(tmp_path):
    from pathlib import Path
    pkg = Path(R.__file__).resolve().parent / "harness"
    d = "".join(_diff(f"brain/calc/harness/{p.name}", p.read_text(encoding="utf-8").splitlines())
                for p in sorted(pkg.glob("*.py")))
    assert R.screen(d, TEXTS)["violations"] == []


# ---------------------------------------------------------------- H_0 reproduces B

@pytest.fixture(scope="module")
def kiwi():
    from kiwipiepy import Kiwi
    return Kiwi()


H0_COMMIT = "44eb0032e74c66c2faac2ffe8e83ef2e9b3f3ef3"  # H_0: brain/calc/harness/ as baseline B


@pytest.fixture(scope="module")
def h0_root(tmp_path_factory):
    """A checkout root holding brain/calc/harness/ exactly as at H0_COMMIT, so these tests pin
    H_0's code and not the harness the RRSI loop has evolved since."""
    import io
    import subprocess
    import tarfile
    from pathlib import Path
    repo = Path(__file__).resolve().parent.parent
    tar = subprocess.run(["git", "-C", str(repo), "archive", H0_COMMIT, "brain/calc/harness"],
                         check=True, capture_output=True).stdout
    root = tmp_path_factory.mktemp("h0")
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(root)
    return root


@pytest.fixture
def h0(h0_root):
    """H_0's harness package, loaded under brain.calc.harness; the current one is restored after."""
    import sys
    from bench import rrsi_eval as E
    name = "brain.calc.harness"
    saved = {k: m for k, m in sys.modules.items() if k == name or k.startswith(name + ".")}
    try:
        h = E.load_harness(h0_root)
        assert h.pipeline.__file__.startswith(str(h0_root))
        yield h
    finally:
        for k in [k for k in sys.modules if k == name or k.startswith(name + ".")]:
            del sys.modules[k]
        sys.modules.update(saved)


def test_h0_reproduces_b_on_combo2(kiwi, h0):
    from bench import rrsi_eval as E
    H = h0
    stores = E.load_data("combo2")
    dev, _, _, _ = E.evaluate_data(H, stores, "dev", kiwi)
    test, _, _, _ = E.evaluate_data(H, stores, "test", kiwi)
    assert (sum(r["correct"] for r in dev), len(dev)) == (213, 300)    # 0.710
    assert (sum(r["correct"] for r in test), len(test)) == (204, 300)  # 0.680


def test_h0_equals_the_chain_on_a_locomo_conversation(kiwi, h0):
    # per query identical rankings to brain.calc.combo's B on the smallest conversation; the full
    # LoCoMo reproduction (dev 0.247 / test 0.241) is in docs/bench/rrsi.md
    from bench import rrsi_eval as E
    H = h0
    stores = E.load_data("locomo")
    st = min(stores, key=lambda s: len(s["episodes"]) * len(s["queries"]))
    chain = E.ChainHarness("contrast/bm25/none/temporal_kr_week/additive/none/fixed".split("/"))
    a, b = H.build(st["episodes"], kiwi), chain.build(st["episodes"], kiwi)
    for q in st["queries"]:
        assert H.search(a, q["text"], q["now"]) == chain.search(b, q["text"], q["now"])


def test_current_harness_runs_end_to_end(kiwi):
    # the evolving harness, whatever its numbers: build, search, calibrate and decide on a tiny store
    import brain.calc.harness as H
    eps = [{"id": "e1", "run": 1, "text": "카페 알바 시급이 만 원으로 정해졌다.", "important": False},
           {"id": "e2", "run": 2, "text": "Caroline went to the LGBTQ support group", "important": True},
           {"id": "e3", "run": 3, "text": "Melanie painted a sunrise by the lake", "important": False}]
    store = H.build(eps, kiwi)
    qs = [("카페 알바 시급은 얼마야?", 3), ("Where did Caroline go?", 3), ("What did Melanie paint?", 1)]
    rankings = [H.search(store, text, now) for text, now in qs]
    for r in rankings:
        assert isinstance(r, list)
        assert all(isinstance(m, list) and set(m) <= {"e1", "e2", "e3"} for _, m in r)
        assert [s for s, _ in r] == sorted((s for s, _ in r), reverse=True)
    assert rankings[0] and "e1" in rankings[0][0][1]
    assert rankings[1] and "e2" in rankings[1][0][1]
    assert all("e3" not in m for _, m in rankings[2])  # e3 is not visible at now = 1
    params = H.calibrate(rankings, [True, True, False], [False, False, True])
    decisions = [H.decide(r, params) for r in rankings]
    assert all(isinstance(d, bool) for d in decisions)
    assert H.decide([], params) is False


# ---------------------------------------------------------------- no second hop
# (docs/bench/rrsi_nohop.md): the round-3 graph hop is removed; a memory with no query evidence
# is never put above one that matches the query

_FILLER = ["오늘 점심으로 김치찌개를 먹었다.", "주말에 공원에서 산책을 했다.",
           "새 노트북 배터리가 금방 닳는다.", "엄마가 반찬을 보내 주셨다.",
           "회사 회의가 길어져서 피곤했다.", "비가 와서 우산을 샀다."]


def _hop_store(kiwi, extra):
    import brain.calc.harness as H
    eps = [{"id": f"f{i}", "run": 1, "text": t, "important": False} for i, t in enumerate(_FILLER)]
    eps += [{"id": i, "run": r, "text": t, "important": False} for i, r, t in extra]
    return H, H.build(eps, kiwi)


def test_no_hop_past_a_bridge_that_only_names_a_link(kiwi):
    # the old hop put the memory about the name (no query word) above the bridge; now the
    # bridge, which matches the query, stays first and the other memory is not ranked
    H, store = _hop_store(kiwi, [
        ("bridge", 1, "고등학교 은사님 성함은 최병철 선생님이다."),
        ("news", 2, "최병철 선생님이 올해 정년퇴임을 하신다는 문자가 왔다.")])
    r = H.search(store, "고등학교 은사님 무슨 소식 있으셨지?", 3)
    assert r and r[0][1] == ["bridge"]
    assert all(m != ["news"] for _, m in r)


def test_the_hop_code_is_gone():
    import importlib.util
    from brain.calc.harness import pipeline
    assert not hasattr(pipeline, "second_hop")
    assert importlib.util.find_spec("brain.calc.harness.graph") is None


def test_no_hop_over_a_bridge_that_tells_about_the_link(kiwi):
    # a long memory that matches the query and mentions a rare name among many other words
    # answers the query itself: the memory about the name is not put above it
    H, store = _hop_store(kiwi, [
        ("long", 1, "동창회 모임 안내: 올해 모임은 강릉 바닷가 펜션에서 열리고 참가비는 오만 원이며 "
                    "저녁 식사와 기념 사진 촬영, 경품 추첨까지 준비되어 있고 회장 김태수가 "
                    "인사말을 한다."),
        ("other", 2, "김태수 사장님이 새 공장을 지었다.")])
    r = H.search(store, "동창회 모임 참가비 얼마였지?", 3)
    assert r and r[0][1] == ["long"]
    assert all(m != ["other"] for _, m in r)


def test_argmax_from_grid_tables():
    from bench import rrsi_eval as E
    rows = E.grid_rows()
    assert len(rows) == 5100
    b = next(r for r in rows if r[0] == "contrast/bm25/none/temporal_kr_week/additive/none/fixed")
    assert b[1:3] == (213, 244)
    chain, s, row = E.dev_argmax(rows)
    assert all((r[1] / 300 + r[2] / 987) / 2 <= s + 1e-12 for r in rows)
    assert json.dumps(chain)


def test_screen_warns_on_names_from_the_data():
    texts = TEXTS * 10  # Caroline in 10 texts: not rare, but capitalised
    d = _diff("brain/calc/harness/pipeline.py", ["NAMES = re.compile(r'Caroline|어제')"])
    res = R.screen(d, texts)
    assert res["violations"] == []
    assert any("Caroline" in w["reason"] for w in res["warnings"])


def test_harness_root_loads_a_checkouts_harness(tmp_path):
    import shutil
    import sys
    from pathlib import Path
    from bench import rrsi_eval as E
    root = Path(E.__file__).resolve().parent.parent
    shutil.copytree(root / "brain" / "calc" / "harness", tmp_path / "brain" / "calc" / "harness")
    p = tmp_path / "brain" / "calc" / "harness" / "pipeline.py"
    p.write_text(p.read_text(encoding="utf-8").replace("BM25_K1 = 1.2", "BM25_K1 = 1.5"),
                 encoding="utf-8")
    try:
        h = E.load_harness(tmp_path)
        assert h.pipeline.BM25_K1 == 1.5 and h.pipeline.__file__.startswith(str(tmp_path))
        assert E.harness_digest(tmp_path) != E.harness_digest()
    finally:
        for k in [k for k in sys.modules if k.startswith("brain.calc.harness")]:
            del sys.modules[k]
    import brain.calc.harness as H
    assert H.pipeline.BM25_K1 == 1.2


def test_cli_judge_round_trip(tmp_path, capsys):
    h0 = {"S": 0.40, "C": 0.5, "outcomes": {"a": [1, 0] * 50, "b": [1, 0, 0] * 50}}
    (tmp_path / "h0.json").write_text(json.dumps(h0))
    run = lambda *a: R.main(["--runs-dir", str(tmp_path), *a])  # noqa: E731
    assert run("init", "--h0", str(tmp_path / "h0.json"), "--commit", "abc") == 0
    cand = tmp_path / "A.json"
    cand.write_text(json.dumps({"S": 0.40, "C": 0.4, "label": "A",
                                "edits": [{"component": "config", "hypothesis": "k1"}]}))
    capsys.readouterr()
    assert run("judge", "--round", "0", "--candidates", str(cand)) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["winner"] == "A"  # same S, 20% cheaper: shaped 0 - 2 * (-0.2) > 0
    assert R.read_json(tmp_path / "frontier.json")["incumbent"]["C"] == 0.4
    assert R.History(tmp_path / "history.jsonl").records()[0]["outcome"] == "ACCEPTED"
    assert run("context", "--round", "1") == 0
    assert json.loads(capsys.readouterr().out)["tried"] == ["config"]


# ---------------------------------------------------------------- decision score (coord arm K4)
# (docs/bench/rrsi_coord.md): the threshold reads the top score or the top memory's score before
# the coord factor, whichever the calibration queries prefer; the top score wins ties.

def _has_decision_score():
    from brain.calc.harness import pipeline as P
    return hasattr(P, "decision_score")


# the coord arm is not in every harness state (rule R1's line starts from 21317b7, without it)
needs_coord = pytest.mark.skipif(not _has_decision_score(),
                                 reason="harness without the coord arm's decision score")


def _ranked(top, evidence, coverage=1.0):
    from brain.calc.harness import pipeline as P
    r = P.Ranking([(top, ["m"])])
    r.coverage, r.evidence = coverage, evidence
    return r


@needs_coord
def test_decision_score_falls_back_to_the_top_score():
    from brain.calc.harness import pipeline as P
    assert P.decision_score([], "evidence") == -math.inf
    assert P.decision_score([(0.7, ["m"])], "evidence") == 0.7  # a plain list carries no evidence
    assert P.decision_score(_ranked(0.7, 0.99), "ranked") == 0.7
    assert P.decision_score(_ranked(0.7, 0.99), "evidence") == 0.99


@needs_coord
def test_calibration_reads_evidence_only_where_it_separates_better():
    from brain.calc.harness import pipeline as P
    # top scores (after the coord factor) mix the two kinds; the scores before it separate them
    rs = [_ranked(0.9, 0.95), _ranked(0.8, 0.999), _ranked(0.85, 0.998), _ranked(0.7, 0.97)]
    correct, empty = [False, True, True, False], [True, False, False, True]
    params = P.calibrate(rs, correct, empty)
    assert params["score"] == "evidence"
    assert [P.decide(r, params) for r in rs] == [False, True, True, False]
    # where both scores separate equally, the old rule (the top score) is kept
    same = [_ranked(0.9, 0.999), _ranked(0.5, 0.95)]
    assert P.calibrate(same, [True, False], [False, True])["score"] == "ranked"
