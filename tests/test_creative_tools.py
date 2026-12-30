"""The tools that make the memory of creative thinking, on a few words and sentences, and the benches that measure it."""

import array
import ast
import base64
import importlib
import json
import math
import random
import shutil
import sqlite3
import statistics
import subprocess
import sys
import zipfile
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "tools"), str(REPO / "bench")]

import build_creative
import count_likened
import count_popular
import count_served
import count_similes
import count_turned
import creative_answers
import ridge

from brain.calc.creative import judge, liken, uses
from brain.calc.creative.memory import Memory, blob, numbers, unit
from brain.calc.creative.think import soft
from brain.calc.creative.words import GRAMMAR, UNSAID

THINGS = {n: w for n, w in enumerate(("tire", "planter", "brick", "doorstop", "pallet", "coffee table", "table", "jar", "vase", "scarf", "belt"), 1)}
AFTER = " and then we all went home to eat something warm because it was late"


def reader(program, here, words):
    """A function that gives what a program of the tools hears in sentences, one document per sentence, as rows of numbers."""
    if shutil.which("cc") is None:
        pytest.skip("no C compiler")
    subprocess.run(["cc", "-O2", "-o", here / program, REPO / f"tools/{program}.c"], check=True)
    (here / "words.tsv").write_text(words, encoding="utf-8")

    def hear(*sentences):
        text = "".join(json.dumps({"text": s + AFTER}) + "\n" for s in sentences)
        out = subprocess.run([here / program, here / "words.tsv"], input=text, capture_output=True, text=True, check=True).stdout
        return [tuple(map(int, line.split())) for line in out.splitlines()]

    return hear


@pytest.fixture(scope="module")
def heard(tmp_path_factory):
    """What served as what in sentences."""
    names = {w: n for n, w in THINGS.items()} | {p: n for n, w in THINGS.items() for p in count_served.plurals(w)}
    hear = reader("served", tmp_path_factory.mktemp("served"), "".join(f"{n}\t{w}\n" for w, n in names.items()))
    return lambda *sentences: [(way, THINGS[x], THINGS[y]) for way, x, y in hear(*sentences)]


@pytest.fixture(scope="module")
def compared(tmp_path_factory):
    """What is said to be as something as what in sentences, and in how many of them."""
    words = dict(enumerate(("slow", "white", "long", "far", "good", "well", "snail", "snow", "river", "war", "book", "bear", "polar bear"), 1))
    forms = "".join(f"Q\t{n}\t{w}\n" if n <= 6 else "".join(f"T\t{n}\t{form}\n" for form in (w, *count_served.plurals(w))) for n, w in words.items())
    hear = reader("similes", tmp_path_factory.mktemp("similes"), forms)
    return lambda *sentences: {(words[quality], words[thing]): n for quality, thing, n in hear(*sentences)}


@pytest.fixture(scope="module")
def likened(tmp_path_factory):
    """What is likened to what in sentences, and which way of saying it that is."""
    words = dict(enumerate(("moon", "coin", "hair", "curtain", "eye", "star", "car", "tank", "child", "voice", "cake", "door", "cat", "steam engine", "engine"), 1))
    forms = [(kind, n, form) for n, w in words.items() for kind, form in (("N", w), *(("M", p) for p in count_served.plurals(w)), *(("T", f) for f in (w, *count_served.plurals(w))))]
    forms = [f for f in forms if f[0] == "T" or " " not in f[2]] + [("N", 16, "drive"), ("M", 16, "drives"), ("V", 16, "drives")]
    hear = reader("likened", tmp_path_factory.mktemp("likened"), "".join(f"{kind}\t{n}\t{form}\n" for kind, n, form in forms))
    return lambda *sentences: {(way, words.get(noun, "drive"), words[thing]): n for way, noun, thing, n in hear(*sentences)}


@pytest.mark.parametrize("sentence, way, thing, use", [
    ("You can use an old tire as a planter", 1, "tire", "planter"),
    ("A brick can also be used as a doorstop", 2, "brick", "doorstop"),
    ("She turned two pallets into a rustic coffee table", 3, "pallet", "coffee table"),
    ("The brick doubles as a doorstop", 4, "brick", "doorstop"),
    ("He made a coffee table out of an old pallet", 5, "pallet", "coffee table"),
    ("I used a scarf instead of a belt", 6, "scarf", "belt"),
    ("He swung the scarf like a belt", 7, "scarf", "belt"),
    ("Use old bricks as doorstops", 1, "brick", "doorstop"),
    ("Pallets are often used as tables", 2, "pallet", "table"),
    ("She made a vase from an empty jar", 5, "jar", "vase"),
    ("He used bricks instead of doorstops", 6, "brick", "doorstop"),
])
def test_the_reader_hears_every_way_to_say_what_served_as_what(heard, sentence, way, thing, use):
    assert heard(sentence) == [(way, thing, use)]


def test_the_reader_does_not_hear_what_is_not_said(heard):
    assert heard("Use the brick, as a doorstop is missing", "The tire turned planter", "As a planter he was a tire", "We use bricks", "A jar makes a lovely vase",
                 "We use bricks as well", "The scarf looks like a belt") == []


def test_a_pair_counts_once_in_a_document(heard):
    twice = "Use a brick as a doorstop. We always use a brick as a doorstop"
    assert heard(twice) == [(1, "brick", "doorstop")]
    assert heard(twice, twice) == [(1, "brick", "doorstop")] * 2


def test_a_name_is_heard_when_it_is_written_as_two_words():
    """But not when one half only joins, and not where the two words are a name of their own."""
    names = ("doorstop", "teapot", "overcoat", "tea", "pot", "door", "stop", "coat", "over", "teacup", "cup", "tea cup")
    memory = SimpleNamespace(ids={w: n for n, w in enumerate(names)}, texts=dict(enumerate(names)))
    known = {w: memory.ids[w] for w in ("doorstop", "teapot", "overcoat", "teacup", "tea cup")}
    got = count_served.halves(memory, known)
    assert {form: names[n] for form, n in got.items()} == {"door stop": "doorstop", "door stops": "doorstop", "tea pot": "teapot", "tea pots": "teapot", "tea cups": "teacup"}


@pytest.mark.parametrize("sentence, quality, thing", [
    ("The old train is as slow as a snail", "slow", "snail"),
    ("Those people are as slow as snails", "slow", "snail"),
    ("Her hair was as white as the snow", "white", "snow"),
    ("It moved slow like a snail", "slow", "snail"),
    ("The coat was as white as a big polar bear", "white", "polar bear"),
    ("The queue was as long as a river", "long", "river"),
])
def test_the_reader_hears_what_is_as_something_as_what(compared, sentence, quality, thing):
    assert compared(sentence) == {(quality, thing): 1}


