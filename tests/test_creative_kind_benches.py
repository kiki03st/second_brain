"""The benches of the questions answered with sentences and drawings, on made-up answers: how these are read, and that the sums are right."""

import gzip
import io
import json
import math
import random
import statistics
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")
REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "tools"), str(REPO / "bench")]

import cr_english
import cr_kinds
import cr_ocsai
import cr_sense
import creative_kinds
import creative_model

from brain.calc.creative.kinds import MAKERS
from brain.calc.creative.memory import Memory


# ---- people's answers


@pytest.fixture
def collection(tmp_path, monkeypatch):
    """Ten questions of one kind, and what does not belong to them."""
    rows = []
    for n in range(10):
        rows += [{"TasksNamesFull": "Consequences", "Language": "english", "Prompt": f"question {n}", "facsco_grm_scaled": k, "messages": [{"content": "rate this"}, {"content": f"answer {k}"}]} for k in range(40)]
    rows.append({"TasksNamesFull": "Consequences", "Language": "english", "Prompt": "too few answers", "facsco_grm_scaled": 30, "messages": [{"content": "one"}]})
    rows.append({"TasksNamesFull": "Consequences", "Language": "german", "Prompt": "question 0", "facsco_grm_scaled": 30, "messages": [{"content": "eine"}]})
    rows.append({"TasksNamesFull": "Consequences", "Language": "english", "Prompt": "question 0", "facsco_grm_scaled": None, "messages": [{"content": "without a mark"}]})
    for part, some in (("train", rows[::2]), ("validation", rows[1::2]), ("test", [])):
        with gzip.open(tmp_path / f"muce_{part}.jsonl.gz", "wt", encoding="utf-8") as f:
            f.writelines(json.dumps(r) + "\n" for r in some)
    monkeypatch.setattr(cr_kinds.cr_data, "SRC", tmp_path)
    cr_kinds.rows.cache_clear()
    yield
    cr_kinds.rows.cache_clear()


def test_the_questions_are_parted_once_and_for_all(collection):
    built, once = (cr_kinds.questions("what if", part) for part in (False, True))
    assert len(built) == 4 and len(once) == 6 and not set(built) & set(once) and built == cr_kinds.questions("what if", False)
    assert sorted(built + once) == [f"question {n}" for n in range(10)]


def test_an_answer_comes_with_its_question_and_the_mark_people_gave_it(collection):
    some = list(cr_kinds.said("what if", False))
    assert len(some) == 160 and {s.answer for s in some} == {f"answer {k}" for k in range(40)} and all(s.answer == f"answer {s.mark:.0f}" for s in some)


@pytest.mark.parametrize("last, text", [("a duck", "a duck"), ([{"type": "image", "path": "a/b.png"}], "a/b.png"), ([{"type": "text", "text": "a duck"}], "a duck")])
def test_what_a_person_wrote_or_drew_comes_last(last, text):
    assert cr_kinds.answer([{"content": "rate this"}, {"content": last}]) == text


# ---- whether it makes sense


def test_a_rater_is_told_the_task_and_the_answer_and_nothing_else():
    heard = []

    def marks(question, pairs):
        heard.extend(pairs)
        return [[-0.1, -2.3] for _ in pairs]

    asked = [("what if", "What if it rained soup?", "umbrellas\n would  smell"), ("things that are so", "huge", "a whale")]
    out = cr_sense.sense(SimpleNamespace(marks=marks), asked)
    assert set(out) == set(asked) and all(x == 2.2 for x in out.values())
    assert heard == [("What if it rained soup? Name something that would happen.", "umbrellas would smell"), ("Name something that is huge.", "a whale")]


def test_a_rater_can_be_asked_how_original_an_answer_is():
    """Its mark is the one it would give on the mean."""
    questions = []

    def marks(question, pairs):
        questions.append(question)
        return [[-9.0, -9.0, 0.0, 0.0, -9.0] for _ in pairs]

    out = cr_sense.sense(SimpleNamespace(marks=marks), [("why", "The lake boils.", "a dragon")], original=True)
    assert questions == ["original"] and out["why", "The lake boils.", "a dragon"] == pytest.approx(3.5, abs=0.01)


