"""Why people hold to something odd: how the question is read, what sort of oddness it is, and what is said to it, on the small world of `conftest.py`."""

import random
import re

import pytest

from brain.calc.creative import custom, speak, why
from brain.calc.creative.memory import PERSON, Memory, blob, unit
from brain.calc.creative.slots import SLOT

FORMS = {"it", "is", "has", "wants", "its", "them", "was", "does", "knows", "needs", "the_x", "ordinary", "a_x"}  # what goes by whom one speaks of
KOREAN = {"umbrella": "우산", "kite": "연", "king": "왕", "nurse": "간호사", "cat": "고양이", "honey": "꿀"}
PLACES = {"keeper", "act_x", "act", "a_being", "was_beings", "beings", "part", "a_part", "parts", "too_many"}  # what the memory fills
MORE = [  # people need these for it, and who runs what is a word of the memory here
    ("needs", "umbrella", "walk in the desert", 3), ("needs", "bicycle", "ride to the castle", 3), ("needs", "candle", "read in the closet", 3), ("needs", "teapot", "drink honey", 3), ("alone", "", "sleep", 5),
]


@pytest.fixture
def world(world_file, alter):
    vector = blob(unit([1.0, 1.0, 1.0, 1.0, 2.0]))
    people = [("insert into word values (?, ?, ?, ?, ?, ?, ?)", (900 + k, word, noun, field, 4.0, 4.5, vector)) for k, (word, noun, field) in enumerate((("person", 1, PERSON), ("somebody", 1, PERSON), ("someone", 1, PERSON), ("sneeze", 0.3, 0)))]
    return Memory(alter(world_file, *people, *(("insert into deed values (?, ?, ?, ?)", row) for row in MORE)))


@pytest.fixture
def named(world_file, alter):
    """The small world with Korean names for what the reasons here speak of."""
    return Memory(alter(world_file, *(order for en, ko in KOREAN.items() for order in (f"insert or replace into name select id, '{ko}' from word where text = '{en}'", f"insert into ko values ('{ko}', '명사', 1, 0, '{en}', '', '', '{en}')"))))


def said(world, text, *seeds):
    """What is said to it by the new frames, by the way it is put."""
    out = {}
    for seed in seeds or (1,):
        for m in why.made(world, text, random.Random(seed)):
            if m.way in custom.SORTED:
                out.setdefault(m.way, set()).add(m.text)
    return out


# ---- how the question is read


@pytest.mark.parametrize("text, rest", [
    ("It's odd that the cats sleep in the closet.", "the cats sleep in the closet."), ("It is strange how the moon whispers at 3 PM.", "the moon whispers."), ("It is common for people to howl. Why?", "people howl."),
    ("It's peculiar to see that kites glow.", "that kites glow."), ("We often notice that the nurse opens umbrellas.", "the nurse opens umbrellas."), ("One might observe kites in the closet.", "kites in the closet."),
    ("A cat was seen riding a bicycle.", "a cat was riding a bicycle."), ("Umbrellas have been found lying in the desert.", "umbrellas have been lying in the desert."), ("The nurses are instructed to whisper.", "the nurses whisper."),
    ("A pair of shirts has a candle.", "the shirts has a candle."), ("My coworker folds kites.", "my colleague folds kites."), ("Some folks sleep in the bathtub.", "some people sleep in the bathtub."),
    ("The hotel's kitchen glows.", "the kitchen glows."), ("The small hotel's kitchen glows.", "the kitchen glows."), ("The hotel allows no kites.", "the hotel allows kites."), ("Many sleeping in the closet howl.", "people sleeping in the closet howl."),
])
def test_what_is_odd_is_taken_out_of_the_sentence(text, rest):
    assert why.matter(text).replace(" .", ".").strip() == rest


def test_who_lacks_something_has_not_stopped_and_somebody_is_they(world):
    assert not why.odd(world, "The nurse rides a bicycle without a shirt.").never and why.odd(world, "The nurse never rides a bicycle.").never
    assert not why.odd(world, "The nurse rides to the castle with no stops.").ended
    assert why.odd(world, "Somebody sleeps in the bathtub.").several and why.odd(world, "Someone sleeps in the bathtub.").several and not why.odd(world, "The nurse sleeps in the bathtub.").several