def test_what_only_joins_compares_nothing(compared):
    assert compared(
        "He stayed as long as the war lasted", "She went as far as the river", "They read it as well as the book", "It is as good as the book was",
        "The answer came as slow. As a snail he went", "It is as slow as mine", "White snow fell like a snail",
    ) == {}


def test_a_comparison_counts_once_in_a_document(compared):
    twice = "The train is as slow as a snail. My bus is as slow as snails"
    assert compared(twice) == {("slow", "snail"): 1}
    assert compared(twice, twice, "It is as slow as the river") == {("slow", "snail"): 2, ("slow", "river"): 1}


@pytest.mark.parametrize("sentence, way, noun, thing", [
    ("That night the moon looked like a coin", 1, "moon", "coin"),
    ("The moon is round like a coin", 1, "moon", "coin"),
    ("Her hair fell softly like a curtain", 1, "hair", "curtain"),
    ("His eyes were like stars", 1, "eye", "star"),
    ("The old car drives like a tank", 1, "car", "tank"),
    ("The car sounded like an old steam engine", 1, "car", "steam engine"),
    ("We saw a coin-like moon", 2, "moon", "coin"),
    ("She has a child-like voice", 2, "voice", "child"),
])
def test_the_reader_hears_what_is_likened_to_what(likened, sentence, way, noun, thing):
    assert likened(sentence) == {(way, noun, thing): 1}


def test_who_likes_what_and_what_goes_somewhere_like_something_is_no_likeness(likened):
    assert likened(
        "The children like cake", "Does the child like cake", "I would like a cake", "She went through the door like a cat", "The moon rose. Like a coin it shone",
        "The moon looks like it is a coin", "It is like a coin",
    ) == {}


def test_a_likeness_counts_once_in_a_document(likened):
    twice = "The moon looked like a coin. The moon is like coins"
    assert likened(twice) == {(1, "moon", "coin"): 1}
    assert likened(twice, "The moon is like a cake", twice) == {(1, "moon", "coin"): 2, (1, "moon", "cake"): 1}


def test_what_is_likened_is_looked_for_by_its_nouns(memory_file, tmp_path):
    """The verb "house" makes "houses" what something does, too."""
    with zipfile.ZipFile(tmp_path / "wordnet.zip", "w") as z:
        z.writestr("wordnet/index.verb", "  1 a notice\nhouse v 1 0 1 0 00000001  \n")
    m = Memory(memory_file)
    m.noun[m.find("swiss")] = 0.1
    lines = [line.split("\t") for line in count_likened.nouns(m, tmp_path / "wordnet.zip").splitlines()]
    of = lambda kind: {form: m.texts[int(n)] for k, n, form in lines if k == kind}
    assert of("N")["cake"] == "cake" and "swiss" not in of("N") and of("M")["houses"] == "house" and of("M")["cakes"] == "cake"
    assert of("V") == {"houses": "house"}


def test_what_is_compared_too_seldom_or_never_said_does_not_get_into_the_table(likeness_file):
    m = Memory(likeness_file)
    counts = {("slow", "snail"): 7, ("slow", "tram"): 9, ("slow", "devil"): 1, ("slow", "granny"): 50, ("hard", "stone"): 2, ("slow", "slow"): 9}
    notice, *lines = count_similes.table({(m.find(q), m.find(t)): n for (q, t), n in counts.items()}, m, least=2).splitlines()
    assert notice.startswith("# ") and lines == ["hard\tstone 2", "slow\ttram 9, snail 7"]


def table(path):
    """A table of the repository: its notice, and per line the name with the numbers."""
    notice, *lines = path.read_text(encoding="utf-8").splitlines()
    return notice, {name: {word: int(n) for word, _, n in (pair.rpartition(" ") for pair in rest.split(", "))} for name, rest in (line.split("\t") for line in lines)}


@pytest.mark.parametrize("tool, least, word, thing, often", [(count_similes, 2, "slow", "snail", 100), (count_similes, 2, "white", "snow", 1000), (count_likened, 3, "skin", "silk", 100)])
def test_the_comparisons_in_the_repository_follow_the_rules_of_the_tool(tool, least, word, thing, often):
    notice, found = table(tool.TABLE)
    assert "ODC Attribution License" in notice and found[word][thing] > often
    assert min(n for things in found.values() for n in things.values()) >= least
    assert not GRAMMAR & found.keys() and not (UNSAID | liken.UNFIT | GRAMMAR) & {thing for things in found.values() for thing in things}


@pytest.mark.parametrize("path, says", [(build_creative.RATED, "the object would do as the thing"), (build_creative.RATED_LIKES, "it makes sense to liken the one to the other")])
def test_what_the_judges_learn_from_says_whose_marks_they_are(path, says):
    notice, *lines = path.read_text(encoding="utf-8").splitlines()
    assert "blind raters" in notice and says in notice
    rows = {question: [idea.rpartition(" ") for idea in ideas.split(", ")] for question, ideas in (line.split("\t") for line in lines)}
    marks = [[float(x) for x in both.split("/")] for ideas in rows.values() for _, _, both in ideas]
    assert len(rows) > 100 and all(0 <= share <= 1 and all(1 <= original <= 5 for original in rest) for share, *rest in marks)
    assert any(rest for _, *rest in marks) == ("how original" in notice) == (path == build_creative.RATED)
    assert all(len({thing for thing, _, _ in ideas}) == len(ideas) for ideas in rows.values())  # every idea once
    kept = creative_answers.KEPT if path == build_creative.RATED else creative_answers.KEPT_QUALITIES
    assert not kept & {question.split()[0] for question in rows}  # they check the judge, so it does not learn from them


def test_the_smaller_raters_were_asked_about_other_objects_than_the_larger_ones():
    notice, *lines = build_creative.RATED_MORE.read_text(encoding="utf-8").split("\n", 2)
    marks = dict(line.split("\t") for line in lines[-1].splitlines())
    before = {line.partition("\t")[0] for line in build_creative.RATED.read_text(encoding="utf-8").splitlines()}
    assert "Gemma 4 E4B" in notice and "Ministral 3 8B" in notice and lines[0].startswith("#")
    assert len(marks) > 400 and not marks.keys() & (before | creative_answers.KEPT)
    assert all(0 <= float(idea.rpartition(" ")[2]) <= 1 for ideas in marks.values() for idea in ideas.split(", "))


@pytest.fixture
def nouns(monkeypatch):
    """A few nouns in the place of WordNet, which the repository does not hold."""
    known = "band brick coffee table devil dog door doorstop flour goose hat head hold house mine pallet rubber band sack snail stone table tire wall word"
    entries = {*known.split(), "coffee table", "rubber band"}
    monkeypatch.setattr(creative_answers, "lexicon", lambda: ({(n, "1"): 9 for n in entries}, {"geese": "goose"}))


