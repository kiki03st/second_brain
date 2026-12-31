"""The bench that holds the engine against an earlier state of itself: whose answers are asked about, who counts, and how the marks are read."""

import json
import shutil
import sys
from pathlib import Path

import pytest

pytest.importorskip("numpy")

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "bench")]

import cr_sense
import creative_since as bench

QUESTIONS = [f"The {x} is gone." for x in ("moon", "river", "bed", "castle")]
NOW = [{"kind": "why", "question": q, "answers": [f"now {n} {q}" for n in range(2)]} for q in QUESTIONS]
BEFORE = [{"kind": "why", "question": q, "answers": [f"before {n} {q}" for n in range(2)] if q != QUESTIONS[-1] else []} for q in QUESTIONS]


def put(path, what):
    path.write_text(json.dumps(what), encoding="utf-8")
    return path


def got(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def folder(tmp_path):
    bench.lists(put(tmp_path / "now.json", NOW), put(tmp_path / "before.json", BEFORE), tmp_path / "lists")
    return tmp_path / "lists"


def marked(folder, name, mark, what="sense"):
    put(folder / f"{what}.{name}.json", [[*a, mark(a)] for a in got(folder / f"{what}.json")])


def test_a_model_writes_what_is_odd_and_every_sentence_is_kept_once(tmp_path, monkeypatch):
    fake = type("Fake", (), {"__init__": lambda self, path: None, "writes": lambda self, texts, lines, rng, heat: [f"1. The {k} is wet.\n- \"All cats hide.\"\nWhy?" for k in range(len(texts))]})
    monkeypatch.setitem(sys.modules, "creative_model", type(sys)("creative_model"))
    sys.modules["creative_model"].Model = fake
    bench.write(tmp_path / "model", tmp_path / "odd.json", 1)
    assert got(tmp_path / "odd.json") == {"why": ["The 0 is wet.", "All cats hide.", *(f"The {k} is wet." for k in range(1, len(bench.SORTS)))]}


def test_every_answer_is_asked_about_once_and_nobody_is_told_whose_it_is(folder):
    asked, key = got(folder / "sense.json"), got(folder / "key.json")["lines"]
    assert asked == sorted(asked) and {len(a) for a in asked} == {3} and {a[0] for a in asked} == {"why"} <= set(cr_sense.TASKS)
    own = {(q, a) for rows in (NOW, BEFORE) for r in rows for q in [r["question"]] for a in r["answers"]}
    assert {(q, a) for _, q, a in got(folder / "original.json")} == own < {(q, a) for _, q, a in asked}
    moved = [x for x in key if x["whose"] == "moved"]
    assert moved and all(x["question"] not in x["answer"] for x in moved)  # to another question of the kind


def test_it_is_told_how_much_more_often_the_answers_of_now_make_sense(folder):
    """Who tells an answer from one to another question counts, and who has no answer to a question has none that makes sense."""
    fits = lambda a: a[1] in a[2]
    marked(folder, "Knows", lambda a: 1.0 if fits(a) and not a[2].startswith("before 1") else -1.0)
    marked(folder, "Guesses", lambda a: 1.0 if len(a[2]) % 2 else -1.0)
    marked(folder, "Friendly", lambda a: 9.0)
    marked(folder, "published", lambda a: 3.0 if a[2].startswith("now") else 2.0, "original")
    why = bench.read(folder)["why"]
    assert why["questions"] == 4 and why["answered"] == {"now": 4, "before": 3}
    assert why["raters that count"] == ["Knows"] and why["sense"]["now"] == 1.0 and why["sense"]["before"] == pytest.approx(0.375)
    assert why["sense"]["difference"][0] == pytest.approx(0.625) and why["sense"]["difference"][1] > 0
    assert why["original"]["published"] == {"now": 3.0, "before": 2.0, "difference": [1.0, 1.0, 1.0], "questions": 3}  # where both have answers


def test_who_says_yes_to_all_is_read_at_its_own_middle(folder):
    marked(folder, "Friendly", lambda a: 9.0 if a[1] in a[2] else 5.0)
    why = bench.read(folder)["why"]
    assert why["answers to their own question more often than to another"]["Friendly"][1] >= 0 and why["sense by rater"]["Friendly"]["now"] <= 1.0


def test_the_two_have_to_be_asked_the_same(tmp_path):
    with pytest.raises(SystemExit, match="not asked the same"):
        bench.lists(put(tmp_path / "now.json", NOW), put(tmp_path / "before.json", BEFORE[1:]), tmp_path / "lists")


def test_the_engine_of_a_checkout_answers_with_its_own_memory(tmp_path, world_file):
    (tmp_path / ".cache/creative").mkdir(parents=True)
    shutil.copy(world_file, tmp_path / ".cache/creative/memory.sqlite")
    bench.say(put(tmp_path / "asked.json", {"whatif": ["What if there were no umbrellas any more?"]}), tmp_path / "said.json", tmp_path)
    (row,) = got(tmp_path / "said.json")
    assert row["kind"] == "whatif" and 1 <= len(row["answers"]) <= bench.MANY and all(isinstance(a, str) and a for a in row["answers"])
