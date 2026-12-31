"""Creative thinking on a memory small enough to check by hand."""

import math
import random
import statistics
from dataclasses import replace

import pytest

from brain.calc.creative import apart, free, judge, liken, link, served, uses
from brain.calc.creative.memory import Memory
from brain.calc.creative.people import MOST, OWN, SHARED, nature, person
from brain.calc.creative.think import PULL, Mind, Task, choosy, filled, moved, soft, strength, think
from brain.calc.creative.words import GRAMMAR, LANDS, NO_OBJECTS, PEOPLES, PERSONS, PERSONS_KO, UNSAID, UNSAID_KO, participles

IDEAL = Mind(reach=10**9, strict=0.3, hold=0.5)


@pytest.fixture
def memory(memory_file):
    return Memory(memory_file)


# ---- the shared process


def task(fields, worth=lambda w: 1.0, like=lambda a, b: 0.0, leads=lambda w: {}):
    return Task(fields, worth, like, leads)


def said(found):
    return [f.word for f in found if f.said]


def test_the_ideal_thinker_says_the_best_and_drops_what_does_not_work():
    worth = {1: 0.9, 2: 0.6, 3: 0.1}
    found = think(task({"a": {1: 1, 2: 2, 3: 3}}, worth.get), IDEAL)
    assert said(found) == [1, 2]
    assert [f.word for f in found if not f.said] == [3]


def test_a_way_is_left_when_it_brings_no_more_than_the_turns_did_on_average():
    worth = {1: 0.9, 2: 0.5, 3: 0.4, 4: 0.8, 5: 0.75, 6: 0.3}
    ways = task({"a": {1: 1, 2: 1, 3: 1}, "b": {4: 1, 5: 1, 6: 1}}, worth.get)
    assert said(think(ways, IDEAL)) == [1, 4, 2, 5, 6, 3]  # 5 beats 0.74, the average of the four turns so far; 1 is its own average


def test_a_way_that_brings_nothing_is_left_at_once():
    ways = task({"a": {n: 1 for n in range(1, 9)}, "b": {9: 1}}, lambda w: float(w == 9))
    found = think(ways, Mind(reach=1), rng=random.Random(0), enough=1)
    assert [f.way for f in found] == ["a", "b"]


def test_a_thing_found_along_one_way_is_not_said_again_along_another():
    assert said(think(task({"a": {1: 1, 2: 1}, "b": {1: 1, 2: 1}}), IDEAL)) == [1, 2]


def test_what_works_is_asked_first_and_what_it_is_worth_after():
    worth, works = {1: 0.9, 2: 0.6, 3: 0.2}, {1: 0.1, 2: 0.7, 3: 0.8}
    both = Task({"a": {1: 1, 2: 1, 3: 1}}, worth.get, lambda a, b: 0.0, works=works.get)
    assert said(think(both, IDEAL)) == [2, 3]
    assert said(think(both, IDEAL, cut=["judge"])) == [1, 2, 3]


def test_what_wears_out_is_worth_less_every_time_and_works_as_well_as_before():
    worth = {1: 0.9, 2: 0.8, 3: 0.7, 4: 0.5}
    fields, alike = {"a": {1: 1, 2: 1, 3: 1, 4: 1}}, lambda a, b: 0.5 * (4 not in (a, b))  # three of a kind, and one that is not
    each_time = Task(fields, {**worth, 4: 0.3}.get, alike, works=lambda w: 1.0, worn=alike)
    assert said(think(each_time, Mind(hold=0.8, strict=0.5))) == [1, 2, 4, 3]  # .8 × .6, then .7 × .6 × .6 is less than .3
    assert said(think(Task(fields, {**worth, 4: 0.3}.get, alike, works=lambda w: 1.0), Mind(hold=0.8, strict=0.5))) == [1, 2, 3, 4]


def test_what_is_a_little_like_many_things_said_is_the_staler_the_more_there_are_where_that_adds_up():
    field, alike, mind = {"a": {n: 1.0 / n for n in range(1, 6)}}, lambda a, b: 0.5 * (5 not in (a, b)), Mind(hold=0.5, strict=0.5)  # four of a kind
    works = lambda adds: said(think(Task(field, lambda w: 0.9, alike, works=lambda w: 0.85, adds=adds), mind))
    assert works(False) == [1, 5, 2, 3, 4]  # each is half like the others: .85 × .75
    assert works(True) == [1, 5, 2, 3]  # the third is .85 × (1 - .5 × .75) = .53, the fourth .85 × (1 - .5 × .875) = .48, too little

def test_without_the_value_the_first_that_works_is_said():
    worth, works = {1: 0.3, 2: 0.6, 3: 0.9}, {1: 0.7, 2: 0.7, 3: 0.7}
    both = Task({"a": {1: 3, 2: 2, 3: 1}}, worth.get, lambda a, b: 0.0, works=works.get)
    assert said(think(both, IDEAL)) == [3, 2, 1]
    assert said(think(both, IDEAL, cut=["value"])) == [1, 2, 3]


def test_without_the_judge_everything_that_comes_to_mind_is_said():
    bad = task({"a": {1: 2, 2: 1}}, lambda w: 0.0)
    assert said(think(bad, IDEAL)) == []
    assert said(think(bad, IDEAL, cut=["judge"])) == [1, 2]


def test_without_switching_the_first_way_is_used_up_before_the_next():
    ways = task({"a": {1: 1, 2: 1, 3: 1}, "b": {4: 1}}, {1: 0.9, 2: 0.5, 3: 0.4, 4: 0.8}.get)
    assert said(think(ways, IDEAL)) == [1, 4, 2, 3]
    assert said(think(ways, IDEAL, cut=["switch"])) == [1, 2, 3, 4]


def test_people_start_alike_and_spread_out_with_every_switch():
    ways = task({"a": {w: 1 / w for w in range(1, 101)}})
    lists = lambda **k: [said(think(ways, Mind(gain=2, reach=1, hold=0), 6, random.Random(n), **k)) for n in range(600)]
    rank = lambda lists, place: statistics.fmean(l[place] for l in lists)
    whole, stuck = lists(), lists(cut=["switch"])
    assert rank(whole, 0) == rank(stuck, 0) < rank(whole, 5) / 4
    assert rank(whole, 5) > 1.4 * rank(stuck, 5)  # the strong ones are used up in both


def test_what_comes_easily_to_one_mind_does_so_along_every_way():
    ways = task({"a": {1: 2, 2: 1}, "b": {2: 1, 3: 2}}, lambda w: float(w == 2))
    came = lambda own: [(f.way, f.word) for f in think(ways, Mind(reach=1, own=own), enough=1)]
    assert came(None) == [("a", 1), ("b", 3), ("a", 2)]
    assert came({1: 1, 2: 3, 3: 1}) == [("a", 2)] and came({1: 9, 2: 3, 3: 1}) == [("a", 1), ("b", 2)]


def test_chance_picks_the_way_where_it_is_known_how_often_people_take_each():
    """Every turn brings as much as the one before, so each is the last along its way. Without the shares the ways take turns."""
    turns = task({"a": {w: 1.0 for w in range(1, 41)}, "b": {w: 1.0 for w in range(41, 81)}})
    drawn = replace(turns, often={"a": 0.8, "b": 0.2})
    came = lambda task, n: "".join(f.way for f in think(task, Mind(reach=1, hold=0), 8, random.Random(n)))
    assert {came(turns, n) for n in range(20)} == {"abababab"}
    lists = [came(drawn, n) for n in range(500)]
    assert statistics.fmean(l.count("a") / 8 for l in lists) == pytest.approx(0.8, abs=0.03)
    assert statistics.fmean(x == y for l in lists for x, y in zip(l, l[1:])) == pytest.approx(0.8**2 + 0.2**2, abs=0.03)  # the same way again, too
    assert [f.way for f in think(drawn, IDEAL, 8)] == [f.way for f in think(turns, IDEAL, 8)]  # the thinker has no chance
    stays = [think(drawn, Mind(reach=1, hold=0), 8, random.Random(n), cut=["switch"]) for n in range(200)]
    assert {len({f.way for f in l}) for l in stays} == {1} and {f.way for l in stays for f in l} == {"a", "b"}