def test_what_people_turn_things_into_follows_the_rules_of_the_tool():
    notice, found = table(count_turned.TABLE)
    assert "ATOMIC 2020" in notice and "CC-BY" in notice and found["tire"]["swing"] >= 1
    assert not UNSAID & (found.keys() | {use for uses in found.values() for use in uses}) and not any(thing in uses for thing, uses in found.items())


@pytest.mark.parametrize("phrase, use", [
    ("use as a doorstop", "doorstop"), ("wear it like a hat", "hat"), ("turn into a makeshift hat", "hat"), ("cut up and sew into some hats", "hat"),
    ("make a birdhouse", None), ("make a hat with", "hat"), ("wear on head", None), ("hold the door", None), ("use as unknown", None),
])
def test_a_phrase_tells_what_people_turn_the_thing_into(nouns, phrase, use):
    assert count_turned.becomes(phrase, {"doorstop", "hat", "head", "door"}) == use


def test_people_are_asked_about_a_thing_by_more_than_its_name(nouns):
    asked = lambda name: count_turned.asked(name, {"tire", "coffee table", "table", "doorstop"}, {"rubber band", "tires"})
    assert [asked(x) for x in ("tire", "old tires", "PersonX's coffee table", "door stop", "very old and quite rusty tire", "idea", "strong rubber bands", "band")] == [
        "tire", "tire", "coffee table", "doorstop", None, None, "rubber band", None]


def test_what_conceptnet_says_word_for_word_is_left_out(nouns, memory_file):
    m = Memory(memory_file)  # where ConceptNet says that a brick is used to "build a wall"
    rows = [("old bricks", ["use as a doorstop", "as a doorstop", "As a doorstop.", "build a wall", "turn into a hat", "as a brick"]), ("wall", ["build a wall", "make a hat"])]
    assert count_turned.count(rows, m) == {"brick": {"doorstop": 2, "hat": 1}, "wall": {"hat": 1}}


def test_what_people_liken_anything_to_follows_the_rules_of_the_tool():
    notice, *lines = count_popular.TABLE.read_text(encoding="utf-8").splitlines()
    found = {thing: int(n) for thing, n in (line.split("\t") for line in lines)}
    assert "SCOPE" in notice and "CC BY 2.0" in notice and found["dog"] > 500 and len(found) == len(lines)
    assert list(found.values()) == sorted(found.values(), reverse=True) and min(found.values()) >= 1
    assert not (GRAMMAR | UNSAID | liken.UNFIT | count_similes.NO_THINGS) & found.keys()


@pytest.mark.parametrize("sentence, thing", [
    ("He eats like a dog.", "dog"), ("She sings like a dog, and he moves like an old goose!", "goose"), ("They ran like a dog with a hat", "dog"),
    ("It hit me like a sack of flour", None), ("I would like a word", None), ("Dogs like hats", None), ("He is like that", None),
])
def test_a_sentence_tells_what_something_is_likened_to(nouns, sentence, thing):
    assert count_popular.vehicle(sentence, {"dog", "goose", "hat", "sack", "flour"}) == thing


def test_every_sentence_that_likens_something_to_a_thing_counts(nouns, likeness_file):
    said = ["It hit him like a stone", "she froze like a stone", "slow like a snail", "he drinks like a devil", "it works like a mine"]
    assert count_popular.count(said, Memory(likeness_file)) == {"stone": 2, "snail": 1, "devil": 1}


@pytest.fixture
def draft(tmp_path):
    m = build_creative.Draft(tmp_path / "memory.sqlite")
    # meaning as (heavy, hollow, soft)
    for word, v in {"brick": (9, 0, 0), "stone": (8, 1, 0), "book": (6, 0, 1), "jar": (1, 9, 0), "cup": (0, 9, 1), "scarf": (0, 0, 9), "iron": (9, 1, 1), "doorstop": (5, 0, 1), "vase": (1, 7, 0)}.items():
        m.word(word, vec=blob(unit(list(map(float, v)))), conc=5.0, noun=1.0)
        m.db.execute("insert into thing values (?, 1, 0, 0, 0)", (m.ids[word],))
    return m


@pytest.fixture
def tables(tmp_path, monkeypatch):
    """The tables of the repository, with these lines."""

    def write(**lines):
        for name in ("SERVED", "TURNED", "SIMILES", "LIKENED", "POPULAR", "LOOKS"):
            path = tmp_path / f"{name}.tsv"
            path.write_text("# where it comes from\n" + lines.get(name.lower(), ""), encoding="utf-8")
            monkeypatch.setattr(build_creative, name, path)

    return write


def test_the_tables_of_the_repository_are_read_without_their_notice(draft, tmp_path, tables):
    texts = {"brick": "doorstop 4, vase 1, unknown 3", "jar": "vase 6", "cup": "vase 2", "book": "doorstop 5", "stone": "doorstop 1", "scarf": "cup 1", "nobody": "vase 2"}
    tables(served="".join(f"{thing}\t{uses}\n" for thing, uses in texts.items()), turned="brick\tvase 3\nunknown\tvase 9\n")
    build_creative.served(draft, tmp_path)
    ids = draft.ids
    assert set(draft.db.execute("select thing, use, n from served where source = 'text' and thing in (?, ?)", (ids["brick"], ids["jar"]))) == {
        (ids["brick"], ids["doorstop"], 4), (ids["brick"], ids["vase"], 1), (ids["jar"], ids["vase"], 6)}
    assert draft.db.execute("select * from served where source = 'people'").fetchall() == [("people", ids["brick"], ids["vase"], 3)]
    rare = [draft.db.execute("select rare from thing where word = ?", (ids[w],)).fetchone()[0] for w in ("cup", "vase", "scarf", "iron")]
    assert rare == pytest.approx((math.log(6 / 2), math.log(6 / 4), 0, 0))  # six things served as something, one as a cup and three as a vase
    length = dict(draft.db.execute("select text, length from job join word on word.id = job.word"))
    assert length.keys() == {"brick", "jar", "cup", "book", "stone", "scarf"}
    assert (length["cup"], length["scarf"]) == pytest.approx((math.log(3) * math.log(6 / 4), math.log(2) * math.log(6 / 2)))


