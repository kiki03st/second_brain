"""Situations told in a few sentences, and what is made of them: problems of daily life, two things put together, titles, what to study and how to
test it, the good side, feelings and nicknames, on the small world of `conftest.py`."""

import random
import re
from itertools import pairwise

import pytest

from brain.calc.creative import bright, combine, feel, kinds, needed, nick, phrases, scene, slots, solve, spin, stage, study, title
from brain.calc.creative.forms import american
from brain.calc.creative.memory import Memory, blob, unit
from brain.calc.creative.think import IDEAL
from brain.calc.creative.words import UNSAID

KNOWN = [  # what people need things for, do after a deed, and how it feels
    ("needs", "umbrella", "walk in the desert", 3), ("needs", "teapot", "warm honey", 4), ("needs", "candle", "warm bed", 3), ("then", "steal", "ride the bicycle to the castle", 3), ("then", "sleep", "open the closet", 3), ("leisure", "", "ride a bicycle", 3),
    ("feels", "steal", "nervous", 3), ("feels", "steal", "happy", 2), ("feels", "steal", "curious", 2), ("feels", "steal honey", "guilty", 2), ("feels", "steal", "guilty", 2), ("felt", "umbrella", "happy", 3), ("moves", "happy", "open an umbrella", 3),
    ("moves", "happy", "fold a shirt", 2), ("does", "cat", "howl", 5), ("does", "nurse", "steal", 5), ("doer", "ride", "king", 3), ("doer", "open", "butler", 3), ("doer", "fold", "nurse", 3),
]
FEELINGS = {"happy": (0, 0, (3, 3, 1, 0, 0)), "nervous": (0, 0, (0, 0, 1, 5, 4)), "curious": (0, 0, (5, 0, 0, 5, 0)), "guilty": (0, 0, (1, 0, 0, 0, 5)), "happiness": (1, 12, (3, 3, 1, 0, 0)), "curiosity": (1, 12, (5, 0, 0, 5, 0)), "guilt": (1, 12, (1, 0, 0, 0, 5)),
            "nervousness": (1, 12, (0, 0, 1, 5, 4)), "warm": (0.1, 0, (3, 3, 3, 0, 0)), "monday": (1, 28, (1, 0, 0, 0, 0)), "people": (1, 14, (3, 1, 1, 1, 3)), "rose": (0.6, 20, (1, 1, 1, 0, 0)), "name": (1, 10, (1, 0, 0, 0, 1))}
KINDS = {  # a question of each kind that the small world knows something of
    "solve": "The nurse always steals your honey. You want to sleep, but your umbrella is broken.", "combine": "warm the honey", "title": "A king rides a bicycle through the desert. A cat steals his umbrella.",
    "research": "You come to a castle where nobody sleeps.", "experiment": "You think that cats howl when somebody steals their pillow.", "bright": "You lost your umbrella in the desert.",
    "feeling": "happiness", "feelings": "You steal honey.", "feels": "You steal honey.", "evoke": "happy", "nick": "umbrella",
}


@pytest.fixture
def world(world_file, alter):
    words = [("insert into word (text, noun, cat, freq, conc, vec) values (?, ?, ?, 3.5, ?, ?)", (w, noun, cat, 2.0 if cat in (0, 12) else 4.0, blob(unit(list(map(float, v)))))) for w, (noun, cat, v) in FEELINGS.items()]
    return Memory(alter(world_file, *words, *(("insert into deed values (?, ?, ?, ?)", row) for row in KNOWN)))


def made(world, kind, cue=None, seeds=range(4)):
    out = {}
    for seed in seeds:
        for m in kinds.MAKERS[kind](world, cue or KINDS[kind], random.Random(seed)):
            out.setdefault(m.way, []).append(m)
    return out


def said(got):
    return [m.text for some in got.values() for m in some]


def alone(some):
    """What is thought in one way, without what it goes on with."""
    return {m.text for m in some if not m.tail}


