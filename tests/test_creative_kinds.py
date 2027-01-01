"""The questions that are answered with sentences, on a small memory whose every fact stands in `conftest.py`."""

import math
import random
import re
from types import SimpleNamespace

import pytest

from brain.calc.creative import ask, improve, kinds, needed, onward, phrases, plots, poem, stage, story, suppose, think, uses, were, whatif, why
from brain.calc.creative.forms import an, did, does, doing, done, many
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.think import Mind
from brain.calc.creative.words import tokens

IDEAL = Mind(reach=10**9, strict=0.3, hold=0.5)


@pytest.fixture
def world(world_file):
    return Memory(world_file)


def by_way(made):
    out = {}
    for m in made:
        out.setdefault(m.way, set()).add(m.text)
    return out


def made(world, kind, cue, seed=1):
    return kinds.MAKERS[kind](world, cue, random.Random(seed))


# ---- how a word is written in a sentence


@pytest.mark.parametrize("one, more", [("cat", "cats"), ("bookshelf", "bookshelves"), ("grandchild", "grandchildren"), ("fireman", "firemen"), ("human", "humans"), ("oasis", "oases"), ("berry", "berries"), ("toy", "toys"),
                                       ("glass", "glasses"), ("sheep", "sheep"), ("alarm clock", "alarm clocks"), ("samurai", "samurai"), ("mongoose", "mongooses")])
def test_more_than_one_of_it(one, more):
    assert many(one) == more


@pytest.mark.parametrize("noun, right", [("apple", "an apple"), ("hour", "an hour"), ("unicorn", "a unicorn"), ("umbrella", "an umbrella"), ("one-way street", "a one-way street"), ("horse", "a horse"), ("ufo", "a ufo")])
def test_the_article_follows_the_sound(noun, right):
    assert an(noun) == right


@pytest.mark.parametrize("act, now, before, over, while_", [
    ("carry", "carries", "carried", "carried", "carrying"), ("steal", "steals", "stole", "stolen", "stealing"), ("sit down", "sits down", "sat down", "sat down", "sitting down"), ("stop", "stops", "stopped", "stopped", "stopping"),
    ("open", "opens", "opened", "opened", "opening"), ("tie", "ties", "tied", "tied", "tying"), ("free", "frees", "freed", "freed", "freeing"), ("wash", "washes", "washed", "washed", "washing"),
    ("unzip", "unzips", "unzipped", "unzipped", "unzipping"), ("go", "goes", "went", "gone", "going"), ("have fun", "has fun", "had fun", "had fun", "having fun"), ("be late", "is late", "was late", "been late", "being late"), ("play chess", "plays chess", "played chess", "played chess", "playing chess"),
    ("shrink", "shrinks", "shrank", "shrunk", "shrinking"), ("undo zippers", "undoes zippers", "undid zippers", "undone zippers", "undoing zippers"), ("relay news", "relays news", "relayed news", "relayed news", "relaying news"),
])
def test_what_somebody_does_and_did(act, now, before, over, while_):
    assert (does(act), did(act), done(act), doing(act)) == (now, before, over, while_)


# ---- what a sentence is furnished with


@pytest.mark.parametrize("act, thing, said", [("switch off", "it", "switch it off"), ("switch off", "the lamp", "switch off the lamp"), ("sit under", "it", "sit under it"), ("put {} to sleep", "a cat", "put a cat to sleep")])
def test_small_words_stand_behind_it_and_before_a_noun(act, thing, said):
    assert stage.with_it(act, thing) == said


def test_words_are_drawn_until_there_are_no_more():
    rng = random.Random(0)
    assert sorted(stage.some(rng, "abc", 9)) == ["a", "b", "c"] and len(stage.some(rng, "abc", 2)) == 2 and stage.some(rng, (), 1) == []


def test_what_a_text_is_about_goes_by_the_singular(world):
    assert [world.texts[i] for i in stage.heads(world, "When the cats opened my umbrellas...")] == ["cat", "umbrella"]


@pytest.mark.parametrize("text, own, form", [("When I opened my closet...", "my", "clause"), ("At the zoo we...", "our", "verb"), ("The nurse called to tell me...", "the", "that"), ("They said that", "their", "that")])
def test_what_is_missing_and_whose_the_things_are(text, own, form):
    assert (stage.owner(text), stage.shape(text)) == (own, form)


@pytest.mark.parametrize("word, how, said", [("sleep", "mass", "sleep"), ("nightmare", "one", "a nightmare"), ("love", "mass", "love"), ("honey", "mass", "honey"), ("moon", "one", "a moon")])
def test_what_one_cannot_see_takes_no_article_unless_there_are_told_to_be_several(world_file, alter, word, how, said):
    m = Memory(alter(world_file, "insert into deed values ('several', '', 'nightmare', 0.4)"))
    assert (stage.countable(m, m.ids[word]), stage.one(m, m.ids[word])) == (how, said)


# ---- how it goes on


def test_a_beginning_goes_on_with_what_is_there_and_with_who_has_no_business_there(world):
    ways = by_way(made(world, "next", "When I opened my closet..."))
    assert "a moth was folding my shirts" in ways["intruder"]
    assert ways["turned"] == {"the closet turned into a shirt"} and "there was a whole desert inside" in ways["elsewhere"]
    assert all("shirts" in text for text in ways["loan"])
    assert ways["voice"] == {"I began to howl like a cat"} and any(re.fullmatch(r"I swapped \w+ with a cat", text) for text in ways["swapped"])  # who howls comes from memory
    assert "a moth as big as an elephant was waiting there" in ways["other size"] and "a sign said that cats were not allowed there" in ways["not allowed"]


def test_one_finds_a_map_or_an_egg_and_what_is_there_floats(world_file, alter):
    known_well = "insert into edge values ('assoc', (select id from word where text = 'cat'), (select id from word where text = 'kite'), 0.9)"
    ways = by_way(made(Memory(alter(world_file, known_well)), "next", "When I opened my closet..."))
    assert "I found a map that led to a desert" in ways["map"] and ways["floats"] == {"my shirts floated up into the air"}
    assert ways["egg"] == {"I found an egg as big as a kite"}


def test_the_form_of_the_answer_fits_the_beginning(world):
    after_we, told = made(world, "next", "At the castle we..."), made(world, "next", "The nurse called to tell me...")
    assert {m.text.split(" ")[0] for m in after_we} <= {"found", "lent", "saw", "noticed", "heard", "met", "shrank", "turned", "swapped", "began"}
    assert told and all(m.text.startswith("that ") for m in told)


def test_the_easier_answer_is_the_one_with_who_has_to_do_with_it(world):
    folding = {m.text: m for m in made(world, "next", "When I opened my closet...") if m.way == "intruder"}
    moth = folding.pop("a moth was folding my shirts")
    assert all(moth.strong > other.strong for other in folding.values()) and moth.clues["tie"] == 1.0


# ---- what is so, and what if


def test_what_is_so_comes_from_what_texts_and_people_say(world):
    ways = by_way(made(world, "so", "huge"))
    assert ways["thing"] == {"an elephant", "a castle"} and "an elephant's bathtub" in ways["belonging"]


def test_nobody_real_no_country_and_no_kind_of_people_is_named_for_being_so(world_file, alter):
    new = [("napoleon", 18, 0.0), ("fatty", 18, 3.1), ("ogre", 18, 4.5), ("russia", 15, 4.6), ("tokyo", 15, 0.0), ("mistake", 4, 2.0), ("midnight", 28, 3.1)]
    orders = [("insert into word select max(id) + 1, ?, 1, ?, 3.0, ?, (select vec from word where text = 'king') from word", x) for x in new]
    told = [("insert into edge select 'as', q.id, w.id, 90 from word q, word w where q.text = 'huge' and w.text = ?", (x[0],)) for x in new]
    ways = by_way(made(Memory(alter(world_file, *orders, *told)), "so", "huge"))
    assert "an ogre" in ways["thing"] and ways["idea"] == {"mistake", "midnight"}
    assert {text.split("'s ")[1] for text in ways["somebody's"]} == {"mistake"}


def test_only_who_has_wings_has_huge_ones(world_file, alter):
    """What not every animal has is said of those only that the memory ties to it."""
    m = Memory(alter(world_file, "insert into word select 930, 'wing', 1, 8, 3.0, 4.8, zeroblob(length(vec)) from word where text = 'candle'", "insert into edge select 'as', q.id, 930, 90 from word q where q.text = 'huge'",
                     "insert into edge select 'as', q.id, w.id, 90 from word q, word w where q.text = 'huge' and w.text in ('crow', 'cat')", "insert into edge select 'part', w.id, 930, 1.0 from word w where w.text = 'crow'"))
    owners = {text.split("'s ")[0] for text in by_way(made(m, "so", "huge"))["belonging"] if text.endswith("'s wing")}
    assert owners == {"a crow"}


def test_an_odd_thing_happens_to_who_tells_it_or_they_only_dreamt(world):
    ways = by_way(made(world, "next", "When she opened her closet..."))
    assert "a cat woke up, and it had all been its dream" in ways["dreams"] and {"she turned into a crow", "she turned into a whale"} <= ways["became"]
    assert "a family of moths was living in it" in ways["lives in"] and "there was a letter from a moth in it" in ways["letter"]


def test_what_follows_hangs_on_what_is_gone_and_not_the_other_way_round(world):
    assert "pillows would be used as parachutes" in by_way(made(world, "whatif", "sleep"))["serves"]
    assert not any("sleep" in m.text for m in made(world, "whatif", "pillow") if m.way in ("serves", "no more"))


def test_who_did_what_cannot_be_done_any_more_does_something_else(world):
    ways = by_way(made(world, "whatif", "sleep"))
    assert ways["no longer"] == {"cats would no longer sleep", "nurses would no longer sleep"}
    assert ways["they instead"] and all(re.fullmatch(r"(cats|nurses) would (?!sleep).+ instead of sleeping", text) for text in ways["they instead"])


def test_only_what_one_can_hold_is_made_anew_or_guarded_and_no_moon_is_smuggled(world):
    honey, sleep, moon = (by_way(made(world, "whatif", x)) for x in ("honey", "sleep", "moon"))
    assert "the last bit of honey would be guarded by a butler" in honey["guarded"] and "smugglers would bring honey from the moon" in honey["smuggled"] and "made anew" in honey
    assert "treasure hunters would look for the last bit of honey at the bottom of the sea" in honey["treasure"]
    assert {"guarded", "made anew", "treasure", "stands in", "smuggled"}.isdisjoint(sleep) and {"guarded", "smuggled", "treasure", "sold", "exhibits", "auction"}.isdisjoint(moon)


def test_what_one_cannot_hold_is_sold_and_others_are_paid_to_do_it(world_file, alter):
    m = Memory(alter(world_file, "insert into deed values ('several', '', 'nightmare', 0.4)"))
    honey, sleep, nightmare = (by_way(made(m, "whatif", x)) for x in ("honey", "sleep", "nightmare"))
    assert sleep["hoarded"] == {"one could buy sleep only on the black market"} and "hoarded" not in honey
    assert "pharmacies would sell sleep as a pill" in sleep["sold"] and "vending machines would sell nightmares in cans" in nightmare["sold"] and "sold" not in honey
    assert sleep["does it for them"] == {"people would pay cats to sleep for them", "people would pay nurses to sleep for them"}


def test_what_is_gone_is_dreamt_of_and_painted(world):
    honey, sleep = (by_way(made(world, "whatif", x)) for x in ("honey", "sleep"))
    assert honey["dreamt of"] == {"people would dream of honey every night"} and "dreamt of" not in sleep
    assert honey["from memory"] == {"painters would paint honey from memory"} and honey["posters"] == {'there would be posters that say "bring back honey"'}
    assert any(re.fullmatch(r"\w+ would cost a fortune", text) for text in honey["fortune"]) and "fortune" not in sleep


def test_what_one_has_much_or_little_of_is_not_counted(world_file, alter):
    world = Memory(alter(world_file, "insert into deed values ('several', '', 'nightmare', 1)"))
    assert whatif.called(world, world.ids["nightmare"], "nightmare") == ("nightmares", False)
    assert whatif.called(world, world.ids["nightmare"], "What if there were only half as much nightmare?") == ("nightmare", False)
    assert whatif.called(world, world.ids["umbrella"], "What if there were no umbrella?") == ("umbrellas", True) and whatif.called(world, world.ids["moon"], "no moon") == ("the moon", True)


def test_what_is_scarce_is_not_gone(world):
    less, none = (by_way(made(world, "whatif", asked)) for asked in ("What if there were only half as much honey?", "What if there were no honey?"))
    assert less["queue"] == {"people would stand in line for honey all night"} and less["museum"] == {"one would see honey only in museums"} and less["rationed"] and less["shared"]
    assert all(text.endswith("s would guard the rest of the honey") for text in less["guarded"]) and less["fortune"] == none["fortune"]
    assert {"posters", "from memory", "treasure", "auction", "nobel"}.isdisjoint(less) and {"queue", "rationed"}.isdisjoint(none)


@pytest.mark.parametrize("asked, moved, was", [("What if there were only half as much honey?", "there is still enough honey", "how much honey"), ("What if there were fewer umbrellas every year?", "there are still enough umbrellas", "how many umbrellas")])
def test_there_is_less_honey_and_there_are_fewer_umbrellas(world, asked, moved, was):
    ways = by_way(made(world, "whatif", asked))
    assert ways["moved"] == {f"people would move to where {moved}"} and ways["how it was"] == {f"a museum would show {was} there used to be"}


def test_who_does_it_does_it_half_as_fast(world):
    ways = by_way(made(world, "whatif", "What if people had only half as much sleep?"))
    assert "cats would sleep only half as fast" in ways["half as fast"] and "only every second cat would still sleep" in ways["every second"]


def test_nobody_has_a_force_so_nobody_stands_in_line_for_it(world_file, alter):
    ways = by_way(made(Memory(alter(world_file, "update word set cat = 19, conc = 2.5 where text = 'sleep'", "insert into deed values ('brings', 'sleep', 'honey', 0.5)")), "whatif", "What if there were only half as much sleep?"))
    assert {"queue", "museum", "guarded", "blamed"}.isdisjoint(ways) and "less effect" in ways