def test_other_names_one_can_ask_about_are_heard_but_a_thing_keeps_every_way_to_write_it(draft):
    here = dict(vec=blob([1.0, 0.0, 0.0]))
    for word, known in {"bubble wrap": dict(conc=5.0), "teapot": dict(conc=5.0, noun=1.0), "tea pot": dict(conc=5.0), "tea": {}, "pot": {}, "shade": dict(conc=4.0, noun=1.0),
                        "shades": dict(cat=6), "mend": dict(conc=4.0), "good idea": dict(conc=2.0)}.items():
        draft.word(word, **here | known)
    draft.db.commit()
    memory = Memory(draft.path)
    heard = {form: memory.texts[i] for form, i in count_served.forms(memory).items()}
    want = {"bubble wrap": "bubble wrap", "bubble wraps": "bubble wrap", "teapot": "teapot", "tea pot": "teapot", "tea pots": "teapot", "shades": "shade", "bricks": "brick"}
    assert heard | want == heard and not {"mend", "good idea", "tea", "pot"} & heard.keys()


def test_what_is_no_thing_can_serve_as_one(draft, tmp_path, tables):
    """One can ask about a rubber band, but nothing is turned into one."""
    draft.word("rubber band", conc=0.0)
    tables(served="rubber band\tscarf 3\nbrick\trubber band 9, vase 2\n", turned="rubber band\tscarf 1\n")
    build_creative.served(draft, tmp_path)
    ids = draft.ids
    assert set(draft.db.execute("select * from served")) == {
        ("people", ids["rubber band"], ids["scarf"], 1), ("text", ids["rubber band"], ids["scarf"], 3), ("text", ids["brick"], ids["vase"], 2)}
    assert {i for i, in draft.db.execute("select word from job")} == {ids["rubber band"], ids["brick"]}


def test_what_texts_compare_and_liken_is_read_for_the_words_the_memory_knows(draft, tmp_path, tables):
    tables(similes="stone\tbrick 3, unknown 8, jar 2\nunknown\tbrick 7\n", likened="brick\tstone 5, unknown 4\n")
    build_creative.similes(draft, tmp_path)
    assert draft.edges == {("as", draft.ids["stone"], draft.ids["brick"]): 3, ("as", draft.ids["stone"], draft.ids["jar"]): 2, ("sim", draft.ids["brick"], draft.ids["stone"]): 5}


def test_how_popular_a_likeness_is_is_read_for_the_words_the_memory_knows(draft, tmp_path, tables):
    tables(popular="stone\t30\nunknown\t9\njar\t2\n")
    build_creative.popular(draft, tmp_path)
    assert dict(draft.db.execute("select text, popular from thing join word on word.id = thing.word where popular > 0")) == {"stone": 30, "jar": 2}


def test_what_things_look_like_is_read_for_the_words_the_memory_knows(draft, tmp_path, tables):
    sides = lambda *numbers: base64.b64encode(array.array("b", numbers).tobytes()).decode()
    tables(looks=f"jar\t{sides(-127, 0)}\nunknown\t{sides(127, 1)}\nvase\t{sides(-30, 40)}\n")
    build_creative.looks(draft, tmp_path)
    draft.db.commit()
    assert {text: numbers(v) for text, v in draft.db.execute("select text, look.vec from look join word on word.id = look.word")} == {
        "jar": pytest.approx([-1, 0]), "vase": pytest.approx([-0.6, 0.8])}


def test_how_things_look_is_told_in_fewer_numbers():
    np, embed_looks = pytest.importorskip("numpy"), importlib.import_module("embed_looks")
    here = np.random.default_rng(1)
    names = embed_looks.unit(here.normal(size=(40, 3)) @ here.normal(size=(3, 12)) + 5.0)  # they differ in three directions and share a fourth
    shared = embed_looks.unit(names - names.mean(0))
    told = embed_looks.shorter(names, 4)
    assert told.dtype == np.int8 and told.shape == (40, 4) and (np.abs(told).max(1) == 127).all()
    assert embed_looks.unit(told.astype(float)) @ embed_looks.unit(told.astype(float)).T == pytest.approx(shared @ shared.T, abs=0.02)


def test_a_sentence_is_read_the_same_whatever_is_read_with_it():
    np, embed_looks = pytest.importorskip("numpy"), importlib.import_module("embed_looks")
    here, wide = np.random.default_rng(1), 24
    some = lambda *shape: here.normal(size=shape).astype(np.float32) / 5
    t = {"text_model.embeddings.token_embedding.weight": some(30, wide), "text_model.embeddings.position_embedding.weight": some(9, wide), "text_projection.weight": some(5, wide)}
    layers = [f"text_model.encoder.layers.{k}." for k in range(embed_looks.LAYERS)]
    sizes = {"layer_norm1": (wide,), "layer_norm2": (wide,), "mlp.fc1": (2 * wide, wide), "mlp.fc2": (wide, 2 * wide)} | {f"self_attn.{w}_proj": (wide, wide) for w in ("q", "k", "v", "out")}
    for name, shape in {"text_model.final_layer_norm": (wide,)}.items() | {(at + part, shape) for at in layers for part, shape in sizes.items()}:
        t |= {name + ".weight": some(*shape), name + ".bias": some(shape[0])}
    short, long = [1, 7, 3, 2], [1, 9, 9, 4, 8, 5, 2]
    assert embed_looks.read(t, [short, long]) == pytest.approx(np.concatenate([embed_looks.read(t, [short]), embed_looks.read(t, [long])]), abs=1e-5)
    assert np.abs(embed_looks.read(t, [short]) - embed_looks.read(t, [[1, 3, 7, 2]])).max() > 1e-3  # the order counts
    assert embed_looks.bump(np.array([-2.0, 0.0, 0.5])) == pytest.approx([x * (1 + math.erf(x / math.sqrt(2))) / 2 for x in (-2.0, 0.0, 0.5)], abs=1e-6)


ADJECTIVES = """\
00000001 00 a 02 slow 0 dull(p) 0 003 ! 00000002 a 0101 & 00000003 a 0000 & 00000005 a 0000 | not moving quickly
00000002 00 a 01 fast 0 002 ! 00000001 a 0101 & 00000004 a 0000 | acting or moving quickly
00000003 00 s 01 sluggish 0 001 & 00000001 a 0000 | with little movement
00000004 00 s 01 swift 0 001 & 00000002 a 0000 | moving very fast
00000005 00 s 02 poky 0 slow 1 001 & 00000001 a 0000 | wasting time
00000006 00 a 01 wooden 0 000 | made of wood
"""


