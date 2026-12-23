"""Creative thinking on a memory small enough to check by hand."""

import json
import math
import random
import sqlite3
import statistics

import pytest

from brain.calc.creative import apart, free, judge, link, uses
from brain.calc.creative.memory import INDEX, SCHEMA, Memory, blob, unit
from brain.calc.creative.people import MOST, person
from brain.calc.creative.think import Mind, Task, think

IDEAL = Mind(reach=10**9, strict=0.3, hold=0.5)

# text: meaning as (building, food, cloth, tool, animal)
WORDS = {
    "cottage": (9, 1, 0, 0, 0), "swiss": (3, 5, 0, 1, 1), "cake": (0, 9, 0, 0, 0), "cheese": (1, 8, 0, 0, 2), "house": (9, 0, 0, 1, 0),
    "chocolate": (0, 9, 1, 0, 0), "army": (1, 0, 1, 3, 0), "brick": (7, 0, 0, 3, 0), "stone": (6, 0, 0, 4, 1), "doorstop": (4, 0, 0, 5, 0),
    "paperweight": (2, 0, 0, 7, 0), "hat": (0, 0, 9, 1, 0), "cap": (0, 0, 9, 1.2, 0), "wall": (9, 0, 0, 2, 0), "dog": (1, 1, 0, 0, 9),
    "bread": (0, 8, 0, 1, 0), "hammer": (1, 0, 0, 9, 0), "stop": (1, 0, 0, 2, 1), "hold": (0, 0, 2, 4, 0), "build": (8, 0, 0, 4, 0),
}
EDGES = [  # kind, from, to, strength
    ("comp", "cottage", "cheese", 1), ("comp", "swiss", "cheese", 1), ("comp", "cheese", "cake", 1), ("comp", "swiss", "army", 1),
    ("comp", "chocolate", "cake", 1), ("comp", "swiss", "chocolate", 1), ("assoc", "cottage", "house", 0.5), ("assoc", "cake", "chocolate", 0.3),
    ("assoc", "house", "cottage", 0.2), ("assoc", "bread", "cheese", 0.2), ("assoc", "brick", "wall", 0.6), ("assoc", "hat", "cap", 0.4),
    ("assoc", "brick", "house", 0.2), ("act", "brick", "build", 0.7), ("act", "brick", "stop", 0.1), ("made", "brick", "stone", 1), ("made", "wall", "stone", 1),
]
TURNED = [("doorstop", "stone", 9), ("doorstop", "hat", 1), ("paperweight", "stone", 5), ("paperweight", "brick", 30), ("hat", "cake", 1), ("cap", "cake", 1), ("wall", "stone", 3)]
THINGS = ("doorstop", "paperweight", "hat", "cap", "wall", "house", "hammer", "cake", "dog", "bread")


@pytest.fixture
def memory(tmp_path):
    path = tmp_path / "memory.sqlite"
    db = sqlite3.connect(path)
    db.executescript(SCHEMA + INDEX)
    ids = {w: n for n, w in enumerate(WORDS, 1)}
    vectors = {w: unit(list(map(float, v))) for w, v in WORDS.items()}
    db.executemany("insert into word values (?, ?, 1, 6, 3, 4.5, ?)", [(ids[w], w, blob(v)) for w, v in vectors.items()])
    db.executemany("insert into edge values (?, ?, ?, ?)", [(k, ids[a], ids[b], w) for k, a, b, w in EDGES])
    db.executemany("insert into use values (?, ?, 'test')", [(ids["brick"], "build a wall")])
    middle = [statistics.fmean(c) for c in zip(*vectors.values())]
    skills = {"build": [1.0, 0, 0, 0.5, 0], "hold": [0, 0, 1.0, 1.0, 0], "eat": [0, 1.0, 0, 0, 0]}
    profile = lambda v: [math.sumprod(s, [a - b for a, b in zip(v, middle)]) for s in skills.values()]
    db.executemany("insert into skill values (?, ?, 1.0)", [(a, blob(v)) for a, v in skills.items()])
    db.executemany("insert into thing values (?, ?)", [(ids[t], math.hypot(*profile(vectors[t]))) for t in THINGS])
    db.executemany("insert into turned values (?, ?, ?, 2.5)", [(ids[t], o, n) for t, o, n in TURNED])
    about = {"middle": middle, "taste": [0.0] * 5, "body": {"large": [[1.0, 0, 0, 0, 0], 0.4]}}
    db.executemany("insert into about values (?, ?)", [(k, json.dumps(v)) for k, v in about.items()])
    db.commit()
    db.close()
    return Memory(path)