def test_a_way_that_is_used_up_is_not_picked_again():
    ways = replace(task({"a": {1: 1.0}, "b": {2: 1.0, 3: 1.0}}), often={"a": 0.99, "b": 0.01})
    assert {frozenset(said(think(ways, Mind(reach=1, hold=0), rng=random.Random(n)))) for n in range(20)} == {frozenset({1, 2, 3})}


def test_a_way_runs_dry_where_what_was_said_keeps_coming_to_mind():
    """Three of a hundred things come to mind as good as always. Somebody who cannot leave the way hardly gets past them."""
    strong = lambda first: {w: 1000.0 if w < first + 3 else 1.0 for w in range(first, first + 100)}
    ways = task({"a": strong(1), "b": strong(101), "c": strong(201)})
    dry = replace(ways, dry=True)
    says = lambda task, **k: statistics.fmean(len(said(think(task, Mind(reach=1, hold=0), 20, random.Random(n), **k))) for n in range(200))
    assert says(ways) == says(ways, cut=["switch"]) == 20
    assert says(dry, cut=["switch"]) < 5 < 9 < says(dry)
    assert all(len(set(l)) == len(l) for n in range(50) if (l := said(think(dry, Mind(reach=3, hold=0), 20, random.Random(n)))))  # nothing is said twice
    assert think(dry, IDEAL, 20) == think(ways, IDEAL, 20)  # the thinker looks at all there is and does not go over it again
    few = replace(task({"a": {1: 1000.0, 2: 1.0}, "b": {3: 1.0}}), dry=True)
    assert {frozenset(said(think(few, Mind(reach=1, hold=0), rng=random.Random(n)))) for n in range(20)} == {frozenset({1, 2, 3})}  # in the end it is over


def test_simulated_people_take_the_ways_to_a_use_as_often_as_people_do(memory, monkeypatch):
    seen = []
    monkeypatch.setattr(uses, "think", lambda task, *_: seen.append(task) or [])
    uses.imagine(memory, memory.find("brick"), Mind(), 3, random.Random(0))
    assert set(seen[0].often) == set(seen[0].ways) and sum(seen[0].often.values()) == pytest.approx(1) and seen[0].dry


def test_who_has_found_nothing_yet_keeps_to_the_strongest_links():
    ways = task({"a": {w: 1 / w for w in range(1, 101)}}, lambda w: 0.0)
    came = lambda **k: [[f.word for f in think(ways, Mind(gain=2, reach=1), 6, random.Random(n), **k)] for n in range(50)]
    assert came() == came(cut=["switch"])


def test_a_way_can_be_cut():
    assert said(think(task({"a": {1: 1}, "b": {2: 1}}), IDEAL, cut=["a"])) == [2]


def test_where_it_is_a_matter_of_taste_people_do_not_agree():
    poor = Task({"a": {1: 1}}, lambda w: 0.4, lambda a, b: 0.0)
    say = lambda task: statistics.fmean(bool(said(think(task, Mind(), rng=random.Random(n)))) for n in range(1000))
    assert say(poor) == 0 and 0.30 < say(replace(poor, taste=1.0)) < 0.39  # 0.4 is 0.41 below 0.5 on the scale of `soft`
    assert said(think(replace(poor, taste=1.0), Mind())) == []  # the thinker has nobody's taste
    two = Task({"a": {1: 1, 2: 1}}, {1: 0.6, 2: 0.7}.get, lambda a, b: 0.0, works=lambda w: 0.999)
    first = lambda task: statistics.fmean(said(think(task, Mind(reach=2), rng=random.Random(n)))[0] == 1 for n in range(1000))
    assert first(two) == 0 and 0.3 < first(replace(two, taste=1.0)) < 0.45  # nor on what is better
    again = replace(poor, ways={"a": {1: 1}, "b": {1: 1}}, taste=1.0)
    assert say(again) == say(replace(poor, taste=1.0))  # nobody changes their mind
    assert moved(0.3, 0) == 0.3 and moved(0.5, 1) == soft(1) and moved(1.0, -1) > 0.99 and moved(0.0, 1) < 0.01


def test_likenesses_and_uses_are_a_matter_of_taste_and_answers_are_not(memory, memory_of_trains):
    slow, train = memory_of_trains.find("slow"), memory_of_trains.find("train")
    odd = lambda rng: {x.thing for x in liken.imagine(memory_of_trains, slow, train, replace(SENSE, reach=9), 9, rng)} - {"tram", "snail"}
    assert not odd(None) and any(odd(random.Random(n)) for n in range(20))
    brick = memory.find("brick")
    few = lambda rng: {x.thing for x in uses.imagine(memory, brick, Mind(reach=9), 9, rng)}
    assert len({frozenset(few(random.Random(n))) for n in range(20)}) > 1
    assert link.problem(memory, ("bread", "house")).taste == 0


def test_what_is_like_something_already_said_waits():
    alike = lambda a, b: float({a, b} == {1, 2})
    ways = task({"a": {1: 1, 2: 1, 3: 1}}, {1: 0.9, 2: 0.8, 3: 0.7}.get, alike)
    assert said(think(ways, Mind(reach=9, strict=0.1, hold=0.5))) == [1, 3, 2]
    assert said(think(ways, Mind(reach=9, strict=0.1, hold=0.0))) == [1, 2, 3]


def test_what_is_so_like_what_was_said_that_it_no_longer_does_is_never_said():
    alike = lambda a, b: float({a, b} == {1, 2})
    ways = task({"a": {1: 1, 2: 1, 3: 1}}, {1: 0.9, 2: 0.8, 3: 0.7}.get, alike)
    assert said(think(ways, Mind(reach=9, strict=0.6, hold=0.5))) == [1, 3]


def test_who_wants_few_ideas_waits_for_the_good_ones():
    """Three ways take turns. Who asks for two ideas gets the best two and not one of the first two ways."""
    ways, mind = task({"a": {1: 1}, "b": {2: 1}, "c": {3: 1, 4: 1}}, {1: 0.9, 2: 0.42, 3: 0.8, 4: 0.6}.get), Mind(reach=9, strict=0.4, hold=0.0)
    assert said(think(ways, mind, enough=2)) == [1, 2] and said(choosy(ways, mind, 2)) == [1, 3] and set(said(choosy(ways, mind, 3))) == {1, 3, 4}
    assert set(said(choosy(ways, mind, 9))) == {1, 2, 3, 4} and set(said(choosy(ways, replace(mind, strict=0.5), 9))) == {1, 3, 4}
    assert said(choosy(ways, mind, 0)) == [] == said(choosy(task({"a": {}}, {}.get), mind, 1))


def test_what_works_but_is_worth_little_is_said_only_where_more_is_wanted():
    """Three things work well and one does not. Who is choosy says what is worth the most first and still never what does not work."""
    works, worth = {1: 0.9, 2: 0.9, 3: 0.8, 4: 0.2}, {1: 0.3, 2: 0.9, 3: 0.7, 4: 0.95}
    ways = Task({name: {n: 1} for n, name in enumerate("abcd", 1)}, worth.get, lambda a, b: 0.0, works=works.get)
    mind = Mind(reach=9, strict=0.5, hold=0.0)
    assert [said(choosy(ways, mind, n)) for n in (1, 2, 3, 4)] == [[2], [2, 3], [1, 2, 3], [1, 2, 3]]
    assert said(think(ways, replace(mind, choice=0.6))) == [2, 3] and said(think(ways, replace(mind, strict=0.1, choice=0.8))) == [2, 4]


