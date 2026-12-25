"""The benches of creative thinking on made-up answers of people: how these are read, and that the sums are right."""

import collections
import json
import math
import random
import statistics
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / part) for part in ("tools", "bench")]

import blind_likes
import blind_rating
import cr_abroad
import cr_data
import cr_fresh
import cr_judge
import creative_crowd
import creative_fair

from brain.calc.creative import apart, people, think


OFFICE = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'


@pytest.mark.parametrize("text, answers", [
    ("doorstop / a weapon / paper weight", ["doorstop", "a weapon", "paper weight"]),
    ("doorstop/ hat / ", ["doorstop", "hat"]),
    ("and/or a plate / hat", ["and/or a plate", "hat"]),
    ("doorstop, hat, a stool.", ["doorstop", "hat", "a stool"]),
    ("hold paper, or string / hat", ["hold paper, or string", "hat"]),
    ("doorstop", ["doorstop"]), ("", []),
])
def test_what_one_person_wrote_is_parted_into_answers(text, answers):
    assert cr_fresh.parted(text) == answers


def test_the_marks_of_two_raters_are_put_on_one_scale_and_no_use_has_none(tmp_path, monkeypatch):
    monkeypatch.setattr(cr_fresh, "SRC", tmp_path)
    rows = [("1", "a hat", (1, 4), (2, 3)), ("2", "a boat", (3, 5), (4, 5)), ("3", "nonsense", (0, 0), (0, 0)), ("4", "a drum", (2, 0), (0, 2))]
    for n in (1, 2):
        lines = [f"{id},p{id},can,{text},{marks[n - 1][0]},{marks[n - 1][1]}" for id, text, *marks in rows]
        head = f"response_id,respondent_id,object,translated_response,originality_rater0{n},utility_rater0{n}"
        (tmp_path / f"can_{n}.csv").write_text("\n".join([head, *lines]) + "\n", encoding="utf-8")
    hat, boat, nonsense, drum = cr_fresh.scored("dutch", "can_1.csv", "can_2.csv")
    assert (hat.asked, hat.object, hat.person, hat.answer) == ("dutch", "can", "p1", "a hat")
    assert hat.mark == pytest.approx((-1 - 0.5**0.5) / 2) and boat.mark == pytest.approx((1 + 0.5**0.5) / 2)  # 1, 3, 2 and 2, 4
    assert nonsense.mark is None and drum.mark == 0  # the second rater found no use in it
    assert (hat.useful, boat.useful, drum.useful) == (3.5, 5, 1)


def test_files_of_two_raters_with_other_rows_are_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(cr_fresh, "SRC", tmp_path)
    for n, ids in ((1, "12"), (2, "13")):
        lines = [f"{id},p,can,a hat,{k + 1},3" for k, id in enumerate(ids)]
        (tmp_path / f"{n}.csv").write_text("\n".join([f"response_id,respondent_id,object,translated_response,originality_rater0{n},utility_rater0{n}", *lines]), encoding="utf-8")
    with pytest.raises(ValueError, match="not the same rows"):
        list(cr_fresh.scored("dutch", "1.csv", "2.csv"))


@pytest.mark.parametrize("answer, named", [
    ("eating", None), ("popping balloons", None), ("eating with it", None), ("eating utensil", "utensil"), ("use it as a hat", "hat"), ("making a hat", "hat"), ("hat", "hat"),
])
def test_who_only_says_what_one_does_names_no_thing(monkeypatch, answer, named):
    things = {"hat": 1, "utensil": 2, "eating": 3, "balloon": 4}
    monkeypatch.setattr(cr_fresh, "doings", lambda: frozenset(("eating", "popping")))
    monkeypatch.setattr(cr_fresh, "thing", lambda answer, ids: next((t for t in things if t in answer.split() or t + "s" in answer.split()), None))
    monkeypatch.setattr(cr_fresh, "singular", lambda word: word.removesuffix("s"))
    m = SimpleNamespace(ids=things, things=frozenset(things.values()))
    assert cr_fresh.names(answer, "fork", m) == ((things[named],) if named else ())


