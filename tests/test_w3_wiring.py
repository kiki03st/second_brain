"""The ideas of stage 3 on two small stores: notes with dates, and a talk."""

import numpy as np
import pytest
from kiwipiepy import Kiwi

from bench import w_arms, w_frames as F, w_novel, w_rules, w_run, w_techniques


@pytest.fixture(scope="module")
def kiwi():
    return Kiwi(num_workers=1)


def arms_of(texts, asks, kiwi, tmp_path, now=99):
    """Arms of one store; `texts`: (run, text), `asks`: (question, position of the gold memory or None)."""
    eps = [{"id": f"m{k:02d}", "run": r, "text": t, "important": False} for k, (r, t) in enumerate(texts)]
    qs = [{"id": f"q{k}", "group": f"q{k}", "kind": "x", "split": "dev", "now": now, "text": t,
           "gold": [] if g is None else [f"m{g:02d}"]} for k, (t, g) in enumerate(asks)]
    f = F.build({"episodes": eps, "queries": qs, "epoch": None}, False, kiwi)
    f.morph = {t: [(m.form, m.tag, m.start, m.len) for m in f.analyser.tokenize(t)]
               for t in [e["text"] for e in eps] + [q["text"] for q in qs]}
    a = object.__new__(w_arms.Arms)
    a.name, a.scratch, a.frames, a.dir, a.mem = "toy", tmp_path, [f], tmp_path, {}
    a._words, a._pos, a._near = None, None, {}
    return a


def rows_of(a):
    f = a.frames[0]
    return {k: v for k, v in f.finish(f.fuse(f.lex)).items() if k not in ("scores", "member", "via")}


NOTES = [(1, "세차장에서 세차를 하고 왁스까지 발랐다."), (5, "주말에 세차를 했는데 비가 왔다."), (9, "퇴근길에 세차장에 들러 세차를 했다."),
         (9, "고등학교 은사님 성함은 최병철 선생님이다."), (12, "최병철 선생님이 다음 달에 퇴임하신다고 한다."),
         (30, "저녁에 된장찌개를 끓였다."), (31, "병원에서 독감 주사를 맞았다."), (31, "점심으로 김밥을 먹었다.")]


def test_a_series_gives_its_newest_memory(kiwi, tmp_path):
    a = arms_of(NOTES, [("마지막으로 세차한 게 언제야?", 2), ("최근에 세차 어디서 했어?", 2), ("세차할 때 왁스 발랐어?", 0)], kiwi, tmp_path)
    f, rows = a.frames[0], rows_of(a)
    assert [w_rules.wants_last(f, i) for i in range(3)] == [True, True, False]
    new = w_rules.apply(rows, a, {"series": 1.0})
    assert new["pos"].tolist() == [2, 2, 0] and new["hit"].tolist() == [True, True, True]
    assert new["top"] is rows["top"] and new["cov"][0] == f.cov[0, 2]
    assert w_rules.apply(rows, a, {}) is rows


def test_a_name_tag_leads_on_and_covers_with_it(kiwi, tmp_path):
    a = arms_of(NOTES, [("고등학교 은사님 퇴임하셔?", 4), ("고등학교 은사님 성함이 뭐야?", 3)], kiwi, tmp_path)
    rows = rows_of(a)
    assert rows["pos"].tolist() == [3, 3]
    new = w_rules.apply(rows, a, {"nametag": True})
    assert new["pos"].tolist() == [4, 3] and new["hit"].tolist() == [True, True]
    assert new["cov"][0] == pytest.approx(1.0) and new["cov"][0] > a.frames[0].cov[0, 4]


def test_the_second_versions_of_the_rules(kiwi, tmp_path, monkeypatch):
    a = arms_of([*NOTES, (32, "지난주에 세차장 직원이 바뀌었다.")],
                [("마지막으로 셀프 세차장에서 왁스 발랐을 때 언제야?", 0), ("어제 마지막으로 뭐 먹었지?", 7),
                 ("고등학교 은사님 소식 바뀐 거 있어?", 4)], kiwi, tmp_path, now=33)
    f, rows = a.frames[0], rows_of(a)
    assert all(w_rules.wants_last(f, i) for i in range(3))
    one, two = (w_rules.apply(rows, a, {"series": s, "nametag": t}) for s, t in ((0.3, True), ([0.3, 0.5], "after")))
    assert w_rules.names_a_date(f, 1) and not w_rules.names_a_date(f, 0)
    assert f.runs[one["pos"][0]] == 32 and one["path"][0] == w_rules.SERIES
    assert two["pos"][0] == rows["pos"][0] == 0                         # the newer ones hold less than half of the topic
    assert two["path"][1] == w_rules.RANKING and two["pos"][1] == rows["pos"][1]
    assert one["pos"][2] == 3 and two["pos"][2] == 4 and two["path"][2] == w_rules.NAMETAG
    for name in ("question_signs", "memory_signs"):
        monkeypatch.setattr(w_run, name, lambda *_: dict.fromkeys(w_run.COLUMNS, 0.0))
    s = w_run.signs_of(a, {**two, "two": np.zeros((3, 2))})
    assert s[:, w_run.COLUMNS.index("by_nametag")].tolist() == [0, 0, 1] and not s[:, w_run.COLUMNS.index("by_series")].any()