def test_who_judges_nothing_is_not_choosy():
    ways, mind = task({"a": {1: 1}, "b": {2: 1}}, {1: 0.4, 2: 0.9}.get), Mind(reach=9, strict=0.3, hold=0.0)
    assert said(choosy(ways, mind, 1, cut={"judge"})) == [1] and said(choosy(ways, mind, 1)) == [2]


def test_what_is_the_same_again_counts_less_for_who_is_choosy_too():
    alike = lambda a, b: float({a, b} == {1, 2})
    ways = task({"a": {1: 1, 2: 1, 3: 1}}, {1: 0.9, 2: 0.8, 3: 0.55}.get, alike)
    assert said(choosy(ways, Mind(reach=9, strict=0.3, hold=0.5), 2)) == [1, 3]


def test_time_is_counted_in_turns_and_more_reach_finds_the_best_sooner():
    worth = lambda w: 1.0 if w == 50 else 0.0
    ways = task({"a": {w: 1.0 for w in range(1, 101)}}, worth)
    solved = lambda reach: sum(bool(said(think(ways, Mind(reach=reach), 5, random.Random(n)))) for n in range(300)) / 300
    assert solved(1) == pytest.approx(0.05, abs=0.04)
    assert solved(10) == pytest.approx(0.5, abs=0.1)


def test_a_weak_search_loses_the_share_of_its_turns_that_bring_nothing():
    assert [filled(time, 0.25, None) for time in (0, 1, 2, 4, 20, 21)] == [0, 1, 1, 3, 15, 16]
    assert filled(20, 0.0, None) == filled(20, 0.0, random.Random(1)) == 20
    crowd = [filled(20, 0.26, random.Random(n)) for n in range(2000)]
    assert statistics.fmean(crowd) == pytest.approx(20 * 0.74, abs=0.15)
    assert statistics.stdev(crowd) == pytest.approx(math.sqrt(20 * 0.26 * 0.74), abs=0.15)


def test_every_cue_multiplies_the_others_and_each_count_adds_less_than_the_one_before():
    one, two, three = (strength([n, 1.0], 0.0, 6) for n in (1, 2, 3))
    assert 0 < three - two < two - one
    assert strength([2, 3], 0.4, 6) == pytest.approx(strength([2, 1], 0.4, 6) * strength([1, 3], 0.4, 6) / strength([1, 1], 0.4, 6))
    assert strength([2, 2, 2], 0.4, 6) == pytest.approx(strength([2], 0.4, 6))  # by how many cues it is known does not matter
    half, same, none, less = (strength([1.0], alike, 6) for alike in (0.5, 1.0, 0.0, -0.1))
    assert half > same > less and same == pytest.approx(none)


def test_what_just_came_to_mind_pulls_what_goes_with_it():
    ways = lambda leads, pull: replace(task({"a": {w: 1.0 for w in range(1, 41)}}, leads=leads), pull=pull)
    second = lambda leads, pull=PULL: sum(said(think(ways(leads, pull), Mind(reach=1), 2, random.Random(n)))[1] == 40 for n in range(400))
    assert second(lambda w: {40: 1.0}) > 5 * second(lambda w: {})
    assert second(lambda w: {40: 1.0}, 10) < second(lambda w: {40: 1.0}, 100)


def test_a_count_counts_by_its_power_and_likeness_by_its_pull():
    assert strength([4, 9], 0.0, 8, (0.5, 0.0)) == pytest.approx(2)
    assert strength([4, 9], 0.0, 8, (0.5, 0.5)) == pytest.approx(6)
    assert strength([1.0], 0.5, 8, (1.0,)) == pytest.approx(math.exp(8 * 0.25))


def test_a_wrong_idea_put_in_ones_head_blocks_until_a_break():
    ways = task({"a": {w: 1.0 for w in range(1, 41)}}, lambda w: float(w == 7))
    solved = lambda **k: sum(bool(said(think(ways, Mind(reach=1), 20, random.Random(n), **k))) for n in range(400))
    assert solved(held=[3]) < solved(held=[3], rest=5) < solved()


# ---- one word for three cues


def test_the_word_that_goes_with_all_cues_comes_first(memory):
    (word, sure), *rest = link.answers(memory, ("cottage", "swiss", "cake"))
    assert word == "cheese"
    assert all(chance < sure for _, chance in rest)


def test_a_cue_is_never_the_answer_even_where_it_goes_with_another_cue(memory):
    assert not {"cottage", "swiss", "cake"} & {w for w, _ in link.answers(memory, ("cottage", "swiss", "cake"), 50)}
    cues = ("cottage", "cheese", "cake")  # cottage cheese, cheesecake
    assert "chocolate" in dict(link.answers(memory, cues, 50)) and not {*cues} & dict(link.answers(memory, cues, 50)).keys()
    assert not {memory.find(c) for c in cues} & {w for way in link.problem(memory, cues).ways.values() for w in way}


def test_the_answer_is_one_word(likeness_file, alter):
    memory = Memory(alter(likeness_file, "insert into edge select 'assoc', a.id, b.id, 0.5 from word a, word b where a.text = 'brick' and b.text in ('snail mail', 'snail')"))
    assert {"snail", "wall"} <= {memory.texts[w] for w in link.goes_with(memory, "brick")} >= {"house"} and not any(" " in memory.texts[w] for w in link.goes_with(memory, "brick"))


def test_of_two_words_that_go_with_a_cue_the_one_that_comes_to_mind_more_easily_is_ahead(memory):
    """Swiss chocolate, Swiss cheese and Swiss Army are said alike, but cakes remind people of chocolate, and nothing of an army."""
    words = link.problem(memory, ("swiss", "house")).ways["with swiss"]
    chocolate, cheese, army = (memory.find(w) for w in ("chocolate", "cheese", "army"))
    assert list(words) == [chocolate, cheese, army]
    assert words[chocolate] / words[army] == pytest.approx((0.35 / 0.05) ** link.EASE) and words[army] == pytest.approx(0.05**link.EASE)


def test_a_cue_may_be_called_like_a_stage(memory_file, alter):
    add = "insert into edge select 'comp', (select id from word where text = 'judge'), id, 1 from word where text in ('cheese', 'house')"
    memory = Memory(alter(memory_file, "insert into word select max(id) + 1, 'judge', 1, 18, 3, 4.5, null from word", add))
    found = link.guess(memory, ("judge", "swiss", "cake"), IDEAL, cut=["judge"])
    assert {f.way for f in found if f.said} >= {"with judge"}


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


def test_to_people_a_use_has_to_work_and_the_best_of_what_works_is_said(memory, monkeypatch):
    brick, rng = memory.find("brick"), random.Random(1)
    monkeypatch.setattr(uses, "TASTE", 0.0)
    monkeypatch.setattr(uses, "works", lambda m, object, thing: float(m.texts[thing] != "hat"))
    monkeypatch.setattr(uses, "worth", lambda m, object, thing, new: {"hat": 0.9, "paperweight": 0.8}.get(m.texts[thing], 0.1))
    among = [memory.find(w) for w in ("anvil", "hat", "paperweight", "wall")]
    assert [i.thing for i in uses.imagine(memory, brick, Mind(reach=10**9, strict=0.5, hold=0.0), 40, rng, among=among)][0] == "paperweight"
    assert "hat" not in [i.thing for i in uses.imagine(memory, brick, Mind(reach=10**9, strict=0.5, hold=0.0), 40, rng)]


