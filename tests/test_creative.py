"""Creative thinking on a memory small enough to check by hand."""

import math
import random
import statistics

import pytest

from brain.calc.creative import apart, free, judge, liken, link, uses
from brain.calc.creative.memory import Memory
from brain.calc.creative.people import MOST, SHARED, nature, person
from brain.calc.creative.think import Mind, Task, think
from brain.calc.creative.words import GRAMMAR, UNSAID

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


def test_a_way_is_left_when_it_brings_less_than_the_turns_did_on_average():
    worth = {1: 0.9, 2: 0.5, 3: 0.4, 4: 0.8, 5: 0.75, 6: 0.3}
    ways = task({"a": {1: 1, 2: 1, 3: 1}, "b": {4: 1, 5: 1, 6: 1}}, worth.get)
    assert said(think(ways, IDEAL)) == [1, 2, 4, 5, 6, 3]  # 5 beats the average 0.733 of the turns before it, 6 does not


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
    assert said(think(ways, IDEAL)) == [1, 2, 4, 3]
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


def test_a_weak_search_has_turns_that_bring_nothing_and_no_other_ideas():
    ways = task({"a": {n: 1 for n in range(1, 40)}, "b": {n: 1 for n in range(40, 80)}}, lambda w: 1 / w)
    whole, weak = (think(ways, Mind(reach=10**9, strict=0), 20, blank=blank) for blank in (0.0, 0.25))
    assert (len(whole), len(weak)) == (20, 15)
    assert said(weak) == said(whole)[:15] and weak[-1].time > whole[14].time
    crowd = [len(think(ways, Mind(strict=0), 20, random.Random(n), blank=0.25)) for n in range(400)]
    assert statistics.fmean(crowd) == pytest.approx(15, abs=0.3)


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


def test_a_use_has_to_work_and_the_best_of_what_works_is_said(memory, monkeypatch):
    brick = memory.find("brick")
    monkeypatch.setattr(uses, "works", lambda m, object, thing: float(m.texts[thing] != "hat"))
    monkeypatch.setattr(uses, "worth", lambda m, object, thing, new: {"hat": 0.9, "paperweight": 0.8}.get(m.texts[thing], 0.1))
    ideas = uses.imagine(memory, brick, IDEAL)
    assert "hat" not in [i.thing for i in ideas]
    assert next(i.thing for i in ideas if i.way == "people") == "paperweight"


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


def test_a_count_grows_into_strength_less_and_less_and_one_way_helps_the_other(memory):
    brick = memory.find("brick")
    ways, field = {way: find(memory, brick) for way, find in uses.FINDERS.items()}, uses.fields(memory, brick)
    for way, other in (("text", "people"), ("people", "text")):
        strong = lambda t: ways[way][t] ** uses.OFTEN * (ways[other].get(t, 0.0) + uses.NEVER[other]) ** uses.OTHER / (1 + memory.usual[t]) ** uses.FAN
        assert field[way] and field[way] == {t: pytest.approx(strong(t)) for t in field[way]}
    assert set(field["traits"].items()) <= set(ways["traits"].items())


def test_what_people_turn_anything_into_may_do_for_this_object_too(memory):
    hat, stone, anvil = (memory.find(w) for w in ("hat", "stone", "anvil"))
    assert memory.turned[anvil] == memory.served("people", stone)[anvil] == 90
    assert uses.broad(memory, hat)[anvil] == 90 and uses.fields(memory, hat)["broad"][anvil] == pytest.approx(90**uses.ANY)
    assert anvil not in uses.broad(memory, stone)  # only the stone was ever turned into one, and its own answers are not told
    assert [(r.kind, r.n) for r in uses.why(memory, hat, anvil, "broad")][:1] == [("broad", 90)]
    assert "broad" not in {r.kind for r in uses.why(memory, hat, anvil, "people")}