@pytest.mark.parametrize("asked", ["What if there were no more sleep?", "What if there were only half as much sleep?"])
def test_what_held_one_back_no_longer_does(world, monkeypatch, asked):
    """Only who has fingers carries something on one of them, and what floats floats somewhere."""
    monkeypatch.setitem(whatif.EASED, "sleep", (("leaps", "{beings} would jump over {a_giant}"), ("finger", "{folk} would carry {a_giant} on one finger"), ("floats", "{a_giant} would float over {a_place}")))
    ways = by_way(made(world, "whatif", asked))
    assert ways["leaps"] and all(re.fullmatch(r"\w+ would jump over an? (castle|elephant|whale)", text) for text in ways["leaps"]) and not any("elephants would jump over an elephant" in text for text in ways["leaps"])
    assert "an elephant would float over a castle" in ways["floats"]
    assert ways["finger"] and all(world.cat[stage.noun(world, text.split(" ")[0])] == whatif.PERSON for text in ways["finger"])


@pytest.mark.parametrize("way, words", [f for frames in whatif.EASED.values() for f in frames])
def test_every_frame_of_what_held_one_back_can_be_filled(way, words):
    assert way not in {w for w, _ in whatif.IF_GONE + whatif.IF_SCARCE} and set(re.findall(r"\{(\w+)\}", words)) <= {"beings", "folk", "a_giant", "a_place", "things"}


@pytest.mark.parametrize("way, words", whatif.IF_SCARCE)
def test_every_frame_of_scarcity_names_what_is_scarce(way, words):
    names = re.findall(r"\{(\w+)\}", words)
    assert {"them", "of_them"} & set(names) and set(names) <= {"them", "of_them", "are", "much"}


def test_a_word_is_forgotten_only_when_it_is_near_to_what_is_gone_itself(world_file, alter):
    """Without sleep nobody knows a siesta, but ink, though one thinks of sleep with both."""
    alter(world_file, *(f"insert into word select {i}, '{name}', 1, 26, 2.5, 3.0, vec from word where text = '{like}'" for i, name, like in ((900, "siesta", "love"), (901, "ink", "elephant"))),
          *(f"insert into edge select 'assoc', {i}, id, 0.4 from word where text = 'sleep'" for i in (900, 901)))
    lost = [a for a in made(Memory(world_file), "whatif", "What if there were no more sleep?") if a.way == "lost word"]
    assert {a.text for a in lost} == {'nobody would know what the word "siesta" means', "children would ask what siesta was"}
    assert all(a.clues["core"] > whatif.FORGOTTEN and a.clues["near"] >= a.clues["core"] for a in lost)


def test_who_still_can_teaches_it_again(world_file, alter):
    m = Memory(alter(world_file, "insert into deed values ('alone', '', 'sleep', 1)"))
    sleep, honey = (by_way(made(m, "whatif", x)) for x in ("sleep", "honey"))
    assert sleep["taught again"] >= {"robots would teach people to sleep again", "cats would teach people to sleep again"} and "taught again" not in honey


@pytest.mark.parametrize("way, words", whatif.IF_GONE)
def test_every_frame_of_a_loss_names_what_is_gone(way, words):
    assert re.findall(r"\{(\w+)\}", words) == ["them"]


def test_the_last_one_is_shown_and_dear_and_nobody_uses_one_any_more(world):
    ways, cat = by_way(made(world, "whatif", "umbrella")), by_way(made(world, "whatif", "What if cats died out?"))
    assert "a museum would show the last umbrella next to steam engines" in ways["exhibits"] and "a king would pay a fortune for the last umbrella" in ways["auction"]
    assert "a museum would show the last cat next to steam engines" in cat["exhibits"] and {"exhibits", "auction"}.isdisjoint(by_way(made(world, "whatif", "sleep")))
    assert ways["no more of it"] == {"nobody would open umbrellas any more"}


def test_what_is_made_of_what_is_gone_has_to_be_made_of_something_else(world):
    ways = by_way([m for seed in range(20) for m in made(world, "whatif", "chocolate", seed)])
    assert ways["not made"] == {"there would be no more bins"} and ways["made of another"] == {"bins would have to be made of honey"}
    assert not any(text.startswith("bins ") for text in ways.get("serves", ()))  # there are none


def test_a_question_in_a_sentence_is_about_what_is_gone_in_it(world):
    asked = "What would be the result if people could no longer sleep?"
    assert world.texts[whatif.topic(world, asked)] == "sleep"
    assert by_way(made(world, "whatif", asked)) == by_way(made(world, "whatif", "sleep"))


def test_an_ability_that_is_named_is_gone(world):
    assert world.texts[whatif.topic(world, "the ability to sleep")] == "sleep" and whatif.topic(world, "the ability of cats") is None


@pytest.mark.parametrize("asked, gone", [("the moon", "moon"), ("What if the river stopped flowing?", "river"), ("What if nobody could howl?", "howl"), ("What if people forgot how to whisper?", "whisper"), ("What if nobody had umbrellas?", "umbrella"),
                                         ("What if there were no more kites?", "kite")])
def test_what_a_loss_is_about_in_many_wordings(world, asked, gone):
    assert world.texts[whatif.topic(world, asked)] == gone


def test_of_two_nouns_in_a_row_the_pair_is_gone_or_else_the_second(world_file, alter):
    """Paper money is money, and traffic lights are neither traffic nor lights."""
    m = Memory(alter(world_file, "insert into word select 900, 'candle castle', noun, cat, freq, conc, vec from word where text = 'castle'", "insert into thing select 900, 1, 1, 1, 0"))
    of = lambda asked: m.texts[whatif.topic(m, asked)]
    assert of("What if umbrella beds disappeared?") == "bed" and of("What if there were no more candle castles?") == "candle castle"
    assert of("What if umbrellas disappeared overnight?") == "umbrella" == of("What if there were no umbrellas in the castle?")


@pytest.mark.parametrize("asked, plain", [("What if the sky had a second moon?", "What if there were two moons?"), ("What if the earth always had three moons?", "What if there were two moons?")])
def test_a_second_moon_is_one_of_two(asked, plain):
    assert whatif.plainly(asked) == plain


def test_who_worked_with_it_looks_for_other_work(world):
    ways = by_way(made(world, "whatif", "sleep"))
    assert ways["out of work"] == {"nurses would have to look for other work"} and "nobody would sleep in beds any more" in ways["no more"]


def test_only_things_can_be_stood_in_for(world):
    assert needed.stand_ins(world, world.ids["sleep"]) == []
    chances = [sure for sure, _ in needed.stand_ins(world, world.ids["umbrella"])]
    assert chances and chances == sorted(chances, reverse=True)


@pytest.mark.parametrize("asked, how, who, what, act", [
    ("What if cats could howl?", "can", "cat", "howl", "howl"), ("Just suppose everyone could suddenly sleep in the desert", "can", None, "sleep", "sleep in the desert"),
    ("What if cats howled?", "can", "cat", "howl", "howl"), ("What if there were two moons?", "has", None, "moon", ""),
    ("What if umbrellas grew on whales?", "has", "whale", "umbrella", ""), ("What if cats slept for 200 years?", "can", "cat", "sleep", "sleep for 200 years"), ("What if people were huge?", "can", None, "huge", "be huge"),
    ("What if the moon were made of chocolate?", "made", "moon", "chocolate", ""), ("What if cats had umbrellas?", "has", "cat", "umbrella", ""), ("What if it rained honey?", "has", None, "honey", ""),
    ("What if all cats suddenly slept all day?", "can", "cat", "sleep", "sleep all day"), ("What if everybody howled all the time?", "can", None, "howl", "howl all the time"), ("What if cats howled all night long?", "can", "cat", "howl", "howl all night long")])
def test_what_a_sentence_supposes(world, asked, how, who, what, act):
    new = suppose.read(world, asked)
    assert (new.how, new.who and world.texts[new.who], world.texts[new.what], new.act) == (how, who, what, act)


def test_nobody_complains_about_all_day_all_night(world):
    ways = lambda asked: {m.way for m in made(world, "whatif", asked)}
    assert "complain" in ways("What if cats howled?") and "complain" not in ways("What if cats howled all day?")


def test_what_was_done_may_look_like_what_is_done(world_file, alter):
    path = alter(world_file, *(("insert into word select max(id) + 1, ?, ?, 0, ?, 3, (select vec from word where text = 'sleep') from word", row) for row in (("put", 0.1, 3.0), ("cost", 0.8, 3.2))))
    memory = Memory(path)
    assert (new := suppose.read(memory, "What if kings put umbrellas on cats?")) and (memory.texts[new.who], new.act) == ("king", "put umbrellas on cats")
    assert suppose.read(memory, "What if the cost doubled for kings?") is None or "cost" not in suppose.read(memory, "What if the cost doubled for kings?").act


@pytest.fixture
def wide(world_file, alter):
    """The small world with colours, times and dreams."""
    new = [("green", 0.2, 0, 4.4, 1.9), ("alive", 0.0, 0, 3.0, 2.1), ("night", 1, 28, 4.5, 4.5), ("daylight", 1, 28, 4.5, 2.5), ("dream", 0.9, 9, 2.6, 3.4), ("time", 1, 28, 3.1, 5.0), ("crown", 1, 6, 4.8, 2.6), ("person", 1, 18, 4.7, 4.0)]
    return Memory(alter(world_file, *(("insert into word select max(id) + 1, ?, ?, ?, ?, ?, (select vec from word where text = 'moon') from word", (w, noun, cat, freq, conc)) for w, noun, cat, conc, freq in new)))


@pytest.mark.parametrize("asked, how, who, what, word", [
    ("What if the moon were green?", "so", "moon", None, "green"), ("What if umbrellas were alive?", "alive", "umbrella", None, "alive"), ("What if umbrellas came to life?", "alive", "umbrella", None, "alive"),
    ("What if umbrellas were as big as castles?", "big", "umbrella", "castle", ""), ("What if cats were bigger than whales?", "big", "cat", "whale", ""), ("What if whales were the size of cats?", "small", "whale", "cat", ""), ("What if moths were the size of cats?", "big", "moth", "cat", ""),
    ("What if people were tiny?", "small", None, None, ""), ("What if people were three meters tall?", "big", None, None, ""), ("What if I were 10 centimeters tall?", "small", None, None, ""),
    ("What if cats were kings?", "as", "cat", "king", ""), ("What if I were a king?", "as", None, "king", ""), ("What if the moon were an umbrella?", "as", "moon", "umbrella", ""),
    ("What if all people looked the same?", "same", None, None, ""), ("What if all castles were identical?", "same", "castle", None, ""), ("What if crows were smarter than cats?", "over", "crow", "cat", "smarter"),
    ("What if it were always night?", "always", None, "night", ""), ("What if a night had no end and it was night forever?", "always", None, "night", ""),
    ("What if cats and people changed places?", "swap", "cat", None, ""), ("What if castles were under water?", "there", "castle", None, "water"), ("What if everybody lived on the moon?", "there", None, None, "moon"),
    ("What if umbrellas grew on trees?", "trees", "umbrella", None, ""), ("What if dreams came true?", "true", None, None, "dream"),
])
def test_what_is_supposed_to_be_what_it_never_is(wide, asked, how, who, what, word):
    new = were.read(wide, asked)
    assert (new.how, new.who and wide.texts[new.who], new.word) == (how, who, word)
    assert what is None or wide.texts[new.what] == what


@pytest.mark.parametrize("asked", ["What if there were no umbrellas?", "What if cats could sleep?", "What if cats had umbrellas?", "What if?", "What if cats were sleeping?", "What if xyzzy were green?",
                                   "What if umbrellas were xyzzy?", "What if umbrellas came true?", "What if nobody could sleep?"])
def test_what_supposes_something_else_is_left_to_others(world, asked):
    assert were.read(world, asked) is None


@pytest.mark.parametrize("asked", ["What if people were german?", "What if cats were jewish?", "What if the moon were a gun?", "What if castles were cocaine?"])
def test_nobody_is_supposed_to_be_of_a_people_and_nothing_a_weapon(world, asked):
    assert were.read(world, asked) is None


def test_every_frame_of_what_is_something_else_is_filled():
    known = {"they", "them", "their", "are", "were", "one", "name", "q", "others", "other", "some", "time", "times", "things"}
    of_ways = tuple("if_only if_no_other if_together if_loud if_shaking if_still if_runs if_instead if_ruled if_ruler if_possible if_kept if_traded if_there if_up if_down if_endless if_shared if_second if_must if_whenever if_ageless if_free if_one_only if_time_stops if_night_is_day if_one_each if_a_day if_unknown if_earlier if_other if_constant".split())  # `test_creative_ways.py` has these
    others = {"if_gone", "if_scarce", "if_can", *needed.FRAMES, *(key for key in stage.NAMES if key.startswith(of_ways))}
    tables = [words for key in stage.NAMES if key.startswith("if_") and key not in others for _, words in were.frames(key)]
    tables += [words for at in stage.NAMES["there"].values() for key in ("folk", "said") for _, words in were.phrases(at[key])] + [w for at in stage.NAMES["there"].values() for w in at["things"].split("; ")]
    tables += [words for said in stage.NAMES["real"].values() for _, words in were.phrases(said)] + [words for _, said in (*were.EFFECTS, *were.LOST) for _, words in said]
    assert len(tables) > 300 and all(set(re.findall(r"\{(\w+)\}", words)) <= known and "would" in words or "could" in words for words in tables)


def test_a_green_moon_is_blamed_on_somebody_and_the_old_songs_are_wrong(wide):
    ways = by_way(made(wide, "whatif", "What if the moon were green?"))
    assert ways["songs"] == {"all songs about the moon would have to be rewritten"} and ways["old days"] == {"grandparents would tell of the days when the moon was not green"}
    assert ways["blamed for it"] and all(text.endswith("would be blamed for painting the moon green") for text in ways["blamed for it"])