@pytest.fixture
def wordnet(tmp_path):
    """A small WordNet of nouns read into a draft with these words. A noun is given by its field, its names, its kind and what it means."""
    harm = {"91": (6, "explosive_device", "", "bursts"), "92": (6, "explosive", "", "blows up"), "93": (6, "instrument_of_execution", "", "kills")}

    def read(nouns, *words):
        nouns = harm | nouns
        data = [f"{i} {field:02} n {len(names.split()):02x} {' '.join(n + ' 0' for n in names.split())} "
                + (f"001 @ {kind} n 0000" if kind else "000") + f" | {gloss}" for i, (field, names, kind, gloss) in nouns.items()]
        lemmas = {}
        for i, (_, names, _, _) in nouns.items():
            for n in names.lower().split():
                lemmas.setdefault(n, []).append(i)
        with zipfile.ZipFile(tmp_path / "wordnet.zip", "w") as z:
            z.writestr("wordnet/data.adj", ADJECTIVES)
            z.writestr("wordnet/data.noun", "\n".join(data) + "\n")
            z.writestr("wordnet/index.noun", "".join(f"{n} n {len(ids)} 0 {len(ids)} 0 {' '.join(ids)}  \n" for n, ids in lemmas.items()))
            z.writestr("wordnet/index.sense", "".join(f"{n}%1:06:00:: {i} 1 1\n" for n, ids in lemmas.items() for i in ids))
        m = build_creative.Draft(tmp_path / "wordnet.sqlite")
        for word in words:
            m.word(word)
        build_creative.wordnet(m, tmp_path)
        return m

    return read


def test_a_quality_without_an_opposite_has_that_of_the_word_it_is_a_kind_of(wordnet):
    m = wordnet({}, "slow", "dull", "fast", "sluggish", "swift", "wooden")
    text = {i: w for w, i in m.ids.items()}
    assert {(text[a], text[b]) for kind, a, b in m.edges if kind == "anti"} == {("slow", "fast"), ("dull", "fast"), ("fast", "slow"), ("sluggish", "fast"), ("swift", "slow")}


def test_what_kills_or_blows_up_and_kinds_of_person_are_no_things_to_make(wordnet):
    m = wordnet({
        "04": (6, "bomb", "91", "a device"), "05": (6, "car_bomb", "04", "a bomb in a car"), "06": (4, "mine", "", "a hole in the ground"),
        "07": (6, "mine land_mine", "91", "a device in the ground"), "08": (18, "teacher", "", "who teaches"), "09": (6, "cup", "", "for drinking"),
        "10": (18, "cook", "", "who cooks"), "11": (13, "cook", "", "as if it were food"),
    }, "bomb", "car bomb", "land mine", "mine", "teacher", "cook", "cup", "noose")
    assert m.never == {m.ids[w] for w in ("bomb", "car bomb", "land mine", "teacher", "noose")}  # a mine is a hole first


def test_a_word_is_what_it_means_first_without_a_capital(wordnet):
    m = wordnet({"01": (18, "Crane Stephen_Crane", "", "a writer"), "02": (6, "crane", "", "it lifts"), "03": (5, "crane", "", "a bird"), "04": (18, "Bach", "", "a composer")}, "crane", "bach")
    assert dict(m.db.execute("select text, cat from word")) == {"crane": 6, "bach": 18}


def test_a_word_is_of_the_sort_that_it_is_nearest_to_in_meaning(wordnet):
    thing, food, person = (6, "", "a thing"), (13, "", "one eats it"), (18, "", "somebody")
    of = lambda name, sort: (sort[0], name, sort[1], sort[2])
    m = wordnet({
        "01": of("oven", thing), "02": of("kettle", thing), "03": of("lamp", thing), "04": of("bread", food), "05": of("cheese", food), "06": of("soup", food), "07": of("baker", person), "08": of("waiter", person),
        "09": of("toaster", person), "10": of("toaster", thing), "11": of("cake", thing), "12": of("cake", food), "13": of("salmon", food), "14": of("salmon", (5, "", "it swims")), "15": of("trouser", thing), "16": of("guess", person),
    }, "oven", "kettle", "lamp", "bread", "cheese", "soup", "baker", "waiter", "toaster", "cake", "salmon", "trouser", "trousers", "guess")
    meaning = {(1, 0, 0): "oven kettle lamp toaster trouser", (0, 1, 0): "bread cheese soup cake salmon", (0, 0, 1): "baker waiter"}
    m.db.executemany("update word set vec = ? where text = ?", ((build_creative.blob(build_creative.unit([*map(float, v), 0.1 * k])), w) for v, words in meaning.items() for k, w in enumerate(words.split())))
    build_creative.sorts(m, None)
    got = {text: (noun, cat) for text, noun, cat in m.db.execute("select text, noun, cat from word")}
    assert got["toaster"][1] == 6 and got["cake"][1] == 13  # the dictionary has who proposes a toast first, and a cake of soap
    assert got["salmon"][1] == 5 and got["trousers"] == (1, 6) and got["guess"][1] == 18  # which it has no meaning for


def test_nothing_stands_in_for_what_is_no_thing_to_make(draft, tmp_path, tables):
    ids = draft.ids
    draft.never.add(ids["cup"])  # as if a cup were a kind of person
    tables(served="brick\tcup 4, vase 2\ncup\tvase 5\n", turned="brick\tcup 1, vase 1\ncup\tvase 1\n")
    build_creative.served(draft, tmp_path)
    assert set(draft.db.execute("select * from served")) == {("people", ids["brick"], ids["vase"], 1), ("text", ids["brick"], ids["vase"], 2)}
    assert draft.db.execute("select count(*) from thing where word = ?", (ids["cup"],)).fetchone() == (0,)


def test_what_people_find_original_is_learned_from_their_marks_and_those_of_raters(memory_file, tmp_path, monkeypatch):
    """People here find an answer the better the farther it is from the object and the more it says, whatever the object. Raters say
    the same of things and marvel at every animal."""
    m = Memory(memory_file)
    monkeypatch.setattr(build_creative, "RATED", tmp_path / "rated.tsv")
    build_creative.RATED.write_text("# marks\n", encoding="utf-8")
    things = ("doorstop", "paperweight", "hat", "cap", "wall", "house", "hammer", "cake", "dog", "bread", "anvil", "shelf", "rack", "block")
    told = [(o, answer, mark) for o in ("brick", "stone", "bread", "hammer") for t in things if t != o
            for answer, mark in ((f"a {t}", 3 - m.near(m.ids[o], m.ids[t])), (f"a very big old funny {t}", 3.5 - m.near(m.ids[o], m.ids[t])))]
    monkeypatch.setattr(build_creative, "ratings", lambda unseen=False: [] if unseen else told)
    monkeypatch.setattr(creative_answers, "lexicon", lambda: ({(t, "1"): 9 for t in (*things, "stone", "hammer")}, {}))
    learned = build_creative.original(m)
    assert learned["signs"]["near"] < 0 < learned["signs"]["much"]
    say = lambda o, idea: judge.scored(learned, *judge.signs(m, m.ids[o], idea))
    assert say("stone", "cake") > say("stone", "wall") and say("stone", "a very big old funny cake") > say("stone", "a cake")
    marks = [say(o, answer) for o, answer, _ in told]
    assert abs(math.fsum(marks) / len(marks)) < 0.2  # an average answer stands at nought
    without = build_creative.original(m, left="bread")  # to try it on an object it never saw
    assert without != learned and without["signs"]["near"] < 0
    build_creative.RATED.write_text("# marks\nhat\t" + ", ".join(f"{t} 1/{3 + 2 * m.vector(m.ids[t])[4]:.3g}" for t in things if t != "hat") + "\n", encoding="utf-8")
    both = build_creative.original(m)
    assert both["meaning"][4] > learned["meaning"][4] + 0.1 and both["signs"]["near"] < 0
    assert build_creative.original(m, left="hat") == learned  # nobody else was asked about a hat


