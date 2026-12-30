"""Situations told in a few sentences, and what is made of them: problems of daily life, two things put together, titles, what to study and how to
test it, the good side, feelings and nicknames, on the small world of `conftest.py`."""

import random
import re

import pytest

from brain.calc.creative import bright, combine, feel, kinds, needed, nick, phrases, scene, slots, stage, study, title
from brain.calc.creative.forms import american
from brain.calc.creative.memory import Memory, blob, unit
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
        "solve_people": {"who", "do", "they_do", "does", "did", "doing", "treat", "chore", "being", "gift", "thing", "things"}, "combine": {"a", "b"},
        "research": {"living", "things", "thing", "it", "human", "lack", "mystery", "new", "trade", "being", "count"}, "research_never": {"do", "doing", "living"}, "research_also": {"do", "doing", "living"},
        "experiment_one": {"one", "do", "doing", "trade", "being", "where", "treat"}, "experiment_is": {"one", "role", "a_role", "tool"},
        "experiment": {"who", "whom", "else", "stream", "able", "x", "the_x", "more_x", "heard", "noise", "solid", "do", "doing", "stuff", "costume", "cond", "living", "things", "thing", "it", "new", "trade", "being"},
        "title": {"who", "phrase", "thing", "only", "things", "a_thing", "other", "image", "never", "feeling", "do", "did", "does", "doing"}, "title_plays": {"who", "thing", "only", "things", "a_thing", "other", "image", "never", "feeling", "do", "did", "does", "doing"},
        "bright": {"leisure", "a_leisure", "new", "a_new", "more_new", "trade", "chore", "glad", "treat", "worse", "virtue", "who", "being", "again"}, "feel_like": {"feeling", "felt", "image", "body", "who"},
        "feel_evoke": {"do", "does", "doing", "a_who", "another", "whos", "where"}, "solve_crowd": {"who", "do", "does", "doing", "chore", "treat", "beasts", "being"},
        "bright_grave": {"gentle", "strength", "ill"},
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


def test_two_things_serve_what_is_wanted_and_nothing_big_is_hung_or_tied(world):
    got = made(world, "combine")
    texts = said(got)
    assert any(t.startswith("a teapot") for t in texts) and not any("honey" in t for t in texts)
    assert combine.made(world, "keep the honey warm", random.Random(1)) and {m.parts[0] for m in combine.made(world, "keep the honey warm", random.Random(1))} == {m.parts[0] for m in combine.made(world, "warm the honey", random.Random(1))}
    big = [m for way, some in got.items() if way not in (combine.LOOSE, combine.SAME) for m in some if stage.big(world, m.parts[0])]
    assert not big, big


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
    assert "film" in made(world, "experiment", "You think that cats can steal bread.") and "blindfold" not in made(world, "experiment", "You think that cats can steal bread.")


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


@pytest.mark.parametrize("text, so", [("Your sister is in the hospital.", True), ("Your mother has cancer.", True), ("The king had a heart attack.", True), ("Your heart is with the king.", False), ("You missed the train.", False), ("Your house burned down.", True)])
def test_what_is_no_matter_for_a_joke_is_known(text, so):
    assert scene.grave(text) is so


def test_the_good_side_of_something_grave_is_told_gently(world):
    ways = {way for way, _ in bright.GENTLE}
    got = made(world, "bright", "The nurse had an accident with your bicycle in the desert.")
    assert got and set(got) <= ways and not ways & {way for way, _ in bright.FRAMES}
    assert not set(made(world, "bright", "The nurse stole your bicycle in the desert.")) & ways
    burned = made(world, "bright", "The castle burned down in the desert.")
    assert burned and set(burned) <= ways and {"for each other", "rest"} <= set(got) and not {"for each other", "rest"} & set(burned)  # nobody has to get well


def test_a_sentence_about_something_grave_makes_no_joke(world):
    got = made(world, "feels", "You steal honey in the hospital.")
    assert set(got) <= set(feel.GENTLE) < {way for way, _ in feel.SENTENCES}


@pytest.mark.parametrize("text, so", [
    ("Your neighbour's favourite colour is grey.", "Your neighbor's favorite color is gray."), ("What if lorries flew?", "What if trucks flew?"), ("Mum lost her jewellery", "Mom lost her jewelry"),
    ("The four of us pour flour.", "The four of us pour flour."), ("An hour of labour in the harbour", "An hour of labor in the harbor"), ("programmers", "programmers"),
])
def test_british_spelling_is_read_as_the_memory_spells(text, so):
    assert american(text) == so