def test_which_of_two_answers_belongs_is_asked_with_either_first():
    """A rater that leans to what stands first says nothing by that."""
    heard = []

    def marks(question, pairs):
        heard.extend((question, *p) for p in pairs)
        return [[0.0, -3.0 - (2.0 if "First answer: a dragon" in text else 0.0)] for _, text in pairs]  # yes to both ways round, a little more to the dragon first

    dragon, frost = ("why", "The lake boils.", "a dragon", "an early\nfrost"), ("why", "The lake froze.", "an early frost", "a dragon")
    out = cr_sense.belongs(SimpleNamespace(marks=marks), [dragon, frost])
    assert out == {dragon: 1.0, frost: -1.0} and {q for q, *_ in heard} == {"belongs"} and len(heard) == 4
    assert heard[0][2] == "First answer: a dragon\nSecond answer: an early frost" and heard[1][2] == "First answer: an early frost\nSecond answer: a dragon"


def test_the_raters_know_a_task_for_every_kind_the_engine_answers():
    from learn_frames import NAMES

    asked = set(creative_kinds.ENGINE) | set(NAMES.values()) | {"things made better"}
    assert asked <= set(cr_sense.TASKS) and asked <= set(cr_ocsai.KINDS)


def test_marking_goes_on_where_it_stopped(tmp_path, monkeypatch):
    asked = [["why", "It is so.", f"because {n}"] for n in range(5)]
    (tmp_path / "in.json").write_text(json.dumps(asked))
    (tmp_path / "out.json").write_text(json.dumps([[*asked[0], 7.0]]))
    monkeypatch.setattr(cr_sense, "Model", lambda path: SimpleNamespace(marks=lambda question, pairs: [[-0.7, -0.7] for _ in pairs]))
    monkeypatch.setattr(sys, "argv", ["cr_sense.py", "small.gguf", str(tmp_path / "in.json"), str(tmp_path / "out.json")])
    assert cr_sense.main() == 0
    said = {tuple(a): x for *a, x in json.loads((tmp_path / "out.json").read_text())}
    assert len(said) == 5 and said[tuple(asked[0])] == 7.0 and said[tuple(asked[1])] == 0.0


# ---- what people said in other languages


@pytest.fixture
def abroad(tmp_path, monkeypatch):
    """Three German questions, of which one is not asked, and one of them has an English wording."""
    rows = [{"TasksNamesFull": "Invent Nicknames", "Language": "german", "Prompt": q, "facsco_grm_scaled": k, "messages": [{"content": "rate this"}, {"content": f"{q} Antwort {k}"}]} for q in ("Milch", "Hemd", "Wiese") for k in range(45)]
    for part, some in (("train", rows), ("validation", []), ("test", [])):
        with gzip.open(tmp_path / f"muce_{part}.jsonl.gz", "wt", encoding="utf-8") as f:
            f.writelines(json.dumps(r) + "\n" for r in some)
    (tmp_path / "english").mkdir()
    (tmp_path / "english" / "questions.json").write_text(json.dumps({"nicknames": {"Milch": "milk", "Hem": "shirt", "Wiese": None}}))
    monkeypatch.setattr(cr_kinds.cr_data, "SRC", tmp_path)
    monkeypatch.setattr(creative_kinds, "PARTS", {"all": ({"nicknames": "nick"}, False)})
    monkeypatch.setitem(cr_kinds.KINDS, "nicknames", ("Invent Nicknames", "german", 1.0))
    for f in (cr_kinds.rows, cr_kinds.wordings, cr_kinds.translated):
        f.cache_clear()
    yield tmp_path
    for f in (cr_kinds.rows, cr_kinds.wordings, cr_kinds.translated):
        f.cache_clear()


def test_a_question_of_another_language_is_asked_in_english_or_not_at_all(abroad):
    assert [cr_kinds.asked("nicknames", q) for q in ("Milch", "Hemd", "Wiese")] == ["milk", "shirt", None] and cr_kinds.asked("why", "Why is it red?") == "Why is it red?"
    assert [q for _, q, _, _ in creative_kinds.of_people("all")] == ["Hemd", "Milch"]


def test_a_question_that_is_left_out_changes_nothing_for_the_others(abroad, monkeypatch):
    before = list(creative_kinds.of_people("all"))
    monkeypatch.setattr(creative_kinds, "LEFT", {"nicknames": ("Hemd",)})
    assert list(creative_kinds.of_people("all")) == [row for row in before if row[1] != "Hemd"] != []