@pytest.mark.parametrize("text, goals, missing, people, deeds", [
    ("You want to ride your bicycle, but the wheel is broken.", ("ride your bicycle",), ["wheel"], [], [("ride your bicycle", True, False)]),
    ("The nurse always steals your honey.", (), [], ["the nurse"], [("steal your honey", False, True)]),
    ("On Monday the butler folded a shirt.", (), [], ["the butler"], [("fold a shirt", False, False)]),
    ("You never open the umbrella.", (), [], [], []),
    ("You cannot find your umbrella.", (), ["umbrella"], [], []),
    ("Lena rides the bicycle and you open the umbrella.", (), [], ["Lena"], [("ride the bicycle", False, False), ("open the umbrella", True, False)]),
    ("Rose stole a kite.", (), [], ["Rose"], [("steal a kite", False, False)]),
    ("How could you open the closet without a teapot?", ("open the closet",), ["teapot"], [], None),
    ("You stole it in the desert.", (), [], [], [("steal", True, False)]),
    ("You stole the last raft home.", (), [], [], [("steal the last raft", True, False)]),
    ("The closet is almost open.", (), [], [], []),
])
def test_a_situation_is_read_as_who_wants_does_and_lacks_what(world, text, goals, missing, people, deeds):
    got = scene.read(world, text)
    assert got.goals == goals and [world.texts[i] for i in got.missing] == missing and [name for name, _ in got.people] == people
    if deeds is not None:
        assert [(d.said, d.you, d.often) for d in got.deeds] == deeds


@pytest.mark.parametrize("text, crowd, goals, for_all", [
    ("Many nurses open the umbrella in the castle. What could be done about it?", ("nurses", "open the umbrella in the castle", True), ("stop nurses from opening the umbrella in the castle",), True),
    ("Some of the nurses never open the umbrella. What can be done about it?", ("nurses", "open the umbrella", False), ("get nurses to open the umbrella",), True),
    ("Most cats do not sleep in the closet, although it is warm. What could the city do?", ("cats", "sleep in the closet", False), ("get cats to sleep in the closet",), True),
    ("What could be done against the nightmares?", None, ("reduce the nightmares",), True),
    ("Cats often howl. How can you get them to sleep?", ("cats", "howl", True), ("get cats to sleep",), False),
    ("Your umbrella is broken. What can you do?", None, (), False),
])
def test_what_many_do_and_what_all_could_do_about_it_is_read(world, text, crowd, goals, for_all):
    got = scene.read(world, text)
    assert (got.crowd, got.goals, got.for_all) == (crowd, goals, for_all)


def test_what_all_could_do_is_no_advice_to_one(world):
    got = made(world, "solve", "Many nurses steal honey. What could be done about it?")
    by_crowd = {way for way, _ in slots.frames("solve_crowd")}
    assert set(got) & by_crowd and all(way in by_crowd or way.startswith("goal ") for way in got), set(got) - by_crowd
    assert any("nurses" in t and "steal" in t for t in said(got))
    assert not set(made(world, "solve", "You want to sleep, but the nurse steals your honey. What can you do?")) & by_crowd