def test_the_odds_are_learned_from_how_often_something_came_true():
    rows = [[1.0, float(a), float(b)] for a in range(-3, 4) for b in range(-3, 4)]  # with a sign more that is always 1
    true = lambda r, second=-0.7: 1 / (1 + math.exp(-(0.5 + 1.2 * r[1] + second * r[2])))

    def weights(freely, rows, shares, counted=None):
        common = [[freely * math.sumprod(r, s) for s in rows] for r in rows]
        counts = ridge.odds(lambda v: [math.sumprod(row, v) for row in common], [row[i] for i, row in enumerate(common)], shares, counted)
        return [freely * math.sumprod(counts, column) for column in zip(*rows)]

    assert weights(1e4, rows, [true(r) for r in rows]) == pytest.approx([0.5, 1.2, -0.7], abs=1e-3)
    _, first, second = weights(0.05, rows, [true(r) for r in rows])
    assert 0 < first < 1.2 and -0.7 < second < 0
    both, says = [*rows, *rows], [*(true(r) for r in rows), *(true(r, 0.7) for r in rows)]  # some say the one, some the other
    even, less = (weights(1e4, both, says, [1.0] * len(rows) + [w] * len(rows)) for w in (1.0, 0.1))
    assert even[2] == pytest.approx(0, abs=1e-3) and less[2] < -0.4


def test_what_works_and_what_makes_sense_is_learned_from_marks_with_what_goes_together(likeness_file):
    """Raters here say yes when an object is to be the kind of thing it is, and to animals, whatever the quality."""
    m = Memory(likeness_file)
    things = [m.find(w) for w in ("doorstop", "paperweight", "hat", "cap", "wall", "house", "hammer", "cake", "bread", "anvil", "shelf", "rack", "block", "snail", "tram")]
    marks = {(m.find(o), t, o): max(0.0, m.near(m.find(o), t)) ** 2 for o in ("brick", "cake", "cap", "hammer") for t in things if t != m.find(o)}
    m.about["works"] = works = build_creative.yes(m, [marks], "works")
    assert works["signs"].keys() == uses.clues(m, things[0], things[1]).keys() and [len(side) for side in works["pairs"]] == [5] * 5
    judge.mark.cache_clear()
    say = lambda o, t: uses.odds(m, m.find(o), m.find(t))
    assert say("brick", "wall") > say("brick", "bread") and say("cake", "bread") > say("cake", "wall") and say("stone", "wall") > say("stone", "bread")
    assert statistics.fmean((soft(uses.odds(m, o, t)) - share) ** 2 for (o, t, _), share in marks.items()) < 0.01
    m.about["sense"] = sense = build_creative.yes(m, [{(m.find(q), t, q): m.vector(t)[4] ** 2 for q in ("slow", "hard", "hardened") for t in things}], "sense")
    assert sense["signs"].keys() == liken.clues(m, m.find("slow"), things[0]).keys()
    judge.mark.cache_clear()
    assert all(liken.works(m, m.find(q), m.find("tram")) > liken.works(m, m.find(q), m.find("cake")) for q in ("slow", "hard"))


def test_further_raters_teach_what_goes_together_and_not_how_often_it_works(likeness_file):
    """The two raters say yes to half of all, whatever it is. Those asked about other objects say no to nearly all but buildings."""
    m = Memory(likeness_file)
    things = [m.find(w) for w in ("doorstop", "paperweight", "wall", "house", "cake", "bread", "shelf", "rack", "block", "snail", "tram")]
    first = {(m.find(o), t, o): 0.5 for o in ("brick", "cake") for t in things if t != m.find(o)}
    further = {(m.find(o), t, o): 0.4 if m.vector(t)[0] > 0.7 else 0.02 for o in ("hammer", "mason", "anvil", "house") for t in things if t != m.find(o)}
    say = lambda o, t: uses.odds(m, m.find(o), m.find(t))
    of_buildings = {}
    for name, marks in {"alone": [first], "both": [first, further]}.items():
        m.about["works"] = build_creative.yes(m, marks, "works")
        judge.mark.cache_clear()
        assert statistics.fmean(uses.odds(m, o, t) for o, t, _ in first) == pytest.approx(0, abs=0.1)
        of_buildings[name] = say("stone", "wall") - say("stone", "bread")
    assert of_buildings["alone"] == pytest.approx(0, abs=0.1) and of_buildings["both"] > 0.5


@pytest.mark.parametrize("table", ["Shared", "Quick"])
def test_what_marks_have_in_common_is_gone_through_without_a_table_of_every_two(table):
    """Two objects, five things, two kinds of raters, and sides that lie in different parts."""
    if table == "Quick":
        pytest.importorskip("numpy")
    rng = random.Random(3)
    asked, things, kinds = (1, 1, 1, 2, 2), (3, 4, 5, 3, 5), (0, 1, 0, 1, 1)
    sides = {i: [rng.gauss(0, 1) for _ in range(7)] for i in range(1, 6)}
    rows = [[rng.gauss(0, 1) for _ in range(2)] for _ in asked]
    every = lambda a, b: math.sumprod(sides[asked[a]], sides[asked[b]]) * math.sumprod(sides[things[a]], sides[things[b]])
    whole = [[build_creative.ANY * (kinds[a] == kinds[b]) + math.sumprod(rows[a], rows[b]) + build_creative.FREELY**2 * every(a, b) for b in range(5)] for a in range(5)]
    counts, here = [0.5, -1.0, 2.0, 0.0, 1.5], SimpleNamespace(map=lambda f, *lists: map(f, *lists))
    shared = getattr(build_creative, table)(kinds, rows, asked, things, sides)
    build_creative.hold(shared)
    assert shared.own == pytest.approx([row[n] for n, row in enumerate(whole)])
    assert shared.times(here, counts) == pytest.approx([math.sumprod(row, counts) for row in whole])