def test_what_is_not_in_english_yet_is_translated_once_and_goes_on_where_it_stopped(abroad, monkeypatch, capsys):
    some, asked = creative_kinds.foreign("all"), []
    assert len(some) == 60 and all(answer.startswith(question) for _, question, answer in some)  # thirty of each, and none again where it stands spoilt

    class Small:
        def __init__(self, path):
            self.path = path

        def writes(self, texts, lines, rng, heat):
            asked.extend(texts)
            assert min(lines) >= 3 and heat < 1
            return ["\n \"in English " + t.split("Antwort ")[1].split()[0] + "\"\nand more" for t in texts]

    monkeypatch.setattr(creative_model, "Model", Small)
    monkeypatch.setattr(sys, "argv", ["cr_english.py", "small.gguf", "all"])
    assert cr_english.main() == 0 and len(asked) == 60 and all("Task: milk" in t or "Task: shirt" in t for t in asked)
    cr_kinds.translated.cache_clear()
    assert creative_kinds.foreign("all") == [] and cr_kinds.in_english("nicknames", "Milch Antwort 7") in ("in English 7", None)
    assert cr_kinds.in_english("why", "a duck") == "a duck"
    asked.clear()
    assert cr_english.main() == 0 and not asked


def test_what_comes_to_nothing_stays_as_it_was():
    assert cr_english.one_line("  \n", "Ente") == "Ente" and cr_english.one_line("„a duck“\nthat is", "Ente") == "a duck"


def test_the_kinds_of_the_seventeenth_round_have_commands_that_know_them():
    for engine, _ in creative_kinds.PARTS.values():
        assert set(engine) <= set(cr_kinds.KINDS) and set(engine.values()) <= set(MAKERS) and {cr_kinds.OF[k] for k in engine} <= set(cr_sense.TASKS)
    assert set(creative_kinds.MORE) == {"what if, English", "what if, German", "what if, Russian", "what to do, German", "what to do, Italian", "what to do, Russian"}


# ---- the engine beside people


@pytest.fixture
def lists(tmp_path, monkeypatch, world_file):
    """Two questions. People's answers make sense and spoilt ones do not; every second of the thinker's does, and they are more original."""
    monkeypatch.setattr(creative_kinds.cr_data, "SRC", tmp_path)
    monkeypatch.setattr(creative_kinds, "memory", lambda: Memory(world_file))
    lines, number = [], lambda x: int(x["answer"].split()[-1])
    for q, other in (("q1", "q2"), ("q2", "q1")):
        lines += [{"kind": "why", "question": q, "answer": f"{q} people {n}", "whose": "people", "mark": 10 + n} for n in range(20)]
        lines += [{"kind": "why", "question": other, "answer": f"{q} people {n}", "whose": "spoilt"} for n in range(20)]
        lines += [{"kind": "why", "question": q, "answer": f"{q} thinker {n}", "whose": "thinker", "way": "a frame"} for n in range(10)]
        lines += [{"kind": "why", "question": q, "answer": f"{q} first {n}", "whose": "first", "way": "another"} for n in range(4)]
    to = creative_kinds.folder("built")

    def write(name, value, some=lines):
        (to / name).write_text(json.dumps([[*creative_kinds.key(x), value(x)] for x in some]))

    (to / "key.json").write_text(json.dumps(lines))
    write("sense.good.json", lambda x: 2.0 if x["whose"] == "people" and number(x) != 0 or x["whose"] == "thinker" and number(x) % 2 else -2.0)
    write("sense.blind.json", lambda x: 1.0)
    asked = [x for x in lines if x["whose"] != "spoilt"]
    write("original.published.json", lambda x: 4.0 if x["whose"] == "thinker" else 1.0 if x["whose"] == "first" else 1 + number(x) / 10, asked)
    write("original.good.json", lambda x: 0.0 if x["whose"] == "thinker" else 1 + number(x) / 10, asked)
    write("original.blind.json", lambda x: 5.0 if x["whose"] == "thinker" else 1 + number(x) % 2, asked)
    return to