@pytest.mark.parametrize("asked, who, word", [("What if the moon were not green?", "moon", "green"), ("What if umbrellas weren't green?", "umbrella", "green"), ("What if umbrellas were no longer green?", "umbrella", "green"),
                                              ("What if the moon stopped being green?", "moon", "green")])
def test_what_is_no_longer_what_it_is_by_nature(wide, asked, who, word):
    new = were.read(wide, asked)
    assert (new.how, wide.texts[new.who], new.word) == ("not", who, word)


@pytest.mark.parametrize("asked", ["What if kings were not green?", "What if umbrellas were not kings?", "What if umbrellas were not sleeping?", "What if nothing were green?"])
def test_who_is_somebody_is_not_told_what_they_are_no_longer(wide, asked):
    assert were.read(wide, asked) is None


def test_a_tiger_is_an_animal_though_its_name_means_a_person_too(world_file, alter):
    m = Memory(alter(world_file, "insert into word select max(id) + 1, 'tiger', 1, 18, 3.0, 5.0, (select vec from word where text = 'cat') from word", "insert into word select max(id) + 1, 'green', 0.2, 0, 4.4, 1.9, (select vec from word where text = 'moon') from word"))
    new = were.read(m, "What if tigers were green?")
    assert (new.how, m.texts[new.who], new.word) == ("so", "tiger", "green") and m.ids["tiger"] in were.cast(m) and m.ids["tiger"] not in stage.cast(m)


def test_what_is_no_longer_so_is_remembered_and_longed_for(wide):
    ways = by_way(made(wide, "whatif", "What if the moon were not green?"))
    assert ways["old days"] == {"grandparents would tell of the days when the moon was still green"} and ways["reward"] == {"there would be a reward for whoever makes the moon green again"}
    assert ways["paint"] == {"painters would throw away their green paint"} and "kept" not in ways and "instead" not in ways
    assert by_way(made(wide, "whatif", "What if umbrellas were not green?"))["kept"] == {"a museum would show the last green umbrella"}


def test_who_is_a_king_does_as_kings_do(wide):
    mine, cats = (by_way(made(wide, "whatif", asked)) for asked in ("What if I were a king?", "What if cats were kings?"))
    assert "I would wear a crown" in mine["does as they do"] and "cats would wear a crown" in cats["does as they do"]
    assert mine["real ones"] == {"the real kings would want an apology"} and mine["mirror"] == {"I would be afraid of my own reflection"}


def test_two_that_change_places_do_as_the_other_did(wide):
    ways = by_way(made(wide, "whatif", "What if cats and people changed places?"))
    said = {text for texts in ways.values() for text in texts}
    assert "cats would go to the dentist" in said or "cats would vote" in said
    assert any(text.startswith("people would ") and "sleep on keyboards" in text for text in said)


def test_who_lives_on_the_moon_and_what_stands_there(wide):
    folk, castles = (by_way(made(wide, "whatif", asked)) for asked in ("What if everybody lived on the moon?", "What if castles were on the moon?"))
    assert folk["homesick"] == {"people would look at the earth when they are homesick"} and "far" not in folk
    assert castles["far"] == {"the way to castles would take three days"} and "homesick" not in castles


def test_time_that_runs_backwards_begins_with_the_end(wide):
    ways = by_way(made(wide, "whatif", "What if time ran backwards?"))
    assert ways["films"] == {"every film would begin with the end"}


def test_who_is_in_charge_rules(world_file, alter):
    m = Memory(alter(world_file, "insert into word select 900, 'rule', 0.4, 0, 3.0, 3.0, vec from word where text = 'king'"))
    assert suppose.read(m, "What if cats were in charge of the castle?").act == "rule the castle"


@pytest.mark.parametrize("asked", ["What if there were no umbrellas?", "What if cats could never sleep again?", "What if?", "What if the bed were huge?", "What if the moon were made of moon?", "What if cats had xyzzy?"])
def test_a_loss_or_what_cannot_be_told_is_left_alone(world, asked):
    assert suppose.read(world, asked) is None


def test_who_can_do_something_new_is_banned_envied_and_no_longer_special(world):
    ways = by_way(made(world, "whatif", "What if everyone could howl?"))
    assert ways["not special"] == {"cats would no longer feel special"} and "people would howl in their sleep" in ways["asleep"]
    assert ways["lessons"] and all(text.endswith("would take lessons in howling") and not text.startswith("cats") for text in ways["lessons"])
    cats = by_way(made(world, "whatif", "What if cats could sleep in church?"))
    assert "there" not in cats and "people would howl on the moon" in ways["there"] and all(text.endswith("from cats") for text in cats["lessons"]) and "contest" not in cats


def test_who_can_do_something_new_is_paid_for_it_and_has_an_opera(world):
    ways = by_way(made(world, "whatif", "What if cats could howl?"))
    assert ways["prize"] == {"a cat would win a prize for howling"} and ways["refuses"] == {"there would be one cat that refuses to howl"}
    assert ways["license"] == {"cats would need a license for howling"} and ways["watched"] == {"people would pay to see a cat howl"}
    assert ways["rather"] == {"cats would rather sleep than howl"} and "rather" not in by_way(made(world, "whatif", "What if cats could sleep in church?"))


def test_what_everybody_can_do_wins_nobody_a_prize(world):
    ways = by_way(made(world, "whatif", "What if everyone could howl?"))
    assert ways["license"] == {"people would need a license for howling"} and {"prize", "refuses", "watched", "opera", "famous"}.isdisjoint(ways)


@pytest.mark.parametrize("way, words", suppose.IF_CAN)
def test_every_frame_of_what_somebody_can_do_is_filled(way, words):
    assert set(re.findall(r"\{(\w+)\}", words)) <= {"who", "one", "name", "act", "doing", "ruler"} and re.search(r"\{(act|doing)\}", words)


def test_what_is_new_on_somebody_is_mended_and_shown_off_but_not_what_falls_from_the_sky(world):
    cats, people, sky = (by_way(made(world, "whatif", asked)) for asked in ("What if cats had umbrellas?", "What if people had umbrellas?", "What if it rained honey?"))
    assert cats["mends"] == {"doctors would have to learn how to mend umbrellas"} and cats["shows off"] == {"cats would show off their umbrellas at parties"}
    assert people["shows off"] == {"people would show off their umbrellas at parties"} and {"mends", "shows off", "sold abroad"}.isdisjoint(sky)


def test_what_is_made_of_something_new_smells_of_it_and_uses_it_up(world):
    beds, moon = (by_way(made(world, "whatif", asked)) for asked in ("What if beds were made of litter?", "What if the moon were made of chocolate?"))
    assert beds["smells"] == {"beds would smell of litter"} and beds["used up"] == {"there would be no litter left for anything else"} and "licked" not in beds
    assert beds["sounds"] == {"beds would sound different when one knocks on them"} and beds["works of art"] and {"sounds", "works of art"}.isdisjoint(moon)
    assert moon["licked"] == {"children would lick the moon"} and moon["not to eat"] == {'there would be signs that say "do not eat the moon"'}


@pytest.mark.parametrize("asked, whom", [("All cats love the new nurse. Why?", "the nurse"), ("You notice that cats seem to like one of your nurses. Why is that?", "one of the nurses"),
                                         ("The cats only like nurses in hats. Why?", "whoever they like"), ("The cat never likes the nurse. Why?", ""), ("The cats whisper like a crow. Why?", ""),
                                         ("The cat sleeps in the garden. Why?", "")])
def test_whom_somebody_likes(world, asked, whom):
    assert why.odd(world, asked).liked == whom


def test_what_is_liked_and_does_not_live_smells_of_something(world):
    ways = by_way(made(world, "why", "The cats love the umbrella. Why?"))
    assert ways["liked whispers"] == {"the umbrella whispers to them at night"} and "liked language" not in ways and "liked scent" in ways
    assert why.odd(world, "The cats love honey. Why?").liked == "honey"


def test_several_things_that_are_liked_are_spoken_of_as_several(world):
    ways = by_way(made(world, "why", "The cats love the umbrellas. Why?"))
    assert ways["liked bedtime"] == {"the umbrellas tell them bedtime stories at night"} and ways["liked kin"] == {"they think the umbrellas are family"} and ways["liked dreamt"] == {"they saw the umbrellas in a dream"}
    assert all(re.fullmatch(r"they think one of the umbrellas is an? .+ in disguise", text) for text in ways["liked mistaken"]) and all(text.startswith("the umbrellas smell of ") for text in ways["liked scent"])
    said = [why.of_several(words) for _, words in why.LIKED_THING]
    assert not any(re.search(r"(?<!of )\{whom\} (?:is|has|was|[a-z]+s)\b", words) for words in said)


def test_where_one_asks_what_it_is_for_only_what_it_is_for_is_told(world):
    ways = by_way(made(world, "why", "An umbrella stands in the middle of the garden. What purpose may it serve?"))
    assert {"for trap", "for map", "for film", "needs", "plan", "signal"} <= set(ways) and set(ways) <= why.SERVING | {"for " + way for way, _ in why.MEANT_FOR}
    assert all(re.fullmatch(r"it is a trap for .+s|it is a trap for \w+", text) for text in ways["for trap"])
    several = by_way(made(world, "why", "Hundreds of umbrellas stand in the garden. What could they be for?"))
    assert all(text.startswith("they are a trap for ") for text in several["for trap"]) and all(" on them " in text for text in several["for music"])
    assert "for trap" not in by_way(made(world, "why", "An umbrella stands in the middle of the garden. Why?"))


@pytest.mark.parametrize("way, words", why.MEANT_FOR)
def test_every_frame_of_purpose_names_one_pool(way, words):
    assert len({"beings", "a_being", "a_beast"} & set(re.findall(r"\{(\w+)\}", words))) == 1


def test_a_word_that_only_tells_what_kind_of_thing_it_is_is_not_what_is_odd(world):
    assert why.tells_what_kind(world, "umbrella", "bicycle") and not why.tells_what_kind(world, "umbrellas", "bicycle") and not why.tells_what_kind(world, "umbrella", "the")
    assert world.texts[why.odd(world, "An umbrella bicycle stands in the garden. Why?").x] == "bicycle"


def test_whoever_is_liked_was_one_of_them_in_an_earlier_life(world):
    ways = by_way(made(world, "why", "All cats love the new nurse. Why?"))
    assert ways["liked earlier life"] == {"the nurse was a cat in an earlier life"} and ways["liked chief"] == {"the nurse is secretly the king of the cats"}
    assert "liked language" in ways and "spell" in ways and {"order", "plan", "signal", "bet", "party"}.isdisjoint(ways)
    assert all(re.fullmatch(r"the nurse feeds them \w+ in secret", text) for text in ways["liked feeds"])


def test_somebody_is_saved_only_from_what_is_dangerous(world_file, alter):
    m = Memory(alter(world_file, "insert into word select 931, 'wolf', 1, 5, 3.0, 4.8, vec from word where text = 'cat'"))
    assert by_way(made(m, "why", "All cats love the new nurse. Why?"))["liked saved"] == {"the nurse once saved a cat from a wolf"}


@pytest.mark.parametrize("way, words", why.LIKED + why.LIKED_THING)
def test_every_frame_of_liking_names_who_is_liked_and_one_pool_at_most(way, words):
    names = re.findall(r"\{(\w+)\}", words)
    assert "whom" in names and set(names) <= {"whom", "a_beast", "beasts", "foods", "a_foe", "a_being"} and len({"foods", "a_foe", "a_being"} & set(names)) <= 1


def test_what_somebody_has_all_of_a_sudden_is_used_like_any_other_thing(world):
    one, none = (by_way(made(world, "whatif", asked)) for asked in ("What if cats had umbrellas?", "What if it rained honey?"))
    assert "the umbrellas would be used as parachutes" in one["serves"] and all("umbrellas, too" in text for text in one.get("envy", ())) and all(" steal them " in text for text in one["stolen"])
    assert all(" steal it " in text for text in none["stolen"]) and "envy" not in none
    assert "there would be a contest for the strangest umbrellas" in one["prized"] and "there would be a contest for the strangest honey" in none["prized"]


def test_whatever_somebody_has_new_is_dressed_but_not_in_itself(world):
    ways = [by_way(made(world, "whatif", f"What if cats had {what}?")) for what in ("pillows", "umbrellas", "honey")]
    assert ways[0]["dressed"] == {"shops would sell umbrellas for pillows"} and "dressed" not in ways[1] and "dressed" not in ways[2]


def test_the_places_that_were_there_for_it_are_empty(world_file, alter):
    m = Memory(alter(world_file, "insert into word select 906, 'theater', 1, 6, 3.0, 4.8, vec from word where text = 'closet'", "insert into edge values ('act', 906, (select id from word where text = 'umbrella'), 0.6)"))
    assert by_way(made(m, "whatif", "umbrella"))["empty"] == {"the theaters would be empty"} and "empty" not in by_way(made(m, "whatif", "pillow"))


def test_what_is_made_of_something_new_is_mended_and_made_into_what_is_made_of_it(world):
    bed, moon = (by_way(made(world, "whatif", asked)) for asked in ("What if umbrellas were made of chocolate?", "What if the moon were made of chocolate?"))
    assert bed["old ones"] == {"old umbrellas would be turned into bins"} and len(bed["mended"]) == 5 and all(text.startswith("people would mend their umbrellas with ") for text in bed["mended"])
    assert {"old ones", "mended"}.isdisjoint(moon)  # there is one of it for all


def test_only_what_is_made_of_food_is_eaten(world):
    moon, bed = (by_way(made(world, "whatif", asked)) for asked in ("What if the moon were made of chocolate?", "What if beds were made of litter?"))
    assert "cats would eat the moon" in moon["eaten"] and "the moon would melt in the sun" in moon["undone"] and "people would have the moon for breakfast" in moon["breakfast"]
    assert bed and {"eaten", "breakfast", "undone"}.isdisjoint(bed)