def test_an_object_the_memory_has_no_such_thing_for_goes_by_the_word_the_command_finds():
    class Small:
        ids = {"sandal": 1, "sandals": 2, "pants": 3, "pant": 4}
        texts = {i: word for word, i in ids.items()}
        things = frozenset((1, 3))
        find = staticmethod(ids.get)
        served = staticmethod(lambda source, thing: {1: 1.0})
        vector = staticmethod(lambda i: None)

    assert [cr_fresh.called(object, Small()) for object in ("sandals", "sandal", "pants")] == ["sandal", "sandal", "pants"]


def test_a_workbook_is_read_by_the_names_in_its_first_row(tmp_path):
    book = tmp_path / "book.xlsx"
    cell = lambda at, value, kind="s": f'<c r="{at}" t="{kind}">' + (f"<is><t>{value}</t></is>" if kind == "inlineStr" else f"<v>{value}</v>") + "</c>"
    with zipfile.ZipFile(book, "w") as z:
        z.writestr("xl/sharedStrings.xml", f"<sst {OFFICE}><si><t>Fork</t></si><si><t>Table</t></si><si><r><t>a </t></r><r><t>comb &amp; more</t></r></si></sst>")
        z.writestr("xl/worksheets/sheet2.xml", f'<worksheet {OFFICE}><sheetData><row r="1">{cell("A1", 0)}{cell("C1", 1)}</row><row r="2">{cell("A2", 2)}{cell("C2", "a boat", "inlineStr")}</row></sheetData></worksheet>')
    assert [dict(r) for r in cr_data.table(book, 2)] == [{"Fork": "a comb & more", "Table": "a boat"}]


def test_the_judge_is_asked_in_the_words_of_its_card():
    assert cr_judge.asked("umbrella", " a boat, (small)! ") == "autscore question: What is a surprising use for an UMBRELLA </s> response: a boat small </s>"


def test_the_judge_agrees_with_people_when_it_does_so_within_the_objects():
    """An object with high marks throughout proves nothing."""
    rows = [("brick", "a", 1.0), ("brick", "b", 2.0), ("hat", "a", 4.0), ("hat", "b", 5.0)]
    judged = {("brick", "a"): 2.0, ("brick", "b"): 1.0, ("hat", "a"): 5.0, ("hat", "b"): 4.0}
    assert cr_judge.agreement(rows, judged) == {"answers": 4, "agreement within objects": pytest.approx(-1), "marks higher by": 0}


@pytest.fixture
def blind(tmp_path, monkeypatch):
    """Puts a list with its key and the marks of the raters where the bench looks for them."""
    monkeypatch.setattr(cr_data, "SRC", tmp_path)

    def put(part, key, *raters):
        path = blind_rating.folder(part)
        (path / "key.json").write_text(json.dumps(key), encoding="utf-8")
        for n, marks in enumerate(raters, 1):
            (path / f"rater{n}.tsv").write_text("".join(f"{i}\t{works}\t{new}\n" for i, (works, new) in enumerate(marks, 1)), encoding="utf-8")

    return put


def line(object, text, *sources, **known):
    return {"object": object, "text": text, "from": [[s, 0] for s in sources], **known}


def test_the_share_that_works_is_taken_by_source(blind):
    key = [line("brick", "a hat", "thinker", "the fixed list", thing="hat", sure=0.9), line("brick", "a boat", "the fixed list", thing="boat", sure=0.5),
           line("brick", "hit it", "people"), line("jar", "a drum", "thinker", thing="drum", sure=0.7)]
    blind("strangers", key, [(1, 3), (0, 2), (1, 1), (1, 5)], [(1, 4), (0, 3), (1, 1), (0, 4)])
    got = blind_rating.works_by("strangers")
    assert got["works"]["thinker"][:2] == [2, 0.75] and got["works"]["the fixed list"][:2] == [2, 0.5] and got["works"]["people"][:2] == [1, 1.0]
    assert got["by rater"]["thinker"] == [1.0, 0.5]
    assert got["how sure the engine is of its ideas, minus how many work"]["thinker"][0] == pytest.approx(0.05)
    assert got["the thinker minus"]["the fixed list"][0] == pytest.approx(0.5)  # only the brick has both
    assert [m[:2] for m in got["marks"]] == [["brick", "hat"], ["brick", "boat"], ["jar", "drum"]]  # what people wrote stays here