def test_the_engine_is_held_against_people_by_the_raters_that_know_people(lists):
    found = creative_kinds.measure("built")["why"]
    assert found["raters of sense that count"] == ["good"] and found["people's own answers more often than spoilt ones"]["blind"][0] == 0
    assert found["sense"]["people"] == 0.95 and found["sense"]["thinker"] == 0.5 and found["sense"]["difference"][0] == -0.45
    assert found["frames"] == {"a frame": 20} and found["answers"] == {"people": 40, "thinker": 20, "thinker's, by question": [10, 10]}


def test_what_is_good_is_read_by_the_published_judge_and_by_the_raters_apart(lists):
    found = creative_kinds.measure("built")["why"]
    judges = found["judges of originality"]
    assert judges["published"]["with people's marks"][0] == 1.0 and judges["published"]["mean mark"] == {"people": 1.95, "thinker": 4.0}
    assert found["raters of originality that count"] == ["good"] and judges["blind"]["with people's marks"][1] < 0
    assert found["good by the published judge"]["people"] == 0.5 and found["good by the published judge"]["thinker"] == 0.5
    assert found["good by the raters"]["people"] == 0.5 and found["good by the raters"]["thinker"] == 0
    assert found["good by the published judge"]["first to mind"]["difference"][0] == 0.5 and found["sense"]["first to mind"]["first"] == 0


def test_a_rater_that_goes_by_something_else_does_not_count_and_without_any_there_is_no_answer(lists):
    (lists / "sense.good.json").unlink()
    found = creative_kinds.measure("built")["why"]
    assert found["raters of sense that count"] == [] and found["sense"] is None and found["good by the published judge"] is None and found["good by the raters"] is None


def test_a_rater_that_says_yes_to_all_is_read_where_it_tells_people_from_spoilt_ones(lists):
    lines = json.loads((lists / "key.json").read_text())
    kind = creative_kinds.Kind(lines)
    mild = {creative_kinds.key(x): 3.0 if x["whose"] == "spoilt" else 5.0 for x in lines}
    assert creative_kinds.point(kind, mild) == 3.0
    assert creative_kinds.point(kind, {k: x - 4 for k, x in mild.items()}) == 0.0


def test_a_question_without_an_answer_counts_as_one_without_a_good_answer(lists):
    line = lambda q, whose, good: {"kind": "questions", "question": q, "answer": f"{q} {whose} {good}", "whose": whose, "good": good}
    kind = creative_kinds.Kind([line(q, "people", good) for q in ("a bed", "a cup") for good in (0.0, 1.0)] + [line("a bed", "thinker", 1.0), line("a bed", "first", 1.0)])
    found = kind.good(lambda x: x["good"])
    assert found["people"] == 0.5 and found["thinker"] == 0.5 and found["by question"] == [0.5, -0.5]
    assert found["first to mind"]["by question"] == [0.0, 0.0]
    assert kind.pair(lambda x: x["good"])["by question"] == [0.5], "how original its answers are cannot be told where there are none"


def test_an_answer_that_fits_any_question_is_told_from_one_that_fits_its_own(lists):
    lines = json.loads((lists / "key.json").read_text())
    pairs = creative_kinds.paired(lines)
    assert len(pairs) == 2 * 2 * creative_kinds.PAIRS and {x["whose"] for x in pairs} == {"people", "thinker"}
    assert all(a.startswith(f"{q} {x['whose']}") and other.startswith(f"{'q2' if q == 'q1' else 'q1'} {x['whose']}") for x in pairs for _, q, a, other in [x["asked"]])
    (lists / "pairs.json").write_text(json.dumps(pairs))
    told = lambda name, value: (lists / f"belongs.{name}.json").write_text(json.dumps([[*x["asked"], value(x)] for x in pairs]))
    told("good", lambda x: 1.0 if x["whose"] == "people" or x["asked"][1] == "q1" else 0.0), told("blind", lambda x: -1.0)
    found = creative_kinds.measure("built")["why"]["belongs"]
    assert found["raters that count"] == ["good"] and found["people"][0] == 1.0 and found["thinker"][0] == 0.5 and found["by question"] == [0.0, -1.0]
    (lists / "belongs.good.json").unlink()
    assert creative_kinds.measure("built")["why"]["belongs"] is None
    alone = [x for x in lines if x["question"] == "q1"]
    assert creative_kinds.paired(alone) == [], "with a single question there is no other to take an answer from"