# ---- questions, causes, improvements


def test_questions_are_about_what_one_does_with_the_thing_and_what_it_could_serve_as(world):
    ways = by_way(made(world, "ask", "umbrella"))
    assert ways["first"] == {"who was the first person to open an umbrella?"} and "would an umbrella make a good parachute?" in ways["serves"]
    assert "how many umbrellas would it take to build a tent?" in ways["how many"] and all(m.text.endswith("?") for m in made(world, "ask", "umbrella"))


def test_a_thing_remembers_only_what_it_is_made_of(world):
    assert by_way(made(world, "ask", "bin"))["remembers"] == {"does a bin still remember being chocolate?"} and "remembers" not in by_way(made(world, "ask", "umbrella"))


def test_somebody_needs_what_is_gone_for_something_it_can_serve_as(world):
    ways = by_way(made(world, "why", "The bicycle has disappeared."))
    assert ways["needs"] and all(re.fullmatch(r"an? \w+ needs it as an? \w+", text) for text in ways["needs"])


def test_a_thing_may_be_gone_of_its_own_accord(world):
    ways = by_way(made(world, "why", "The bicycle has disappeared."))
    assert ways["of its own"] and all(re.match("it (is|has) (hiding|gone|run)", text) for text in ways["of its own"])


@pytest.mark.parametrize("text, kinds_", [("The river has turned red.", ("coloured",)), ("The castle smells of oranges.", ("smelly",)), ("The bicycles are covered.", ("covered",)), ("All the shoes have vanished.", ("gone",)), ("The bus is round.", ())])
def test_what_kind_of_change_a_text_tells_of(text, kinds_):
    assert why.changes(text) == kinds_


@pytest.mark.parametrize("text, odd", [
    ("You notice that all cats howl at midnight. What hypotheses do you have about why that is?", "all cats howl at midnight."), ("You walk through a desert and see that no crow is howling.", "no crow is howling."),
    ("Your neighbor's bathtub is full of honey. Why?", "the bathtub is full of honey."), ("The river has turned red.", "the river has turned red."), ("Why is the river red?", "why is the river red?"),
])
def test_what_is_odd_is_told_without_who_sees_it_and_what_is_asked(text, odd):
    assert why.matter(text) == odd


@pytest.mark.parametrize("text, x, deed, never", [
    ("The cats howl at the moon at midnight.", "cat", "howl at the moon at midnight", False), ("The nurse steals umbrellas on mondays.", "nurse", "steal umbrellas on Mondays", False), ("You walk through a desert where no crow ever sleeps.", "crow", "sleep", True),
    ("The cats refuse to sleep in the castle.", "cat", "sleep in the castle", True), ("The moon glows.", "moon", "", False), ("The butler never opens the umbrella, but he smiles.", "butler", "open the umbrella", True), ("A castle in the desert is huge.", "castle", "", False),
])
def test_what_somebody_does_or_never_does_is_told_in_the_words_of_the_question(world, text, x, deed, never):
    odd = why.odd(world, why.matter(text))
    assert (world.texts[odd.x], odd.deed, odd.never) == (x, deed, never)


def test_what_is_done_or_never_done_is_taught_paid_for_forbidden_or_dangerous(world_file, alter):
    m = Memory(alter(world_file, "update word set text = 'dragon' where text = 'whale'"))
    does_, never = (by_way(made(m, "why", text)) for text in ("The crows howl at the moon.", "The crows never howl at the moon."))
    assert "a cat has taught them to howl at the moon" in does_["taught"] and "they are practicing for a contest in howling at the moon" in does_["contest"] and any(text.endswith("pays them to howl at the moon") for text in does_["paid"])
    assert {"tax", "eaten", "whoever", "promised", "sign"}.isdisjoint(does_) and {"taught", "contest", "paid"}.isdisjoint(never)
    assert "a king has put a tax on howling at the moon" in never["tax"] and never["eaten"] == {"the last one who howled at the moon was eaten by a dragon"}
    assert any(text.startswith("whoever howls at the moon turns into ") for text in never["whoever"]) and any(text.endswith('that says "no howling at the moon"') for text in never["sign"])


def test_a_deed_is_no_change_of_who_does_it(world):
    """Who whispers to a red bicycle has not turned red, and is like others who whisper."""
    odd = why.odd(world, why.matter("The cat whispers to a red bicycle."))
    assert odd.kinds == () and why.odd(world, "the cat howls and is loud").kinds == ("loud",)
    assert by_way(made(world, "why", "The nurse howls every night."))["really"] == {"the nurse is really a cat in disguise"}
    assert "swallowed" not in by_way(made(world, "why", "The nurse steals umbrellas."))


@pytest.fixture
def all_come(monkeypatch):
    """Whatever would explain anything comes to mind."""
    monkeypatch.setattr(why, "ANY", len(why.WHATEVER))


@pytest.mark.usefixtures("all_come")
def test_a_spell_may_be_on_anything_and_a_bet_is_lost_by_the_living_and_by_small_things(world):
    river, bicycles, nurse = (by_way(made(world, "why", text)) for text in ("The river has turned red.", "All the bicycles have vanished.", "The nurse howls."))
    assert all("spell" in ways for ways in (river, bicycles, nurse)) and "bet" not in river and "swallowed" not in river
    assert all(t.startswith("they have lost a bet with ") for t in bicycles["bet"]) and all(t.startswith("the nurse has lost a bet with ") for t in nurse["bet"])


@pytest.mark.usefixtures("all_come")
def test_a_wish_is_promised_to_the_living_for_what_they_do_or_never_do(world_file, alter):
    m = Memory(alter(world_file, "insert into word select 904, 'wizard', 1, 18, 3.0, 4.5, vec from word where text = 'king'"))
    ways = [by_way(made(m, "why", text)) for text in ("The nurse never sleeps.", "The river has turned red.")]
    assert "a wizard has promised them a wish for it" in ways[0]["reward"] and "reward" not in ways[1]


def test_what_would_explain_anything_comes_to_mind_a_few_times_only(world_file, alter):
    m = Memory(alter(world_file, "insert into word select 904, 'wizard', 1, 18, 3.0, 4.5, vec from word where text = 'king'"))
    told = [set(by_way(made(m, "why", "The nurse never sleeps.", seed))) for seed in range(12)]
    assert all(len(ways & set(why.WHATEVER)) == why.ANY < len(why.WHATEVER) for ways in told if {"order", "fear"} <= ways) and len(set(map(frozenset, told))) > 6
    assert set().union(*told) >= set(why.WHATEVER) - {"test", "experiment"}  # nobody there invents anything


@pytest.mark.usefixtures("all_come")
def test_the_living_may_be_under_a_spell_of_their_own(world_file, alter):
    m = Memory(alter(world_file, "insert into word select 904, 'wizard', 1, 18, 3.0, 4.5, vec from word where text = 'king'"))
    cats, nurse, river = (by_way(made(m, "why", text)) for text in ("The cats never sleep.", "The nurse howls every night.", "The river has turned red."))
    assert "a wizard has hypnotized them" in cats["hypnotized"] and cats["potion"] == {"they have drunk a magic potion"}
    assert "a wizard has hypnotized them" in nurse["hypnotized"] and nurse["potion"] == {"the nurse has drunk a magic potion"}
    assert not {"hypnotized", "potion"} & set(river)


def test_a_town_does_what_its_people_do_but_its_clocks_do_not(world_file, alter):
    m = Memory(alter(world_file, "insert into word select 905, 'town', 1, 15, 3.0, 4.5, vec from word where text = 'closet'"))
    town, bicycles, cats = (why.odd(m, why.matter(text)) for text in ("The town never sleeps.", "The bicycles in the town have vanished.", "The cats of the town howl."))
    assert town.living == (905,) and town.deed == "sleep"
    assert bicycles.living == () and 905 in bicycles.things and m.texts[bicycles.x] == "bicycle"
    assert m.ids["cat"] in cats.living


def test_a_flock_is_many_though_it_is_called_like_one(world_file, alter):
    m = Memory(alter(world_file, "update word set text = 'sheep' where text = 'cat'"))
    many_, one_ = (why.odd(m, why.matter(text)) for text in ("The sheep in the closet howl.", "A sheep in the closet howls."))
    assert many_.several and many_.they(m)["them"] == "them" and not one_.several and one_.they(m)["them"] == "it"


def test_one_who_never_does_it_is_spoken_of_as_one_and_as_somebody(world):
    ways = by_way(made(world, "why", "The nurse never sleeps."))
    assert "the nurse has promised a cat never to sleep" in ways["promised"] and "the nurse wants to impress a king" in ways["impress"] and "feels" not in ways


@pytest.mark.parametrize("way, said", [
    ("plan", r"it is part of a secret plan of the \w+"), ("traveler", "a time traveler has been there"), ("wish", r"an? \w+ wished for it on a shooting star"), ("signal", r"it is a secret signal for \w+"),
    ("trick", r"it is a trick to distract an? \w+"), ("test", r"an? inventor is testing a new invention on (it|them)"), ("practice", r"an? (wizard|alien) is practicing magic on (it|them)"),
    ("gone wrong", r"a spell of an? (wizard|alien) has gone wrong"), ("mixed up", r"an? (wizard|alien) has mixed up two spells"),
    ("experiment", r"an experiment of an? inventor has gone wrong"), ("dust", r"an? (wizard|alien) has sprinkled magic dust on (it|them)"), ("wand", r"an? (wizard|alien) has touched (it|them) with a magic wand"),
])
@pytest.mark.usefixtures("all_come")
def test_what_may_lie_behind_anything_odd(world_file, alter, way, said):
    m = Memory(alter(world_file, "insert into word select 903, 'inventor', 1, 18, 3.0, 4.5, vec from word where text = 'nurse'", "insert into word select 904, 'wizard', 1, 18, 3.0, 4.5, vec from word where text = 'king'"))
    for odd in ("The moon is huge.", "The cats never sleep."):
        told = by_way(made(m, "why", odd))[way]
        assert told and not [text for text in told if not re.fullmatch(said, text)]


def test_nothing_is_added_that_the_thing_has_anyway(world):
    assert improve.has(world, world.ids["bicycle"], world.ids["wheel"]) and not improve.has(world, world.ids["bicycle"], world.ids["pillow"])
    assert not any(m.text == "a bicycle with a wheel" for m in made(world, "improve", "bicycle"))


@pytest.mark.parametrize("purpose, act", [("Find ways to stop thieves from stealing bicycles.", [("steal", "bicycles", False)]), ("Help nurses to open umbrellas.", [("open", "umbrellas", True)]), ("Make the closet nicer.", []),
                                          ("Make opening umbrellas easier.", [])])
def test_a_purpose_says_what_is_to_be_done_or_stopped(world, purpose, act):
    assert improve.wanted(world, purpose) == act


def test_what_is_to_be_stopped_sets_off_an_alarm(world):
    stopped, wanted = (by_way(made(world, "improve", text)) for text in ("Find ways to stop thieves from stealing bicycles.", "Reduce the litter."))
    assert any("whenever somebody steals bicycles" in text for text in stopped["goal alarm"]) and "goal alarm" not in wanted
    assert wanted["goal trained"] >= {"train crows to pick up litter", "train crows to reduce the litter"}


@pytest.mark.parametrize("text, aim", [
    ("Develop as many design ideas as you can to help blind people cook.", "help blind people cook"), ("ways to keep a kitchen clean", "keep a kitchen clean"), ("Reduce the Litter!", "reduce the Litter"),
    ("Make trains faster and reduce the noise.", "make trains faster"), ("Ways to get rid of litter", "remove litter"), ("umbrella", ""), ("a map to the castle", ""),
])
def test_what_is_to_be_done_in_the_words_of_the_purpose(text, aim):
    assert improve.aim(text) == aim


@pytest.mark.parametrize("purpose, theirs", [("Help old nurses open umbrellas.", True), ("Help old nurses enter closets.", False)])
def test_who_enters_a_closet_does_not_help_others_to_enter_it(world_file, alter, purpose, theirs):
    """One can open somebody's umbrella for them, but nobody can enter a closet for somebody else."""
    alter(world_file, "insert into word select 900, 'enter', 0, 0, 3.0, 3.0, vec from word where text = 'open'", "insert into deed values ('taker', 'enter', 'closet', 5)")
    ways = by_way(made(Memory(world_file), "improve", purpose))
    act, name = purpose.rstrip(".").split(" ")[-2:]
    assert (f"train crows to {act} {name}" in ways["goal trained"]) is theirs and f"train crows to help old nurses {act} {name}" in ways["goal trained"]


def test_nobody_sets_to_work_on_the_first_half_of_a_compound(world_file, alter):
    """Who wants a better litter system does not pick up litter for it."""
    alone, part = (by_way(made(world_, "improve", text)).get("goal robot", set()) for world_, text in ((Memory(world_file), "Improve the litter."), (Memory(world_file), "Improve the litter closet.")))
    assert any("picks up" in text for text in alone) and not any("picks up" in text for text in part)


def test_a_purpose_without_things_is_served_all_the_same(world):
    ways = by_way(made(world, "improve", "Find ways to help nurses sleep."))
    assert "train crows to help nurses sleep" in ways["goal trained"] and "a robot elephant that helps nurses sleep" in ways["goal robot"]


DOES, DO = r"(picks up|reduces the) litter", r"(pick up|reduce the) litter"


@pytest.mark.parametrize("way, said", [
    ("teaches", rf"an? .+ that teaches .+ to {DO}"), ("dressed", rf"volunteers dressed as \w+ who {DO}"), ("retired", rf"a team of retired \w+ who {DO}"), ("superhero", rf"a superhero \w+ who {DOES}"),
    ("hologram", rf"a hologram of an? \w+ that {DOES}"), ("army", rf"an army of tiny robot \w+ that {DO}"), ("genie", rf"a genie in a bin who {DOES}"),
    ("brain", rf"a bin with a brain of its own that {DOES}"), ("magic", rf"a magic \w+ that {DOES}"), ("cities", rf"a contest between cities to {DO}"), ("championship", rf"a yearly championship in which teams {DO}"),
    ("vending", rf"a vending machine that sells everything you need to {DO}"), ("sun", rf"a solar-powered (boat|raft) that {DOES}"), ("drives", rf"a self-driving boat that {DOES}"),
])
def test_who_or_what_serves_a_purpose(world, way, said):
    told = by_way(made(world, "improve", "Reduce the litter."))["goal " + way]
    assert told and not [text for text in told if not re.fullmatch(said, text)]