def test_the_thinker_weighs_how_well_an_idea_works_against_how_original_it_is(memory, monkeypatch):
    brick = memory.find("brick")
    monkeypatch.setattr(uses, "beforehand", lambda m, thing: 0.0)
    apt, new = {"hat": 0.3, "paperweight": 0.8, "anvil": 1.0}, {"hat": 0.9, "paperweight": 0.8, "anvil": 0.1}
    for name, table in (("sure", apt), ("original", new)):
        monkeypatch.setattr(uses, name, lambda m, object, thing, table=table: table.get(m.texts[thing], 0.0))
    among = [memory.find(w) for w in ("anvil", "hat", "paperweight", "wall")]
    says = lambda enough, *cut: [i.thing for i in uses.imagine(memory, brick, Mind(reach=10**9, strict=0.05, hold=0.0), enough=enough, cut=cut, among=among)]
    assert says(1) == ["paperweight"] and says(9) == ["paperweight", "hat", "anvil"]  # a wall is worth nothing
    assert says(3, "works") == ["hat", "paperweight", "anvil"] and says(3, "new") == ["anvil", "paperweight", "hat"]
    worth = [new[x] ** (1 / 2) * apt[x] ** (1 / 6) for x in ("paperweight", "hat", "anvil")]  # and all of them come as a surprise
    assert [i.worth for i in uses.imagine(memory, brick, Mind(reach=10**9, strict=0.05, hold=0.0), among=among)] == pytest.approx(worth)


def test_what_people_said_about_the_object_itself_is_left_out(memory):
    told = uses.carried(memory, memory.find("brick"), "people")
    # thirty people turned the brick into a paperweight; only the five of the stone may count
    stone = uses.likest(memory, memory.find("brick"), "people")[memory.find("stone")]
    assert told[memory.find("paperweight")] == pytest.approx(stone * math.log1p(5))


def test_what_text_says_of_the_object_itself_counts_most(memory):
    brick = memory.find("brick")
    field = uses.text(memory, brick)
    assert field[memory.find("house")] == pytest.approx(4)
    assert field[memory.find("house")] > field[memory.find("hammer")] > 0  # four texts say it of the stone too


@pytest.mark.parametrize("looks", [{}, {"brick": [1.0, 0.0], "hat": [3.0, 4.0], "house": [0.0, -1.0]}])
def test_what_texts_and_people_say_and_what_it_looks_like_counts_along_every_way(seen, looks):
    memory = seen(**looks)
    brick = memory.find("brick")
    ways, field = {way: find(memory, brick) for way, find in uses.FINDERS.items()}, uses.fields(memory, brick)
    said = lambda way, t: ways[way].get(t, 0.0) + uses.NEVER[way]
    alike = {memory.find("hat"): 0.6} if looks else {}
    for way in field:
        own = lambda t: [] if way in uses.NEVER else [ways[way][t]]
        assert field[way] and field[way] == {
            t: pytest.approx(strength([said("text", t), said("people", t), *own(t)], alike.get(t, 0.0), uses.LOOKS)) for t in field[way]
        }


def test_a_way_brings_only_so_many_things_to_mind(memory, monkeypatch):
    brick = memory.find("brick")
    whole = uses.text(memory, brick)
    monkeypatch.setattr(uses, "WIDE", 3)
    field = uses.fields(memory, brick)["text"]
    assert len(field) == 3 and min(whole[t] for t in field) >= max(n for t, n in whole.items() if t not in field)


def test_what_people_turn_anything_into_may_do_for_this_object_too(memory):
    hat, stone, anvil = (memory.find(w) for w in ("hat", "stone", "anvil"))
    assert memory.turned[anvil] == memory.served("people", stone)[anvil] == 90
    assert uses.broad(memory, hat)[anvil] == 90 and anvil in uses.fields(memory, hat)["broad"]
    assert [(r.kind, r.n) for r in uses.why(memory, hat, anvil, "broad")][:1] == [("broad", 90)]
    assert "broad" not in {r.kind for r in uses.why(memory, hat, anvil, "people")}


def test_where_newness_goes_unnoticed_an_idea_is_worth_as_much_as_it_works(memory):
    brick, anvil = memory.find("brick"), memory.find("anvil")
    assert uses.worth(memory, brick, anvil, noticed=False) == uses.works(memory, brick, anvil) != uses.worth(memory, brick, anvil)
    plain = [i.thing for i in uses.imagine(memory, brick, IDEAL, cut=("new",))]
    assert plain != [i.thing for i in uses.imagine(memory, brick, IDEAL)]


def test_the_more_original_an_idea_the_more_it_is_worth_and_the_less_the_more_easily_anything_does_as_it(memory, monkeypatch):
    brick, anvil, doorstop, shelf = (memory.find(w) for w in ("brick", "anvil", "doorstop", "shelf"))
    monkeypatch.setattr(uses, "new", lambda memory, object, thing: 0.3)
    assert [memory.easy[t] for t in (anvil, doorstop, shelf)] == [2, 1, 0]
    assert uses.worth(memory, brick, anvil) < uses.worth(memory, brick, doorstop) < uses.worth(memory, brick, shelf) == soft(0.3 * uses.NEWER)
    monkeypatch.setattr(uses, "new", lambda memory, object, thing: 0.4)
    assert uses.worth(memory, brick, shelf) > soft(0.3 * uses.NEWER)


def test_things_are_alike_when_they_mean_the_same_or_did_the_same_jobs(memory):
    brick, stone, bread, hat = (memory.find(w) for w in ("brick", "stone", "bread", "hat"))
    jobs = memory.jobs(brick)
    assert jobs[stone] > 0 and jobs[bread] > 0 and hat not in jobs  # only the hat never held a door open
    weight = uses.likest(memory, brick, "text")
    assert weight[stone] > weight[bread] > 0
    assert weight[bread] / weight[hat] == pytest.approx(math.exp(served.LIKE * (memory.near(brick, bread) + jobs[bread] - memory.near(brick, hat))))
    assert math.fsum(weight.values()) == pytest.approx(1.0)
    assert memory.jobs(memory.find("swiss")) == {}


def test_a_job_that_few_things_did_tells_more_and_what_few_texts_speak_of_is_alike_to_nothing(memory):
    rare = lambda things: math.log(40 / (1 + things))  # of the forty that did anything
    length = lambda *told: math.hypot(*(math.log1p(texts) * rare(things) for texts, things in told))
    brick, bread = length((7, 3), (4, 1), (40, 2), (40, 2), (40, 2), (4, 1)), length((3, 3), (2, 1))
    same = math.log1p(7) * math.log1p(3) * rare(3) ** 2  # both held a door open, and so did the stone
    assert memory.jobs(memory.find("brick"))[memory.find("bread")] == pytest.approx(same / (5 + brick) / (5 + bread))


def test_things_that_look_alike_are_alike(memory, seen):
    brick, stone, bread, hat = (memory.find(w) for w in ("brick", "stone", "bread", "hat"))
    before = uses.likest(memory, brick, "text")
    memory = seen(brick=[1.0, 0.0], hat=[3.0, 4.0], bread=[0.0, -1.0])
    assert (memory.looks(brick, hat), memory.looks(brick, bread), memory.looks(brick, stone)) == (pytest.approx(0.6), 0, None)
    assert served.likeness(memory, brick, hat) == pytest.approx((memory.near(brick, hat) + 0.6) / 2)
    assert served.likeness(memory, brick, bread) == pytest.approx(memory.near(brick, bread) / 2)
    assert served.likeness(memory, brick, stone) == memory.near(brick, stone)  # nobody knows what the stone looks like
    weight = uses.likest(memory, brick, "text")
    assert weight[hat] / weight[stone] > before[hat] / before[stone]


def test_a_kind_of_the_object_is_no_new_use(memory):
    word = {"hat": 1, "cowboy hat": 2, "chat": 3, "lightbulb": 4, "bulb": 5, "sandbox": 6, "box": 7, "sand": 8, "hats": 9}
    names = type("Names", (), {"texts": {i: w for w, i in word.items()}, "ids": word})
    itself = lambda object, thing: uses.itself(names, word[object], word[thing])
    assert itself("hat", "cowboy hat") and itself("box", "sandbox") and itself("lightbulb", "bulb") and itself("hat", "hats") and itself("hat", "hat")
    assert not itself("hat", "chat") and not itself("sandbox", "sand") and not itself("bulb", "box")