def test_what_is_taken_over_from_another_kind_is_judged_as_it_is_there(world, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", {("improve", "sense"): {"": 2.0}, ("solve", "sense"): {"": -2.0}})
    of = lambda way: phrases.weighed(world, "solve", "sense", phrases.Made("sleep", way, (), 1.0, {}))
    assert of("goal reward") == phrases.weighed(world, "improve", "sense", phrases.Made("sleep", "goal reward", (), 1.0, {})) > 0.5 > of("reward")


def test_what_comes_after_a_deed_is_known_from_the_same_deed_done_to_another_thing(world_file, alter):
    rows = [("then", "steal #6", "look for the #", 5), ("then", "steal #6", "buy a #", 5), ("then", "steal #6", "count the #s", 5), ("then", "steal #6", "buy umbrella", 5), ("then", "steal", "ride to the moon", 5), ("then", "open", "sleep", 5)]
    small = Memory(alter(world_file, *(("insert into deed values (?, ?, ?, ?)", row) for row in rows)))
    got = {b.act for b in needed.beside(small, "then", "steal", "umbrella")}
    assert got == {"look for the umbrella", "buy an umbrella", "count the umbrellas"}  # nothing that is told of any theft where there is something nearer
    assert {b.act for b in needed.beside(small, "then", "steal", "honey")} == {"ride to the moon"}  # honey is of another sort


@pytest.mark.parametrize("act, so", [("fold umbrella", True), ("fold the umbrella", False), ("open the king's umbrella", False), ("travel by raft", False), ("go to bed", False), ("ride the bicycle to castle", True), ("steal honey", False)])
def test_one_of_something_is_not_said_without_saying_which(world, act, so):
    assert (needed.missing(world, act.split()) is not None) is so


def test_who_is_told_of_is_no_thing_that_is_there(world):
    got = scene.read(world, "Rose and the nurse ride a bicycle in the desert.")
    assert [world.texts[i] for i in got.things] == ["bicycle", "desert"]


def test_a_frame_with_an_empty_place_is_not_said_and_nobody_meets_themselves(world):
    out = []
    put = lambda way, text, parts, strong, **clues: out.append((way, text, clues))
    one, two = slots.Fill("a cat", (1,), {"tie": 0.5}), slots.Fill("a crow", (2,), {"tie": 0.2})
    slots.filled([("full", "{a} and {b}"), ("empty", "{a} and {c}"), ("none", "nobody")], random.Random(0), {"a": [one, two], "b": [one, two], "c": []}, put, 40)
    assert {way for way, *_ in out} == {"full", "none"} and {text for _, text, _ in out} == {"a cat and a crow", "a crow and a cat", "nobody"}
    assert {way: len([1 for w, *_ in out if w == way]) for way in ("full", "none")} == {"full": 2, "none": 1}


@pytest.mark.parametrize("kind", KINDS)
def test_every_kind_says_something_whole_and_clean(world, kind):
    got = made(world, kind)
    assert got, kind
    for m in [m for some in got.values() for m in some]:
        assert m.text == " ".join(m.text.split()) and not re.search(r"[{}_]|\bNone\b", m.text) and m.strong > 0, m
        assert all(i in world.texts for i in m.parts) and all(isinstance(w, float) for w in m.clues.values()), m
        assert UNSAID.isdisjoint(m.text.lower().split()), m


@pytest.mark.parametrize("kind", KINDS)
def test_the_same_luck_makes_the_same_and_another_makes_other_things(world, kind):
    first, again, other = ([m.text for m in kinds.MAKERS[kind](world, KINDS[kind], random.Random(seed))] for seed in (1, 1, 2))
    assert first == again and (set(first) != set(other) or kind in ("feeling", "feelings"))


def test_every_place_of_a_frame_is_filled_by_its_maker():
    places = {
        "solve_missing": {"it", "its", "stuff", "good"}, "solve_goal": {"do", "does", "doing", "trade", "trades", "beast", "beasts", "treat", "good"}, "solve_mishap": {"it", "small", "being", "did", "doing"}, "solve_any": {"thing", "things", "game", "treat"},
        "solve_people": {"who", "do", "they_do", "does", "did", "doing", "treat", "chore", "being", "gift", "thing", "things"}, "solve_comfort": {"who", "do", "did", "mine", "doing", "treat", "being", "gift", "thing", "things"}, "solve_lost": {"who", "treat", "being", "gift", "thing", "things", "another"}, "combine": {"a", "b"},
        "research": {"living", "things", "thing", "it", "human", "lack", "mystery", "new", "trade", "being", "count"}, "research_never": {"do", "doing", "living"}, "research_also": {"do", "doing", "living"},
        "experiment_one": {"one", "do", "doing", "trade", "being", "where", "treat"}, "experiment_is": {"one", "role", "a_role", "tool"},
        "experiment": {"who", "whom", "else", "stream", "able", "x", "the_x", "more_x", "heard", "noise", "solid", "do", "doing", "stuff", "costume", "cond", "living", "things", "thing", "it", "new", "trade", "being", "group", "given"},
        "experiment_look": {"who", "group", "given", "poured", "look", "again", "hang", "cond", "treat"},
        "experiment_can": {"who", "do", "doing", "many", "rival", "trade", "treat"}, "experiment_those": {"who", "do", "does", "are"},
        "research_fact": {"who", "do", "doing", "other", "trade"}, "research_thing": {"thing", "things", "a_thing", "trade"},
        "title": {"who", "phrase", "thing", "only", "things", "a_thing", "other", "image", "never", "feeling", "do", "did", "does", "doing"}, "title_plays": {"who", "thing", "only", "things", "a_thing", "other", "image", "never", "feeling", "do", "did", "does", "doing"},
        "bright": {"leisure", "a_leisure", "new", "a_new", "more_new", "trade", "chore", "glad", "treat", "worse", "virtue", "who", "being", "again", "a_use", "broken", "folk", "folks", "gone", "thing"}, "feel_like": {"feeling", "felt", "image", "body", "who"},
        "feel_evoke": {"do", "does", "doing", "a_who", "another", "whos", "where"}, "solve_crowd": {"who", "do", "does", "doing", "chore", "treat", "beasts", "being"},
        "bright_grave": {"gentle", "strength", "ill"}, **{f"spin_{sort}": {"a", "other", "treat", "beasts", "being"} for sort in spin.TAILS},
    }
    for key, known in places.items():
        table = slots.frames(key)
        assert table and len({way for way, _ in table}) == len(table), key
        for way, frame in table:
            assert set(slots.slots(frame)) <= known, (key, way)


def test_what_is_missing_is_stood_in_for_and_who_makes_trouble_is_met(world):
    got = made(world, "solve")
    assert any("umbrella" in t for t in said(got)) and "instead" in got
    assert all("umbrella" in m.text for m in got["instead"])
    assert any("the nurse" in t and "honey" in t for t in said(got))


def test_who_has_lost_something_is_comforted_and_not_talked_out_of_it(world, monkeypatch):
    comfort, lost, people = ({way for way, _ in slots.frames(f"solve_{key}")} for key in ("comfort", "lost", "people"))
    once = "The nurse folded your umbrella."
    assert not (lost - comfort) & set(made(world, "solve", once)) and (people - comfort) & set(made(world, "solve", once))
    monkeypatch.setattr(solve, "MISHAPS", frozenset(("fold",)))
    assert (comfort - people) & set(got := made(world, "solve", once)) and not (people - comfort) & set(got) and not (lost - comfort) & set(got)
    assert any("when you folded your umbrella yourself" in t for t in said(got))
    monkeypatch.setattr(solve, "GONE", frozenset(("fold",)))
    assert (lost - comfort) & set(made(world, "solve", once)) and (people - comfort) & set(made(world, "solve", "The nurse always folds your umbrella."))


def test_two_things_serve_what_is_wanted_and_nothing_big_is_hung_or_tied(world):
    got = made(world, "combine")
    texts = said(got)
    assert any(t.startswith("a teapot") for t in texts) and not any("honey" in t for t in texts)
    assert combine.made(world, "keep the honey warm", random.Random(1)) and {m.parts[0] for m in combine.made(world, "keep the honey warm", random.Random(1))} == {m.parts[0] for m in combine.made(world, "warm the honey", random.Random(1))}
    big = [m for way, some in got.items() if way not in (*combine.LARGE, combine.SAME) for m in some if stage.big(world, m.parts[0]) or world.texts[m.parts[0]] in combine.BULKY]
    assert not big, big


def test_what_cannot_be_moved_is_not_put_together_with_anything(world):
    assert combine.handy(world, world.ids["candle"]) and not combine.handy(world, world.ids["castle"])
    assert not any("castle" in t for cue in ("open a tent", "warm the honey", "steal an umbrella") for t in said(made(world, "combine", cue)))


def test_the_words_of_a_story_that_make_a_title_are_a_quality_and_a_thing(world_file, alter):
    """"The huge castle", but no "without candles" and no "make rafts"."""
    small = "insert into word select {}, '{}', 0, cat, 6.0, 2.0, vec from word where text = 'huge'"
    memory = Memory(alter(world_file, small.format(900, "without"), small.format(901, "make")))
    said = {f.said for f in title.worded(memory, "An alien lives in a huge castle without candles. They make rafts.")}
    assert "huge castle" in said and not {s for s in said if s.startswith(("without", "make"))}


def test_a_title_is_written_as_titles_are(world):
    assert title.titled("the old man and the sea") == "The Old Man and the Sea" and title.titled("never ride a bicycle") == "Never Ride a Bicycle"
    texts = said(made(world, "title"))
    assert any("Bicycle" in t for t in texts) and any("Umbrella" in t for t in texts) and all(t.split()[0][0].isupper() for t in texts)


def test_what_is_odd_there_is_asked_about_but_not_where_nobody_has_been(world):
    never = {way for way, _ in slots.frames("research_never")}
    assert study.odd(world, KINDS["research"]) == ("sleep", True, None) and never & set(made(world, "research"))
    cat = "You meet a cat that can open umbrellas."
    assert study.odd(world, cat) == ("open umbrellas", False, world.ids["cat"])
    assert not any(" there" in t for t in said(made(world, "research", cat)))  # no place is told of
    untouched = "You come to a castle that nobody has ever opened."
    assert study.odd(world, untouched) is None and not never & set(made(world, "research", untouched)) and not any("the people" in t for t in said(made(world, "research", untouched)))


def test_an_experiment_changes_what_the_guess_hangs_on(world):
    got = made(world, "experiment")
    assert study.condition(world, "cats howl when somebody steals their pillow") == "somebody steals their pillow"
    assert any("whether somebody steals their pillow" in m.text for m in got["coin"]) and all("pillow" in m.text for m in got["two groups"])
    assert not any("somebodies" in t for t in said(got)) and all("cat" in m.text for m in got["film"])
    smells = made(world, "experiment", "You think that people sleep longer when the castle smells of honey.")
    assert any("the castle smells of honey" in m.text for way in ("coin", "half", "machine") for m in smells.get(way, ()))  # all of it is said, not "the castle honey"


@pytest.mark.parametrize("claim, look, again, hang", [
    ("cats howl more when they are happy", "how much cats howl", "how much they howl", "when they are happy"), ("kings sleep longer in a tent", "how long kings sleep", "how long they sleep", "in a tent"),
    ("crows steal more umbrellas at night", "how many umbrellas crows steal", "how many umbrellas they steal", "at night"), ("elephants steal more honey when a king sleeps", "how much honey elephants steal", "how much honey they steal", "when a king sleeps"),
    ("happy cats howl in the desert", "whether happy cats howl", "whether they howl", "in the desert"),
])
def test_what_shows_whether_a_guess_is_true_is_counted_or_measured(world, claim, look, again, hang):
    assert study.outcome(world, claim) == (look, again, hang)
    got = made(world, "experiment", f"You think that {claim}.")
    assert got["a month"][0].text == f"write down for a month {look} {hang}, and {again} the rest of the time, and compare" and again in got["robot"][0].text


def test_what_a_whole_kind_does_is_tried_like_what_it_can_do(world):
    assert study.outcome(world, "cats open umbrellas") is None and study.as_able(world, "cats open umbrellas") == "cats can open umbrellas" and not study.as_able(world, "cats howl more when they are happy")
    assert set(made(world, "experiment", "You think that cats open umbrellas.")) & {way for way, _ in study.CAN}


@pytest.mark.parametrize("text, claim, who", [
    ("You think that cats howl when it rains.", "cats howl when it rains", "You"), ("Your uncle says that he can hear the rain.", "he can hear the rain", "Your uncle"),
    ("Music makes cats howl louder.", "cats howl louder with Music", ""), ("You think that only bread and milk determine how big a cat grows. How could you test that?", "a cat grows with bread and milk", "You"),
    ("Cats make more noise when it rains.", "Cats make more noise when it rains", ""), ("How could one find out whether cats dream?", "How could one find out whether cats dream?", ""),
])
def test_what_makes_something_so_is_told_after_it(world, text, claim, who):
    assert study.guess(world, text) == (claim, who)


@pytest.mark.parametrize("one, who, whom", [
    ("he", "Your uncle", "your uncle"), ("her cat", "Lena", "Lena's cat"), ("your cat", "You", "your cat"), ("he", "You", ""), ("the cats", "You", ""), ("Tom", "You", "Tom"), ("Cats", "You", ""), ("their king", "Your nurse", "your nurse's king"),
])
def test_a_guess_is_about_a_single_one_or_about_all_of_them(world, one, who, whom):
    assert study.whom(world, one, who) == whom


def test_what_somebody_says_they_can_do_or_are_is_tried_on_them(world):
    can = made(world, "experiment", "Lena is sure that her cat can steal bread.")
    assert "blindfold" in can and all("Lena's cat" in m.text for way in ("blindfold", "teach", "film") for m in can[way]) and all("steal bread" in m.text for m in can["stranger"])
    is_ = made(world, "experiment", "You suspect that your nurse is a butler.")
    assert "party" in is_ and all("your nurse" in m.text and "a butler" in m.text for m in is_["party"]) and "two groups" not in is_
    kind_ = made(world, "experiment", "You think that cats can steal bread.")
    assert {"side by side", "bets"} <= kind_.keys() and "blindfold" not in kind_ and all("cats" in m.text and "steal bread" in m.text for m in kind_["bets"])


@pytest.mark.parametrize("text, goals", [
    ("I want to sleep, but the crows keep howling. I don't want to scare them away.", ("sleep", "stop the crows from howling")), ("The cats keep eating my honey.", ("stop the cats from eating your honey",)),
    ("My bicycle is too heavy.", ("make your bicycle lighter",)), ("You always forget your umbrella.", ("remember your umbrella",)), ("You don't want to open the closet.", ()),
])
def test_what_stands_in_the_way_is_to_be_done_away_with_and_what_one_does_not_want_is_no_wish(world, text, goals):
    assert scene.read(world, text).goals == goals


@pytest.mark.parametrize("text", ["I need honey.", "My umbrella won't open.", "You cannot find your umbrella."])
def test_what_one_needs_or_what_does_not_work_is_missing(world, text):
    assert [world.texts[i] for i in scene.read(world, text).missing] == [text.split()[-1].rstrip(".")] if "open" not in text else ["umbrella"]


def test_what_somebody_has_noticed_is_asked_about(world):
    got = made(world, "research", "You notice that cats sleep in the castle.")
    assert {m.text for m in got["everywhere"]} == {"do these cats sleep everywhere, or only there?"} and all("sleep" in m.text for m in got["since when"])


def test_what_a_whole_kind_can_do_better_is_tried_against_the_other(world):
    got = made(world, "experiment", "You think that cats can open closets better than a king.")
    assert alone(got["side by side"]) == {"let cats and a king open closets side by side, and see who gives up first"} and not any("{" in t or "better" in t for t in said(got))


def test_what_becomes_of_those_who_do_something_is_tried_with_and_without_it(world):
    got = made(world, "experiment", "People who sleep in tents are happier.")
    assert alone(got["twins"]) == {"find twins of whom only one sleeps in tents, and compare the two"} and any("whether they are happier" in m.text for m in got["half a village"])
    assert study.by_a_kind(world, "The umbrella is green.", random.Random(0)) == []


def test_the_good_side_speaks_of_what_was_lost_and_of_who_was_there(world):
    lost, thief = made(world, "bright", "You lost your umbrella in the desert."), made(world, "bright", "The nurse stole your bicycle.")
    assert alone(lost["one less"]) == {"one umbrella less to dust"} and alone(thief["favor"]) == {"from now on the nurse owes me a favor"}
    assert "favor" not in lost and "good for" in made(world, "bright", "Your teapot is broken.")


def test_the_good_side_speaks_of_oneself(world):
    assert bright.mine("walk their dog") == "walk my dog"
    texts = said(made(world, "bright"))
    assert any("ride a bicycle" in t or "riding a bicycle" in t for t in texts) and any("umbrella" in t for t in texts)


def test_three_feelings_are_named_by_nouns_and_are_not_the_same_twice(world):
    trios = [m.text for m in made(world, "feelings")["trio"]]
    names = {"nervousness", "happiness", "curiosity", "guilt"}
    assert trios and all(set(re.split(r", | and ", t)) <= names and len(set(re.split(r", | and ", t))) == 3 for t in trios)
    assert all(m.text.startswith("happiness") for some in made(world, "feeling").values() for m in some)


def test_what_makes_people_feel_so_is_done_by_somebody_unusual(world):
    texts = said(made(world, "evoke"))
    assert any("umbrella" in t for t in texts) and any("shirt" in t for t in texts) and not made(world, "evoke", "moth")
    assert {t for t in texts} == {t for t in said(made(world, "evoke", "happiness"))}


def test_a_nickname_is_two_words_and_not_the_name(world):
    got = [m for some in made(world, "nick").values() for m in some]
    assert got and all("umbrella" not in m.text for m in got) and nick.doer("make") == "maker" and nick.doer("carry") == "carrier"
    every = [m for some in made(world, "nick", "cat").values() for m in some]
    assert {m.text.split(" ")[0] for m in every if m.way == "a lot"} <= set(stage.named("nick_sirs")) and "Lady Howls-a-lot" in {m.text.replace("Sir", "Lady").replace("Mister", "Lady") for m in every}
    assert {m.text.split(" ")[0] for m in every if m.way == "captain"} <= set(stage.named("nick_titles"))


@pytest.mark.parametrize("a, b, so", [("candle", "king", 1.0), ("city", "sun", 1.0), ("knee", "night", 1.0), ("cheese", "castle", 0.0), ("apple", "ant", 0.0), ("bed", "tent", 0.0)])
def test_two_words_that_begin_alike_ring(a, b, so):
    assert nick.rings(a, b) == so


def test_what_one_feels_there_is_what_people_name_oftener_there_than_elsewhere(world):
    got = feel.felt(world, "You steal honey.")
    assert max(got, key=got.get) == "guilty" and got["guilty"] == 1.0 and all(0 < w <= 1 for w in got.values())
    assert feel.felt(world, "You open the umbrella.")["happy"] == 1.0
    assert feel.felt(world, "zzz qqq") == {} == feel.felt(world, "You whisper.")


def test_where_few_told_of_the_very_deed_the_wider_counts_more(world_file, alter):
    names = [("insert into word (text, noun, cat, freq, conc, vec) values (?, 0, 0, 3.5, 2.0, ?)", (w, blob(unit([1.0, k, 1.0, 0.0, 0.0])))) for k, w in enumerate(("happy", "guilty", "nervous"), 1)]
    told = [("feels", "ride", "happy", 20), ("feels", "steal", "nervous", 60), ("feels", "steal", "guilty", 40), ("feels", "steal #6", "guilty", 60), ("feels", "steal umbrella", "happy", 1), ("feels", "steal bicycle", "happy", 80)]
    small = Memory(alter(world_file, *names, *(("insert into deed values (?, ?, ?, ?)", row) for row in told)))
    first = lambda text: max(got := feel.felt(small, text), key=got.get)
    assert first("You steal honey.") == "nervous" and first("You steal an umbrella.") == "guilty" and first("You steal a bicycle.") == "happy"


def test_what_means_the_same_is_one_feeling(world_file, alter):
    words = [("insert into word (text, noun, cat, freq, conc, vec) values (?, ?, ?, 3.5, 2.0, ?)", (w, noun, cat, blob(unit([1.0, 0, 0, 0, k + 1.0])))) for k, (w, noun, cat) in enumerate((("sad", 0, 0), ("sadness", 1, 12), ("happy", 0, 0), ("happiness", 1, 12)))]
    memory = Memory(alter(world_file, *words, *(("insert into deed values ('feels', ?, ?, ?)", row) for row in (("steal", "upset", 5), ("steal", "unhappy", 2), ("ride", "glad", 9)))))
    assert feel.shares(memory, "feels", "steal") == {"sad": 7.0} and feel.common(memory) == {"sad": 7 / 16, "happy": 9 / 16}


@pytest.mark.parametrize("text, dead", [("Your friend died yesterday.", True), ("The king's funeral is on Monday.", True), ("Your grandmother passed away.", True), ("The cat was buried in the desert.", True), ("My phone died.", False),
                                        ("The umbrella is broken.", False), ("The nurse is late.", False)])
def test_somebody_dead_is_told_from_a_phone_that_died(world, text, dead):
    assert scene.mourning(world, text) is dead


@pytest.mark.parametrize("text, so", [("Your sister is in the hospital.", True), ("Your mother has cancer.", True), ("The king had a heart attack.", True), ("Your heart is with the king.", False), ("Your son has disappeared.", True), ("Their daughter went missing.", True), ("Your umbrella disappeared.", False), ("Your friend is missing the train.", False), ("You missed the train.", False), ("Your house burned down.", True)])
def test_what_is_no_matter_for_a_joke_is_known(text, so):
    assert scene.grave(text) is so


def test_the_good_side_of_something_grave_is_told_gently(world):
    ways = {way for way, _ in bright.GENTLE}
    got = made(world, "bright", "The nurse had an accident with your bicycle in the desert.")
    assert got and set(got) <= ways and not ways & {way for way, _ in bright.FRAMES}
    assert not set(made(world, "bright", "The nurse stole your bicycle in the desert.")) & ways
    burned = made(world, "bright", "The castle burned down in the desert.")
    assert burned and set(burned) <= ways and {"for each other", "rest"} <= set(got) and not {"for each other", "rest"} & set(burned)  # nobody has to get well


@pytest.mark.parametrize("kind", [kind for kind in KINDS if kind in spin.TAILS])
def test_a_thought_that_goes_on_begins_with_a_thought_and_tells_how_it_goes_on(world, kind):
    got = [m for some in made(world, kind).values() for m in some]
    plain, spun = {m.text: m for m in got if not m.tail}, [m for m in got if m.tail]
    assert spun and {m.tail.removeprefix(phrases.TAIL) for m in spun} <= {way for sort in (kind, "design") if sort in spin.TAILS for way, _ in spin.TAILS[sort]}
    for m in spun:
        begins = max((text for text in plain if m.text.removeprefix("first ").startswith(text)), key=len, default=None)
        assert begins is not None and m.clues["spun"] == 1.0, m.text
        assert phrases.alike(world, m, plain[begins]) == 1.0 and m.way in {x.way for x in plain.values() if x.text == begins}  # only one of the two is ever said


def test_what_goes_on_with_another_thought_goes_on_with_a_likely_one_of_another_form(world, monkeypatch):
    makes = lambda text, way, sense: phrases.Made(text, way, (), 0.5, {"sense": sense})
    thoughts = [makes("fold the shirt", "coin", 0.1), makes("ask the king", "ask who can", 0.9), makes("open the closet", "order", 0.0), makes("steal a kite, or two", "rent", 1.0)]
    monkeypatch.setattr(spin, "weighed", lambda memory, kind, what, m, asked: m.clues["sense"])
    monkeypatch.setattr(spin, "BEST", 1)
    monkeypatch.setitem(spin.TAILS, "solve", (("if not", "{a}, and if that does not help, {other}"),))
    assert set(spin.ACTS) >= {m.way for m in thoughts}
    out = {m.text for seed in range(9) for m in spin.spun(world, "solve", "You lost it.", thoughts, random.Random(seed))}
    assert "fold the shirt, and if that does not help, ask the king" in out and not any("kite" in text for text in out)
    monkeypatch.setattr(spin, "BEST", 4)  # with four thoughts that is the first of them alone, but never fewer than there are
    assert not any(text.startswith("ask the king, and if that does not help, ask") for text in out)


def test_what_one_does_goes_on_otherwise_than_what_one_has_made():
    sort = lambda text, way: spin.sort_of("solve", phrases.Made(text, way, (), 0.5))
    assert (sort("toss a coin", "coin"), sort("a robot elephant that carries it", "goal robot"), sort("signs that say no", "signs")) == ("solve", "design", None)
    assert spin.ACTS >= {way for key in ("missing", "goal", "people", "mishap", "any") for way, _ in solve.FRAMES[key]}


def test_where_a_joke_would_hurt_a_thought_goes_on_with_a_gentle_one_only(world):
    ways = {way for way, _ in bright.GENTLE}
    got = [m for some in made(world, "bright", "The nurse had an accident with your bicycle in the desert.").values() for m in some if m.tail]
    assert got and {m.tail for m in got} == {"+besides"} and {m.way for m in got} <= ways


def test_two_thoughts_that_go_on_alike_are_of_one_form(world):
    makes = lambda text, way, tail: phrases.Made(text, way, (), 0.5, {tail: 1.0} if tail else {})
    a, b, c = makes("fold it, and film it", "coin", "+film"), makes("ask them, and film it", "rent", "+film"), makes("open the closet", "order", "")
    assert phrases.same_form(a, b) and not phrases.same_form(a, c) and not phrases.same_form(c, makes("steal a kite", "rent", ""))


def test_a_sentence_about_something_grave_makes_no_joke(world):
    got = made(world, "feels", "You steal honey in the hospital.")
    assert set(got) <= set(feel.GENTLE) < {way for way, _ in feel.SENTENCES}


@pytest.mark.parametrize("text, so", [
    ("Your neighbour's favourite colour is grey.", "Your neighbor's favorite color is gray."), ("What if lorries flew?", "What if trucks flew?"), ("Mum lost her jewellery", "Mom lost her jewelry"),
    ("The four of us pour flour.", "The four of us pour flour."), ("An hour of labour in the harbour", "An hour of labor in the harbor"), ("programmers", "programmers"),
])
def test_british_spelling_is_read_as_the_memory_spells(text, so):
    assert american(text) == so


def test_a_thing_is_named_after_what_does_the_same_for_something_else(world_file, alter):
    m = Memory(alter(world_file, "insert into use select id, 'open the closet', 'x' from word where text = 'umbrella'", "insert into use select id, 'open the castle', 'x' from word where text = 'teapot'"))
    umbrella, closet, teapot = map(m.find, ("umbrella", "closet", "teapot"))
    (first, second, a, b), = nick.counterparts(m, umbrella)
    assert (a, b) == (closet, teapot) and 0 < first <= 1 and second == 1 / 3
    got = [x for seed in range(3) for x in nick.made(m, "umbrella", random.Random(seed)) if x.way == "does the same"]
    assert {x.text for x in got} == {"closet teapot"}
    assert not nick.counterparts(m, m.find("raft"))  # nobody told what it is for


@pytest.mark.parametrize("sure, wanted, said", [(0.9, 5, 5), (0.6, 5, 3), (0.6, 2, 2), (0.3, 5, 3), (0.2, 5, 0)])
def test_who_finds_hardly_anything_good_enough_says_the_best_few(world, monkeypatch, sure, wanted, said):
    """What is worth less than half is not said, unless there would be hardly an answer; and what hardly works is never said."""
    monkeypatch.setattr(phrases, "weighed", lambda memory, kind, what, made, asked=frozenset(): sure if what == "sense" else 0.4)
    ways = [phrases.Made(f"{a} {b}", f"{a}", (world.ids[a], world.ids[b]), 0.5) for a, b in pairwise(("umbrella", "castle", "crow", "honey", "river", "sunset", "teapot", "alien"))]
    got = phrases.imagine(world, "nick", ways, IDEAL["nick"], enough=wanted)
    assert len(got) == said and all(x.sure == sure for x in got)


def test_what_one_does_meanwhile_hardly_tells_how_one_feels(world):
    with_it, without = (feel.felt(world, text) for text in ("You steal honey while you are riding a bicycle.", "You steal honey."))
    beside = feel.felt(world, "You are riding a bicycle.")
    if with_it and without and beside:
        first = lambda got: max(got, key=got.get)
        assert first(with_it) == first(without)


def test_a_chicken_walks_about_as_one(world_file, alter):
    m = Memory(alter(world_file, "insert into word select 901, 'chicken', noun, 5, freq, conc, vec from word where text = 'crow'"))
    assert stage.one(m, 901) == "a chicken"