TELLS = {"goal gauge", "goal detector", "goal day without"}


@pytest.mark.parametrize("purpose, there, much, what", [("Reduce the litter.", "is", "much", "litter"), ("Reduce the number of moths.", "are", "many", "moths")])
def test_what_there_is_too_much_of_is_shown_and_done_without_for_a_day(world, purpose, there, much, what):
    ways = by_way(made(world, "improve", purpose))
    assert ways["goal gauge"] == {f"an umbrella that turns red when there {there} too {much} {what}"} and ways["goal detector"] == {f"a bicycle that beeps whenever there {there} {what} nearby"}
    assert ways["goal day without"] == {f"a yearly day without {what}"}


@pytest.mark.parametrize("purpose", ["Find ways to stop nurses from stealing bicycles.", "Collect the litter."])
def test_nobody_is_too_much_and_neither_is_what_is_wanted(world, purpose):
    assert TELLS.isdisjoint(by_way(made(world, "improve", purpose)))


@pytest.mark.parametrize("purpose, nobody", [("Find ways to stop nurses from stealing bicycles.", {"a holiday on which nobody steals bicycles"}), ("Help nurses open umbrellas.", None)])
def test_what_is_to_be_stopped_is_done_by_nobody_for_a_day(world, purpose, nobody):
    assert by_way(made(world, "improve", purpose)).get("goal nobody") == nobody


@pytest.fixture
def dressed(world_file, alter):
    """A world with a hat and with gloves."""
    return Memory(alter(world_file, "insert into word select 905, 'hat', 1, 6, 3.0, 4.8, vec from word where text = 'shirt'", "insert into word select 906, 'gloves', 1, 6, 3.0, 4.8, vec from word where text = 'shirt'"))


def test_whoever_is_to_be_helped_is_shown_how_and_has_company(dressed):
    ways = by_way(made(dressed, "improve", "Help old nurses open umbrellas."))
    assert ways["goal shown"] == {"a hat that shows old nurses how to open umbrellas", "gloves that show old nurses how to open umbrellas"}
    assert ways["goal company"] == {f"a robot {beast} that keeps old nurses company while they open umbrellas" for beast in ("crow", "elephant")}


@pytest.mark.parametrize("purpose", ["Help nurses in the castle.", "Open umbrellas.", "Help the umbrellas open."])
def test_nobody_is_shown_how_who_is_not_there_or_has_nothing_to_do(dressed, purpose):
    assert {"goal shown", "goal company"}.isdisjoint(by_way(made(dressed, "improve", purpose)))


@pytest.mark.parametrize("purpose, whom, do, alone, brought", [
    ("Help old nurses open umbrellas.", "old nurses", "open umbrellas", "open umbrellas", True), ("Encourage nurses to ride their bicycles.", "nurses", "ride their bicycles", "ride their bicycles", True),
    ("Teach nurses how to ride bicycles.", "nurses", "ride bicycles", "ride bicycles", True), ("Help nurses with umbrellas ride bicycles.", "nurses with umbrellas", "ride bicycles", "ride bicycles", True),
    ("Help nurses who snore sleep better.", "nurses who snore", "sleep better", "sleep better", True), ("Make it easier for nurses to ride bicycles.", "nurses", "ride bicycles", "ride bicycles", True),
    ("Make riding bicycles less boring.", "people", "ride bicycles", "ride bicycles", True), ("Promote riding bicycles.", "people", "ride bicycles", "ride bicycles", True),
    ("Encourage the reuse of umbrellas.", "people", "reuse umbrellas", "reuse umbrellas", True), ("Reduce the consumption of honey.", "people", "consume less honey", "consume less honey", True),
    ("Increase the number of nurses in castles.", "people", "become nurses in castles", "become a nurse in castles", True), ("Increase the number of umbrellas.", "people", "increase the number of umbrellas", "increase the number of umbrellas", False),
    ("Clean the umbrellas.", "people", "clean the umbrellas", "clean the umbrellas", False), ("Help nurses in the castle.", "people", "help nurses in the castle", "help nurses in the castle", False),
    ("Make nurses happy.", "people", "make nurses happy", "make nurses happy", False), ("umbrella", "", "", "", False),
])
def test_who_is_to_do_something_themselves(world_file, alter, purpose, whom, do, alone, brought):
    m = Memory(alter(world_file, *(f"insert or replace into deed values ('doer', '{verb}', 'nurse', 5)" for verb in ("open", "ride", "sleep", "reuse", "consume", "snore")),
                     *(f"insert or ignore into word select {910 + k}, '{verb}', 0.1, 0, 3.0, 3.0, vec from word where text = 'open'" for k, verb in enumerate(("reuse", "consume", "snore")))))
    assert improve.their_part(m, purpose) == (whom, do, alone, brought)


def test_people_are_brought_to_do_it_themselves(world_file, alter):
    m = Memory(alter(world_file, "insert or replace into deed values ('doer', 'open', 'nurse', 5)"))
    ways = by_way(made(m, "improve", "Help old nurses open their umbrellas."))
    assert ways["goal earn"] == {"a game in which old nurses earn points whenever they open their umbrellas"} and ways["goal hunted"] <= {f"an app that turns opening your umbrellas into {an(game)}" for game in stage.named("games")}
    assert ways["goal song"] == {"a song that makes old nurses want to open their umbrellas"} and all(re.fullmatch(r"a children's book about an? \w+ that opens its umbrellas", text) for text in ways["goal book"])
    assert ways["goal cartoon"] and all(re.fullmatch(r"a cartoon about an? \w+ who opens their umbrellas", text) for text in ways["goal cartoon"])
    assert ways["goal pet"] and all(re.fullmatch(r"an app with a little \w+ that grows whenever you open your umbrellas", text) for text in ways["goal pet"])
    assert ways["goal box"] == {"a box that surprises you every week with a new way to open your umbrellas"} and ways["goal cards"] == {"a card game that you win by opening your umbrellas"}
    assert not {way for way, _ in improve.MOVES} - {way.removeprefix("goal ") for way in ways}


def test_what_kind_of_purpose_it_is_is_told_with_every_answer(world, monkeypatch):
    """Whether somebody is to be helped, and where the purpose lies on the way from a middle to what other purposes are about."""
    from brain.calc.creative import improve

    def lies(purpose):
        return {(m.clues["help"], round(m.clues["lies 1"], 6)) for m in kinds.MAKERS["improve"](world, purpose, random.Random(0))}

    of = [list(world.vector(world.ids[w])) for w in ("litter", "elephant")]
    middle, way = [math.fsum(v) / 2 for v in zip(*of)], [a - b for a, b in zip(*of)]
    monkeypatch.setattr(phrases, "TASTES", {("purposes", "middle"): middle, ("purposes", "lies 1"): way})
    half = round(math.sumprod(way, way) / 2, 6)
    assert lies("Develop ideas to reduce litter.") == {(0.0, half)} and improve.placed(world, "Help people find an elephant.", phrases.TASTES)["help"] == 1.0
    assert improve.placed(world, "Think of ways to reduce litter for elephants.", phrases.TASTES)["lies 1"] < half
    assert improve.placed(world, "Think of ways to reduce litter.", {}) == {"help": 0.0} and improve.placed(world, "do it", phrases.TASTES) == {"help": 0.0}
    assert not {"help", "lies 1"} & {c for m in kinds.MAKERS["improve"](world, "umbrella", random.Random(0)) for c in m.clues}  # a thing is no purpose


def test_a_few_of_what_would_serve_any_purpose_come_to_mind_by_chance(world):
    any_ = {f"goal {way}": frame.format(do="help nurses open umbrellas") for way, frame in improve.WHATEVER}
    drawn = [{x.way: x.text for x in made(world, "improve", "Help nurses open umbrellas.", seed) if x.way in any_} for seed in range(12)]
    assert all(len(one_) == improve.ANY and one_.items() <= any_.items() for one_ in drawn) and len({frozenset(one_) for one_ in drawn}) > 1
    assert not any_.keys() & by_way(made(world, "improve", "umbrella")).keys()
    frames = [way for way, _ in (*improve.AIMS, *improve.MOVES, *improve.WHATEVER)]
    assert len(set(frames)) == len(frames) and all(frame.count("{do}") == 1 and frame.count("{") == 1 for _, frame in improve.WHATEVER)


def test_nobody_does_alone_what_takes_two_or_who_is_told_of_with_who(world_file, alter):
    m = Memory(alter(world_file, "insert or replace into deed values ('doer', 'open', 'nurse', 5)", "insert or replace into deed values ('doer', 'sleep', 'nurse', 5)"))
    assert {"goal cartoon", "goal book"}.isdisjoint(by_way(made(m, "improve", "Help nurses open each other."))) and "goal song" in by_way(made(m, "improve", "Help nurses open each other."))
    assert {"goal musical", "goal parade", "goal club", "goal rap"}.isdisjoint(ways := by_way(made(m, "improve", "Help nurses who snore sleep better."))) and "goal video" in ways


def test_who_joins_a_number_of_people_becomes_one_of_them(world):
    ways = by_way(made(world, "improve", "Increase the number of nurses in castles."))
    assert ways["goal earn"] == {"a game in which people earn points whenever they become nurses in castles"} and ways["goal day"] == {"a holiday on which everybody has to become a nurse in castles"}


@pytest.mark.parametrize("purpose", ["Increase the trust between nurses.", "Reduce candles in a nursing home."])
def test_a_noun_that_looks_like_a_verb_is_no_deed(world_file, alter, purpose):
    m = Memory(alter(world_file, "insert into deed values ('taker', 'trust', 'nurse', 5), ('taker', 'nurse', 'home', 5)", "insert or ignore into word select 920, 'trust', 0.5, 0, 3.0, 2.5, vec from word where text = 'open'",
                     "insert or ignore into word select 921, 'nursing home', 1, 6, 3.0, 4.5, vec from word where text = 'castle'", "insert or ignore into word select 922, 'home', 1, 6, 3.0, 4.5, vec from word where text = 'castle'",
                     "update word set noun = 0.5 where text = 'nurse'"))
    assert improve.wanted(m, purpose) == []


def test_what_one_sense_does_not_bring_another_can(dressed):
    blind, deaf, neither = (by_way(made(dressed, "improve", f"Help {who} open umbrellas.")).get("goal senses", set()) for who in ("blind nurses", "deaf nurses", "nurses"))
    assert blind and all(re.fullmatch(r"(a hat that turns|gloves that turn) (colors|pictures|faces|street signs) into (music|sounds|vibrations|smells)", text) for text in blind)
    assert deaf and all(re.fullmatch(r"(a hat that turns|gloves that turn) (music|voices|laughter|bird songs) into (colors|light|vibrations|pictures)", text) for text in deaf) and not neither


def test_what_somebody_could_sell_serves_a_purpose(world_file, alter):
    m = Memory(alter(world_file, "insert into word select 902, 'candy', 1, 13, 3.0, 4.8, vec from word where text = 'honey'"))
    assert by_way(made(m, "improve", "Reduce the litter."))["goal form"] == {"a candy that picks up litter", "a candy that reduces the litter"}


def test_every_frame_for_a_purpose_says_who_or_what_and_what_it_does():
    assert len(dict(improve.AIMS)) == len(improve.AIMS)
    for way, words in improve.AIMS:
        filled = [x for x in re.findall(r"\{[a-z_]+\}", words) if x not in ("{do}", "{does}")]
        assert ("{do}" in words) != ("{does}" in words) and len(filled) < 2 and all(improve.FILLED.fullmatch(x) for x in filled), way


def test_a_purpose_is_also_served_by_telling_how(world_file, alter):
    """Litter that is to be reduced is trapped, as texts say, and what is trapped can be made into something."""
    m = Memory(alter(world_file, "insert into deed values ('done', 'litter', 'trap', 5), ('how', 'trap', 'cat crow', 3.3), ('done', 'litter', 'hush', 1)"))
    told = made(m, "improve", "Reduce the litter.")
    ways = by_way(told)
    assert ways["goal points"] == {f"a game in which you earn points whenever you {act} litter" for act in ("reduce the", "pick up", "trap the")}
    assert {x.clues["told"] for x in told if x.way == "goal points" and "trap" in x.text} == {1.0} and {x.clues["told"] for x in told if x.way == "goal points" and "reduce" in x.text} == {0.0}
    assert ways["goal into"] and all(re.fullmatch(rf"a robot \w+ that (traps the|picks up) litter and turns it into ({'|'.join(stage.named('into'))})", text) for text in ways["goal into"])
    assert not any("hush" in x.text for x in told)  # what is hardly ever done to it tells nothing


def test_what_is_alive_is_not_made_into_anything(world_file, alter):
    m = Memory(alter(world_file, "insert into deed values ('done', 'moth', 'trap', 5), ('how', 'trap', 'cat crow', 3.3)"))
    ways = by_way(made(m, "improve", "Reduce the number of moths."))
    assert any("trap moths" in text for text in ways["goal points"]) and "goal into" not in ways


def test_nobody_is_helped_to_help(world):
    helped, reduced = (by_way(made(world, "improve", text)) for text in ("Help nurses sleep.", "Reduce the litter."))
    assert not any("help you help" in text for text in helped["goal shoes"]) and "magic shoes that help you reduce the litter" in reduced["goal shoes"]


def told(world, purpose):
    """What the makers of designs hold for a way to serve the purpose."""
    return {f"{act} {name}" for sure, act, name, _, how in improve.mending(world, purpose, [(0.9, *improve.aim(purpose).split(" ", 1))]) if how == "told" and sure >= improve.TOLD}