def test_without_newness_an_idea_is_worth_as_much_as_it_works(memory):
    brick, anvil, house = (memory.find(w) for w in ("brick", "anvil", "house"))
    new = lambda t: uses.clues(memory, brick, t)["new"]
    assert (uses.worth(memory, brick, anvil) > uses.worth(memory, brick, anvil, new=False)) == (new(anvil) > 0)
    assert (uses.worth(memory, brick, house) > uses.worth(memory, brick, house, new=False)) == (new(house) > 0)
    plain = [i.thing for i in uses.imagine(memory, brick, IDEAL, cut=("new",))]
    assert plain != [i.thing for i in uses.imagine(memory, brick, IDEAL)]


def test_things_are_alike_when_they_mean_the_same_or_did_the_same_jobs(memory):
    brick, stone, bread, hat = (memory.find(w) for w in ("brick", "stone", "bread", "hat"))
    jobs = memory.jobs(brick)
    assert jobs[stone] > 0 and jobs[bread] > 0 and hat not in jobs  # only the hat never held a door open
    weight = uses.likest(memory, brick, "text")
    assert weight[stone] > weight[bread] > 0
    assert weight[bread] / weight[hat] == pytest.approx(math.exp(uses.LIKE * (memory.near(brick, bread) + jobs[bread] - memory.near(brick, hat))))
    assert math.fsum(weight.values()) == pytest.approx(1.0)
    assert memory.jobs(memory.find("swiss")) == {}


def test_a_kind_of_the_object_is_no_new_use(memory):
    word = {"hat": 1, "cowboy hat": 2, "chat": 3, "lightbulb": 4, "bulb": 5, "sandbox": 6, "box": 7, "sand": 8, "hats": 9}
    names = type("Names", (), {"texts": {i: w for w, i in word.items()}, "ids": word})
    itself = lambda object, thing: uses.itself(names, word[object], word[thing])
    assert itself("hat", "cowboy hat") and itself("box", "sandbox") and itself("lightbulb", "bulb") and itself("hat", "hats") and itself("hat", "hat")
    assert not itself("hat", "chat") and not itself("sandbox", "sand") and not itself("bulb", "box")


def test_a_thing_with_a_common_word_needs_more_to_speak_for_it(memory):
    brick, doorstop = memory.find("brick"), memory.find("doorstop")
    rare = uses.works(memory, brick, doorstop)
    memory.freq[doorstop] = 6.0
    uses.clues.cache_clear()
    assert uses.works(memory, brick, doorstop) < rare


def test_only_a_thing_larger_than_the_object_has_its_size_held_against_it(memory):
    hat, wall = memory.find("hat"), memory.find("wall")
    assert uses.clues(memory, hat, wall)["larger"] > 0
    assert uses.clues(memory, wall, hat)["larger"] == 0


def test_what_has_what_it_takes_serves_better(memory):
    doorstop, able = memory.find("doorstop"), lambda w: uses.clues(memory, memory.find(w), memory.find("doorstop"))["able"]
    assert able("hammer") > able("house") > able("cake")
    assert able("hammer") == pytest.approx(-0.5 + math.sumprod(memory.takes(doorstop)[1], memory.vector(memory.find("hammer"))))
    assert uses.clues(memory, memory.find("brick"), memory.find("dog"))["able"] == 0.0  # nobody knows what that takes


def test_an_idea_says_what_brought_it_to_mind(memory):
    brick, stone = memory.find("brick"), memory.find("stone")
    why = lambda thing: uses.why(memory, brick, memory.find(thing))
    assert why("doorstop") == [uses.Reason("text", None, 7), uses.Reason("like", stone, 5), uses.Reason("people", stone, 9)]
    assert why("paperweight") == [uses.Reason("people", stone, 5)]  # not the thirty who said it of the brick
    assert why("wall") == [uses.Reason("people", stone, 3), uses.Reason("made", stone)]
    along = lambda way: [r.kind for r in uses.why(memory, brick, memory.find("doorstop"), way)]
    assert along("text") == ["text", "like", "people"] and along("people") == ["people", "text", "like"]  # what it was found by first
    assert [r.kind for r in uses.why(memory, brick, memory.find("wall"), "traits")] == ["made", "people"]