def test_what_is_done_to_what_somebody_has_is_no_deed_of_theirs(world):
    assert why.odd(world, "The nurse has a castle opened every day.").deed == "" and why.odd(world, "The nurse has a big pillow folded by the king.").deed == ""
    assert why.odd(world, "The nurse has opened a castle.").deed == "open a castle"


def test_what_cannot_be_done_is_not_avoided(world):
    unable, avoided = why.odd(world, "The nurse cannot open umbrellas."), why.odd(world, "The nurse never opens umbrellas.")
    assert unable.unable and not avoided.unable and custom.sorts(world, unable, "the nurse cannot open umbrellas.") == () and custom.sorts(world, avoided, "the nurse never opens umbrellas.") == ("never",)
    assert "the last one who did so got stuck" in {m.text for m in why.by_what_is_usual(world, avoided)} and not list(why.by_what_is_usual(world, unable))


def test_a_long_deed_is_not_said_again(world):
    long = why.odd(world, "The nurse steals honey in the castle in the desert by the river at sunset.")
    assert len(long.deed.split()) > why.LONG and long.so == "do so" and why.odd(world, "The nurse steals honey.").so == "steal honey"


# ---- what sort of oddness it is


@pytest.mark.parametrize("text, sorts", [
    ("A teapot comes with a built-in candle.", ("made",)), ("The umbrella is made of chocolate.", ("made",)), ("The hotel gives every guest honey.", ("held", "seen")), ("The castle opens only at sunset.", ("held", "seen")),
    ("Many people keep honey in the bathtub.", ("habit",)), ("Some people can howl.", ("can",)), ("The nurse sleeps in the bathtub every night.", ("one",)), ("The nurses sleep in the bathtub.", ("one", "habit")),
    ("The king makes the nurses sleep in the bathtub.", ("held", "one")), ("The nurse never sleeps in the bed.", ("never",)), ("The cats never sleep in the bed.", ()),
    ("A cat rides a bicycle.", ("seen", "has", "acts")), ("Cats always howl.", ("always", "acts")), ("The moon always whispers.", ("always",)), ("An umbrella lies in the desert.", ("seen", "found")),
])
def test_what_is_odd_is_odd_in_a_way_of_its_own(world, text, sorts):
    text = why.matter(text)
    assert custom.sorts(world, why.odd(world, text), text) == sorts


def test_what_a_body_does_is_no_habit(world):
    for text, sort in (("many people howl.", "habit"), ("many people sneeze.", "body")):
        assert custom.sorts(world, why.odd(world, text), text) == (sort,)


# ---- what is said to it


def test_what_somebody_made_was_made_by_somebody(world):
    got = said(world, "A teapot comes with a built-in candle.", *range(6))
    assert "the inventor loves candles more than anything else" in got["fond of it"] and "too many candles were left over" in got["left over"] and "the factory has mixed up two orders" in got["two orders"]
    assert "the inventor could not decide between a teapot and a candle" in got["could not decide"] and "the teapot did not want to be an ordinary teapot" in got["not ordinary"]
    assert "whoever has it can drink honey and read in the closet at the same time" in got["both at once"] and "the inventor once wanted to read in the closet and had no candle" in got["had none"]
    assert not got.keys() & {way for sort in ("held", "habit", "one") for way, _ in custom.TABLES[sort]}


def test_a_rule_has_somebody_who_made_it(world):
    got = said(world, "The hotel gives every guest honey.", *range(4))
    assert "the manager has lost a bet" in got["keeper's bet"] and "too much honey was left over" in got["leftovers"] and "best customers" in got
    assert "the king has lost a bet" in said(world, "The castle opens only at sunset.")["keeper's bet"] and "best customers" not in said(world, "The castle opens only at sunset.", *range(4))


def test_one_and_many_are_spoken_of_as_such(world):
    one, many = said(world, "The nurse sleeps in the bathtub every night."), said(world, "Many people keep honey in the bathtub.")
    assert "the nurse has forgotten why and does not dare to stop" in one["forgot why"] and "a rich aunt has left them money on this condition" in one["rich aunt"]
    assert "their grandmothers did so, too" in many["grandmothers"] and "the honey asked for it" in many["asked for it"]