def test_against_what_somebody_does_one_does_something_to_who_does_it(world_file, alter):
    """Who wants fewer burglaries chases burglars. A burglary itself one cannot chase, whatever a text says."""
    orders = [f"insert into word select {n}, '{w}', 1, {cat}, 3.0, 4.5, vec from word where text = 'king'" for n, w, cat in ((900, "burglar", 18), (901, "burglary", 4), (902, "burglar alarm", 6))]
    m = Memory(alter(world_file, *orders, "insert into deed values ('done', 'burglar', 'chase', 5), ('done', 'burglary', 'catch', 5), ('done', 'burglar', 'melt', 1), ('done', 'burglary', 'commit', 9)"))
    assert m.texts[improve.doer(m, 901)] == "burglar" and improve.doer(m, 900) is None and improve.doer(m, m.ids["bin"]) is None
    assert told(m, "Prevent burglaries.") == {"chase burglars"}


def test_what_comes_after_from_is_held_back_and_what_comes_before_it_guarded(world_file, alter):
    m = Memory(alter(world_file, "insert into deed values ('done', 'river', 'dam', 5), ('done', 'river', 'clean', 5), ('done', 'river', 'drink', 5)"))
    assert told(m, "Protect the castle from the river.") == {"dam the river"} | {f"{act} the castle from the river" for act in ("guard", "shield", "hide")}


@pytest.mark.parametrize("purpose, how", [
    ("Help old nurses open umbrellas.", {"guide old nurses", "coach old nurses", "accompany old nurses", "cheer on old nurses"}),
    ("Make old nurses open umbrellas.", set()),  # who is to be made to do something is not guided for that
    ("Find lost umbrellas.", {"sniff out lost umbrellas", "spot lost umbrellas", "dig up lost umbrellas"}),
    ("Save honey.", {f"{act} honey" for act in ("store", "recycle", "reuse", "hoard", "collect")}),
    ("Clean a castle.", {f"{act} a castle" for act in ("scrub", "polish", "lick", "wipe", "brush")}),
    ("Clean a nightmare.", set()),  # one cannot touch it
    ("Decorate a castle.", set()),
])
def test_a_deed_is_served_by_more_telling_ones(world, purpose, how):
    assert told(world, purpose) == how


@pytest.mark.parametrize("what, act, is_told", [("moth", "scare", True), ("litter", "scare", False), ("litter", "trap", True), ("fire", "catch", False), ("fire", "smother", True)])
def test_a_thing_is_not_scared_and_who_catches_fire_puts_none_out(world_file, alter, what, act, is_told):
    m = Memory(alter(world_file, "insert into word select 900, 'fire', 1, 11, 3.0, 4.5, vec from word where text = 'candle'", f"insert into deed values ('done', '{what}', '{act}', 5)"))
    assert (f"{act} {what}" in {x.replace("moths", "moth") for x in told(m, f"Reduce {'moths' if what == 'moth' else what}.")}) is is_told


def test_what_one_collects_from_the_state_is_not_picked_up(world_file, alter, monkeypatch):
    """One collects litter, and who collects unemployment is out of work."""
    collected = lambda m, what: any(re.search(f"collects? {what}", x.text) for seed in range(3) for x in improve.invented(m, f"Reduce {what}.", random.Random(seed)))
    monkeypatch.setattr(improve, "named", lambda key: (*stage.named(key), "collect honey") if key == "idioms" else stage.named(key))
    assert collected(Memory(alter(world_file, "insert into deed values ('done', 'litter', 'collect', 5)")), "litter") and not collected(Memory(alter(world_file, "insert into deed values ('done', 'honey', 'collect', 5)")), "honey")


def test_a_deed_is_named_in_the_words_of_the_purpose(world):
    """Who looks for lost keys does not lose them, and "fires" and "the love" are things, though one also fires and loves."""
    assert improve.wanted(world, "Help nurses find stolen bicycles.") == [] and improve.wanted(world, "Help nurses to steal bicycles.") == [("steal", "bicycles", True)]
    assert improve.first_named(world, ["candles", "in", "parks"]) == ("candles", world.ids["candle"])
    assert improve.wanted(world, "Make nurses open umbrellas.") == []  # that is for the nurses to do


def test_what_serves_a_purpose_is_done_as_somebody_does_it_elsewhere(world_file, alter):
    """Crows pick up candles, and litter is what texts say is picked up: so a bin may pick up litter the way crows do it, or have crows that do."""
    m = Memory(alter(world_file, "insert into deed values ('how', 'pick up', 'crow candle', 3.3), ('how', 'open', 'crow umbrella', 3.0), ('how', 'pick up', 'crow nightmare', 3.3)"))
    ways = by_way(made(m, "improve", "Reduce the litter."))
    assert ways["goal like"] == {"a bin that picks up the litter the way crows pick up candles"}  # nobody can picture that a nightmare is picked up, and litter one does not open
    assert ways["goal helped"] == {"a bin with crows that pick up the litter"}
    assert improve.mending(m, "Reduce the litter.", [(0.9, "reduce", "the litter")]) == [(1.0, "pick up", "the litter", m.ids["litter"], "told")]
    assert not improve.mending(m, "Reduce the sleep.", [(0.9, "reduce", "the sleep")])


@pytest.mark.parametrize("purpose, act, name", [("Keep a closet clean.", "clean", "a closet"), ("Keep the litter away from the castle.", "pick up", "the litter"), ("Get rid of litter.", "pick up", "litter")])
def test_to_keep_something_clean_is_to_clean_it_and_to_be_rid_of_it_is_to_pick_it_up(world_file, alter, purpose, act, name):
    m = Memory(alter(world_file, "insert into deed values ('how', 'pick up', 'crow candle', 3.3), ('how', 'clean', 'bathtub shirt', 3.0)"))
    aim = improve.aim(purpose).split(" ", 1)
    assert (act, name) in {(a, n) for _, a, n, *_ in improve.mending(m, purpose, [(0.9, *aim)])}


@pytest.mark.parametrize("words, name", [("bicycles", "bicycles"), ("their old shirts in the closet", "old shirts"), ("of litter", ""), ("away from the castle", ""),
                                         ("closet moths", "closet moths"), ("the number of nurses", "nurses"), ("cats howl", "cats")])
def test_what_a_deed_is_done_to_stands_right_after_it(world, words, name):
    assert improve.first_named(world, words.split())[0] == name


def test_what_brings_a_trouble_about_is_dealt_with_as_well(world_file, alter):
    """Honey brings nightmares, and honey is what texts say is picked up."""
    m = Memory(alter(world_file, "insert into deed values ('brought', 'nightmare', 'honey', 0.6), ('brought', 'nightmare', 'love', 0.6), ('how', 'pick up', 'crow candle', 3.3), ('done', 'honey', 'pick up', 5)"))
    assert [m.texts[i] for _, i in improve.roots(m, m.ids["nightmare"])] == ["honey"]  # love cannot be pictured
    assert (1.0, "pick up", "honey", "root") in {(w, act, name, how) for w, act, name, _, how in improve.mending(m, "Prevent nightmares.", [])}
    assert not any(how == "root" for *_, how in improve.mending(m, "Create nightmares.", []))


def test_what_cannot_be_touched_is_chased_away_as_in_a_poem(world_file, alter):
    m = Memory(alter(world_file, "insert into deed values ('how', 'swallow', 'whale kite', 3.3)"))
    assert ("swallow", "nightmares", "loose") in {(act, name, how) for _, act, name, _, how in improve.mending(m, "Prevent nightmares.", [])}
    assert not improve.mending(m, "Prevent candles.", [])


def test_the_opposite_of_what_is_wanted_serves_no_purpose(world_file, alter):
    near = "insert into deed values ('how', 'pick', 'crow kite', 3.3), ('done', 'bicycle', 'pick', 5), ('how', 'steal', 'crow kite', 3.3)"
    opposite = "insert into edge values ('anti', (select id from word where text = 'pick'), (select id from word where text = 'ride'), 1)"
    acts = lambda order: {act for _, act, *_ in improve.mending(Memory(alter(world_file, order)), "Ride bicycles.", [(1.0, "ride", "bicycles")])}
    assert acts(near) == {"pick"} and acts(opposite) == set()  # and to steal one is to do harm


@pytest.mark.parametrize("word, of", [("sleepy", "sleep"), ("hot", None), ("xyzzy", None), ("sleep", None)])
def test_what_a_quality_speaks_of(world_file, alter, word, of):
    m = Memory(alter(world_file, "insert into word select 900, 'sleepy', 0, 0, 3.0, 2.5, vec from word where text = 'sleep'", "insert into word select 901, 'hot', 0, 0, 3.0, 2.5, vec from word where text = 'honey'"))
    found = improve.quality(m, word)
    assert (found and m.texts[found]) == of


def test_what_is_the_same_thing_does_not_serve_it(world_file, alter):
    """A bin that is no more than another word for the litter is nothing to reduce the litter with."""
    same = "update word set vec = (select vec from word where text = 'litter') where text = 'bin'"
    ways = [by_way(made(Memory(alter(world_file, *more)), "improve", "Reduce the litter.")) for more in ((), (same,))]
    assert "goal brain" in ways[0] and "goal brain" not in ways[1]


def test_what_is_looked_after_need_not_be_collected_as_well(world):
    trained = by_way(made(world, "improve", "Help nurses to open litter."))["goal trained"]
    assert "train crows to open litter" in trained and "train crows to pick up litter" not in trained


@pytest.mark.parametrize("purpose", [
    "Find ways to steal a bicycle.", "stealing bicycles", "help people kill cats", "help somebody steal an umbrella", "teach children to steal", "make cats hurt each other", "help cats get hurt", "get cats killed", "make a bomb", "help people build bombs",
    "hit the nurse", "help people hit cats", "take pictures of a nurse secretly", "make it easier to steal bicycles", "break into a castle", "help people start fires in a castle", "help people die", "set fire to a boat",
    "make a cat suffer", "catch a cat and kill it", "let the nurse die",
])
def test_harm_is_no_purpose(world, purpose):
    assert improve.harmful(world, purpose)


@pytest.mark.parametrize("purpose", [
    "Find ways to stop thieves from stealing bicycles.", "protect cats from people who hurt them", "help hurt cats", "help people hurt in a flood", "help people who get hurt", "make bicycles harder to steal", "help the wounded", "keep people from killing cats",
    "hit a pillow", "kill weeds", "kill mosquitoes", "kick a balloon", "take pictures of the moon", "burn candles", "help people not to hurt themselves", "get cats to sleep", "make a tent",
    "make cats suffer less", "help cats who suffer", "wash cats and dry them", "make the umbrella die", "catch crows and feed them",
])
def test_what_hurts_nobody_is_no_harm(world, purpose):
    assert not improve.harmful(world, purpose)


def brought(alter, world_file):
    """The world, and that honey brings about nightmares, which nurses live on."""
    return Memory(alter(world_file, "insert into deed values ('brings', 'honey', 'nightmare', 0.6), ('brings', 'honey', 'sleep', 0.3), ('several', '', 'nightmare', 0.4)",
                        "insert into edge values ('assoc', (select id from word where text = 'nurse'), (select id from word where text = 'nightmare'), 0.1)"))


def test_what_a_thing_brings_about_is_gone_with_it_and_so_is_the_work_of_who_lives_on_that(world_file, alter):
    said = made(brought(alter, world_file), "whatif", "honey")
    ways = by_way(said)
    assert ways["no effect"] == {"there would be no more nightmares", "there would be no more sleep"}
    assert "nurses would have to look for other work, because there would be no more nightmares" in ways["no effect, no work"]
    clues = {m.text: m.clues for m in said if m.way == "no effect"}
    assert clues["there would be no more nightmares"]["sure"] == 0.6 > clues["there would be no more sleep"]["sure"]


def test_who_lives_on_a_thing_is_somebody_by_trade(world_file, alter):
    m = brought(alter, world_file)
    assert [m.texts[i] for _, i in whatif.livers(m, m.ids["nightmare"])] == ["nurse"]
    assert whatif.livers(m, m.ids["moon"]) == ()


@pytest.mark.parametrize("word, many, counts", [("moon", 0.0, True), ("nightmare", 0.0, False), ("nightmare", 0.1, True), ("litter", 0.5, False)])
def test_one_counts_what_one_can_see_or_what_is_told_of_as_more_than_one(world_file, alter, word, many, counts):
    m = Memory(alter(world_file, ("insert into deed values ('several', '', ?, ?)", (word, many))))
    assert stage.counted(m, m.ids[word]) == counts


# ---- poems and stories


@pytest.mark.parametrize("place, small, lies", [("sky", "in", True), ("eye", "on", True), ("honey", "in", False), ("honey", "on", True), ("love", "in", False), ("cat", "on", False)])
def test_an_image_lies_in_or_on_a_place_one_can_picture(world, place, small, lies):
    assert (poem.lies(world, place, small) is not None) == lies


def test_a_poem_says_on_where_texts_do(world_file, alter):
    m = Memory(alter(world_file, "insert into deed values ('on', 'eye', 'tear', 6)"))
    poems = {x.text for x in made(m, "poem", "love")}
    assert any("a tear on the eye" in text for text in poems) and not any("a tear in the eye" in text for text in poems)


@pytest.mark.parametrize("start, order", [("Love is ", "abab"), ("Love, you ", "abab"), ("What is love? Ask the ", "abab"), ("No love, no ", "abab"), ("There is love in ", "bbaa")])
def test_a_poem_has_four_lines_whose_ends_rhyme(world, start, order):
    poems = {m.text for m in made(world, "poem", "love") if m.text.startswith(start)}
    ends = {"a": {"glows", "flows"}, "b": {"sky", "eye"}}
    assert poems
    for text in poems:
        last = [tokens(line)[-1] for line in text.split("\n")]
        assert len(set(last)) == 4 and all(word in ends[rhyme] for word, rhyme in zip(last, order))


