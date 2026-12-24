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
from types import ModuleType

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "tools"), str(REPO / "bench")]

import build_creative
import count_served
import count_similes
import creative_answers

from brain.calc.creative.memory import Memory, blob, unit
from brain.calc.creative.words import GRAMMAR, UNSAID

THINGS = {n: w for n, w in enumerate(("tire", "planter", "brick", "doorstop", "pallet", "coffee table", "table", "jar", "vase", "scarf", "belt"), 1)}
AFTER = " and then we all went home to eat something warm because it was late"


@pytest.fixture(scope="module")
def heard(tmp_path_factory):
    """A function that gives the pairs the reader hears in sentences, one document per sentence."""
    if shutil.which("cc") is None:
        pytest.skip("no C compiler")
    here = tmp_path_factory.mktemp("served")
    subprocess.run(["cc", "-O2", "-o", here / "served", REPO / "tools/served.c"], check=True)
    names = {w: n for n, w in THINGS.items()} | {p: n for n, w in THINGS.items() for p in count_served.plurals(w)}
    (here / "things.tsv").write_text("".join(f"{n}\t{w}\n" for w, n in names.items()), encoding="utf-8")

    def hear(*sentences):
        text = "".join(json.dumps({"text": s + AFTER}) + "\n" for s in sentences)
        out = subprocess.run([here / "served", here / "things.tsv"], input=text, capture_output=True, text=True, check=True).stdout
        return [(int(way), THINGS[int(x)], THINGS[int(y)]) for way, x, y in map(str.split, out.splitlines())]

    return hear


@pytest.mark.parametrize("sentence, way, thing, use", [
    ("You can use an old tire as a planter", 1, "tire", "planter"),
    ("A brick can also be used as a doorstop", 2, "brick", "doorstop"),
    ("She turned two pallets into a rustic coffee table", 3, "pallet", "coffee table"),
    ("The brick doubles as a doorstop", 4, "brick", "doorstop"),
    ("He made a coffee table out of an old pallet", 5, "pallet", "coffee table"),
    ("I used a scarf instead of a belt", 6, "scarf", "belt"),
    ("A jar makes a lovely vase", 7, "jar", "vase"),
])
def test_the_reader_hears_every_way_to_say_what_served_as_what(heard, sentence, way, thing, use):
    assert heard(sentence) == [(way, thing, use)]


def test_the_reader_does_not_hear_what_is_not_said(heard):
    assert heard("Use the brick, as a doorstop is missing", "The tire turned planter", "As a planter he was a tire", "We use bricks") == []


def test_a_pair_counts_once_in_a_document(heard):
    twice = "Use a brick as a doorstop. We always use a brick as a doorstop"
    assert heard(twice) == [(1, "brick", "doorstop")]
    assert heard(twice, twice) == [(1, "brick", "doorstop")] * 2


def test_books_compare_when_they_say_as_a_thing_and_not_when_they_only_join():
    counts = {
        "as slow as a snail": 5, "as slow as the snail": 2, "as black as coal .": 7, "as long as a river": 4,
        "as long as the war": 50, "as well as men ,": 60, "as good as it gets": 9, "as slow as snails are": 3, f"as slow as a {min(UNSAID)}": 8,
        "as good as mine .": 40, "as large as the others": 30, "as soon as possible .": 90, "as strong as ever .": 20, "as the as a snail": 10,
        **{f"as {word} as the snow": 70 for word in count_similes.JOINS},
    }
    lines = [f"{words}\t{year}\t{n}\t1\n" for words, n in counts.items() for year in (1949, 1950)]
    assert count_similes.pairs(lines) == {("slow", "snail"): 7, ("black", "coal"): 7, ("long", "river"): 4}


def test_the_comparisons_in_the_repository_follow_the_rules_of_the_tool():
    notice, *lines = count_similes.TABLE.read_text(encoding="utf-8").splitlines()
    table = {quality: dict(pair.rsplit(" ", 1) for pair in things.split(", ")) for quality, things in (line.split("\t") for line in lines)}
    assert "Creative Commons Attribution 3.0" in notice and int(table["slow"]["snail"]) > 100 and int(table["white"]["snow"]) > 1000
    assert not (GRAMMAR | UNSAID) & table.keys() and not (count_similes.NOTHING | UNSAID) & {thing for things in table.values() for thing in things}