def test_a_story_put_together_from_several_has_a_sentence_of_each_from_its_place():
    told = [f"{who} woke. {who} ate. {who} slept." for who in ("Ann", "Bob", "Cid", "Dot")]
    mixed = creative_kinds.pieced("stories", told, random.Random(1))
    assert [s.split()[1] for s in mixed.rstrip(".").split(". ")] == ["woke", "ate", "slept"] and len({s.split()[0] for s in mixed.split(". ")}) == 3
    assert creative_kinds.pieced("poems", ["a, b", "c, d", "e, f"], random.Random(1)).count(", ") == 1
    some = [SimpleNamespace(answer=a) for a in told]
    both = creative_kinds.spoilt("stories", "q1", some, ["q2"], random.Random(1))
    assert {q for q, _ in both} == {"q1", "q2"} and creative_kinds.spoilt("why", "q1", some, ["q2"], random.Random(1)) == [("q2", a) for a in told]


def test_a_poem_is_written_down_as_peoples_are():
    assert creative_kinds.laid("poems", "Winter is a sea, / frost on the grass / and ice.") == "Winter is a sea, frost on the grass, and ice."
    assert creative_kinds.laid("why", "a / b") == "a / b"


def test_who_says_the_same_over_and_over_is_more_alike_and_the_words_of_the_question_do_not_count(lists):
    some = {"people": ("bed", "moon", "crow"), "thinker": ("bed", "a bed", "a pillow")}
    lines = [{"question": "q", "answer": a, "whose": whose} for whose, said in some.items() for a in said]
    near = creative_kinds.varied(creative_kinds.Kind(lines))
    assert all(near[name]["thinker"] > near[name]["people"] and near[name]["by question"][0] > 0 for name in ("in meaning", "in words"))
    assert near["in words"] == {"people": 0, "thinker": pytest.approx(0.5), "by question": [pytest.approx(0.5)]}  # of three pairs one has the bed in common, one the article
    for question in ("a bed", "a room of beds"):
        less = creative_kinds.varied(creative_kinds.Kind([x | {"question": question} for x in lines]))
        assert less["in words"] is None  # without them the thinker has said one thing only


def test_an_interval_holds_the_number_and_narrows_with_more_answers():
    few, many = (creative_kinds.spread(lambda pick, n=n: statistics.fmean(pick([0.0, 1.0] * n))) for n in (2, 50))
    assert few[0] == many[0] == 0.5 and few[1] <= few[0] <= few[2] and many[2] - many[1] < few[2] - few[1]


def test_all_kinds_together_count_alike_and_their_questions_are_drawn_anew():
    assert creative_kinds.over_all([[0.5, 0.5, 0.5], [0.1]]) == [0.3, 0.3, 0.3] and creative_kinds.over_all([]) is None
    low, high = creative_kinds.over_all([[0.0, 1.0], [0.5]])[1:]
    assert (low, high) == (0.25, 0.75)