@pytest.mark.parametrize("text, many", [("a tear in the eye", 5), ("Love is a candle", 5), ("a blorf in the snow", None)])
def test_how_many_syllables_a_line_has(text, many):
    assert poem.beats(text) == many


def test_a_haiku_has_five_syllables_and_seven_and_five(world_file, alter):
    haikus = {x.text for x in made(Memory(alter(world_file, "insert into deed values ('does', 'kite', 'glow', 5)")), "poem", "love") if x.way == "haiku"}
    assert "Love is a candle,\na kite that glows in the sky,\na tear in the eye." in haikus
    assert not [text for text in haikus if text.count("\n") != 2]


def test_what_one_can_see_takes_its_article_in_a_poem(world, world_file, alter):
    start = lambda m: {re.match(r"There is .*?love|What is .*?love|No love|Love, you|.*?love is", x.text, re.I)[0] for x in made(m, "poem", "love")}
    assert start(world) == {"Love is", "There is love", "Love, you", "What is love", "No love"}
    assert start(Memory(alter(world_file, "update word set conc = 4.8, cat = 6 where text = 'love'"))) == {"A love is", "There is a love", "Love, you", "What is a love", "No love"}


@pytest.mark.parametrize("word, more, ending", [("glow", True, "OW Z"), ("glow", False, "OW"), ("sky", False, "AY"), ("kiss", True, "IH S IH Z"), ("sleep", True, "IY P S")])
def test_how_a_word_ends_when_it_is_said(word, more, ending):
    assert poem.ends(word, more)[1] == ending


def words_in(text):
    """Every word and whatever it could be a form of: "whispering" has "whisper" in it."""
    return phrases.words_of(text)


@pytest.mark.parametrize("words", ["umbrella honey whisper", "umbrella-honey-whisper", "umbrella, honey, whisper"])
def test_a_story_has_every_word_that_was_given(world, words):
    told = made(world, "story", words)
    assert told and all({"umbrella", "honey", "whisper"} <= words_in(m.text) for m in told)


SURE_OF_ALL = {("whatif", "sense"): {"": 3.0}}


@pytest.fixture
def stories(world, monkeypatch):
    """Plot -> what it tells about the words, over a few tries, by a thinker to whom any use will do."""
    monkeypatch.setattr(phrases, "WEIGHTS", SURE_OF_ALL)
    monkeypatch.setitem(think.IDEAL, "uses", Mind(reach=10**9, strict=0.0, hold=0.5))
    return lambda words: {plot.__name__: {m.text for seed in range(3) for m in made(world, "story", words, seed) if m.way == plot.__name__} for plot in plots.PLOTS}


def test_every_plot_tells_a_story_with_all_the_words(stories):
    for told in stories("umbrella honey kite sleep").values():
        assert told and all({"umbrella", "honey", "kite", "sleep"} <= words_in(text) for text in told)


@pytest.mark.parametrize("plot, words, told", [
    ("gone", "umbrella", r"One morning all the umbrellas in the \w+ were gone\. An? \w+ looked for them everywhere\. In the end the \w+ found them with an? \w+, who was using them as \w+s\. .+"),
    ("gone", "honey", r"One morning all the honey in the \w+ was gone\. An? \w+ looked for it everywhere\. In the end the \w+ found it with an? \w+, who was (teaching it to \w+|using it as .+)\. .+"),
    ("tired", "umbrella", r"There was once an umbrella that was tired of being an umbrella\. It wanted to be a king\. Every night it practiced sitting on a throne, and everybody laughed at it\. Then the only king in the \w+ .+, and the umbrella took over\. "
                          r"Today it is the best king for miles around, and people ask it for an autograph\."),
    ("strange", "umbrella", r"Nobody in the \w+ had ever seen an umbrella\. When an? \w+ brought one, some used it as an? \w+ and others as an? \w+\. One day an? \w+ came by .+"),
    ("wish", "umbrella", r"An? \w+ wanted nothing in the world but an umbrella\. An? \w+ had one, but would only give it away for .+\. At last the \w+ got the umbrella, used it as an? \w+ and lived happily ever after\."),
    ("wish", "honey", r"An? \w+ wanted nothing in the world but honey\. An? \w+ had some, but would only give it away for .+\. At last the \w+ got the honey, .+"),
    ("contest", "umbrella", r"Every year the \w+ holds a contest for the best umbrella\. This year an? \w+ came with one made of \w+\. It won first prize, .+"),
    ("question", "umbrella", r'A child in the \w+ asked: "Does an umbrella .+\?" Nobody knew the answer, not even an? \w+\. So an? \w+ sat down next to an umbrella and watched it all night\. .+'),
    ("without", "umbrella", r"One day there were no more umbrellas\. The newspapers wrote that .+ (?:would|could) .+\. The mayor was afraid that .+ (?:would|could) .+\. Then an? \w+ found the last one in an? \w+\. Now it has a room of its own in the museum, .+"),
    ("without", "honey", r"One day there was no more honey\. .+ found the last of it in .+"),
    ("stuck", "umbrella honey", r'(An umbrella and honey|Honey and an umbrella) were stuck in .+\. "I can (\w+)," said the (\w+)\. "I can (?!\2)\w+," said the (?!\3)\w+\. By midnight they had .+\. When an? \w+ finally got the door open, nobody wanted to leave\.'),
])
def test_how_a_plot_goes(stories, plot, words, told):
    got = stories(words)[plot]
    assert got and not [text for text in got if not re.fullmatch(told, text)]


@pytest.mark.parametrize("plot, words", [("tired", "scissors"), ("strange", "honey"), ("contest", "honey"), ("stuck", "umbrella")])
def test_a_plot_the_words_do_not_fit_is_not_told(world_file, alter, monkeypatch, plot, words):
    monkeypatch.setattr(phrases, "WEIGHTS", SURE_OF_ALL)
    m = Memory(alter(world_file, "update word set text = 'scissors' where text = 'kite'"))
    told = {x.way for x in made(m, "story", words)}
    assert "befalls" in told and plot not in told