@pytest.fixture
def draft(tmp_path):
    m = build_creative.Draft(tmp_path / "memory.sqlite")
    # meaning as (heavy, hollow, soft)
    for word, v in {"brick": (9, 0, 0), "stone": (8, 1, 0), "book": (6, 0, 1), "jar": (1, 9, 0), "cup": (0, 9, 1), "scarf": (0, 0, 9), "iron": (9, 1, 1), "doorstop": (5, 0, 1), "vase": (1, 7, 0)}.items():
        m.word(word, vec=blob(unit(list(map(float, v)))), conc=5.0, noun=1.0)
        m.db.execute("insert into thing values (?, 1, 0, 0, 0)", (m.ids[word],))
    return m


def test_the_table_of_the_repository_is_read_without_its_notice(draft, tmp_path, monkeypatch):
    table = tmp_path / "served.tsv"
    table.write_text("# where it comes from\nbrick\tdoorstop 4, vase 1, unknown 3\njar\tvase 6\nnobody\tvase 2\n", encoding="utf-8")
    monkeypatch.setattr(build_creative, "SERVED", table)
    build_creative.text(draft, tmp_path)
    ids = draft.ids
    assert set(draft.db.execute("select thing, use, n from served")) == {(ids["brick"], ids["doorstop"], 4), (ids["brick"], ids["vase"], 1), (ids["jar"], ids["vase"], 6)}
    assert draft.db.execute("select usual from thing where word = ?", (ids["vase"],)).fetchone() == (7,)


def test_what_books_compare_is_read_by_its_singular_and_never_with_itself(draft, tmp_path, monkeypatch):
    table = tmp_path / "similes.tsv"
    table.write_text("# where it comes from\nstone\tbricks 4, brick 3, stone 9, unknown 8\nunknown\tbrick 7\n", encoding="utf-8")
    monkeypatch.setattr(build_creative, "SIMILES", table)
    build_creative.similes(draft, tmp_path)
    assert draft.edges == {("as", draft.ids["stone"], draft.ids["brick"]): 7}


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
            z.writestr("wordnet/data.noun", "\n".join(data) + "\n")
            z.writestr("wordnet/index.noun", "".join(f"{n} n {len(ids)} 0 {len(ids)} 0 {' '.join(ids)}  \n" for n, ids in lemmas.items()))
            z.writestr("wordnet/index.sense", "".join(f"{n}%1:06:00:: {i} 1 1\n" for n, ids in lemmas.items() for i in ids))
        m = build_creative.Draft(tmp_path / "wordnet.sqlite")
        for word in words:
            m.word(word)
        build_creative.wordnet(m, tmp_path)
        return m

    return read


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


def test_nothing_stands_in_for_what_is_no_thing_to_make(draft, tmp_path, monkeypatch):
    ids = draft.ids
    draft.never.add(ids["cup"])  # as if a cup were a kind of person
    monkeypatch.setattr(build_creative, "ratings", lambda unseen=False: [] if unseen else [("brick", "a cup", 3.0), ("brick", "a vase", 3.0)])
    monkeypatch.setattr(creative_answers, "lexicon", lambda: ({("cup", "1"): 9, ("vase", "1"): 9}, {}))
    table = tmp_path / "served.tsv"
    table.write_text("brick\tcup 4, vase 2\ncup\tvase 5\n", encoding="utf-8")
    monkeypatch.setattr(build_creative, "SERVED", table)
    build_creative.people(draft, tmp_path)
    build_creative.text(draft, tmp_path)
    assert set(draft.db.execute("select * from served")) == {("people", ids["brick"], ids["vase"], 1), ("text", ids["brick"], ids["vase"], 2)}
    assert draft.db.execute("select count(*) from thing where word = ?", (ids["cup"],)).fetchone() == (0,)


def test_what_it_takes_is_learned_from_everything_that_served(draft, tmp_path):
    ids = draft.ids
    did = {"brick": "doorstop", "stone": "doorstop", "book": "doorstop", "jar": "vase", "cup": "vase", "scarf": "vase"}
    draft.db.executemany("insert into served values ('text', ?, ?, 1)", [(ids[x], ids[y]) for x, y in did.items()])
    build_creative.takes(draft, tmp_path)
    draft.db.executemany("insert into about values (?, ?)", [("body", "{}"), ("middle", "[0, 0, 0]")])
    draft.close()
    memory = Memory(draft.path)
    able = lambda thing: memory.able(ids[thing], ids["doorstop"])
    assert able("iron") > 0.5 > 0 > able("cup")  # no text ever said it of the iron
    assert math.fsum(map(able, did)) == pytest.approx(0, abs=1e-5)
    assert math.fsum(able(x) ** 2 for x in did) / len(did) == pytest.approx(1, abs=1e-4)
    assert memory.able(ids["iron"], ids["scarf"]) == 0.0  # nothing ever served as a scarf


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