def test_how_sure_and_how_original_a_use_is_is_said_beside_the_answers_of_people(memory, monkeypatch):
    brick, anvil = memory.find("brick"), memory.find("anvil")
    odds, new = uses.odds(memory, brick, anvil), uses.new(memory, brick, anvil)
    monkeypatch.setattr(uses, "PEOPLES", (odds, 0.5))
    assert uses.sure(memory, brick, anvil) == 0.5  # half of what people say is less sure
    monkeypatch.setattr(uses, "PEOPLES", (odds - 2.0, 0.5))
    assert uses.sure(memory, brick, anvil) == pytest.approx(soft(1.0))
    start, steep = uses.FRESH
    assert uses.original(memory, brick, anvil) == pytest.approx(soft(start + steep * new)) and start > 0 < steep  # what people name is above the mean more often than not


def test_that_anything_does_as_a_thing_is_known_before_one_has_looked_at_the_object(memory, monkeypatch):
    """So it is no surprise, and to the thinker it is worth the less. Who does not know what works or what is new is not surprised either."""
    brick, anvil, doorstop, shelf = (memory.find(w) for w in ("brick", "anvil", "doorstop", "shelf"))
    monkeypatch.setitem(memory.about, "easy", [-1.0, 1.0])
    assert [uses.beforehand(memory, t) for t in (anvil, doorstop, shelf)] == pytest.approx([soft(1.0), 0.5, soft(-1.0)])
    monkeypatch.setattr(uses, "sure", lambda *_: 0.8)
    monkeypatch.setattr(uses, "original", lambda *_: 0.5)
    said = lambda cut=(): {i.thing: i.worth for i in uses.imagine(memory, brick, Mind(reach=10**9, strict=0.0, hold=0.0), cut=cut)}
    all_three = said()
    assert [all_three[t] for t in ("anvil", "doorstop", "shelf")] == pytest.approx([0.5 ** (1 / 2) * surprise ** (1 / 3) * 0.8 ** (1 / 6) for surprise in (soft(-1.0), 0.5, soft(1.0))])
    assert set(said(("new",)).values()) == {0.8} and set(said(("works",)).values()) == {0.5} and set(said(("new", "works")).values()) == {1.0}


def test_to_the_thinker_an_original_idea_that_may_not_work_is_worth_more_than_a_plain_one_that_does(memory, monkeypatch):
    """Of two ideas with the same two chances the wrong way round. But what cannot work is worth nothing, however original it is."""
    brick, anvil, doorstop, shelf = (memory.find(w) for w in ("brick", "anvil", "doorstop", "shelf"))
    chances = {anvil: (0.4, 0.8), doorstop: (0.8, 0.4), shelf: (0.0, 1.0)}
    monkeypatch.setattr(uses, "beforehand", lambda *_: 0.0)
    monkeypatch.setattr(uses, "sure", lambda memory, object, thing: chances.get(thing, (0.0, 0.0))[0])
    monkeypatch.setattr(uses, "original", lambda memory, object, thing: chances.get(thing, (0.0, 0.0))[1])
    assert [i.thing for i in uses.imagine(memory, brick, IDEAL, enough=3)] == ["anvil", "doorstop"]


def test_people_guess_at_a_glance_what_the_thinker_has_tried(memory, monkeypatch):
    """The thinker knows by heart that the brick makes no anvil. Whoever has a minute for the brick says so all the same."""
    brick, anvil = memory.find("brick"), memory.find("anvil")
    crowd = lambda: [i.thing for n in range(40) for i in uses.imagine(memory, brick, person(random.Random(n)), rng=random.Random(n), enough=2)]
    glance, guess, sure, before = uses.works(memory, brick, anvil), uses.guessed(memory, brick, anvil), uses.sure(memory, brick, anvil), crowd()
    thinker = lambda: [i.thing for i in uses.imagine(memory, brick, IDEAL, enough=3)]
    assert "anvil" in before and "anvil" in thinker()
    monkeypatch.setattr(memory, "tried", lambda object: {anvil: guess - 9.0} if object == brick else {})
    uses.works.cache_clear()
    assert uses.odds(memory, brick, anvil) == guess - 9.0 and uses.sure(memory, brick, anvil) < sure
    assert "anvil" not in thinker() and uses.works(memory, brick, anvil) == glance and crowd() == before


def test_a_thing_with_a_common_word_needs_more_to_speak_for_it(memory):
    brick, doorstop = memory.find("brick"), memory.find("doorstop")
    rare = uses.works(memory, brick, doorstop)
    memory.freq[doorstop] = 6.0
    uses.clues.cache_clear()
    uses.works.cache_clear()
    assert uses.works(memory, brick, doorstop) < rare


def test_what_is_known_of_the_object_itself_speaks_for_an_idea_more_than_what_is_known_of_its_like(memory):
    brick, stone, paperweight = (memory.find(w) for w in ("brick", "stone", "paperweight"))
    clues = lambda object: uses.clues(memory, object, paperweight)
    assert clues(brick)["own"] == math.log1p(30) and clues(stone)["own"] == math.log1p(5)
    assert clues(brick)["turned"] == clues(stone)["turned"] == math.log1p(35)  # whatever the object
    assert clues(brick)["told"] == pytest.approx(math.log(0.01 + uses.carried(memory, brick, "people")[paperweight]))
    assert clues(brick)["served"] == 0 and uses.clues(memory, brick, memory.find("house"))["served"] == math.log1p(4)


def test_one_can_do_the_same_with_what_would_do_as_the_thing(memory):
    fits = lambda object, thing: uses.clues(memory, memory.find(object), memory.find(thing))["fits"]
    assert fits("hat", "cap") > 0.99 and fits("bread", "cake") > 0.9
    assert fits("brick", "wall") > 0 > fits("brick", "cake")
    assert fits("brick", "stone") == pytest.approx(fits("stone", "brick"))


def test_a_thing_without_a_meaning_fits_nothing(memory_file, alter):
    memory = Memory(alter(memory_file, "update word set vec = null where text = 'cap'"))
    assert memory.fits(memory.find("hat"), memory.find("cap")) == memory.fits(memory.find("cap"), memory.find("hat")) == 0


def test_what_kinds_of_thing_and_of_object_go_together_tells_too_whether_a_use_works(memory, alter, memory_file, monkeypatch):
    brick, anvil = memory.find("brick"), memory.find("anvil")
    mark = memory.about["works"]
    plain = uses.odds(memory, brick, anvil)
    assert plain == pytest.approx(mark["start"] + math.fsum(mark["signs"][k] * x for k, x in uses.clues(memory, brick, anvil).items()))
    pairs = {"pairs": [[0.0] * 5, [0.0] * 5, [0.0] * 5, [0.0] * 5, [3.0, 0, 0, 0, 0]]}  # an animal out of a building
    monkeypatch.setitem(memory.about, "works", mark | pairs)
    judge.mark.cache_clear()
    assert uses.odds(memory, brick, anvil) == pytest.approx(plain + 3 * memory.vector(anvil)[4] * memory.vector(brick)[0])
    unknown = Memory(alter(memory_file, "update word set vec = null where text = 'brick'"))
    without = uses.odds(unknown, brick, anvil)
    monkeypatch.setitem(unknown.about, "works", mark | pairs)
    judge.mark.cache_clear()
    assert uses.odds(unknown, brick, anvil) == without  # what an object without a meaning goes with is not known