def test_a_criterion_is_met_only_when_both_readings_say_so():
    good = lambda least: {"difference": [0.1, least, 0.3], "by question": [0.1, 0.1], "first to mind": {"by question": [0.2]}}
    near = {"in meaning": {"by question": [0.02, 0.04]}, "in words": None}
    knows = lambda low: {creative_kinds.JUDGE: {"with people's marks": [0.4, low, 0.6]}}
    kind = lambda one, other, sense: {"good by the published judge": good(one), "good by the raters": other and good(other), "sense": {"difference": [sense, sense - 0.3, 0.1]}, creative_kinds.ALIKE: near,
                                      "judges of originality": knows(0.2)}
    found = {"why": kind(-0.05, -0.2, -0.05), "so": kind(-0.05, -0.09, -0.15), "poems": kind(0.1, None, 0.2)}
    whole = creative_kinds.together_with(found)
    asked = creative_kinds.criteria(found, whole)
    assert [asked[f"{k}: good as often as people's"] for k in found] == [False, True, None]
    assert [asked[f"{k}: makes sense as often as people's"] for k in found] == [True, False, True]
    assert whole["good by the raters"]["than people's"] == [0.1, 0.1, 0.1] and asked["all kinds: good more often than people's"] and asked["all kinds: good more often than what comes to mind first"]
    assert asked["all kinds: two answers differ in meaning as much as people's"] and whole["more alike than people's"]["in words"] is None
    for low, told in (0.01, True), (0.0, None), (-0.2, None):  # what a judge says that does not go with people's marks tells nothing, though it says that all is good
        found["so"]["judges of originality"] = knows(low)
        assert creative_kinds.criteria(found, whole)["so: good as often as people's"] is told
    found["so"]["judges of originality"] = {creative_kinds.JUDGE: {"with people's marks": None}}
    assert creative_kinds.criteria(found, whole)["so: good as often as people's"] is None
    alone = creative_kinds.criteria(found, whole, alone=True)  # and there the raters whose marks do go with people's tell it alone
    assert alone["so: good as often as people's"] is True and alone["poems: good as often as people's"] is None and alone["why: good as often as people's"] is False
    assert creative_kinds.together_with(found | {"so": found["so"] | {"good by the published judge": good(0.9) | {"by question": [0.9]}}}, alone=True)["good by the published judge"]["than people's"] == [0.1, 0.1, 0.1]
    name = "all kinds: one can tell as often as with people's which question an answer belongs to"
    assert name not in creative_kinds.criteria(found, whole) and creative_kinds.criteria(found, whole | {"told to belong to the question, more often than people's": [-0.05, -0.09, 0.0]})[name]
    assert not creative_kinds.criteria(found, whole | {"told to belong to the question, more often than people's": [-0.05, -0.11, 0.0]})[name]
    whole["good by the raters"]["than people's"][1], whole["more alike than people's"]["in meaning"][2] = 0.0, 0.05
    asked = creative_kinds.criteria(found, whole)
    assert not asked["all kinds: good more often than people's"] and not asked["all kinds: two answers differ in meaning as much as people's"]


def test_what_is_written_down_holds_the_numbers_and_the_verdicts(lists, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(creative_kinds, "OUT", tmp_path), monkeypatch.setattr(sys, "argv", ["creative_kinds.py", "read", "built"])
    assert creative_kinds.main() == 0
    got = json.loads((tmp_path / "kinds_built.json").read_text())
    assert got["kinds"]["why"]["sense"]["by question"] == [-0.45, -0.45] and not got["criteria"]["why: makes sense as often as people's"]
    assert got["all kinds"]["good by the published judge"]["than what comes to mind first"][0] == 0.5
    assert "all kinds: good more often than what comes to mind first: missed" in capsys.readouterr().out  # the raters find nothing of the thinker's original


def test_marks_go_together_within_the_questions_only():
    assert creative_kinds.agree([(1, 1, "a"), (2, 2, "a"), (11, 1, "b"), (12, 2, "b")]) == [1.0, 1.0, 1.0]
    assert creative_kinds.agree([(1, 5, "a"), (1, 6, "a")]) is None


# ---- drawings

PIL = pytest.importorskip("PIL")
import creative_draw as bench
from PIL import Image, ImageDraw


def drawn(*lines, width=4):
    image = Image.new("L", (384, 384), 255)
    for line in lines:
        ImageDraw.Draw(image).line(line, fill=0, width=width, joint="curve")
    return image


def round_(x, y, r, start=0, end=360):
    return [(x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a))) for a in range(start, end + 1, 4)]


def test_a_line_is_followed_from_end_to_end_and_straight_on_where_another_crosses_it():
    lines = bench.traced(np.asarray(drawn([(50, 200), (300, 200)], [(170, 80), (170, 320)])) < 128)
    assert sorted(round(bench.draw.length(l) / 10) for l in lines) == [24, 25]
    for line in lines:
        assert abs(line[-1] - line[0]) == pytest.approx(bench.draw.length(line), rel=0.05)


def test_two_rings_are_two_lines_though_one_touches_the_other():
    lines = bench.traced(np.asarray(drawn(round_(192, 192, 80), round_(192, 192, 70), [(115, 192), (119, 192)])) < 128)
    long = sorted(bench.draw.length(l) for l in lines if bench.draw.length(l) > 100)
    assert 1.8 * math.pi * 70 < long[0] and long[-1] < 2.3 * math.pi * 80  # none goes round twice