def test_the_judge_finds_the_usual_use_less_original(memory):
    brick = memory.find("brick")
    assert judge.new(memory, brick, "build a wall") < judge.new(memory, brick, "a dog hat")


def test_the_judge_tells_whether_an_idea_was_meant_for_the_object(memory):
    brick = memory.find("brick")
    assert judge.suits(memory, brick, "build a wall") > judge.suits(memory, brick, "eat bread")
    assert judge.suits(memory, brick, "of the") == 0.0


# ---- likenesses


@pytest.fixture
def memory_of_trains(likeness_file):
    return Memory(likeness_file)


def compare(memory, quality, topic=None, **more):
    return [x.thing for x in liken.imagine(memory, memory.find(quality), memory.find(topic) if topic else None, IDEAL, **more)]


def test_of_what_goes_with_the_quality_the_farthest_from_the_topic_is_said_first(memory_of_trains):
    assert compare(memory_of_trains, "slow", enough=2) == ["tram", "snail"]
    assert compare(memory_of_trains, "slow", "train", enough=2) == ["snail", "tram"]
    assert compare(memory_of_trains, "slow", "train", enough=2, cut=["value"]) == ["tram", "snail"]  # the strongest link


def test_what_is_a_kind_of_the_topic_or_not_to_be_said_is_no_likeness(memory_of_trains):
    slow, train = memory_of_trains.find("slow"), memory_of_trains.find("train")
    comes = lambda topic: {memory_of_trains.texts[t] for field in liken.fields(memory_of_trains, slow, topic).values() for t in field}
    # all of them are tied to slowness as strongly as can be: an attribute, a person by age and kin, and a word that is a noun in the dictionary alone
    assert not {"speed", "granny", "wetter"} & comes(None) and "night train" in comes(None)
    assert not {"train", "night train"} & comes(train)
    assert min(UNSAID) not in GRAMMAR and UNSAID.isdisjoint(memory_of_trains.texts[t] for t in liken.nameable(memory_of_trains))


def test_what_stands_for_everything_says_little_of_one_quality(memory_of_trains):
    stone, devil = (memory_of_trains.find(w) for w in ("stone", "devil"))
    hard = memory_of_trains.find("hard")
    assert memory_of_trains.out("as", hard)[stone] == memory_of_trains.out("as", hard)[devil] == 80
    assert liken.compared(memory_of_trains, hard)[stone] > 3 * liken.compared(memory_of_trains, hard)[devil]
    assert liken.works(memory_of_trains, hard, stone) > liken.works(memory_of_trains, hard, devil)


def test_a_name_of_two_words_does_not_come_to_mind_by_meaning_alone(memory_of_trains):
    slow, snail, mail = (memory_of_trains.find(w) for w in ("slow", "snail", "snail mail"))
    assert memory_of_trains.near(slow, snail) == memory_of_trains.near(slow, mail)
    ways = liken.fields(memory_of_trains, slow)
    assert snail in ways["near"] and mail not in ways["near"]
    assert memory_of_trains.find("night train") in ways["said"]  # it does when people say so


def test_a_likeness_has_reasons_and_what_nobody_ties_to_the_quality_has_none(memory_of_trains):
    why = lambda thing: liken.why(memory_of_trains, memory_of_trains.find("slow"), memory_of_trains.find(thing))
    assert {k: v for k, v in why("snail").items() if k != "near"} == {"books": 80, "makes": 0.05}
    assert why("tram") == {"books": 80, "known": 0.6, "recalls": 0.5, "makes": 0.3}  # its meaning is farther from slow than most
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
    assert len(set(crowd)) == 500


# ---- the memory


def test_words_are_found_in_their_other_spellings(memory):
    assert memory.texts[memory.find("Door Stop")] == memory.texts[memory.find("doorstops")] == "doorstop"
    assert memory.find("nothing") is None


def test_a_missing_memory_is_said_so(tmp_path):
    with pytest.raises(FileNotFoundError):
        Memory(tmp_path / "none.sqlite")
