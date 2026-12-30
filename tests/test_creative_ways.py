"""What if something were done in another way, what one needs a thing for, and why on any day somebody does something, on the small world of `conftest.py`."""

import random
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

import count_needs

from brain.calc.creative import kinds, needed, stage, ways
from brain.calc.creative.memory import Memory

KNOWN = [  # what people need things for, do something for, and do before and after it
    ("needs", "umbrella", "walk in the desert", 3), ("needs", "bicycle", "ride to the castle", 3), ("aims", "howl", "steal honey", 3), ("then", "howl", "sleep in the closet", 3), ("led", "howl", "open the closet", 3),
    ("leisure", "", "ride a bicycle", 3), ("lack", "sleep", "nightmare", 0.5), ("does", "cat", "howl", 5),
]
SLOTS = {  # what the frames of each table may ask for
    "if_only": {"new_them", "act", "doing", "who"}, "if_only_food": {"new_them"}, "if_no_other": {"them", "act"}, "if_together": {"act", "doing", "who", "did"}, "if_loud": set(), "if_shaking": set(), "if_still": set(),
    "if_runs_out": {"them"}, "if_instead": {"them", "old_them", "old_name"}, "if_ruled": {"rulers", "ruler", "name", "place"}, "if_ruler_does": {"act", "doing"}, "if_ruler_likes": {"them"},
    "if_possible": {"act", "doing", "done", "them"}, "if_kept": {"done", "them"}, "if_traded": {"them"}, "if_there": {"them", "one"}, "if_there_does": {"them", "act", "doing"},
    "if_up_price": {"them", "one", "use", "single"}, "if_down_price": {"them"}, "if_up_pay": set(), "if_up_pay_other": {"other"}, "if_down_pay": set(), "if_up_life": set(), "if_up_life_other": {"other"},
    "if_down_life": set(), "if_up_free": set(), "if_up_free_other": {"other"}, "if_down_free": set(), "if_up_thing": {"them"}, "if_down_thing": {"them"}, "if_up_people": set(), "if_down_people": set(),
    "if_missed": {"act", "doing", "them"}, "if_lacking": {"effect"}, "if_spared": {"act", "other"},
}


@pytest.fixture
def world(world_file, alter):
    return Memory(alter(world_file, *(("insert into deed values (?, ?, ?, ?)", row) for row in KNOWN)))


def made(world, kind, cue, seeds=(1,)):
    out = {}
    for seed in seeds:
        for m in kinds.MAKERS[kind](world, cue, random.Random(seed)):
            out.setdefault(m.way, set()).add(m.text)
    return out


# ---- how a question is read


@pytest.mark.parametrize("asked, how, who, verb, what, other", [
    ("What if people rode only bicycles?", "only", None, "ride", "bicycle", None), ("What if cats could only open umbrellas?", "only", "cat", "open", "umbrella", None),
    ("What if people opened nothing but umbrellas?", "only", None, "open", "umbrella", None), ("What if everybody howled at the same time?", "together", None, "howl", None, None),
    ("What if all cats howled at once?", "together", "cat", "howl", None, None), ("What if people used umbrellas instead of kites?", "instead", None, "", "umbrella", "kite"),
    ("What if umbrellas were replaced by kites?", "instead", None, "", "kite", "umbrella"), ("What if kites took the place of umbrellas?", "instead", None, "", "kite", "umbrella"),
    ("What if cats ruled the castle?", "ruled", "cat", "", "castle", None), ("What if hotels were run by cats?", "ruled", "cat", "", "hotel", None), ("What if elephants took over the castles?", "ruled", "elephant", "", "castle", None),
    ("What if nightmares could be folded?", "possible", None, "fold", "nightmare", None), ("What if aliens moved in next door?", "there", None, "", "alien", None), ("What if aliens really existed?", "there", None, "", "alien", None),
    ("What if the price of honey doubled?", "up", None, "", "honey", None), ("What if honey were twice as expensive?", "up", None, "", "honey", None), ("What if honey cost only half as much?", "down", None, "", "honey", None),
    ("What if people lived twice as long?", "up", None, "", None, None), ("What if we lived for a thousand years?", "up", None, "", None, None), ("What if the number of cats tripled?", "up", None, "", "cat", None),
])
def test_what_is_done_in_another_way(world, asked, how, who, verb, what, other):
    way, name = ways.read(world, asked), lambda i: None if i is None else world.texts[i]
    assert (way.how, name(way.who), name(way.what), name(way.other)) == (how, who, what, other) and (verb == way.verb or how == "instead")