def test_which_looks_go_together_is_learned_as_well(seen):
    """Raters here say yes when a thing is as round as the object or as edged, whatever they mean."""
    round, edged = [1.0, 0.0], [0.0, 1.0]
    look = {"brick": edged, "cake": round, "hat": round, "wall": edged, "hammer": edged, "bread": round, "cap": round, "house": edged, "anvil": edged, "dog": round}
    m = seen(**look)
    asked = ("brick", "cake", "hat", "wall")
    marks = {(m.find(o), m.find(t), o): float(look[o] == look[t]) for o in asked for t in look if t != o}
    m.about["works"] = works = build_creative.yes(m, [marks], "works")
    assert [len(side) for side in works["pairs"]] == [7] * 7 and works["signs"]["looks"] > 0
    judge.mark.cache_clear()
    say = lambda o, t: uses.odds(m, m.find(o), m.find(t))
    assert say("hammer", "house") > 0 > say("hammer", "dog") and say("bread", "dog") > 0 > say("bread", "house")  # nobody was asked about these two


def test_the_marks_are_read_for_the_words_the_memory_knows(likeness_file, tmp_path, monkeypatch):
    m = Memory(likeness_file)
    monkeypatch.setattr(build_creative, "RATED", tmp_path / "rated.tsv")
    monkeypatch.setattr(build_creative, "RATED_LIKES", tmp_path / "rated_likes.tsv")
    build_creative.RATED.write_text("# marks\nbrick\tdoorstop 1/3.5, unknown 1/2, wall 0.75\nunknown\twall 1/4\n", encoding="utf-8")
    build_creative.RATED_LIKES.write_text("# marks\nslow train\tsnail 1, tram 0.25\nslow\tsnail 0.5\nunknown train\tsnail 1\n", encoding="utf-8")
    find = m.find
    assert build_creative.rated(m, build_creative.RATED) == {(find("brick"), find("doorstop"), "brick"): 1, (find("brick"), find("wall"), "brick"): 0.75}
    assert build_creative.rated(m, build_creative.RATED, 1) == {(find("brick"), find("doorstop"), "brick"): 3.5}  # how original, where they were asked
    assert build_creative.rated(m, build_creative.RATED_LIKES) == {
        (find("slow"), find("snail"), "slow train"): 1, (find("slow"), find("tram"), "slow train"): 0.25, (find("slow"), find("snail"), "slow"): 0.5}


def test_how_easily_anything_does_as_a_thing_is_its_mean_over_the_objects_with_marks(likeness_file, monkeypatch):
    m, asked = Memory(likeness_file), ("brick", "stone")
    monkeypatch.setattr(build_creative, "stock", lambda memory: {})
    monkeypatch.setattr(build_creative, "rated", lambda memory, path: {(m.find(o), m.find(t), o): share for o in asked for t, share in (("wall", 1.0), ("cake", 0.0), ("hat", 0.5))})
    building = 2 / sum(m.vector(m.find(o))[0] for o in asked)  # so that on average it counts once
    likes = {"start": 0.0, "signs": dict.fromkeys(uses.clues(m, m.find("brick"), m.find("wall")), 0.0), "pairs": [[building, 0, 0, 0, 0]] + [[0.0] * 5] * 4}  # buildings do well as buildings
    monkeypatch.setattr(build_creative, "yes", lambda memory, marks, key: likes)
    db = sqlite3.connect(likeness_file)
    db.execute("delete from about where key in ('works', 'sense', 'easy')")
    db.commit()
    build_creative.usefulness(SimpleNamespace(path=likeness_file, db=db))
    db.commit()
    done = Memory(likeness_file)
    easy = done.easy
    mean = [m.vector(t)[0] for t in m.things]
    middle, wide = statistics.fmean(mean), statistics.pstdev(mean)
    assert all(easy[t] == pytest.approx((x - middle) / wide, abs=1e-3) for t, x in zip(m.things, mean)) and easy[m.find("wall")] > 1 > 0 > easy[m.find("cake")]
    assert done.about["easy"] == pytest.approx([middle, wide])  # so that one can tell the odds again


def agreed(marks):
    return list(map(build_creative.together(marks), marks))


def test_a_third_rater_counts_as_much_as_the_second():
    marks = [[1, 10, 6], [3, 30, 2], [2, 20, 4], [-1], [-5]]
    third = [6, 2, 4, 10, 18]  # of the last two it was not asked, and what it says falls by two for every one of the first
    scaled = lambda column: [(y - statistics.fmean(column)) / statistics.pstdev(column) for y in column]
    mean = [statistics.fmean(x) for x in zip(scaled([1, 3, 2, -1, -5]), scaled([10, 30, 20, -10, -50]), scaled(third))]
    assert agreed(marks) == pytest.approx([x / statistics.pstdev(mean) for x in mean])
    assert agreed([[1], [3], [2]]) == pytest.approx(scaled([1, 3, 2]))


def test_what_two_raters_say_is_put_together_each_on_a_scale_of_its_own():
    """The second says ten times as much as the first, and is only asked about what the first likes."""
    marks = [[1, 10], [3, 30], [2, 20], [-1], [-5]]
    got = agreed(marks)
    assert statistics.fmean(got) == pytest.approx(0) and statistics.pstdev(got) == pytest.approx(1)
    assert got == pytest.approx([k * m for m in (1, 3, 2, -1, -5) for k in [1 / statistics.pstdev((1, 3, 2, -1, -5))]])  # their mean is 0
    split = agreed([[1, 30], [3, 10], [2, 20], [-1], [-5]])
    assert split[0] == pytest.approx(split[1]) and split[3] != pytest.approx(got[3])
    assert build_creative.together(marks)([4, 40]) == pytest.approx(4 / statistics.pstdev((1, 3, 2, -1, -5)))  # the scale holds for marks of other things, too


@pytest.fixture
def same_judge(monkeypatch):
    """Whatever marks it is taught by, the judge stays what it is. Gives the marks it was last taught by."""
    marks = []
    monkeypatch.setattr(build_creative, "yes", lambda memory, theirs, key: marks.append(theirs) or memory.about[key])
    return marks