def test_a_list_with_a_line_nobody_marked_is_refused(blind):
    blind("strangers", [line("brick", "a hat", "thinker"), line("brick", "a boat", "thinker")], [(1, 3)])
    with pytest.raises(SystemExit, match="1 marks for 2 lines"):
        blind_rating.works_by("strangers")


def test_the_thinker_stands_against_people_on_the_scale_of_the_published_judge(blind, monkeypatch):
    """Four answers to the brick are judged 1, 1, 3, 3: their mean is 2 and their spread 1. Two of them are in the list."""
    marks = {"stone": 1.0, "wall": 1.0, "hat": 3.0, "boat": 3.0, "a drum": 5.0, "a lamp": 1.5}
    monkeypatch.setattr(blind_rating, "told_by_people", lambda: {"brick": [(a, None, None) for a in ("stone", "wall", "hat", "boat")]})
    monkeypatch.setattr(cr_judge, "scores", lambda pairs: {(o, a): marks[a] for o, a in pairs})
    monkeypatch.setattr(cr_judge, "answers", lambda *parts: [("brick", "stone", 1.0)])
    monkeypatch.setattr(cr_judge, "checked", dict)
    key = [line("brick", "a drum", "thinker", thing="drum"), line("brick", "a lamp", "thinker", thing="lamp"), line("brick", "stone", "people", mark=1.0, useful=5.0),
           line("brick", "hat", "people", mark=3.0, useful=1.0)]
    blind("judged", key, [(1, 5), (1, 2), (1, 1), (0, 3)], [(1, 4), (1, 2), (1, 2), (0, 3)])
    got = blind_rating.read_judged()
    assert got["by source"]["thinker"]["original"][0] == pytest.approx((3 - 0.5) / 2) and got["by source"]["people"]["original"][0] == 0
    ahead = got["minus people"]["thinker"]
    assert ahead["works"][0] == 0.5 and ahead["original"][0] == pytest.approx(1.25) and ahead["works and more original than people's mean"][0] == 0.5
    assert got["what works for a rater was found useful by people"] == [pytest.approx(1), pytest.approx(1)]
    assert got["of these with answers nobody had read"] == []  # one of them is among those the judge was checked on


def test_the_share_of_likenesses_that_make_sense_is_taken_by_source(blind):
    key = [line("The slow train is...", "a snail", "engine", "people's things", thing="snail", sure=0.9), line("The slow train is...", "a hat", "engine", thing="hat", sure=0.7),
           line("The slow train is...", "a rocket", "the opposite", thing="rocket", sure=0.1)]
    blind("likes fresh", key, [(1, 2), (0, 2), (0, 1)], [(1, 1), (1, 3), (0, 1)])
    got = blind_likes.read("fresh")
    assert got["makes sense"]["engine"][:2] == [2, 0.75] and got["the engine minus"]["the opposite"][0] == 0.75
    assert got["each rater tells people's things from the opposite"] == [1, 1]
    assert got["how sure the engine is of its ideas, minus how many make sense"][0] == pytest.approx(0.05)