@pytest.mark.parametrize("asked", [
    "What if there were only half as much honey?", "What if the moon were twice as big?", "What if nobody had umbrellas?", "What if cats could howl?", "What if people had only one eye?", "What if the moon were made of honey?",
    "What if the river ran backwards?", "What if umbrellas could be stolen?", "umbrella",
])
def test_what_the_other_readings_know_is_left_to_them(world, asked):
    assert ways.read(world, asked) is None


@pytest.mark.parametrize("asked, act", [("What if the price of honey doubled?", "price"), ("What if honey were twice as expensive?", "price"), ("What if we lived for a thousand years?", "life"), ("What if the number of cats tripled?", "")])
def test_of_what_there_is_more(world, asked, act):
    assert ways.read(world, asked).act == act


# ---- what follows


@pytest.mark.parametrize("key", [*SLOTS])
def test_every_frame_asks_only_for_what_there_is(key):
    frames = ways.said(key)
    assert frames and all(set(re.findall(r"\{(\w+)\}", words)) <= SLOTS[key] and ("would" in words or "could" in words) for _, words in frames)
    assert len({way for way, _ in frames}) == len(frames)


def test_every_table_of_the_ways_is_known_here():
    known = {key for key in stage.NAMES if key.startswith(tuple(key.rstrip("s") for key in SLOTS))}
    assert known <= set(SLOTS) | {"if_over"}


def test_who_does_one_thing_only_misses_the_others(world):
    ways_ = made(world, "whatif", "What if people opened only umbrellas?")
    assert "everybody would be tired of umbrellas by Friday" in ways_["tired of it"]


def test_all_do_it_at_once(world):
    got = made(world, "whatif", "What if everybody howled at the same time?")
    assert "all the windows would break" in got["windows"] and "a clock would tell everybody when to howl" in got["the sign"]
    assert got["then all"] == {"then everybody would sleep in the closet at the same time, too"} and "quake" not in got


def test_what_takes_the_place_of_something_is_needed_for_the_same(world):
    got = made(world, "whatif", "What if people used kites instead of umbrellas?")
    assert "people would need kites to walk in the desert" in got["needed for"] and "people would open kites" in got["done with"]
    assert "children would ask what umbrellas were for" in got["what for"] and "there would be kites in every closet" not in got.get("lies there", set())


def test_who_rules_does_what_they_always_did(world):
    got = made(world, "whatif", "What if cats ruled the castle?")
    assert "everybody would have to howl" in got["everybody must"] and "there would be a statue of a cat in every square" in got["statue"]


def test_what_becomes_possible_is_forbidden_and_done_by_mistake(world):
    got = made(world, "whatif", "What if nightmares could be folded?")
    assert "it would be forbidden to fold nightmare without asking" in got["forbidden now"] and "somebody would fold the wrong nightmare by mistake" in got["by mistake"]


def test_what_costs_more_is_kept_in_a_safe_and_a_long_life_needs_candles(world):
    dear, long = made(world, "whatif", "What if the price of umbrellas doubled?"), made(world, "whatif", "What if people lived twice as long?")
    assert "people would lock umbrellas up in a safe" in dear["safe"] and "every family would have only one umbrella" in dear["one each"]
    assert "birthday cakes would need twice as many candles" in long["candles too"] and "people would ride a bicycle at the age of a hundred and twenty" in long["at a hundred"]


# ---- what one needs a thing for


def test_nobody_can_do_any_more_what_takes_it(world):
    got = made(world, "whatif", "What if there were no more umbrellas?", range(8))
    once = made(world, "whatif", "What if there were no more umbrellas?")
    assert sum(any("walk in the desert" in text or "walking in the desert" in text for text in texts) for texts in once.values()) == needed.FRAMED
    assert "nobody could walk in the desert any more" in got["cannot"] and "there would be courses in walking in the desert without umbrellas" in got["lessons"]
    assert "there would be more nightmare" in made(world, "whatif", "What if nobody could sleep any more?")["more of it"]


@pytest.mark.parametrize("asked, spared", [("What if nobody needed umbrellas any more?", True), ("What if people no longer needed or wanted sleep?", True), ("What if there were no more umbrellas?", False), ("What if people needed umbrellas?", False)])
def test_whether_something_is_lost_or_only_not_needed(asked, spared):
    assert needed.spared(asked) is spared


def test_nobody_misses_what_nobody_needs(world):
    got = made(world, "whatif", "What if nobody needed umbrellas any more?")
    assert "people would finally have time to ride a bicycle" in got["time for"] and "a few people would still use umbrellas out of habit" in got["habit"]
    assert {"posters", "invented", "nobel", "dreamt of", "cannot"}.isdisjoint(got)