def test_a_window_is_a_cue_with_the_weight_of_what_it_leaves_out(kiwi, tmp_path):
    # run 32 is 2026-04-02: 어제 = run 31, and "3월" holds runs 1 to 30
    a = arms_of(NOTES, [("어제 점심에 뭐 먹었지?", 7), ("3월에 세차 언제 했지?", 0)], kiwi, tmp_path, now=32)
    f = a.frames[0]
    assert f.window.tolist() == [True, True]
    sense = np.zeros(f.lex.shape)
    sense[0, 6] = 0.9
    strip, near, cue = (w_run.with_window(f, k, sense) for k in ("strip", "sense", "cue"))
    assert "3" in f.qtok[1] and "3" not in strip.qtok[1]
    assert near.temporal[0].argmax() == 6 and strip.temporal[0].argmax() == 7
    idf = np.log((8 - 2 + 0.5) / 2.5 + 1)
    assert np.allclose(cue.lex[0] - near.lex[0], [0, 0, 0, 0, 0, 0, idf, idf])
    assert (cue.cov[0, 6:] > near.cov[0, 6:] - 1e-12).all() and (f.lex[0] >= 0).all()
    everything = arms_of(NOTES[:3], [("3월에 세차 언제 했지?", 0)], kiwi, tmp_path, now=32).frames[0]
    assert everything.window[0] and not w_run.with_window(everything, "cue", None).window[0]


TALK = [(1, "Ann: I had a picnic with some friends from church."), (1, "Bob: Nice! What games did you play with them?"),
        (1, "Ann: Some fun ones like charades and a scavenger hunt."), (1, "Bob: Sounds lovely."),
        (2, "Ann: I play chess on Sundays."), (2, "Bob: I walked the dog in the park this morning.")]


def test_the_reply_to_the_same_question(kiwi, tmp_path):
    a = arms_of(TALK, [("What games did Ann play with her friends from church?", 2), ("Did Bob walk the dog?", 5)], kiwi, tmp_path)
    f = a.frames[0]
    assert f.named[0] == {"Ann"} and f.lex[0, 2] == 0
    echo, stale, given = (a.get(x)[0] for x in ("echo", "stale", "given:0.5"))
    assert echo[0].argmax() == 2 and echo[0, 2] > 0.5 and (echo >= 0).all() and echo.max() <= 1
    assert stale[0].argmax() == 0 and stale[0, 0] > 0 and stale[0, 2] == 0
    assert given[0, 2] > 0 and given[0, 0] > 0 and given.max() < 1


def test_new_arms_are_shares_and_the_signs_have_names(kiwi, tmp_path):
    a = arms_of(NOTES, [("세차장에서 왁스 발랐어?", 0), ("김밥 몇 줄 먹었어?", None), ("독감 주사는 어디서 맞았어?", 6)], kiwi, tmp_path)
    for arm in ("habit:rsj", "habit:times", "blank", "among:10", "among:30", "first"):
        x = a.get(arm)[0]
        assert x.shape == a.frames[0].lex.shape and x.min() >= 0 and x.max() <= 1, arm
    assert not a.get("blank")[0].any()                       # "몇 줄" asks for a number, and no memory holds one
    assert all(0 < r < 1 for q in a.rates()[0] for r in q.values())
    assert len(set(w_run.COLUMNS)) == len(w_run.COLUMNS)


def test_every_idea_is_measured_alone_and_on_top():
    keys = {"odds", "add", "series", "nametag", "window", "refuse"}
    assert set(w_techniques.STAGE3) == set(w_novel.ideas_of({}))
    for name, (slot, settings) in w_techniques.STAGE3.items():
        assert slot and 1 <= len(settings) <= 4 and all(set(c) <= keys for c in settings), name
        assert all(g in w_run.SIGNS for c in settings for g in c.get("refuse", ()))
    for rounds, n in (({}, 14 * 2 * 2 * 2 * 16), ({"round": 2}, 2 * 2 * 2 * 7 * 16)):
        c = w_novel.combos(rounds)
        assert len(c) == n == len(set(c)) and c[0] == () and w_novel.ideas_of(rounds) in c
    s = w_novel.spec(("echo", "window", "series", "votes_gate"), {"series": 0.8, "window": "cue"})
    assert s["features"] == ["echo", "stale"] and s["window"] == "cue" and s["series"] == 0.8 and s["refuse"][-1] == "votes"
    assert "nametag" not in s and w_novel.spec((), {}) == {"ranker": "trees", "refuse": w_novel.GATE_ALL}
    s = w_novel.spec(("committee", "nametag", "source_gate"), {"committee": 8, "nametag": "after"})
    assert s["committee"] == 8 and s["nametag"] == "after" and s["refuse"][-1] == "source"


def test_the_simplest_choice_counts_ideas():
    t = object.__new__(w_novel.Table)
    t.combos = [(), ("echo", "window", "series"), ("series",), ("echo", "series")]
    assert t.simple(np.array([0.70, 0.75, 0.7485, 0.7495]), np.zeros(4)) == 2
    assert t.simple(np.array([0.70, 0.75, 0.7475, 0.7485]), np.zeros(4)) == 3
    assert t.simple(np.array([0.70, 0.75, 0.7490, 0.7485]), np.array([0, 0, -0.01, 0])) == 3