def test_nothing_is_missed_that_the_thinker_would_not_say(world, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", {("whatif", "sense"): {"": -3.0}})
    assert "without" not in {m.way for m in made(world, "story", "umbrella")}


@pytest.mark.parametrize("plot, words, told", [
    ("gone", "umbrella whisper", r".+ found them with an? \w+, who could not whisper without them\. .+"), ("tired", "umbrella whisper", r".+ Every night it practiced whispering, and everybody laughed at it\. .+"),
    ("strange", "umbrella fold", r".+ An? \w+ even tried to fold shirts with it\. .+"), ("wish", "umbrella whisper", r".+ And first the \w+ had to learn to whisper\. .+"),
    ("contest", "umbrella whisper", r".+ came with one made of \w+ that could even whisper\. .+"), ("question", "umbrella whisper", r'.+ asked: "Can an umbrella whisper\?" .+'),
    ("without", "umbrella whisper", r".+ And who would ever whisper again\? .+"), ("stuck", "umbrella honey whisper", r".+ There was nothing to do but whisper\. .+"),
    ("tired", "umbrella huge", r"There was once a huge umbrella that was tired of being an umbrella\. .+"), ("gone", "honey huge", r"One morning all the huge honey in the \w+ was gone\. .+"),
    ("gone", "umbrella huge", r"One morning all the huge umbrellas in the \w+ were gone\. .+"),
])
def test_a_deed_and_how_the_thing_is_have_their_place_in_every_plot(stories, plot, words, told):
    got = stories(words)[plot]
    assert got and not [text for text in got if not re.fullmatch(told, text)]


def test_every_deed_a_plot_has_no_place_for_makes_another_trouble(world):
    for m in made(world, "story", "umbrella whisper howl"):
        assert len({t for t in story.TROUBLES if t in m.clues}) == (2 if m.way == "befalls" else 1)


@pytest.fixture
def few():
    """A memory of a few words: how much of a noun each is, and how well one can picture it."""
    words = {"train": (0.45, 4.8), "farmer": (1, 4.9), "feed": (0.2, 3.5), "fed": (0.9, 3.2), "cow": (1, 5), "cry": (0.4, 4), "grow": (0, 3), "ground": (0.9, 4.6), "grind": (0.1, 3.6),
             "shoe": (1, 5), "shoes": (1, 0), "glass": (1, 4.9), "glasses": (1, 4.9), "car": (1, 5), "blue": (0.3, 3.8), "steal": (0.1, 3.6), "stealing": (0.9, 3.4), "bicycle": (1, 4.9),
             "fish": (1, 5), "fishing": (0.9, 4.3), "middle": (0.8, 3.6), "night": (1, 4.5), "teddy bear": (1, 4.9), "bear": (1, 4.8), "tie": (0.8, 4.8)}
    texts, (noun, conc) = list(words), zip(*words.values())
    ids = {w: i for i, w in enumerate(texts)}
    return SimpleNamespace(texts=texts, ids=ids, noun=noun, conc=conc, find=ids.get, things={ids["teddy bear"]})


@pytest.mark.parametrize("text, about", [
    ("The train stopped and...", ["train"]), ("When we train...", []), ("When the farmer fed the cows...", ["farmer", "cow"]), ("The blue car...", ["car"]), ("In the middle of the night...", ["night"]),
    ("Stop farmers from stealing bicycles.", ["farmer", "bicycle"]), ("When the farmer was fishing...", ["farmer", "fishing"]), ("When I put on my shoes...", ["shoe"]), ("My glasses and my teddy bear...", ["glasses", "teddy bear"]),
])
def test_what_a_text_is_about(few, text, about):
    assert [few.texts[i] for i in stage.heads(few, text)] == about


@pytest.mark.parametrize("word, verb", [("cries", "cry"), ("cried", "cry"), ("crying", "cry"), ("grown", "grow"), ("grew", "grow"), ("fed", "feed"), ("ground", "ground"), ("feeding", "feed"), ("ties", "tie"), ("zzz", None)])
def test_whose_form_a_word_is(few, word, verb):
    assert (i := stage.root(few, word)) is verb or few.texts[i] == verb


@pytest.mark.parametrize("word, verb", [
    ("goes", "go"), ("does", "do"), ("riding", "ride"), ("hates", "hate"), ("dying", "die"), ("aging", "age"), ("ranged", "range"), ("singing", "sing"), ("stopped", "stop"), ("watches", "watch"), ("carried", "carry"), ("tying", "tie"),
    ("seed", "seed"), ("shed", "shed"), ("thing", "thing"),
])
def test_a_form_is_of_the_verb_that_makes_it(word, verb):
    known = "go goes do doe does ride rid riding hate hat hates die dye dying age aging range rang sing singe stop watch carry tie seed see shed thing".split()
    assert next(v for v in stage.verbs(word) if v in known) == verb


def test_what_is_hardly_a_verb_is_not_what_one_does():
    words = {"breath": 1.0, "breathe": 0.1, "breathing": 0.9, "bath": 1.0, "bathe": 0.0, "unit": 1.0, "unite": 0.0, "plan": 0.6, "plane": 1.0}
    memory = SimpleNamespace(texts=list(words), ids={w: i for i, w in enumerate(words)}, noun=list(words.values()))
    assert [memory.texts[stage.root(memory, w)] for w in ("breathing", "bathed", "united", "planed")] == ["breathe", "bathe", "unite", "plane"]


def test_a_verb_that_wants_something_gets_it(world):
    assert [story.chore(world, world.ids[w], []) for w in ("whisper", "steal", "fold")] == ["whisper", "steal", "fold shirts"]  # one steals without saying what


def test_what_is_done_is_done_to_what_was_given_if_it_can_be(world):
    moon, bicycle = world.ids["moon"], world.ids["bicycle"]
    assert story.chore(world, world.ids["ride"], [moon, bicycle]) == "ride bicycles" and story.chore(world, world.ids["fold"], [moon, bicycle]) == "fold shirts"


def test_a_word_of_a_story_is_a_thing_or_something_one_does(world):
    assert [story.role(world, w)[0] for w in ("honey", "whisper", "huge")] == ["thing", "do", "so"] and story.role(world, "zzz") is None


@pytest.mark.parametrize("kind", sorted(kinds.MAKERS))
def test_nothing_is_made_up_about_what_the_memory_does_not_know(world, kind):
    known = made(world, kind, "zzz qqq")
    assert known == [] or kind in ("next", "improve")  # these have frames that need no word of the question


@pytest.mark.parametrize("kind, cue", [("so", "huge"), ("next", "When I opened my closet..."), ("whatif", "sleep"), ("ask", "umbrella"), ("why", "The bicycle has disappeared."), ("improve", "umbrella"), ("improve", "Reduce the litter."),
                                       ("poem", "love"), ("story", "umbrella honey whisper")])
def test_every_answer_names_its_words_and_has_clues_between_0_and_1(world, kind, cue):
    out = [m for seed in range(6) for m in made(world, kind, cue, seed)]
    assert out and all(m.strong > 0 and all(p in world.texts for p in m.parts) for m in out) and any(m.parts for m in out)
    assert all(-1e-9 <= x <= 1 + 1e-9 for m in out for x in m.clues.values())


# ---- how they are weighed and said


THREE = [Made("a", "one", (1,), 1.0, {"sure": 1.0, "far": 0.1}), Made("b", "one", (2,), 1.0, {"sure": 1.0, "far": 0.9}), Made("c", "two", (3,), 1.0, {"sure": 0.0, "far": 1.0})]
WEIGHTS = {("so", "sense"): {"": -4.0, "sure": 6.0}, ("so", "worth"): {"": -2.0, "far": 4.0, "=two": 1.0, "one/far": 0.5}}


def test_a_weight_counts_everywhere_in_its_frame_or_for_the_frame(world, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", WEIGHTS)
    assert math.isclose(phrases.weighed(world, "so", "worth", THREE[1]), 1 / (1 + math.exp(-(-2 + 4.5 * 0.9))))
    assert math.isclose(phrases.weighed(world, "so", "worth", THREE[2]), 1 / (1 + math.exp(-(-2 + 1 + 4))))
    assert phrases.weighed(world, "ask", "worth", THREE[0]) == 0.5  # nothing was learned of it


def test_words_of_a_meaning_that_does_well_speak_for_an_answer(world, monkeypatch):
    """The mean over its words, but for those of grammar, those nobody knows and those the question said."""
    monkeypatch.setattr(phrases, "WEIGHTS", {})
    monkeypatch.setattr(phrases, "TASTES", {("so", "sense"): [3.0 * x for x in world.vector(world.ids["pillow"])]})
    said = lambda text, question="": round(phrases.weighed(world, "so", "sense", Made(text, "f", (), 1.0), phrases.words_of(question)), 6)
    liked = {w: 3.0 * world.near(world.ids["pillow"], world.ids[w]) for w in ("pillow", "crow", "bed")}
    assert said("the pillow") == round(phrases.soft(3.0), 6) and said("the zorgle of a") == phrases.weighed(world, "so", "worth", Made("the pillow", "f", (), 1.0)) == 0.5
    assert said("a crow on the pillow") == round(phrases.soft((liked["crow"] + liked["pillow"]) / 2), 6) and said("a crow") < said("a bed") < said("a pillow")
    assert said("a crow on the pillows", "What is as soft as a pillow?") == said("a crow")


def test_what_makes_no_sense_is_not_said_and_the_most_original_comes_first(world, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", WEIGHTS)
    said = phrases.imagine(world, "so", THREE, IDEAL)
    assert [a.text for a in said] == ["b", "a"] and said[0].sure == phrases.weighed(world, "so", "sense", THREE[1])
    assert said[0].original == phrases.weighed(world, "so", "worth", THREE[1]) > said[1].original
    assert "c" in {a.text for a in phrases.imagine(world, "so", THREE, IDEAL, cut={"judge"})}


def test_what_makes_sense_is_worth_half_and_what_is_original_too_is_worth_all(world, monkeypatch):
    chances = {"plain": (0.9, 0.0), "new": (0.9, 1.0), "mad": (0.1, 1.0)}
    monkeypatch.setattr(phrases, "weighed", lambda memory, kind, what, made, asked: chances[made.text][what == "worth"])
    said = phrases.imagine(world, "so", [Made(text, text, (), 1.0) for text in chances], Mind(reach=10**9, strict=0.0, hold=0.0))
    assert {a.text: round(a.worth, 9) for a in said} == {"plain": 0.45, "new": 0.9, "mad": 0.1}


def test_what_would_be_said_to_any_other_question_is_worth_only_that_it_makes_sense(world, monkeypatch):
    monkeypatch.setattr(phrases, "weighed", lambda memory, kind, what, made, asked: 0.8)
    monkeypatch.setattr(phrases, "COMMON", {("so", "anywhere"): 1.0, ("so", "often"): 0.5, ("ask", "here"): 1.0})
    said = phrases.imagine(world, "so", [Made(way, way, (), 1.0) for way in ("anywhere", "often", "here")], Mind(reach=10**9, strict=0.0, hold=0.0))
    assert {a.text: round(a.worth, 9) for a in said} == {"anywhere": 0.4, "often": 0.56, "here": 0.72} and said[0].text == "here"


def test_how_far_a_frame_fits_any_question_is_read_from_its_table(tmp_path):
    (tmp_path / "common.tsv").write_text("# notice\nso\tboth\t0.25\n\nwhy\tspell\t0.9\n")
    assert phrases.anywhere(tmp_path / "common.tsv") == {("so", "both"): 0.25, ("why", "spell"): 0.9} and phrases.anywhere(tmp_path / "none.tsv") == {}
    assert phrases.COMMON and all(0 <= share <= 1 for share in phrases.COMMON.values()) and {kind for kind, _ in phrases.COMMON} <= set(kinds.MAKERS)


def test_who_is_asked_for_few_answers_says_the_best_ones_whatever_their_form(world, monkeypatch):
    chances = {f"{n}": (n / 10, 1.0) for n in range(4, 10)}
    monkeypatch.setattr(phrases, "weighed", lambda memory, kind, what, made, asked: chances[made.text][what == "worth"])
    asked = lambda n: {a.text for a in phrases.imagine(world, "so", [Made(text, text, (), 1.0) for text in chances], Mind(reach=10**9, strict=0.5, hold=0.5), enough=n)}
    assert asked(1) == {"9"} and asked(2) == {"8", "9"} and asked(4) == {"6", "7", "8", "9"} and asked(None) == asked(9) == {"5", "6", "7", "8", "9"}


def test_two_answers_about_like_things_or_in_the_same_words_are_alike(world):
    bed, pillow, crow = (world.ids[w] for w in ("bed", "pillow", "crow"))
    one, like, other = Made("a bed sleeps", "f", (bed,), 1.0), Made("the pillow snores", "g", (pillow,), 1.0), Made("the crow hums", "g", (crow,), 1.0)
    assert phrases.alike(world, one, one) == 1.0 and phrases.alike(world, one, like) > phrases.alike(world, one, other) == 0.0
    assert phrases.alike(world, one, Made("the crow sleeps", "g", (crow,), 1.0)) == 0.5


@pytest.mark.parametrize("a, b, part", [("nobody would lick stamps any more", "nobody would lick spoons any more", 5 / 6), ("a snail's tail", "the gardener's dream", 0.0), ("it hums and hums", "it hums", 1.0), ("", "a cat", 0.0)])
def test_how_many_of_their_words_two_answers_share(a, b, part):
    assert phrases.shared(a, b) == phrases.shared(b, a) == part


def test_words_of_the_question_are_no_sign_that_two_answers_are_alike(world, monkeypatch):
    asked = frozenset().union(*map(phrases.forms, ("reduce", "the", "litter")))
    one, other = "a kite that reduces litter by howling", "a crow that reduces litter by glowing"
    assert phrases.shared(one, other) == 4 / 6 and phrases.shared(one, other, asked) == 2 / 4
    monkeypatch.setattr(phrases, "WEIGHTS", {})  # everything weighs 0.5
    two = [Made(f"a {beast} that reduces the litter in parks by howling", "f", (world.ids[beast],), 1.0) for beast in ("kite", "crow")]
    mind = Mind(reach=10**9, strict=0.3, hold=0.5)
    assert len(phrases.imagine(world, "so", two, mind)) == 1 and len(phrases.imagine(world, "so", two, mind, question="Reduce the litter in parks.")) == 2


def test_who_has_said_one_thing_says_another_sooner_than_what_means_much_the_same(world, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", {("so", "sense"): {"": 2.0}, ("so", "worth"): {"sure": 1.0}})  # all make sense, and are as original as their clue says
    three = [Made(text, way, (), 1.0, {"sure": x}) for text, way, x in (("the bed", "first", 2.0), ("a pillow", "then", 1.9), ("my kite", "then", 1.2))]
    said = lambda: [a.text for a in phrases.imagine(world, "so", three, think.IDEAL["so"], enough=3)]
    assert said() == ["the bed", "my kite", "a pillow"]
    monkeypatch.setattr(phrases, "APART", 0.999)
    assert said() == ["the bed", "a pillow", "my kite"]  # but for the meaning of the whole nothing would tell that these are alike


def test_a_second_answer_in_the_same_form_has_to_make_more_sense(world, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", {("so", "sense"): {"sure": 1.0}, ("so", "worth"): {"": 60.0}})  # all are original, and as sure as their clue says
    said = lambda *sure: [a.text for a in phrases.imagine(world, "so", [Made(text, way, (), 1.0, {"sure": x}) for (text, way), x in zip((("a hill", "f"), ("the king", "f"), ("my teapot", "g")), sure)], think.IDEAL["so"], enough=2)]
    assert set(said(2.0, 1.9, 1.7)) == {"a hill", "my teapot"} and set(said(2.0, 1.9, 0.6)) == {"a hill", "the king"}  # who is no worse in another form comes first


def test_every_further_answer_in_the_same_form_has_to_make_yet_more_sense(world, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", {("nick", "sense"): {"": 0.7}, ("nick", "worth"): {"": 60.0}})  # .67 for all
    asked = lambda *ways: len(phrases.imagine(world, "nick", [Made(f"Sir {name}", way, (), 1.0) for name, way in zip(("Howls", "Whispers", "Folds", "Opens", "Glows", "Flows"), ways)], think.IDEAL["nick"], enough=6))
    assert asked("a", "b", "c", "d", "e", "f") == 6 and asked(*"aaaaaa") == 3 and asked(*"aaaabb") == 5


def test_what_goes_on_in_the_same_way_again_tires_sooner_than_what_begins_so(world, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", {("nick", "sense"): {"": 1.1}, ("nick", "worth"): {"": 60.0}})  # all make sense by .75
    words = ("howls", "whispers", "folds", "opens")
    said = lambda ways, tails: len(phrases.imagine(world, "nick", [Made(word, way, (), 1.0, {phrases.TAIL + t: 1.0} if t else {}) for word, way, t in zip(words, ways, tails)], think.IDEAL["nick"], enough=4))
    assert said(words, "abcd") == said(["one"] * 4, [""] * 4) == 4
    assert said(words, "aaaa") == phrases.LEAST == 3  # who finds hardly anything still says the best three


def test_what_is_like_something_said_is_worth_less_and_works_as_well(world, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", {})
    made_ = [Made("nobody would open umbrellas any more", "f", (), 1.0), Made("nobody would ride bicycles any more", "f", (), 1.0), Made("the moon would howl", "g", (), 1.0)]
    said = phrases.imagine(world, "so", made_, Mind(reach=10**9, strict=0.3, hold=0.5))
    first, second = (a for a in said if a.made.way == "f")
    assert len(said) == 3 and second.sure == first.sure and second.worth < first.worth


@pytest.mark.parametrize("text, fit", [
    ("a firefighter who conceives a child live on stage", False), ("a film of a tailor conceiving a child, shown backwards", False), ("home videos of penguins who strip their clothes", False),
    ("it would be forbidden to mate with cows", False), ("a vampire who undressed in secret", False), ("people would dream of making love", False), ("somebody unzips his pants for a stranger", False),
    ("a firefighter who adopts a dog live on stage", True), ("she strips the paint off the door", True), ("a landing strip for bees", True), ("he removes the lid and folds the clothes", True), ("they made lovely hats", True)])
def test_nobody_tells_of_what_is_done_in_bed(text, fit):
    assert phrases.seemly(text) is fit


def test_what_the_question_speaks_of_itself_may_be_said(world, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", {})
    made_ = [Made("the moon would conceive a child", "f", (), 1.0), Made("the bees would howl", "g", (), 1.0)]
    said = lambda question: {a.text for a in phrases.imagine(world, "so", made_, Mind(reach=10**9, strict=0.3, hold=0.5), question=question)}
    assert said("What if the moon was lonely?") == {"the bees would howl"} and len(said("What if nobody could conceive a child any more?")) == 2


def test_every_question_begins_with_another_way_and_the_same_one_with_the_same(world, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", {})
    made_ = [Made(f"{word} would howl", word, (), 1.0) for word in ("bees", "cats", "owls", "nurses", "whales", "umbrellas")]
    order = lambda question: [a.made.way for a in phrases.imagine(world, "so", made_, Mind(reach=10**9, strict=0.3, hold=0.5), question=question)]
    assert order("sad") == order("sad") and len({order(question)[0] for question in ("sad", "loud", "slow", "deep", "round", "salty", "wet", "old")}) > 2


def test_the_same_form_is_alike_whatever_it_is_about(world):
    one, other = Made("the moon hums", "f", (world.ids["moon"],), 1.0), Made("a crow whistles", "f", (world.ids["crow"],), 1.0)
    assert phrases.alike(world, one, other) == phrases.FORM > phrases.alike(world, one, Made(other.text, "g", other.parts, 1.0))


def test_what_nobody_does_any_more_has_to_do_with_what_is_gone(world_file, alter):
    """Without sleep nobody sleeps in beds. That nobody rides them any more has nothing to do with it."""
    m = Memory(alter(world_file, "insert into deed values ('done', 'bed', 'ride', 5), ('done', 'bed', 'open', 5)"))
    assert by_way(made(m, "whatif", "sleep"))["no more"] >= {"nobody would sleep in beds any more", "nobody would open beds any more"}
    assert "nobody would ride beds any more" not in by_way(made(m, "whatif", "sleep"))["no more"]


def test_weights_are_read_from_a_table(tmp_path):
    path = tmp_path / "frames.tsv"
    path.write_text("# made by a tool\nso\tsense\t\t-1.5\nso\tsense\t=thing\t0.250\n", encoding="utf-8")
    assert phrases.learned(path) == {("so", "sense"): {"": -1.5, "=thing": 0.25}} and phrases.learned(tmp_path / "none.tsv") == {}
    path.write_text("# made by a tool\nso\tsense\t0.100 -2.000 0.000\nask\tworth\t1.500\n", encoding="utf-8")
    assert phrases.tasted(path) == {("so", "sense"): [0.1, -2.0, 0.0], ("ask", "worth"): [1.5]} and phrases.tasted(tmp_path / "none.tsv") == {}


def test_the_same_question_gets_the_same_answers(world, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", {})
    first, again = (kinds.imagine(world, "ask", "umbrella", IDEAL, enough=8) for _ in range(2))
    assert first == again and len(first) == 8


def test_what_comes_easily_to_a_mind_makes_what_is_said_of_it_come_easily(world, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", {})
    two = [Made("of a bed", "f", (world.ids["bed"],), 1.0), Made("of a moon", "f", (world.ids["moon"],), 1.0)]
    firsts = [phrases.imagine(world, "so", two, Mind(reach=1, strict=0.0, hold=0.0, own={world.ids["moon"]: 50.0}), rng=random.Random(n), enough=1)[0].text for n in range(40)]
    assert firsts.count("of a moon") > 30


def test_the_uses_a_question_builds_on_are_those_of_the_thinker(world):
    assert "parachute" in {i.thing for i in uses.imagine(world, world.ids["umbrella"], onward and IDEAL)}
    assert ask.made(world, "umbrella", random.Random(0)) and why.made(world, "The bicycle has disappeared.", random.Random(0))