# ---- the shared process


def task(fields, worth=lambda w: 1.0, like=lambda a, b: 0.0, leads=lambda w: {}):
    return Task(fields, worth, like, leads)


def said(found):
    return [f.word for f in found if f.said]


def test_the_ideal_thinker_says_the_best_of_every_way_in_turn():
    worth = {1: 0.9, 2: 0.6, 3: 0.1, 4: 0.8}
    found = think(task({"a": {1: 1, 2: 2, 3: 3}, "b": {4: 1}}, worth.get), IDEAL)
    assert said(found) == [1, 4, 2]
    assert [f.word for f in found if not f.said] == [3]


def test_a_thing_found_along_one_way_is_not_said_again_along_another():
    assert said(think(task({"a": {1: 1, 2: 1}, "b": {1: 1, 2: 1}}), IDEAL)) == [1, 2]


def test_without_the_judge_everything_that_comes_to_mind_is_said():
    bad = task({"a": {1: 2, 2: 1}}, lambda w: 0.0)
    assert said(think(bad, IDEAL)) == []
    assert said(think(bad, IDEAL, cut=["judge"])) == [1, 2]


def test_without_switching_the_first_way_is_used_up_before_the_next():
    ways = task({"a": {1: 3, 2: 2}, "b": {3: 3, 4: 2}})
    assert said(think(ways, IDEAL)) == [1, 3, 2, 4]
    assert said(think(ways, IDEAL, cut=["switch"])) == [1, 2, 3, 4]


def test_a_way_can_be_cut():
    assert said(think(task({"a": {1: 1}, "b": {2: 1}}), IDEAL, cut=["a"])) == [2]


def test_what_is_like_something_already_said_waits():
    alike = lambda a, b: float({a, b} == {1, 2})
    ways = task({"a": {1: 1, 2: 1, 3: 1}}, {1: 0.9, 2: 0.8, 3: 0.7}.get, alike)
    assert said(think(ways, Mind(reach=9, strict=0.1, hold=0.5))) == [1, 3, 2]
    assert said(think(ways, Mind(reach=9, strict=0.1, hold=0.0))) == [1, 2, 3]


def test_time_is_counted_in_turns_and_more_reach_finds_the_best_sooner():
    worth = lambda w: 1.0 if w == 50 else 0.0
    ways = task({"a": {w: 1.0 for w in range(1, 101)}}, worth)
    solved = lambda reach: sum(bool(said(think(ways, Mind(reach=reach), 5, random.Random(n)))) for n in range(300)) / 300
    assert solved(1) == pytest.approx(0.05, abs=0.04)
    assert solved(10) == pytest.approx(0.5, abs=0.1)


def test_what_just_came_to_mind_pulls_what_goes_with_it():
    ways = lambda leads: task({"a": {w: 1.0 for w in range(1, 41)}}, leads=leads)
    second = lambda leads: sum(said(think(ways(leads), Mind(reach=1), 2, random.Random(n)))[1] == 40 for n in range(400))
    assert second(lambda w: {40: 1.0}) > 5 * second(lambda w: {})


def test_a_wrong_idea_put_in_ones_head_blocks_until_a_break():
    ways = task({"a": {w: 1.0 for w in range(1, 41)}}, lambda w: float(w == 7))
    solved = lambda **k: sum(bool(said(think(ways, Mind(reach=1), 20, random.Random(n), **k))) for n in range(400))
    assert solved(held=[3]) < solved(held=[3], rest=5) < solved()


# ---- one word for three cues


def test_the_word_that_goes_with_all_cues_comes_first(memory):
    (word, sure), *rest = link.answers(memory, ("cottage", "swiss", "cake"))
    assert word == "cheese"
    assert all(chance < sure for _, chance in rest)


def test_a_cue_is_never_its_own_answer(memory):
    assert not {"cottage", "swiss", "cake"} & {w for w, _ in link.answers(memory, ("cottage", "swiss", "cake"), 50)}


def test_a_person_who_runs_out_of_time_types_the_best_so_far(memory):
    found = link.guess(memory, ("cottage", "swiss", "cake"), Mind(reach=20, strict=0.999999), 3, random.Random(0))
    assert not said(found)
    assert link.typed(memory, found) == "cheese"
    assert link.typed(memory, []) is None