def test_what_people_wrote_is_found_by_the_crowd_and_not_for_another_topic(monkeypatch):
    """One person's thing per beginning. The crowd says it half of the time, with the topic of another beginning never."""
    things = {"snail": 1, "rock": 2, "hat": 3}
    m = SimpleNamespace(texts={v: k for k, v in things.items()}, find=things.get)
    theirs = {("slow", "train"): {1}, ("hard", "bread"): {2}}
    monkeypatch.setattr(creative_fair, "memory", lambda: m)
    monkeypatch.setattr(creative_fair, "figures", lambda part: theirs)
    monkeypatch.setattr(creative_fair, "liked", lambda start: list(theirs[start]))
    monkeypatch.setattr(creative_fair, "likes", lambda job: collections.Counter({3: 5, **{t: 5 for t in theirs[job[0]]}} if job[1] == job[0][1] else {3: 10}))
    monkeypatch.setattr(creative_fair.liken, "nameable", lambda m: set(things.values()))
    monkeypatch.setattr(creative_fair.liken, "told", lambda m, quality: dict.fromkeys(creative_fair.liken.NEVER, {3: 1.0}))
    got = creative_fair.measure_figures(SimpleNamespace(map=map), "fresh")
    assert got["the crowd says it, two of the crowd agree"][0] == 0.5
    assert got["L4 the difference"][0] == 1.0 and set(got["L1 the crowd, more than"]) == {"with another topic", *creative_fair.liken.NEVER}
    assert all(ahead[0] > 0.5 for ahead in got["L1 the crowd, more than"].values())


def test_the_thinker_is_held_against_things_picked_at_random_among_those_people_named(monkeypatch):
    """Ten things with the marks 0 to 9. The thinker has the three best, and one that nobody named."""
    cell, mark = ("dutch", "can"), lambda n: creative_crowd.Answer((n,), float(n), None)
    monkeypatch.setattr(creative_fair, "counted", lambda part: [cell])
    monkeypatch.setattr(creative_fair, "said", lambda part: {cell: [mark(n) for n in range(10)]})
    ahead = lambda *ideas: monkeypatch.setattr(creative_fair, "best", lambda object: list(ideas)) or creative_fair.measure_thinker(SimpleNamespace(map=map), "made up")
    got = ahead(7, 8, 9, 99)
    assert got["ideas people had, objects"] == [3, 1] and got["share of the ideas"] == 0.75
    assert got["U5 above any thing people named"][0] == pytest.approx(3.5 / statistics.stdev(range(10)))
    assert 0.004 < got["U5 as high by chance"] < 0.013  # one set of three in 120
    assert ahead(0, 1, 2)["U5 as high by chance"] == 1


def test_the_marked_part_holds_what_nobody_had_read_beside_what_the_sixth_round_read(monkeypatch):
    answers = lambda mark: [creative_crowd.Answer((n,), mark, None) for n in range(cr_abroad.LEAST)]
    monkeypatch.setattr(creative_crowd, "memory", lambda: None)
    monkeypatch.setattr(cr_fresh, "said", lambda m: {("dutch", "can"): answers(1.0), ("students", "can"): answers(None), ("dutch", "brick"): answers(1.0)})
    monkeypatch.setattr(cr_fresh, "unread", lambda cell, m: cell[1] != "brick")
    monkeypatch.setattr(cr_abroad, "said", lambda m, confirming: {("dutch", "can"): answers(2.0)} if confirming else {})
    creative_crowd.said.cache_clear()
    try:
        got = creative_crowd.said("marked")
    finally:
        creative_crowd.said.cache_clear()
    assert {cell: a[0].mark for cell, a in got.items()} == {("dutch", "can"): 2.0, ("dutch, new", "can"): 1.0}


def test_the_interval_over_objects_is_as_wide_as_the_objects_differ():
    """Fifty lists each, alike within an object. Over lists the interval is narrow, over objects it reaches from one to the other."""
    brick, hat = [1.0] * 50, [0.0] * 50
    assert creative_fair.anew([brick, hat], statistics.fmean) == [0.5, 0.0, 1.0]
    low, high = creative_fair.interval(brick + hat, statistics.fmean)[1:]
    assert 0.35 < low < 0.5 < high < 0.65