def test_what_things_look_like_tells_whether_a_use_works_and_how_original_it_is(seen, monkeypatch):
    memory = seen(brick=[1.0, 0.0], shelf=[4.0, 3.0], rack=[-3.0, 4.0])
    brick, shelf, rack = map(memory.find, ("brick", "shelf", "rack"))
    clue = lambda thing: uses.clues(memory, brick, thing)["looks"]
    assert (clue(shelf), clue(rack), clue(memory.find("wall"))) == (pytest.approx(0.8), pytest.approx(-0.6), 0)  # nobody has seen a wall
    assert judge.signs(memory, brick, "a big shelf")[0]["looks"] == pytest.approx(0.8)
    works, new = memory.about["works"], memory.about["new"]
    before = uses.odds(memory, brick, shelf), uses.odds(memory, brick, rack), judge.new(memory, brick, "shelf"), judge.new(memory, brick, "rack")
    tall_from_wide = [[0.0] * 7 for _ in range(7)]
    tall_from_wide[6][5] = 2.0  # what is tall does well as such when the object is wide
    monkeypatch.setitem(memory.about, "works", works | {"pairs": tall_from_wide})
    monkeypatch.setitem(memory.about, "new", new | {"meaning": [0.0] * 6 + [1.0]})  # and people like what is tall
    for learned in (judge.mark, judge.new):
        learned.cache_clear()
    after = uses.odds(memory, brick, shelf), uses.odds(memory, brick, rack), judge.new(memory, brick, "shelf"), judge.new(memory, brick, "rack")
    assert [b - a for a, b in zip(before, after)] == pytest.approx([2 * 0.6, 2 * 0.8, 0.6, 0.8])


def test_one_use_pulls_the_next_harder_than_one_word_of_ten_does_the_next(memory, monkeypatch):
    seen = []
    for module in (uses, apart):
        monkeypatch.setattr(module, "think", lambda task, *_: seen.append(task) or [])
    uses.imagine(memory, memory.find("brick"), Mind(), 1, random.Random(1))
    apart.name(memory, Mind())
    assert seen[0].pull == uses.PULL > PULL and seen[1].pull is None


def test_an_idea_says_what_brought_it_to_mind(memory):
    brick, stone = memory.find("brick"), memory.find("stone")
    why = lambda thing: uses.why(memory, brick, memory.find(thing))
    assert why("doorstop") == [uses.Reason("text", None, 7), uses.Reason("like", stone, 5), uses.Reason("people", stone, 9)]
    assert why("paperweight") == [uses.Reason("told", None, 30), uses.Reason("people", stone, 5)]  # the thirty said it of the brick itself
    assert why("wall") == [uses.Reason("people", stone, 3), uses.Reason("made", stone)]
    along = lambda way: [r.kind for r in uses.why(memory, brick, memory.find("doorstop"), way)]
    assert along("text") == ["text", "like", "people"] and along("people") == ["people", "text", "like"]  # what it was found by first
    assert [r.kind for r in uses.why(memory, brick, memory.find("wall"), "traits")] == ["made", "people"]


def test_that_it_looks_like_the_object_is_a_reason_when_it_clearly_does(seen):
    memory = seen(brick=[1.0, 0.0], wall=[4.0, 3.0], doorstop=[3.0, 10.0])
    why = lambda thing: [r.kind for r in uses.why(memory, memory.find("brick"), memory.find(thing))]
    assert memory.looks(memory.find("brick"), memory.find("wall")) > uses.ALIKE > memory.looks(memory.find("brick"), memory.find("doorstop")) > 0
    assert why("wall") == ["people", "looks", "made"] and why("doorstop") == ["text", "like", "people"]


def test_the_judge_finds_the_usual_use_less_original(memory):
    brick = memory.find("brick")
    assert judge.new(memory, brick, "build a wall") < judge.new(memory, brick, "a dog hat")


def test_the_judge_weighs_what_the_idea_means_and_how_it_goes_with_the_object(memory, monkeypatch):
    brick, wall = memory.find("brick"), memory.find("wall")
    signs, meaning = judge.signs(memory, brick, "wall")
    assert meaning == memory.vector(wall) and signs["goes"] == math.log(0.603)  # six in ten think of a wall
    assert signs["near"] == pytest.approx(memory.near(brick, wall)) and signs["fits"] == pytest.approx(memory.fits(brick, wall))
    assert signs["common"] == 3 and signs["solid"] == 4.5 and signs["much"] == math.log1p(1)
    mark = {"start": 0.5, "signs": dict.fromkeys(signs, 0.0) | {"near": 2.0}, "meaning": [1.0, 0, 0, 0, 0]}
    monkeypatch.setitem(memory.about, "new", mark)
    assert judge.new(memory, brick, "wall") == pytest.approx(0.5 + 2 * memory.near(brick, wall) + memory.vector(wall)[0])


def test_the_judge_knows_what_the_object_is_for(memory):
    brick = memory.find("brick")
    assert len(judge.known(memory, brick)) == 3  # to build a wall, and the two things people name first
    known = lambda idea: judge.signs(memory, brick, idea)[0]["known"]
    assert known("build") == pytest.approx(1) and known("wall") > known("cake")
    assert judge.signs(memory, memory.find("cake"), "wall")[0]["known"] == 0  # nobody says what a cake is for


def test_an_idea_of_unknown_words_is_judged_by_how_much_is_said(memory):
    signs, meaning = judge.signs(memory, memory.find("brick"), "of the blorb zorp")
    assert not any(meaning) and signs["much"] == math.log1p(2) and signs["near"] == signs["looks"] == signs["known"] == signs["fits"] == 0
    assert judge.new(memory, memory.find("brick"), "of the") < judge.new(memory, memory.find("brick"), "blorb zorp frob")


# ---- likenesses


@pytest.fixture
def memory_of_trains(likeness_file):
    return Memory(likeness_file)


SENSE = Mind(reach=10**9, strict=0.75, hold=0.5)


def compare(memory, quality, topic=None, mind=SENSE, **more):
    return [x.thing for x in liken.imagine(memory, memory.find(quality), memory.find(topic) if topic else None, mind, **more)]


def come(memory, quality, topic=None):
    """What comes to mind along any way."""
    fields = liken.fields(memory, memory.find(quality), memory.find(topic) if topic else None)
    return {memory.texts[t] for field in fields.values() for t in field}


def test_of_what_makes_sense_the_farthest_from_the_topic_is_said_first(memory_of_trains):
    assert compare(memory_of_trains, "slow") == ["tram", "snail"]  # the surest
    assert compare(memory_of_trains, "slow", "train") == ["snail", "tram"]
    assert compare(memory_of_trains, "slow", cut=["value"]) == ["snail", "tram"]  # what comes to mind first, the snail being nearer to slow


def test_what_makes_no_sense_is_not_said_however_far_it_is(memory_of_trains):
    slow, train, cake, tram = (memory_of_trains.find(w) for w in ("slow", "train", "cake", "tram"))
    assert liken.far(memory_of_trains, train, cake) > liken.far(memory_of_trains, train, tram)
    assert liken.works(memory_of_trains, slow, cake) < SENSE.strict < liken.works(memory_of_trains, slow, tram)
    assert "cake" in come(memory_of_trains, "slow", "train") and "cake" not in compare(memory_of_trains, "slow", "train")
    assert "cake" in compare(memory_of_trains, "slow", "train", replace(SENSE, hold=0.0), cut=["judge"])


def test_what_is_a_kind_of_the_topic_or_not_to_be_said_is_no_likeness(memory_of_trains):
    # all of them are tied to slowness as strongly as can be: an attribute, a person by age and kin, and a word that is a noun in the dictionary alone
    assert not {"speed", "granny", "wetter"} & come(memory_of_trains, "slow") and "night train" in come(memory_of_trains, "slow")
    assert not {"train", "night train"} & come(memory_of_trains, "slow", "train")
    assert min(UNSAID) not in GRAMMAR and UNSAID.isdisjoint(memory_of_trains.texts[t] for t in liken.nameable(memory_of_trains))


def test_the_topic_in_one_word_with_another_is_a_kind_of_it(likeness_file, alter):
    row = "insert into word select max(id) + 1, ?, 1, 6, 3, 4.5, (select vec from word where text = 'cake') from word"
    memory = Memory(alter(likeness_file, (row, ("night",)), (row, ("nighttrain",)), "insert into thing select id, 1, 0, 0, 0 from word where text = 'nighttrain'"))
    assert "nighttrain" in come(memory, "slow") and "nighttrain" not in come(memory, "slow", "train")


def test_the_quality_itself_is_no_answer(memory_of_trains):
    assert "snail" in come(memory_of_trains, "slow") and not {"snail", "snail mail"} & come(memory_of_trains, "snail")