# ---- new uses


def test_uses_come_best_first_and_never_name_the_object_itself(memory):
    ideas = uses.imagine(memory, memory.find("brick"), Mind(reach=10**9, strict=0.0, hold=0.0))
    worth = {i.way: [] for i in ideas}
    for i in ideas:
        worth[i.way].append(i.worth)
    assert ideas and "brick" not in {i.thing for i in ideas}
    assert all(w == sorted(w, reverse=True) for w in worth.values())


def test_what_people_said_about_the_object_itself_is_left_out(memory):
    told = uses.turned_into(memory, "brick")
    assert memory.find("doorstop") in told
    # thirty people turned the brick into a paperweight; only the five of the stone may count
    alone = math.exp(uses.LIKE * memory.near(memory.find("brick"), memory.find("stone"))) * math.log1p(5)
    whole = sum(math.exp(uses.LIKE * memory.near(memory.find("brick"), memory.find(o))) for o in ("stone", "hat", "cake"))
    assert told[memory.find("paperweight")] == pytest.approx(alone / whole)


def test_likelier_things_are_what_similar_objects_were_turned_into(memory):
    told = uses.turned_into(memory, "brick")
    assert told[memory.find("doorstop")] > told[memory.find("hat")]


def test_a_thing_with_a_common_word_needs_more_to_speak_for_it(memory):
    brick, doorstop = memory.find("brick"), memory.find("doorstop")
    rare = uses.worth(memory, brick, doorstop)
    memory.freq[doorstop] = 6.0
    uses.clues.cache_clear()
    assert uses.worth(memory, brick, doorstop) < rare


def test_only_a_thing_larger_than_the_object_has_its_size_held_against_it(memory):
    hat, wall = memory.find("hat"), memory.find("wall")
    assert uses.clues(memory, hat, wall)["larger"] > 0
    assert uses.clues(memory, wall, hat)["larger"] == 0


def test_the_judge_finds_the_usual_use_less_original(memory):
    brick = memory.find("brick")
    assert judge.new(memory, brick, "build a wall") < judge.new(memory, brick, "a dog hat")


def test_the_judge_tells_whether_an_idea_was_meant_for_the_object(memory):
    brick = memory.find("brick")
    assert judge.suits(memory, brick, "build a wall") > judge.suits(memory, brick, "eat bread")
    assert judge.suits(memory, brick, "of the") == 0.0


# ---- ten words, free association, people


def test_ten_words_are_different_nouns_with_a_score(memory):
    words = apart.name(memory, Mind(reach=2), 5, rng=random.Random(1))
    assert len(set(words)) == 5
    assert apart.score(memory, words) is None  # seven are needed
    seven = ["cake", "house", "hat", "hammer", "dog", "bread", "wall"]
    gaps = [1 - memory.near(memory.find(a), memory.find(b)) for n, a in enumerate(seven) for b in seven[:n]]
    assert apart.score(memory, seven + ["cap"]) == pytest.approx(100 * statistics.fmean(gaps))


def test_the_gain_decides_how_common_the_first_word_is(memory):
    brick = memory.find("brick")
    first = lambda gain: [free.say(memory, brick, Mind(gain=gain), random.Random(n)) for n in range(60)]
    assert set(first(30.0)) == {"wall"}
    assert set(first(-30.0)) == {"house"}
    steps = [free.farness(memory, memory.find("cottage"), g) for g in (-3, 0, 3)]
    assert steps == sorted(steps, reverse=True) or steps == sorted(steps)


def test_people_stay_within_reason_and_a_seed_is_a_person():
    crowd = [person(random.Random(n)) for n in range(500)]
    assert all(1 <= p.reach <= MOST and 0.1 <= p.strict <= 0.9 and 0 <= p.hold <= 1 and p.gain > 0 for p in crowd)
    assert person(random.Random(3)) == crowd[3]
    assert len(set(crowd)) == 500


# ---- the memory


def test_words_are_found_in_their_other_spellings(memory):
    assert memory.find("Door Stop") == memory.find("doorstops") == memory.find("doorstop")
    assert memory.find("nothing") is None


def test_a_missing_memory_is_said_so(tmp_path):
    with pytest.raises(FileNotFoundError):
        Memory(tmp_path / "none.sqlite")