# ---- what makes somebody do something, and what comes after it


def test_what_goes_with_every_deed_says_nothing_of_this_one(world_file, alter):
    rows = [("then", f"deed {k}", "sleep", 1) for k in range(20)] + [("then", "howl", "sleep", 9), ("then", "howl", "open the closet", 1)]
    m = Memory(alter(world_file, *(("insert into deed values (?, ?, ?, ?)", row) for row in rows)))
    assert [b.act for b in needed.beside(m, "then", "howl")] == ["open the closet"]


def test_who_can_do_something_new_does_it_for_something(world):
    got = made(world, "whatif", "What if cats could howl?")
    assert "cats would howl to steal honey" in got["what for"] and "after howling, cats would sleep in the closet" in got["afterwards"]
    assert "nobody would buy bicycles any more" in made(world, "whatif", "What if everybody could ride to the castle?")["no need"]


def test_reasons_of_any_day_come_beside_the_strange_ones(world):
    got, never = made(world, "why", "The cats are howling. Why?"), made(world, "why", "The cats never ride to the castle. Why?")
    assert "they have opened the closet" in got["led"] and "they want to steal honey" in got["aims"] and "spell" in got
    assert "they have run out of bicycles" in never["run out"] and "they have lost their bicycles" in never["lost it"] and "led" not in never


# ---- the table of what people need, tools/count_needs.py


def test_what_people_told_is_put_plainly(world):
    told = [("PersonX opens the closet", "HinderedBy", "PersonX is out of honey"), ("PersonX opens the closet", "xNeed", "to buy an umbrella"), ("PersonX rides a bicycle", "xIntent", "to steal PersonY's honey"),
            ("PersonX rides a bicycle", "xEffect", "PersonX sleeps"), ("PersonX whispers", "xIntent", "to sleep"), ("PersonX howls", "xEffect", "opens the closet and flowing"), ("PersonX howls", "xWant", "none of it")]
    got = count_needs.count(told, count_needs.Plain(world))
    assert got["needs", "honey"] == {"open the closet": 1} and got["needs", "umbrella"] == {"open the closet": 1}
    assert got["aims", "whisper"] == {"sleep": 1} and got["then", "ride bicycle"] == {"sleep": 1} == got["then", "ride"] and got["led", "sleep"] == {"ride a bicycle": 1}
    assert ("aims", "ride") not in got and ("then", "howl") not in got  # done to somebody, or said in broken words


def test_what_follows_a_deed_is_kept_for_things_of_the_same_sort(world):
    plain = count_needs.Plain(world)
    assert plain.keys("steal a bicycle") == ("steal bicycle", "steal #6", "steal") and plain.keys("howl") == ("howl",)
    assert plain.of_any("steal a bicycle", "ride the bicycle to the castle") == "ride the # to the castle" and plain.of_any("steal a bicycle", "count the bicycles") == "count the #s"
    assert plain.of_any("steal a bicycle", "sleep") == "sleep" and plain.of_any("steal a bicycle", "fold the bicycle umbrella") is None  # there it only tells what sort of umbrella it is


@pytest.mark.parametrize("act, so", [("ride a bicycle", True), ("take a hot bath", True), ("watch the parade", True), ("take the stairs", False), ("walk to work", False), ("find their seat", False), ("sit", False)])
def test_what_is_only_on_the_way_to_fun_is_no_pastime(act, so):
    assert count_needs.pastime(act) is so


def test_the_table_of_needs_says_whose_it_is_and_holds_no_harm():
    text = (REPO / "brain/data/creative/needs.tsv").read_text(encoding="utf-8")
    assert "ATOMIC 2020" in text and "CC-BY" in text
    rows = [line.split("\t") for line in text.splitlines() if not line.startswith("#")]
    assert {kind for kind, *_ in rows} == {"needs", "aims", "then", "led", "leisure", "feels", "felt", "moves"} and all(told and all(x.rpartition(":")[2].isdigit() for x in told) for _, _, *told in rows)
    assert all(count_needs.pastime(x.rpartition(":")[0]) for kind, _, *told in rows if kind == "leisure" for x in told)
    said = {w for _, of, *told in rows for x in (of, *(x.rpartition(":")[0] for x in told)) for w in x.split()}
    assert said & stage.HARM == {"hurt"} == {w for kind, _, *told in rows if kind in ("feels", "felt") for x in told for w in x.rpartition(":")[0].split()} & stage.HARM  # which one can feel
