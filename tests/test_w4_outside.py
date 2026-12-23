"""Reading LongMemEval and reporting on it, on two made-up questions in the format its README describes."""

import json
from types import SimpleNamespace

import numpy as np

from bench import w_data, w_ltr, w_outside


def item(qid, kind="knowledge-update"):
    return {"question_id": qid, "question_type": kind, "question": "What is my best 5K time?", "answer": "25:50",
            "question_date": "2023/06/01 (Thu) 09:00",
            "haystack_dates": ["2023/05/30 (Tue) 23:40", "2023/05/20 (Sat) 02:21", "2023/05/20 (Sat) 10:00"],
            "haystack_session_ids": ["c", "a", "b"],
            "haystack_sessions": [
                [{"role": "user", "content": "I ran 5K in 25:50 today.", "has_answer": True},
                 {"role": "assistant", "content": "Well done!"}],
                [{"role": "user", "content": "My best 5K time is 27:12.", "has_answer": True},
                 {"role": "assistant", "content": " "}],
                [{"role": "user", "content": "Any tips for a stiff neck?"}]]}


def test_a_history_becomes_a_store_in_the_order_of_its_dates():
    eps, q, first = w_data.lme_convert(item("q1"))
    assert first == "2023-05-20" and [e["run"] for e in eps] == [1, 1, 11, 11]
    assert [e["text"] for e in eps][:2] == ["user: My best 5K time is 27:12.", "user: Any tips for a stiff neck?"]
    assert q["now"] == 13 and q["kind"] == "knowledge-update"


def test_only_the_newest_state_answers_a_question_about_an_update():
    eps, q, _ = w_data.lme_convert(item("q1"))
    assert [e["text"] for e in eps if e["id"] in q["gold"]] == ["user: I ran 5K in 25:50 today."]
    eps, q, _ = w_data.lme_convert(item("q1", "multi-session"))
    assert len(q["gold"]) == 2


def test_questions_without_an_answer_and_without_a_mark():
    _, q, _ = w_data.lme_convert(item("q1_abs"))
    assert q["kind"] == "noanswer" and q["gold"] == []
    bare = item("q2", "multi-session")
    for s in bare["haystack_sessions"]:
        for t in s:
            t.pop("has_answer", None)
    assert w_data.lme_convert(bare)[1] is None


def test_the_file_is_cut_into_sets_that_hold_every_question_once(tmp_path, monkeypatch):
    items = [item(f"q{k}") for k in range(30)] + [item(f"q{k}_abs") for k in range(3)]
    (tmp_path / "dl_lme").mkdir()
    (tmp_path / w_data.LME).write_text(json.dumps(items), encoding="utf-8")
    monkeypatch.setattr(w_data, "LME_SHA256", None)
    sets = [w_data.load(n, tmp_path) for n in w_data.LME_SETS]
    ids = [s["queries"][0]["id"] for part in sets for s in part]
    assert sorted(ids) == sorted(x["question_id"] for x in items) and max(map(len, sets)) == 2
    assert {s["queries"][0]["group"] for part in sets for s in part} == {f"q{k}" for k in range(30)}


def test_the_report_counts_the_first_memory_only_where_there_is_an_answer():
    finals = {"baseline": {}, "stage 2 winner": {"ranker": "trees"}}
    z = {"no": np.array([False, False, False, True]), "kinds": np.array(["a", "a", "b", "noanswer"]),
         "latest": np.array([True, False, False, True]),
         "first0": np.array([True, False, False, False]), "right0": np.array([True, False, False, True]), "path0": np.zeros(4, int),
         "first1": np.array([True, True, False, False]), "right1": np.array([True, True, False, False]), "path1": np.array([1, 0, 0, 1])}
    r = w_outside.report(z, finals)
    assert r["all"]["baseline"]["first"]["acc"] == 1 / 3 and r["all"]["baseline"]["right"]["acc"] == 0.5
    d = r["all"]["stage 2 winner"]["first"]["against baseline"]
    assert (d["up"], d["down"]) == (1, 0) and r["noanswer"]["stage 2 winner"]["first"]["acc"] is None
    assert r["asks for the latest"]["n"] == 1 and r["all"]["stage 2 winner"]["moved_by_series"] == 2


def test_the_place_of_a_memory_among_the_right_ones():
    f = SimpleNamespace(ids=["q:0:0", "q:0:1", "q:0:2", "q:1:0", "q:10:0"], gold_reps=[[0]],
                        texts=["user: a", "assistant: b", "user: c", "user: d", "assistant: e"])
    assert [w_outside.place(f, 0, p) for p in range(5)] == ["right", "reply", "session", "elsewhere", "elsewhere"]
    assert [w_outside.assistant(f, p) for p in range(5)] == [False, True, False, False, True]


def test_the_columns_of_some_arms():
    more, first, n = ("x", "y", "z"), len(w_ltr.FEATURES) - 2 * len(w_ltr.ARMS), len(w_ltr.ARMS)
    assert w_outside.subsets(more) == [(), ("x",), ("y",), ("z",), ("y", "z"), ("x", "z"), ("x", "y"), more]
    assert w_outside.columns(more, more) == list(range(first + 2 * (n + 3)))
    assert w_outside.columns(more, ()) == [*range(first + n), *range(first + n + 3, first + 2 * n + 3)]
    got = w_outside.columns(more, ("y",))
    assert got[first + n] == first + n + 1 and got[-1] == first + 2 * n + 3 + 1
