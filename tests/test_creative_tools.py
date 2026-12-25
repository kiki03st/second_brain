"""The tools that make the memory of creative thinking, on a few words and sentences, and the benches that measure it."""

import ast
import importlib
import json
import math
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "tools"), str(REPO / "bench")]

import build_creative
import count_served
import count_similes
import count_turned
import creative_answers

from brain.calc.creative import judge, liken
from brain.calc.creative.memory import Memory, blob, unit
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


def test_what_is_compared_too_seldom_or_never_said_does_not_get_into_the_table(likeness_file):
    m = Memory(likeness_file)
    counts = {("slow", "snail"): 7, ("slow", "tram"): 9, ("slow", "devil"): 1, ("slow", "granny"): 50, ("hard", "stone"): 2, ("slow", "slow"): 9}
    notice, *lines = count_similes.table({(m.find(q), m.find(t)): n for (q, t), n in counts.items()}, m, least=2).splitlines()
    assert notice.startswith("# ") and lines == ["hard\tstone 2", "slow\ttram 9, snail 7"]


def table(path):
    """A table of the repository: its notice, and per line the name with the numbers."""
    notice, *lines = path.read_text(encoding="utf-8").splitlines()
    return notice, {name: {word: int(n) for word, _, n in (pair.rpartition(" ") for pair in rest.split(", "))} for name, rest in (line.split("\t") for line in lines)}


def test_the_comparisons_in_the_repository_follow_the_rules_of_the_tool():
    notice, found = table(count_similes.TABLE)
    assert "ODC Attribution License" in notice and found["slow"]["snail"] > 100 and found["white"]["snow"] > 1000
    assert min(n for things in found.values() for n in things.values()) >= 2
    assert not GRAMMAR & found.keys() and not (UNSAID | liken.UNFIT | GRAMMAR) & {thing for things in found.values() for thing in things}


def test_what_people_turn_things_into_follows_the_rules_of_the_tool():
    notice, found = table(count_turned.TABLE)
    assert "ATOMIC 2020" in notice and "CC-BY" in notice and found["tire"]["swing"] >= 1
    assert not UNSAID & (found.keys() | {use for uses in found.values() for use in uses}) and not any(thing in uses for thing, uses in found.items())


@pytest.mark.parametrize("phrase, use", [
    ("use as a doorstop", "doorstop"), ("wear it like a hat", "hat"), ("turn into a makeshift hat", "hat"), ("cut up and sew into some hats", "hat"),
    ("make a birdhouse", None), ("make a hat with", "hat"), ("wear on head", None), ("hold the door", None), ("use as unknown", None),
])
def test_a_phrase_tells_what_people_turn_the_thing_into(phrase, use):
    assert count_turned.becomes(phrase, {"doorstop", "hat", "head", "door"}) == use


def test_people_are_asked_about_a_thing_by_more_than_its_name():
    asked = lambda name: count_turned.asked(name, {"tire", "coffee table", "table", "doorstop"})
    assert [asked(x) for x in ("tire", "old tires", "PersonX's coffee table", "door stop", "very old and quite rusty tire", "idea")] == [
        "tire", "tire", "coffee table", "doorstop", None, None]


def test_what_conceptnet_says_word_for_word_is_left_out(memory_file):
    m = Memory(memory_file)  # where ConceptNet says that a brick is used to "build a wall"
    rows = [("old bricks", ["use as a doorstop", "as a doorstop", "As a doorstop.", "build a wall", "turn into a hat", "as a brick"]), ("wall", ["build a wall", "make a hat"])]
    assert count_turned.count(rows, m) == {"brick": {"doorstop": 2, "hat": 1}, "wall": {"hat": 1}}


@pytest.fixture
def draft(tmp_path):
    m = build_creative.Draft(tmp_path / "memory.sqlite")
    # meaning as (heavy, hollow, soft)
    for word, v in {"brick": (9, 0, 0), "stone": (8, 1, 0), "book": (6, 0, 1), "jar": (1, 9, 0), "cup": (0, 9, 1), "scarf": (0, 0, 9), "iron": (9, 1, 1), "doorstop": (5, 0, 1), "vase": (1, 7, 0)}.items():
        m.word(word, vec=blob(unit(list(map(float, v)))), conc=5.0, noun=1.0)
        m.db.execute("insert into thing values (?, 1, 0, 0)", (m.ids[word],))
    return m


@pytest.fixture
def tables(tmp_path, monkeypatch):
    """The tables of the repository, with these lines."""

    def write(**lines):
        for name in ("SERVED", "TURNED", "SIMILES"):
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
    rare, jobs = zip(*(draft.db.execute("select rare, jobs from thing where word = ?", (ids[w],)).fetchone() for w in ("cup", "vase", "scarf", "iron")))
    assert rare == pytest.approx((math.log(6 / 2), math.log(6 / 4), 0, 0))  # six things served as something, one as a cup and three as a vase
    assert jobs == pytest.approx((math.log(3) * math.log(6 / 4), 0, math.log(2) * math.log(6 / 2), 0))


def test_what_texts_compare_is_never_the_quality_itself(draft, tmp_path, tables):
    tables(similes="stone\tbrick 3, unknown 8, jar 2\nunknown\tbrick 7\n")
    build_creative.similes(draft, tmp_path)
    assert draft.edges == {("as", draft.ids["stone"], draft.ids["brick"]): 3, ("as", draft.ids["stone"], draft.ids["jar"]): 2}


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


def test_nothing_stands_in_for_what_is_no_thing_to_make(draft, tmp_path, tables):
    ids = draft.ids
    draft.never.add(ids["cup"])  # as if a cup were a kind of person
    tables(served="brick\tcup 4, vase 2\ncup\tvase 5\n", turned="brick\tcup 1, vase 1\ncup\tvase 1\n")
    build_creative.served(draft, tmp_path)
    assert set(draft.db.execute("select * from served")) == {("people", ids["brick"], ids["vase"], 1), ("text", ids["brick"], ids["vase"], 2)}
    assert draft.db.execute("select count(*) from thing where word = ?", (ids["cup"],)).fetchone() == (0,)


def test_what_people_find_original_is_learned_from_their_marks(memory_file, monkeypatch):
    """People here find an answer the better the farther it is from the object and the more it says, whatever the object."""
    m = Memory(memory_file)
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