def test_simulated_people_write_as_much_for_every_object_as_people_do(monkeypatch):
    """People's ideas get no more original, those of simulated people do so by 1 each."""
    m = SimpleNamespace(ids={"a": 1, "b": 2, "c": 3}, find=lambda name: name, near=lambda a, b: 0.0)
    line = lambda *things: [(k, t, None) for k, t in enumerate(things, 1)]
    monkeypatch.setattr(creative_fair, "memory", lambda: m)
    monkeypatch.setattr(creative_fair, "written", lambda part: {("brick", "x"): line(1, 2, 3), ("brick", "y"): line(1, 2, 3), ("hat", "x"): line(1, 2, 3), ("hat", "y"): line(1, None)})
    monkeypatch.setattr(creative_fair.uses, "new", lambda m, object, thing: 0.0)
    monkeypatch.setattr(creative_fair.uses, "imagine", lambda m, object, mind, time, rng, enough: [SimpleNamespace(thing=t, new=k) for k, t in enumerate("abc"[:enough])])
    got = creative_fair.measure_order(SimpleNamespace(map=map), "made up")
    assert got["lists by object"] == {"brick": 2, "hat": 2}
    o1 = got["O1 change with every idea"]
    assert o1["people, the engine's estimate"] == {"over objects": [0, 0, 0], "over lists": [0, 0, 0], "objects, lists": [2, 3]}
    assert o1["simulated people, the engine's estimate"] == {"over objects": [1, 1, 1], "over lists": [1, 1, 1], "objects, lists": [2, 60]}


class Nouns:
    """A memory of sixty made-up nouns, each of which reminds of the next."""

    def __init__(self):
        rng = random.Random(1)
        self.texts = {i: f"w{i}" for i in range(1, 61)}
        self.reminders = {i: 1 / i for i in self.texts}
        self.conc = self.noun = dict.fromkeys(self.texts, 5.0)
        ways = {i: [rng.gauss(0, 1) for _ in range(6)] for i in self.texts}
        self.meaning = {i: [x / math.hypot(*v) for x in v] for i, v in ways.items()}

    def vector(self, i):
        return self.meaning[i]

    def near(self, a, b):
        return math.sumprod(self.meaning[a], self.meaning[b])

    def out(self, kind, a):
        return {a % 60 + 1: 0.3}


def test_the_fast_twin_that_learns_the_population_says_what_the_brain_says(monkeypatch):
    """It draws by another generator, so only how often it says something can be held against the brain."""
    pytest.importorskip("numpy")
    import creative_settings

    nouns, setting = Nouns(), {"GAIN": 1.5, "GAIN_SPREAD": 0.2, "REACH": 2.0, "REACH_SPREAD": 0.6, "WIDER": 0.4, "PULL": 20.0}
    monkeypatch.setattr(creative_settings, "memory", lambda: nouns)
    creative_settings.nouns.cache_clear(), creative_settings.leads.cache_clear()
    for name, x in setting.items():
        monkeypatch.setattr(think if name in ("WIDER", "PULL") else people, name, x)
    twin, brain = [creative_settings.ten_words((tuple(setting.values()), n)) for n in range(3000)], []
    for n in range(3000):
        rng = random.Random(f"ten {n}")
        brain.append([int(w[1:]) for w in apart.name(nouns, people.person(rng), rng=rng)])
    creative_settings.nouns.cache_clear(), creative_settings.leads.cache_clear()
    shows = [
        lambda ls: creative_crowd.twice(collections.Counter(l[0] for l in ls)), lambda ls: creative_crowd.twice(collections.Counter(l[4] for l in ls)),
        lambda ls: statistics.fmean(b == a % 60 + 1 for l in ls for a, b in zip(l, l[1:])), lambda ls: statistics.fmean(1 - nouns.near(a, b) for l in ls for a, b in zip(l, l[1:])),
    ]
    assert [show(twin) for show in shows] == pytest.approx([show(brain) for show in shows], rel=0.08)
    assert shows[0](brain) > 1.5 * shows[1](brain)
