"""What if something were done in another way, what one needs a thing for, and why on any day somebody does something, on the small world of `conftest.py`."""

import random
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

import count_needs

from brain.calc.creative import kinds, misfit, needed, stage, suppose, ways, whatif
from brain.calc.creative.memory import Memory

KNOWN = [  # what people need things for, do something for, and do before and after it
    ("needs", "umbrella", "walk in the desert", 3), ("needs", "bicycle", "ride to the castle", 3), ("aims", "howl", "steal honey", 3), ("then", "howl", "sleep in the closet", 3), ("led", "howl", "open the closet", 3),
    ("alone", "", "sleep", 5), ("leisure", "", "ride a bicycle", 3), ("lack", "sleep", "nightmare", 0.5), ("does", "cat", "howl", 5),
]
SLOTS = {  # what the frames of each table may ask for
    "if_only": {"new_them", "act", "doing", "who"}, "if_only_food": {"new_them"}, "if_no_other": {"them", "act"}, "if_together": {"act", "doing", "who", "did"}, "if_loud": set(), "if_shaking": set(), "if_still": set(),
    "if_runs_out": {"them"}, "if_instead": {"them", "old_them", "old_name"}, "if_ruled": {"rulers", "ruler", "name", "place"}, "if_ruler_does": {"act", "doing"}, "if_ruler_likes": {"them"},
    "if_possible": {"act", "doing", "done", "them"}, "if_kept": {"done", "them"}, "if_traded": {"them"}, "if_there": {"them", "one"}, "if_there_does": {"them", "act", "doing"},
    "if_up_price": {"them", "one", "use", "single", "small", "kept"}, "if_down_price": {"them", "small"}, "if_up_pay": set(), "if_up_pay_other": {"other"}, "if_down_pay": set(), "if_up_life": set(), "if_up_life_other": {"other"},
    "if_down_life": set(), "if_up_free": set(), "if_up_free_other": {"other"}, "if_down_free": set(), "if_up_thing": {"them"}, "if_down_thing": {"them"}, "if_up_people": set(), "if_down_people": set(),
    "if_missed": {"act", "doing", "them"}, "if_lacking": {"effect"}, "if_spared": {"act", "other"},
    "if_endless": {"doing"}, "if_endless_nonstop": {"doing"}, "if_endless_daily": {"doing"}, "if_endless_weather": {"it"}, "if_endless_goods": {"them"}, "if_shared": {"it", "them", "other", "own"},
    "if_shared_name": set(), "if_shared_face": set(), "if_shared_birthday": set(), "if_second": {"it"}, "if_second_sun": set(), "if_second_moon": set(), "if_must": {"act", "doing"}, "if_whenever": {"act", "doing"},
    "if_only_do": {"other", "other_doing"}, "if_ageless": set(), "if_ageless_animals": {"who"}, "if_free": {"them", "are", "small"}, "if_free_ride": {"them"}, "if_one_only": set(), "if_time_stops": set(), "if_night_is_day": set(),
    "if_one_each": {"it", "its", "one", "them"}, "if_a_day": {"it", "do", "per", "them"}, "if_unknown": {"what"}, "if_only_way": {"do", "doing", "them"}, "if_earlier": {"it"}, "if_other_purpose": {"it"},
    "if_other_purpose_do": {"it", "do"}, "if_constant": {"them"},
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
    ("What if honey cost as much as castles?", "up", None, "", "honey", None), ("What if honey cost nothing?", "free", None, "", "honey", None),
    ("What if cats howled all night long?", "endless", "cat", "howl", None, None), ("What if the cat never stopped howling?", "endless", "cat", "howl", None, None), ("What if people rode bicycles every day?", "endless", None, "ride", None, None),
    ("What if the nightmare never ended?", "endless", None, "", "nightmare", None), ("What if everybody had the same umbrella?", "shared", None, "", "umbrella", None), ("What if there were two moons?", "second", None, "", "moon", None), ("What if there were a second moon in the sky?", "second", None, "", "moon", None),
    ("What if we had to open every closet ourselves?", "must", None, "open", None, None), ("What if it were compulsory to fold a shirt?", "must", None, "fold", None, None), ("What if the candle glowed every time somebody whispered?", "whenever", None, "whisper", None, None),
    ("What if umbrellas howled when they were folded?", "whenever", None, "fold", "umbrella", None), ("What if every whisper turned a candle green?", "whenever", None, "whisper", None, None), ("What if people never got old?", "ageless", None, "", None, None),
    ("What if aliens could only whisper?", "only_do", "alien", "whisper", None, None), ("What if people could only whisper?", "only_do", None, "whisper", None, None), ("What if cats could howl only backwards?", "manner", "cat", "howl", None, None), ("What if one could open the closet only once a year?", "manner", None, "open", None, None),
    ("What if there were only one castle in the world?", "one_only", None, "", "castle", None), ("What if time stopped for an hour every day?", "time_stops", None, "", None, None), ("What if day and night switched places?", "night_is_day", None, "", None, None),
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


def test_puppies_and_nobody_grow_old_or_not(world):
    assert ways.read(world, "What if nobody ever got older?") == ways.Way("ageless") and ways.read(world, "What if nobody howled?") is None
    cat = ways.read(world, "What if the cat never grew up?")
    assert cat.how == "ageless" and world.texts[cat.who] == "cat" and "cats would go to school for twenty years" in made(world, "whatif", "What if cats never grew up?")["training"]


@pytest.mark.parametrize("asked, plain", [
    ("What if the river dried up?", "What if the river disappeared?"), ("What if the river ran dry for a week?", "What if the river disappeared?"), ("What if the moon went out tomorrow?", "What if the moon disappeared?"),
    ("What if we went out every night?", None), ("What if candles had feelings?", "What if candles were alive?"), ("What if you woke up as a cat?", "What if you were a cat?"), ("What if you turned into a moth?", "What if you were a moth?"),
    ("What if we swapped cats and kings?", "What if cats and kings switched places?"), ("What if love were weaker?", "What if love were cut in half?"), ("What if we ran out of honey?", None), ("What if the cat had a bicycle?", None),
])
def test_other_words_for_the_same_are_read_alike(asked, plain):
    assert whatif.plainly(asked) == (plain or asked)


@pytest.mark.parametrize("asked, plain", [
    ("What if the concept of sleep disappeared?", "What if sleep disappeared?"), ("What if every closet had to be opened backwards?", "What if people had to open every closet backwards?"),
])
def test_what_is_only_a_way_of_speaking_is_left_out_and_what_is_done_to_things_is_done_by_people(asked, plain):
    assert whatif.plainly(asked) == plain


def test_who_does_something_new_is_named_or_the_question_is_not_read(world):
    new = lambda asked: suppose.read(world, asked)
    assert new("What if umbrellas howled at you?").act == "howl at people" and world.texts[new("What if umbrellas howled at you?").who] == "umbrella" and new("What if you opened your closet?").act == "open their closet"
    assert new("What if love opened the closet?").who == world.ids["love"] and new("What if whatever opened the closet?") is None


def test_what_can_never_be_done_is_missed_not_the_thing(world):
    assert world.texts[whatif.topic(world, "What if umbrellas could never be folded?")] in ("folding", "fold")


@pytest.mark.parametrize("phrase, act", [
    ("floating in", None), ("sleep in", "sleep"), ("cats to sleep in", None), ("sleep on a boat", "sleep on a boat"), ("open closet", "open a closet"), ("fold shirt", "fold a shirt"), ("fold shirt in bin", "fold a shirt in a bin"),
])
def test_uses_told_in_shorthand_are_said_in_full(world, phrase, act):
    assert needed.told(world, phrase) == act


@pytest.mark.parametrize("table, slots", [("manner", {"who", "act", "doing", "them"}), ("acts", {"who", "name"})])
def test_what_follows_by_the_manner_or_the_kind_of_deed_has_only_places_that_are_filled(table, slots):
    for name, of in stage.NAMES[table].items():
        frames = [f.strip().split(": ", 1) for f in of["said"].split(";")]
        assert all(len(f) == 2 for f in frames) and len({way for way, _ in frames}) == len(frames), name
        assert set(re.findall(r"\{(\w+)\}", of["said"])) <= slots and of["of"].split(), name


@pytest.mark.parametrize("key", [*SLOTS])
def test_every_frame_asks_only_for_what_there_is(key):
    frames = ways.said(key)
    assert frames and all(set(re.findall(r"\{(\w+)\}", words)) <= SLOTS[key] and ("would" in words or "could" in words) for _, words in frames)
    assert len({way for way, _ in frames}) == len(frames)


@pytest.mark.parametrize("asked, how, who, verb, what, act", [
    ("What if cats had only one bed?", "one_each", "cat", "", "bed", ""), ("What if people had just one umbrella?", "one_each", None, "", "umbrella", ""), ("What if kings opened only one tent a day?", "a_day", "king", "open", "tent", "day"),
    ("What if nobody knew where they slept?", "unknown", None, "", None, "where they sleep"), ("What if people no longer knew who the king was?", "unknown", None, "", None, "who the king is"),
    ("What if rafts were the only way to open the closet?", "only_way", None, "open", "raft", "open the closet"), ("What if dreaming was only possible in a tent?", None, None, None, None, None),
    ("What if sleeping was only possible in a tent?", "only_way", None, "sleep", "tent", "sleep"), ("What if the bicycle had been invented in the Middle Ages?", "earlier", None, "", "bicycle", "the bicycle"),
    ("What if umbrellas had been invented centuries earlier?", "earlier", None, "", "umbrella", "the umbrella"), ("What if the umbrella had been invented for a different purpose?", "other_purpose", None, "", "umbrella", ""),
    ("What if umbrellas had been made for something else?", "other_purpose", None, "", "umbrella", ""), ("What if the desert never changed?", "constant", None, "", "desert", "desert"),
    ("What if the sky was always the same?", "constant", None, "", "sky", "sky"),
])
def test_of_which_there_is_one_what_nobody_knows_and_what_was_there_long_before(world, asked, how, who, verb, what, act):
    way, name = ways.read(world, asked), lambda i: None if i is None else world.texts[i]
    assert how is None or (way.how, name(way.who), way.verb, name(way.what), way.act) == (how, who, verb, what, act)


@pytest.mark.parametrize("asked", ["What if a closet led to the moon?", "What if the tent had a door that led to the castle?"])
def test_what_leads_somewhere_rules_nobody(world, asked):
    way = ways.read(world, asked)
    assert way is None or way.how != "ruled"


def test_the_new_ways_are_told_of_what_was_asked(world):
    leaf, known, earlier = (made(world, "whatif", q) for q in ("What if cats had only one bed?", "What if nobody knew where they slept?", "What if the bicycle had been invented in the Middle Ages?"))
    assert leaf["own name"] == {"every bed would have a name"} and leaf["a second"] == {"a cat with two beds would be a sensation"}
    assert known["bets"] == {"people would bet on where they sleep"} and earlier["knights"] == {"knights would have quarreled about the bicycle"}
    river, same = made(world, "whatif", "What if rafts were the only way to open the closet?"), made(world, "whatif", "What if the desert never changed?")
    assert river["never"] == {"whoever has no rafts could never open the closet"} and same["tired"] == {"after a year everybody would be tired of the desert"}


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


def test_what_never_ends_is_a_holiday_when_it_does(world):
    cats, dream = made(world, "whatif", "What if cats howled all night long?"), made(world, "whatif", "What if the nightmare never ended?")
    assert "a day without howling would be a national holiday" in cats["day off"] and "one would hear it on the moon" in cats["on the moon"]
    assert f"a day without {stage.more(world, world.ids['nightmare'])} would be a national holiday" in dream["day off"]
    assert "nobody would need a calendar" in made(world, "whatif", "What if people rode bicycles every day?")["calendar"]


def test_what_all_have_alike_and_what_there_is_twice(world):
    same, two = made(world, "whatif", "What if everybody had the same umbrellas?"), made(world, "whatif", "What if there were two moons?")
    assert "nobody could be told by umbrellas any more" in same["tell apart"] and "people would secretly dream of umbrellas of their own" in same["of their own"]
    assert "people would vote on a name for the new moon" in two["a name"] and "every country would race to the second moon" in two["second flag"]


def test_what_one_must_do_is_no_fun_and_what_shows_a_deed_is_talked_about(world):
    must, when = made(world, "whatif", "What if everybody had to fold a shirt?"), made(world, "whatif", "What if the candle glowed every time somebody whispered?")
    assert "nobody would fold a shirt for fun any more" in must["no fun"] and "nobody would whisper in public any more" in when["in public"]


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
    got = made(world, "whatif", "What if everybody could howl?")
    assert "people would howl to steal honey" in got["what for"] and "after howling, people would sleep in the closet" in got["afterwards"]
    cats = made(world, "whatif", "What if umbrellas could whisper?")
    assert "what for" not in cats and "nobody would tell a secret in front of umbrellas any more" in cats["secrets"]
    assert "nobody would buy bicycles any more" in made(world, "whatif", "What if everybody could ride to the castle?")["no need"]


def test_reasons_of_any_day_come_beside_the_strange_ones(world):
    got, never = made(world, "why", "The cats are howling. Why?", range(4)), made(world, "why", "The cats never ride to the castle. Why?")
    assert "they have opened the closet" in got["led"] and "they want to steal honey" in got["aims"] and "spell" in got
    assert "they have run out of bicycles" in never["run out"] and "led" not in never


USUAL = [("needs", "closet", "fold a shirt", 3), ("needs", "umbrella", "open the castle", 3), ("in", "closet", "honey", 4), ("doer", "fold", "nurse", 3)]


@pytest.fixture
def usual(world_file, alter):
    return Memory(alter(world_file, *(("insert into deed values (?, ?, ?, ?)", row) for row in KNOWN + USUAL)))


@pytest.mark.parametrize("deed, thing, them, said, tool, told", [
    ("fold a kite", "kite", "it", "", None, False), ("fold his kites every night", "kite", "them", "", None, False), ("keep the honey in the bathtub", "honey", "it", "in the bathtub", None, False),
    ("open the castle with a candle", "castle", "it", "", "candle", False), ("steal honey in the castle with an umbrella", "honey", "it", "in the castle", "umbrella", False), ("whisper to the moon", "moon", "it", "", None, True),
])
def test_a_deed_falls_into_its_pieces(usual, deed, thing, them, said, tool, told):
    got = misfit.pieces(usual, deed)
    assert (usual.texts[got.thing], got.them, got.said, usual.texts.get(got.tool), got.told) == (thing, them, said, tool, told)
    assert misfit.pieces(usual, "whisper") is None and misfit.pieces(usual, "whisper until sunset") is None


def test_the_odd_piece_is_explained_by_what_would_usually_stand_there(usual):
    kite, kites = made(usual, "why", "The nurse folds a kite. Why?"), made(usual, "why", "The nurses fold kites. Why?")
    assert "the nurse takes it for a shirt" in kite["takes it for"] and "nobody has told them that it is not a shirt" in kite["nobody told"] and "they take them for shirts" in kites["takes it for"]
    assert "takes it for" not in made(usual, "why", "The nurse folds a shirt. Why?")
    with_ = made(usual, "why", "The nurse opens the castle with a candle. Why?")
    assert "the nurse has run out of umbrellas" in with_["no usual tool"] and "takes it for" not in with_
    honey = {a.way: a.text for a in misfit.reasons(usual, "keep the honey in the bathtub", {"it": "the nurse", "is": "is", "has": "has", "wants": "wants", "its": "their"})}
    assert honey["no more room"] == "there is no more room in the closet" and honey["safe from thieves"] == "no thief would ever look in the bathtub" and "quiet" not in honey
    asleep = made(usual, "why", "The nurse sleeps in the bathtub. Why?")
    assert "their bed is broken" in asleep["broken"] and "it is the only quiet place around" in asleep["quiet"] and "well hidden" not in asleep


def test_who_talks_to_a_thing_is_heard_and_what_nobody_does_has_everyday_reasons(usual):
    moon = made(usual, "why", "The nurse whispers to the moon every night. Why?")
    assert "the moon keeps every secret" in moon["keeps secrets"] and "takes it for" not in moon
    never = made(usual, "why", "The cats never sleep in the bed. Why?")
    assert "the last one who did so got stuck" in never["got stuck"] and "the bed wobbles" in never["wobbles"] and "broken" not in never


def test_a_thing_and_somebody_change_for_other_reasons_on_any_day(usual):
    thing, living = made(usual, "why", "The candle has disappeared. Why?"), made(usual, "why", "The cat has disappeared. Why?")
    assert "somebody has put it away" in thing["on any day"] and "it is asleep" in living["on any day"] and "somebody has put it away" not in living["on any day"]


@pytest.mark.parametrize("kind", stage.NAMES["changes"])
def test_what_changes_on_any_day_has_only_places_that_are_filled(kind):
    for key in ("any_day", "any_day_of_the_living"):
        assert {p for p in re.findall(r"{(.*?)}", stage.NAMES["changes"][kind].get(key, ""))} <= {"it", "is", "has", "wants", "misses", "its", "them"}


# ---- the table of what people need, tools/count_needs.py


def test_what_people_told_is_put_plainly(world):
    told = [("PersonX opens the closet", "HinderedBy", "PersonX is out of honey"), ("PersonX opens the closet", "xNeed", "to buy an umbrella"), ("PersonX rides a bicycle", "xIntent", "to steal PersonY's honey"),
            ("PersonX rides a bicycle", "xEffect", "PersonX sleeps"), ("PersonX whispers", "xIntent", "to sleep"), ("PersonX howls", "xEffect", "opens the closet and flowing"), ("PersonX howls", "xWant", "none of it")]
    got = count_needs.count(told, count_needs.Plain(world))
    assert got["needs", "honey"] == {"open the closet": 1} and got["needs", "umbrella"] == {"open the closet": 1}
    assert got["aims", "whisper"] == {"sleep": 1} and got["then", "ride bicycle"] == {"sleep": 1} == got["then", "ride"] and got["led", "sleep"] == {"ride a bicycle": 1}
    assert ("aims", "ride") not in got and ("then", "howl") not in got  # done to somebody, or said in broken words


@pytest.mark.parametrize("act, lost", [
    ("run as fast", True), ("begin as as possible", True), ("run as fast as possible", False), ("eat candy as well", False),
    ("laugh at", True), ("make fun of at school", True), ("agree upon by the kings", True), ("find friends to sleep with", False), ("move on with their life", False), ("look at the moon", False), ("sleep in", False), ("check in at the castle", False),
])
def test_a_deed_that_lost_what_it_is_done_to_is_no_deed(act, lost):
    assert (count_needs.LOOSE.search(act) is not None) is lost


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