def test_only_nouns_that_may_be_said_are_named(likeness_file, alter, monkeypatch):
    monkeypatch.setattr(liken, "UNSAID", frozenset({"cake"}))
    memory = Memory(alter(likeness_file, "update word set noun = 0.1 where text = 'snail'"))
    assert not {"snail", "cake"} & come(memory, "slow") and "bread" in come(memory, "slow")


def test_a_way_to_a_likeness_brings_only_so_many_things_to_mind(memory_of_trains, monkeypatch):
    monkeypatch.setattr(liken, "WIDE", 3)
    ways = liken.fields(memory_of_trains, memory_of_trains.find("slow"), memory_of_trains.find("train"))
    assert [len(field) for field in ways.values()] == [3, 3]


TIE = "insert or replace into edge select ?, a.id, b.id, ? from word a, word b where a.text = ? and b.text = ?"


@pytest.mark.parametrize("cue, kind, ends, w, count", [
    ("recalls", "assoc", ("hat", "slow"), 0.4, 0.4), ("known", "prop", ("hat", "slow"), 0.4, 0.4),
    ("texts", "as", ("slow", "hat"), 40, 40 / math.sqrt(liken.ANYWAY + 40)), ("likened", "sim", ("train", "hat"), 40, 40 / math.sqrt(liken.ANYWAY + 40)),
])
def test_whatever_ties_a_thing_to_the_quality_or_the_topic_brings_it_to_mind_along_both_ways(likeness_file, alter, cue, kind, ends, w, count):
    same = "update word set vec = (select vec from word where text = 'cap') where text = 'hat'"
    memory = Memory(alter(likeness_file, same, "delete from edge where kind = 'assoc'", (TIE, (kind, w, *ends))))
    ways = {name: field[memory.find("hat")] / field[memory.find("cap")] for name, field in liken.fields(memory, memory.find("slow"), memory.find("train")).items()}
    # they mean the same, and only the tie sets them apart
    assert ways == pytest.approx({way: (1 + count / liken.NEVER[cue]) ** liken.COMES[way][cue] for way in ("quality", "topic")}) and min(ways.values()) > 1.05


def test_what_people_liken_all_kinds_of_things_to_comes_to_mind_the_sooner_along_both_ways(likeness_file, alter):
    same = "update word set vec = (select vec from word where text = 'cap') where text = 'hat'"
    often = "update thing set popular = 500 where word = (select id from word where text = 'hat')"
    memory = Memory(alter(likeness_file, same, "delete from edge where kind = 'assoc'", often))
    hat, cap = memory.find("hat"), memory.find("cap")
    ways = {way: field[hat] / field[cap] for way, field in liken.fields(memory, memory.find("slow"), memory.find("train")).items()}
    assert ways == pytest.approx({way: 501 ** liken.COMES[way]["popular"] for way in ("quality", "topic")})


def test_what_texts_liken_the_topic_to_counts_and_what_they_liken_topics_much_like_it_to(likeness_file, alter):
    """A tram is much like a train, a cake and a house are not."""
    memory = Memory(alter(likeness_file, (TIE, ("sim", 50, "tram", "hat")), (TIE, ("sim", 50, "tram", "anvil")), (TIE, ("sim", 50, "cake", "cap"))))
    train = memory.find("train")
    likened = {memory.texts[t]: n * math.sqrt(liken.ANYWAY + liken.texts(memory, t, "sim")) for t, n in liken.likened(memory, train).items()}
    assert likened["stone"] == pytest.approx(20, rel=1e-3) and likened["hat"] == pytest.approx(50, rel=1e-3) and likened["cap"] < 0.01  # the house is likened to a stone 5,000 times
    assert likened["anvil"] == pytest.approx(201 * 51 - 1, rel=1e-3)  # both say so
    topic = liken.fields(memory, memory.find("slow"), train)["topic"]
    assert topic[memory.find("anvil")] > topic[memory.find("hat")] > 2 * topic[memory.find("stone")]


def test_what_is_a_little_near_or_often_reminded_of_comes_to_mind_the_sooner(memory_of_trains):
    ways = liken.fields(memory_of_trains, memory_of_trains.find("slow"), memory_of_trains.find("train"))
    quality, topic = ({memory_of_trains.texts[t]: x for t, x in ways[way].items()} for way in ("quality", "topic"))
    assert quality["snail mail"] > 2 * quality["cake"] and topic["snail mail"] == topic["cake"]  # the one is a little near to "slow", and only the way from the quality goes by that
    assert quality["cap"] > quality["hat"] and topic["cap"] > topic["hat"]  # more words remind of a cap


def test_what_kinds_of_thing_and_of_quality_go_together_tells_too_whether_a_likeness_makes_sense(memory_of_trains, monkeypatch):
    slow, tram = memory_of_trains.find("slow"), memory_of_trains.find("tram")
    mark, before = memory_of_trains.about["sense"], liken.works(memory_of_trains, slow, tram)
    plain = mark["start"] + math.fsum(mark["signs"][k] * x for k, x in liken.clues(memory_of_trains, slow, tram).items())
    assert before == pytest.approx(soft(plain))
    monkeypatch.setitem(memory_of_trains.about, "sense", mark | {"pairs": [[0.0] * 5, [0.0] * 5, [0.0] * 5, [0, 0, 0, -3.0, 0], [0.0] * 5]})
    judge.mark.cache_clear()
    both = memory_of_trains.vector(slow)[3] * memory_of_trains.vector(tram)[3]
    assert both < 0 and liken.works(memory_of_trains, slow, tram) == pytest.approx(soft(plain - 3 * both))


def test_without_a_topic_the_surest_is_said_first_and_not_what_comes_to_mind_first(likeness_file, alter):
    memory = Memory(alter(likeness_file, "insert into edge select 'assoc', a.id, b.id, 9000 from word a, word b where a.text = 'stone' and b.text = 'snail'"))
    assert compare(memory, "slow") == ["tram", "snail"] == compare(memory, "slow", cut=["value"])[::-1]


def test_people_start_to_look_from_the_quality_or_from_the_topic(memory_of_trains):
    slow, train = memory_of_trains.find("slow"), memory_of_trains.find("train")
    first = {liken.imagine(memory_of_trains, slow, train, Mind(strict=0.0), 1, random.Random(n))[0].way for n in range(20)}
    assert first == {"quality", "topic"}


def test_what_stands_for_everything_says_little_of_one_quality(memory_of_trains):
    stone, devil = (memory_of_trains.find(w) for w in ("stone", "devil"))
    hard = memory_of_trains.find("hard")
    assert memory_of_trains.out("as", hard)[stone] == memory_of_trains.out("as", hard)[devil] == 80
    texts = liken.told(memory_of_trains, hard)["texts"]
    assert texts[stone] > 3 * texts[devil] and liken.texts(memory_of_trains, devil) == 5980
    assert liken.often(memory_of_trains, hard, stone) > liken.often(memory_of_trains, hard, devil) > 0
    assert liken.works(memory_of_trains, hard, stone) > liken.works(memory_of_trains, hard, devil)


def test_what_merely_goes_with_the_quality_does_not_have_it(likeness_file, alter):
    before = Memory(likeness_file)
    slow, snail = before.find("slow"), before.find("snail")
    sure, close = liken.works(before, slow, snail), liken.clues(before, slow, snail)["close"]
    memory = Memory(alter(likeness_file, "update word set vec = (select vec from word where text = 'slow') where text = 'snail'"))  # as near as an opposite is
    assert close == 0 < liken.clues(memory, slow, snail)["close"] and liken.works(memory, slow, snail) < sure / 2


def test_what_texts_call_so_oftener_than_chance_has_the_quality_the_sooner(memory_of_trains):
    slow, tram, cake, stone = (memory_of_trains.find(w) for w in ("slow", "tram", "cake", "stone"))
    often = lambda thing: liken.often(memory_of_trains, slow, thing)
    chance = (80 + 80 + 900) * 80 / memory_of_trains.compared
    assert often(tram) == pytest.approx(math.log(80.5 / (chance + 0.5))) and often(cake) == 0  # no text says anything of a cake
    assert often(stone) < 0  # texts speak of stones, and never say that they are slow