def test_what_is_known_by_heart_has_the_odds_of_a_guess_that_would_get_such_marks(memory_file, tmp_path, monkeypatch, same_judge):
    """Of what the judge was not taught the marks rise ten times as fast as its guesses. So ten more is one more in its odds, whoever gets it."""
    monkeypatch.setattr(build_creative, "TRIED", tmp_path / "tried.tsv")
    m = Memory(memory_file)
    first, second = sorted((m.find("brick"), m.find("stone")))
    odds = {(o, t): uses.guessed(m, o, m.find(t)) for o in (first, second) for t in ("house", "doorstop", "wall")}
    odds[second, "wall"] += 0.7
    rows = [m.texts[o] + "".join(f"\t{t}:{7 + 10 * x:.6f}" for (who, t), x in odds.items() if who == o) for o in (first, second)]
    build_creative.TRIED.write_text("# marks\nunknown\twall:1.0\n" + "\tnothing known:5.0\n".join(rows) + "\n", encoding="utf-8")
    build_creative.tried(SimpleNamespace(path=memory_file, db=sqlite3.connect(memory_file)), Memory(memory_file))
    m = Memory(memory_file)
    assert {(o, m.texts[t]): y for o in (first, second) for t, y in m.tried(o).items()} == pytest.approx(odds, abs=1e-3)
    assert all(uses.odds(m, o, m.find(t)) == pytest.approx(x, abs=1e-3) for (o, t), x in odds.items())
    theirs = [{o for o, *_ in marks} for marks in same_judge[-1]]
    assert theirs[2] == {second} and same_judge[-1][:2] == build_creative.teaching(m)["works"][:2]
    hat, cake = m.find("hat"), m.find("cake")
    assert uses.odds(m, first, hat) == uses.guessed(m, first, hat) and uses.odds(m, cake, hat) == uses.guessed(m, cake, hat)  # nobody was asked about that


def test_the_judge_is_taught_by_the_stock_too(memory_file, tmp_path, monkeypatch):
    monkeypatch.setattr(build_creative, "TRIED", tmp_path / "tried.tsv")
    build_creative.TRIED.write_text("brick\tdoorstop:4.0/1.0\twall:-2.0/-3.0\tnothing known:5.0\nstone\twall:1.0/-1.0\n", encoding="utf-8")
    m = Memory(memory_file)
    *_, last = build_creative.teaching(m)["works"]
    brick, stone, wall = (m.find(w) for w in ("brick", "stone", "wall"))
    assert set(last) == {(brick, m.find("doorstop"), "brick"), (brick, wall, "brick"), (stone, wall, "stone")}
    assert last[brick, m.find("doorstop"), "brick"] > 0.9 > 0.5 > last[stone, wall, "stone"] - 0.4 and last[brick, wall, "brick"] < 0.1 and build_creative.STOCK == 2


@pytest.mark.usefixtures("same_judge")
def test_what_is_known_by_heart_is_known_however_it_is_spelt(memory_file, alter, tmp_path, monkeypatch):
    """A cup cake has no marks of its own and gets those of the cupcake, a doorstop has some and keeps them."""
    other = "insert into word select (select max(id) + 1 from word), ?, noun, cat, freq, conc, vec from word where text = ?"
    alter(memory_file, (other, ("cup cake", "cake")), (other, ("cupcake", "cake")), (other, ("door stop", "doorstop")))
    monkeypatch.setattr(build_creative, "TRIED", tmp_path / "tried.tsv")
    build_creative.TRIED.write_text("cupcake\that:4.0\twall:-3.0\ndoorstop\that:1.0/1.0\ndoor stop\that:-2.0\twall:2.0/1.5\n", encoding="utf-8")
    build_creative.tried(SimpleNamespace(path=memory_file, db=sqlite3.connect(memory_file)), Memory(memory_file))
    m = Memory(memory_file)
    known = {name: m.tried(m.find(name)) for name in ("cup cake", "cupcake", "door stop", "doorstop", "cake")}
    assert known["cup cake"] == known["cupcake"] and len(known["cupcake"]) == 2 and known["cake"] == {}
    assert len(known["door stop"]) == 2 and len(known["doorstop"]) == 1 and known["door stop"][m.find("hat")] < known["doorstop"][m.find("hat")]


def test_a_name_of_two_words_is_as_frequent_as_books_say(tmp_path):
    m = build_creative.Draft(tmp_path / "memory.sqlite")
    for word in ("coffee", "table", "coffee table", "step stool"):
        m.word(word, freq=0.0)
    (tmp_path / "books").mkdir()
    (tmp_path / "books/a.tsv").write_text("coffee table\t900\nstep stool\t9\nthe coffee\t99091\n", encoding="utf-8")
    build_creative.pairs(m, tmp_path)
    freq = dict(m.db.execute("select text, freq from word"))
    assert freq["coffee table"] == pytest.approx(math.log10(1 + 900 * build_creative.SUBTITLES / 100_000))
    assert freq["coffee table"] > freq["step stool"] > 0
    assert freq["table"] == 0.0


def test_one_korean_name_for_a_word_and_the_nearest_sense_first(tmp_path):
    m = build_creative.Draft(tmp_path / "memory.sqlite")
    for word in ("ship", "pear", "bucket"):
        m.word(word)
    m.korean["bucket"].update({"양동이": 3, "바께쓰": 1})
    m.korean["unknown"].update({"모름": 3})
    build_creative.name(m, [
        ("배", "명사", 1, 0, "ship", "", "", "ship; boat"), ("선박", "명사", 3, 0, "ship", "", "", "vessel; ship"),
        ("배", "명사", 1, 0, "pear", "", "", "pear"), ("싣다", "동사", 1, 0, "ship", "", "", "ship"),
    ])
    assert dict(m.db.execute("select text, ko from name join word on id = word")) == {"ship": "배", "pear": "배", "bucket": "양동이"}


def test_korean_nouns_come_after_the_english_words_with_their_compounds(tmp_path):
    m = build_creative.Draft(tmp_path / "memory.sqlite")
    m.word("stew")
    sense = lambda text, rank, pos="명사": (text, pos, rank, 0, "x", "", "", "x")
    build_creative.compounds(m, [sense("찌개", 2), sense("김치찌개", 2), sense("김치", 1), sense("물김치", 3), sense("물", 1), sense("찌", 4), sense("먹다", 1, "동사")])
    assert list(m.ids) == ["stew", "김치", "물", "김치찌개", "찌개", "물김치", "찌"]
    name = {i: t for t, i in m.ids.items()}
    assert {(k, name[a], name[b]): w for (k, a, b), w in m.edges.items()} == {("comp", "김치", "찌개"): 1.0, ("comp", "물", "김치"): 0.8}


@pytest.mark.parametrize("name", sorted(p.stem for kind in ("creative_*", "blind_*", "cr_*", "run_creative") for p in (REPO / "bench").glob(kind + ".py")))
def test_a_bench_asks_the_engine_only_for_what_it_has(name):
    """When the engine changes, a bench that is not run stays behind and nobody sees it."""
    pytest.importorskip("numpy")
    bench = importlib.import_module(name)
    engine = {k: v for k, v in vars(bench).items() if isinstance(v, ModuleType) and v.__name__.startswith("brain.")}
    tree = ast.parse(Path(bench.__file__).read_text(encoding="utf-8"))
    asked = {(n.value.id, n.attr) for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in engine}
    assert [f"{module}.{name}" for module, name in sorted(asked) if not hasattr(engine[module], name)] == []