def test_a_beast_has_what_it_should_not_have_from_somebody(world):
    got = said(world, "A cat rides a bicycle.", *range(4))
    assert any(re.fullmatch(r"the bicycle really belongs to an? \w+", t) for t in got["really belongs"]) and "it is tired of being an ordinary cat" in got["tired of it"] and "it wants to ride to the castle" in got["wants it too"]
    assert "they lost a bet at the beginning of the world" in said(world, "Cats always howl.")["first bet"] and "it fell off a truck" in said(world, "An umbrella lies in the desert.")["fell off a truck"]


def test_the_odd_piece_is_what_goes_least_with_the_rest(world):
    text = "the nurse keeps the honey and a teapot in the bathtub."
    what = why.odd(world, text)
    assert world.texts[custom.odd_piece(world, what, text, what.x)] in ("honey", "bathtub") and custom.odd_piece(world, what, "the nurse sleeps.", what.x) is None


@pytest.mark.parametrize("act, well", [("open umbrella", False), ("open the umbrella", True), ("open umbrellas", True), ("sleep in bed", True), ("steal their bicycle", True), ("play kite", True), ("steal honey", True), ("howl", True), ("open the top of umbrella", False), ("open the top of the umbrella", True), ("ride for the king", True), ("walk with umbrella", False)])
def test_what_is_only_noted_down_is_not_said(world, act, well):
    assert custom.whole(world, act) is well


# ---- the frames


def test_every_place_of_a_frame_can_be_filled_and_no_name_means_two_things():
    named = {}
    for sort, table in custom.TABLES.items():
        assert len(table) >= 4 and len({way for way, _ in table}) == len(table), sort
        for way, frame in table:
            assert {m[1] for m in SLOT.finditer(frame)} <= FORMS | PLACES, (sort, way)
            assert named.setdefault(way, frame) == frame, (sort, way)
    assert set(custom.TABLES) == {"made", "held", "habit", "one", "seen", "found", "acts", "wears", "has", "can", "body", "never", "always"}


def test_who_runs_a_place_is_one_word_and_runs_only_places():
    assert len(custom.RUN) > 50 and all(re.fullmatch("[a-z]+", w) for pair in custom.RUN.items() for w in pair) and not custom.RUN.keys() & custom.RUN.values()
    assert custom.SELLERS <= set(custom.RUN.values())


def test_every_new_reason_can_be_told_in_korean(named):
    one = {"it": "it", "is": "is", "has": "has", "wants": "wants", "its": "its", "them": "it", "was": "was", "does": "does", "knows": "knows", "needs": "needs", "the_x": "the umbrella", "ordinary": "an ordinary umbrella", "a_x": "an umbrella", "was_beings": "was a king"}
    many = {"it": "they", "is": "are", "has": "have", "wants": "want", "its": "their", "them": "them", "was": "were", "does": "do", "knows": "know", "needs": "need", "the_x": "the umbrellas", "ordinary": "ordinary umbrellas", "a_x": "umbrellas", "was_beings": "were kings"}
    put = {"keeper": "king", "act_x": "sleep", "act": "steal honey", "a_being": "a nurse", "beings": "nurses", "part": "kite", "a_part": "a kite", "parts": "kites", "too_many": "too many kites were"}
    of_one = {way for sort in ("habit", "can", "body") for way, _ in custom.TABLES[sort]}  # these are said of many people only
    missed = [(way, text) for table in custom.TABLES.values() for way, frame in table for forms in ((many,) if way in of_one else (one, many)) if speak.say(named, "why", text := frame.format(**forms, **put)) is None]
    assert missed == []


@pytest.mark.parametrize("said_, korean", [
    ("the nurse has forgotten why and does not dare to stop", "간호사는 왜 그러는지 잊어버렸는데 그만둘 용기가 나지 않기 때문이다"), ("the boss has lost a bet", "사장이 내기에서 졌기 때문이다"),
    ("the inventor once wanted to steal honey and had no umbrella", "발명가가 언젠가 꿀을 훔치려고 했는데 우산이 없었기 때문이다"), ("the king is secretly a cat", "왕이 알고 보면 고양이이기 때문이다"),
    ("whoever has it can steal honey and open umbrellas at the same time", "꿀을 훔칠 수도 있고 우산을 펼 수도 있기 때문이다"), ("it is an advertisement for kites", "연 광고이기 때문이다"),
])
def test_the_new_reasons_in_korean(named, said_, korean):
    assert speak.say(named, "why", said_) == korean