def test_what_nearly_all_drew_was_given(tmp_path):
    def file(image):
        out = io.BytesIO()
        image.save(out, "PNG")
        return out.getvalue()

    given, rng = [(100, 100), (100, 280)], random.Random(0)
    with zipfile.ZipFile(tmp_path / "images.zip", "w") as z:
        for n in range(12):
            z.writestr(f"images/{n}.png", file(drawn(given, [(rng.randint(120, 380), rng.randint(0, 380)) for _ in range(4)])))
    with zipfile.ZipFile(tmp_path / "images.zip") as z:
        names = {n.split("/")[-1]: n for n in z.namelist()}
        lines = bench.given(z, names, [f"x/{n}.png" for n in range(12)])
    assert len(lines) == 1 and {round(p.real / 5) for p in lines[0]} == {20} and abs(lines[0][0] - lines[0][-1]) == pytest.approx(180, abs=8)


def test_strokes_thrown_about_keep_their_form_and_stay_on_the_sheet():
    lines = [[100 + 100j, 160 + 100j, 160 + 140j], [20 + 20j, 40 + 60j]]
    new = bench.thrown(lines, random.Random(1))
    assert [bench.draw.length(l) for l in new] == pytest.approx([bench.draw.length(l) for l in lines]) and new[0] != lines[0]
    assert all(0 < p.real < bench.SIDE and 0 < p.imag < bench.SIDE for l in new for p in l)


def test_a_drawing_is_held_against_drawings_with_as_much_ink():
    marks, inks = np.arange(40.0), np.array([100] * 20 + [1000] * 20)
    assert bench.like_ink(9.5, 100, marks, inks) == 0.5 and bench.like_ink(9.5, 1000, marks, inks) == 0.0
    assert bench.like_ink(25.5, 5000, marks, inks[::-1]) == pytest.approx(1.0)  # none has so much: the nearest


def test_the_judge_learns_what_marks_go_by():
    rng = np.random.default_rng(0)
    seen = rng.normal(size=(200, 12))
    judge = bench.Judge(seen[:150], seen[:150, 3] * 5 + 30)
    assert np.corrcoef(judge(seen[150:]), seen[150:, 3])[0, 1] > 0.95 and judge(seen[150:]).mean() == pytest.approx(30, abs=1.5)


def test_how_many_names_fit_better_than_the_one_meant():
    names = np.eye(4)
    assert bench.place(np.array([[0.1, 0.9, 0.5, 0.0]]), names, [2]) == [1] and bench.place(np.array([[0.1, 0.9, 0.5, 0.0]]), names, [3]) == [3]
    sure, unsure = bench.certainty(np.array([[0, 0, 1.0, 0], [0.4, 0.5, 0.5, 0.4]]), names)
    assert sure > unsure


def test_the_interval_goes_over_the_beginnings():
    rows = [{"question": q, "five": float(k % 2 if q == "a" else 1)} for q in "ab" for k in range(10)]
    middle, low, high = bench.over(rows, "five")
    assert middle == 0.75 and low == 0.5 and high == 1.0


def test_a_beginning_without_a_drawing_counts_against_the_engine():
    rows = [{"question": "a", "five": 1.0}]
    assert bench.over(rows + bench.empty(rows, "ab"), "five")[0] == 0.5 and bench.empty(rows, "a") == []


def test_the_verdict_on_the_drawings_goes_by_the_lower_ends():
    found = {"judge": {"mean": [0.5, 0.4, 0.6]}, "original": {"people's drawings with as much ink below": [0.6, 0.51, 0.7], "better than thrown about, in marks": [1.0, 0.0, 2.0]},
             "recognised": {"among five": [0.7, 0.56, 0.8], "what the given lines add": [0.1, 0.01, 0.2], "doodles of people": 0.65}}
    assert list(bench.criteria(found).values()) == [True, True, True, False]
    found["judge"]["mean"][1], found["recognised"]["among five"][1] = -0.1, 0.54
    assert list(bench.criteria(found).values()) == [False, True, None, None]


def test_people_draw_some_beginnings_with_a_thin_pen():
    assert bench.pen("IncompleteShapes_2") == 2 and bench.pen("O2") == bench.THICK
    given, more = [[50 + 50j, 50 + 300j]], [[100 + 100j, 300 + 100j]]
    assert bench.ink(bench.pictured(given, more, 5)) > bench.ink(bench.pictured(given, more, 2)) > bench.ink(bench.pictured(given, [], 2)) > 0