def test_what_has_the_opposite_quality_does_not_have_it(likeness_file, alter):
    before = Memory(likeness_file)
    slow, snail, train = (before.find(w) for w in ("slow", "snail", "train"))
    assert liken.clues(before, slow, snail)["rather"] == liken.clues(before, slow, snail)["said"]  # nothing is known to be the opposite
    memory = Memory(alter(
        likeness_file, "insert into word select max(id) + 1, 'fast', 0, 0, 3, 4.5, (select vec from word where text = 'train') from word",
        "insert into edge select 'anti', a.id, b.id, 1 from word a, word b where a.text = 'slow' and b.text = 'fast'",
        "insert into edge select 'as', a.id, b.id, 80 from word a, word b where a.text = 'fast' and b.text = 'snail'",
    ))
    now, tram = liken.clues(memory, slow, snail), memory.find("tram")
    assert now["rather"] == pytest.approx(now["said"] - liken.often(memory, memory.find("fast"), snail)) and now["rather"] < now["said"]
    assert liken.clues(memory, slow, tram)["nearer"] == pytest.approx(memory.near(slow, tram) - memory.near(train, tram))
    assert liken.works(memory, slow, snail) < liken.works(before, slow, snail) and liken.works(memory, slow, tram) < liken.works(before, slow, tram)


def test_a_likeness_has_reasons_and_what_nobody_ties_to_the_quality_has_none(memory_of_trains):
    why = lambda thing, topic="train": liken.why(memory_of_trains, memory_of_trains.find("slow"), memory_of_trains.find(topic) if topic else None, memory_of_trains.find(thing))
    assert why("snail") == {"texts": 80, "likened": 12, "near": pytest.approx(0.298, abs=0.001)}
    assert why("tram") == {"texts": 80, "known": 0.6, "recalls": 0.5}  # its meaning is farther from slow than most
    assert why("anvil")["likened"] == 200 and "likened" not in why("anvil", "cake") and "likened" not in why("anvil", None)
    assert why("cake") == {}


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
    far, even, close = (free.farness(memory, brick, g) for g in (-3, 0, 3))
    assert far > even > close  # a brick leads to a wall more than to a house, and means more nearly the same


def test_a_word_nobody_was_asked_about_brings_to_mind_what_means_nearly_the_same(memory):
    asked = {a for a, in memory.db.execute("select a from edge where kind = 'assoc'")}
    never = memory.find("stone")
    assert never not in asked and memory.find("brick") in asked
    field = free.by_meaning(memory, never)
    assert sum(field.values()) == pytest.approx(1) and never not in field
    best = max(field, key=lambda w: memory.reminders[w] * math.exp(free.CLOSE * memory.near(never, w)))
    assert max(field, key=field.get) == best
    assert free.links(memory, never).keys() >= field.keys()
    assert free.links(memory, memory.find("brick")) == free.told(memory, memory.find("brick"))


def test_a_link_counts_less_when_it_runs_the_other_way(memory):
    bread, cheese = memory.find("bread"), memory.find("cheese")  # bread makes people think of cheese, and nobody was asked about cheese
    assert free.told(memory, bread)[cheese] == pytest.approx(0.2) and free.told(memory, cheese)[bread] == pytest.approx(0.1)


def test_only_the_nearest_words_come_to_mind_by_meaning(memory, monkeypatch):
    stone = memory.find("stone")
    whole = free.by_meaning(memory, stone)
    free.by_meaning.cache_clear()
    monkeypatch.setattr(free, "FEW", 2)
    assert list(free.by_meaning(memory, stone)) == sorted(whole, key=whole.get, reverse=True)[:2]
    free.by_meaning.cache_clear()


def test_everybody_has_a_memory_of_their_own_and_takes_it_along():
    """One thing is twice as strong as the other, and who follows the strongest says it unless their own memory turns it round."""
    ways, crowd = task({"a": {1: 2, 2: 1}}), [person(random.Random(n)) for n in range(3000)]
    first = [said(think(ways, replace(p, gain=1.0), 1))[0] for p in crowd]
    apart = statistics.NormalDist(0, math.sqrt(2) * OWN)  # by how much two things of one person differ
    assert first.count(2) / 3000 == pytest.approx(apart.cdf(-math.log(2)), abs=0.02)
    assert first == [said(think(ways, replace(p, gain=1.0), 1))[0] for p in crowd]
    known = nature(random.Random(1))
    one, two = (person(random.Random(n), known) for n in (2, 3))
    assert one.own[7] == two.own[7] != person(random.Random(2)).own[7] and one.gain != two.gain


def test_somebody_met_twice_is_a_little_like_before():
    rng, pairs = random.Random(0), []
    for _ in range(4000):
        known = nature(rng)
        pairs.append([math.log(person(rng, known).gain) for _ in range(2)])
    assert statistics.correlation(*zip(*pairs)) == pytest.approx(SHARED, abs=0.05)
    alone = [math.log(person(rng).gain) for _ in range(4000)]
    assert statistics.stdev(alone) == pytest.approx(statistics.stdev(a for a, _ in pairs), abs=0.02)


def test_people_stay_within_reason_and_a_seed_is_a_person():
    crowd = [person(random.Random(n)) for n in range(500)]
    assert all(1 <= p.reach <= MOST and 0.1 <= p.strict <= 0.9 and 0 <= p.hold <= 1 and p.gain > 0 for p in crowd)
    assert person(random.Random(3)) == crowd[3]
    assert len({(p.gain, p.reach, p.strict, p.hold) for p in crowd}) == 500 == len({p.own[1] for p in crowd})


# ---- the memory


def test_words_are_found_in_their_other_spellings(memory):
    assert memory.texts[memory.find("Door Stop")] == memory.texts[memory.find("doorstops")] == "doorstop"
    assert memory.find("nothing") is None


def test_the_lists_made_by_hand_hold_words_and_no_remarks():
    english, in_korean = lambda w: w == w.strip() and not set(w.lower()) - set("abcdefghijklmnopqrstuvwxyz -'"), lambda w: all("가" <= letter <= "힣" for letter in w)
    for words in (UNSAID, PERSONS, PEOPLES):
        assert words and all(english(w) and w == w.lower() for w in words)
    for words in (UNSAID_KO, PERSONS_KO):
        assert words and all(map(in_korean, words))
    for words in (NO_OBJECTS, LANDS):  # by their names in both languages, because the English word may be a thing as well
        assert any(map(english, words)) and any(map(in_korean, words)) and all(english(w) or in_korean(w) for w in words)
    assert {"skin", "corpse", "cancer", "손"} <= NO_OBJECTS and {"China", "france", "중국"} <= LANDS and "china" not in LANDS and {w for w in LANDS if w != w.lower()} == {"China", "Turkey"}
    assert PEOPLES <= UNSAID and PEOPLES <= PERSONS and {"crew", "crowd"} <= PERSONS - UNSAID and "사람" in PERSONS_KO
    assert {"shit", "suicide", "holocaust"} <= UNSAID - PERSONS


@pytest.mark.parametrize("verb, going_on, over", [
    ("burn", "burning", "burned"), ("dance", "dancing", "danced"), ("break", "breaking", "broken"), ("stop", "stopping", "stopped"),
    ("cry", "crying", "cried"), ("fly", "flying", "flown"), ("sink", "sinking", "sunk"),
])
def test_how_a_verb_is_written_before_a_noun(verb, going_on, over):
    assert going_on in participles(verb, True) and over in participles(verb, False)
    assert "breaked" not in participles("break", False)


def test_a_missing_memory_is_said_so(tmp_path):
    with pytest.raises(FileNotFoundError):
        Memory(tmp_path / "none.sqlite")
