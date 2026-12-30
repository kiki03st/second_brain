"""The benches of creative thinking on made-up answers of people: how these are read, and that the sums are right."""

import collections
import contextlib
import csv
import gzip
import json
import math
import random
import statistics
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / part) for part in ("tools", "bench")]

import blind_likes
import blind_rating
import cr_abroad
import cr_books
import cr_data
import cr_eleventh
import cr_figures
import cr_fresh
import cr_judge
import cr_left
import cr_tenth
import cr_unread
import creative_alike
import creative_before
import creative_crowd
import creative_fair
import creative_useful

from brain.calc.creative import apart, people, think
from brain.calc.creative.memory import Memory


OFFICE = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'


@pytest.mark.parametrize("text, answers", [
    ("doorstop / a weapon / paper weight", ["doorstop", "a weapon", "paper weight"]),
    ("doorstop/ hat / ", ["doorstop", "hat"]),
    ("and/or a plate / hat", ["and/or a plate", "hat"]),
    ("doorstop, hat, a stool.", ["doorstop", "hat", "a stool"]),
    ("hold paper, or string / hat", ["hold paper, or string", "hat"]),
    ("doorstop", ["doorstop"]), ("", []),
])
def test_what_one_person_wrote_is_parted_into_answers(text, answers):
    assert cr_fresh.parted(text) == answers


def test_the_marks_of_two_raters_are_put_on_one_scale_and_no_use_has_none(tmp_path, monkeypatch):
    monkeypatch.setattr(cr_fresh, "SRC", tmp_path)
    rows = [
        ("1", "a hat", (1, 4), (2, 3)), ("2", "a boat", (3, 5), (4, 5)), ("3", "nonsense", (0, 0), (0, 0)), ("4", "a drum", (2, 0), (0, 2)),
        ("5", "a cap", (0, 9), (0, 4)), ("6", "a bell", (0, ""), (0, 9)),
    ]
    for n in (1, 2):
        lines = [f"{id},p{id},can,{text},{marks[n - 1][0]},{marks[n - 1][1]}" for id, text, *marks in rows]
        head = f"response_id,respondent_id,object,translated_response,originality_rater0{n},utility_rater0{n}"
        (tmp_path / f"can_{n}.csv").write_text("\n".join([head, *lines]) + "\n", encoding="utf-8")
    hat, boat, nonsense, drum, cap, bell = cr_fresh.scored("dutch", "can_1.csv", "can_2.csv")
    assert (hat.asked, hat.object, hat.person, hat.answer) == ("dutch", "can", "p1", "a hat")
    assert hat.mark == pytest.approx((-1 - 0.5**0.5) / 2) and boat.mark == pytest.approx((1 + 0.5**0.5) / 2)  # 1, 3, 2 and 2, 4
    assert nonsense.mark is None and drum.mark == 0  # the second rater found no use in it
    assert (hat.useful, boat.useful, nonsense.useful, drum.useful) == (3.5, 5, 0, 1)
    assert (cap.useful, bell.useful) == (4, None)  # an empty field is no mark, nor is a 9 where the scale ends at 5


@pytest.fixture
def two_raters(tmp_path, monkeypatch):
    """What `scored` reads from the files of two raters. Of every row its number, who wrote it, the text and the mark."""

    def read(*tables):
        monkeypatch.setattr(cr_fresh, "SRC", tmp_path)
        for n, rows in enumerate(tables, 1):
            lines = [f"{id},{person},can,{text},{mark},3" for id, person, text, mark in rows]
            (tmp_path / f"{n}.csv").write_text("\n".join([f"response_id,respondent_id,object,translated_response,originality_rater0{n},utility_rater0{n}", *lines]), encoding="utf-8")
        return list(cr_fresh.scored("dutch", *(f"{n}.csv" for n in range(1, len(tables) + 1))))

    return read


def test_files_of_two_raters_with_other_answers_are_refused(two_raters):
    with pytest.raises(ValueError, match="not the same answers"):
        two_raters([("1", "p", "a hat", 1), ("2", "p", "a cap", 2)], [("1", "p", "a hat", 1), ("3", "p", "a cap", 2)])


def test_what_two_raters_say_of_an_answer_is_found_by_its_number_and_not_by_its_row(two_raters):
    """The second file has other rows, and the text of another answer stands beside every number."""
    given = two_raters([("1", "p", "a hat", 1), ("2", "p", "a boat", 2), ("3", "q", "a drum", 3)], [("3", "q", "a hat", 5), ("1", "p", "a boat", 1), ("2", "p", "a drum", 3)])
    assert [(x.answer, x.person, x.mark) for x in given] == [("a hat", "p", -1), ("a boat", "p", 0), ("a drum", "q", 1)]


def test_an_answer_stands_where_its_number_says_and_parts_after_their_whole(two_raters):
    """Rows out of order, parts of split answers after a dot, and dots that one of the files lost."""
    first = [("101", "p", "d", 1), ("92", "p", "b", 2), ("7", "p", "a", 3), ("93", "q", "a", 1), ("921", "p", "c", 2)]
    given = two_raters(first, [("92.1" if id == "921" else id, *rest) for id, *rest in first])
    assert {(x.person, x.answer): x.place for x in given} == {("p", "a"): 1, ("p", "b"): 2, ("p", "c"): 3, ("p", "d"): 4, ("q", "a"): 1}


def test_answers_with_one_number_get_no_mark_but_each_its_own_place(two_raters):
    rows = [("5.1", "p", "a hat", 1), ("5.1", "p", "a boat", 5), ("6", "p", "a drum", 3), ("7", "p", "a cap", 2)]
    given = two_raters(rows, rows)
    assert [x.place for x in given] == [1, 2, 3, 4]
    assert [x.mark is None for x in given] == [x.useful is None for x in given] == [True, True, False, False]


@pytest.fixture
def unread_files(tmp_path, monkeypatch):
    """The unread answers, but made up: some lines for each file. Caches of what was read before are emptied."""

    def write(**files):
        for name, text in files.items():
            (tmp_path / f"{name}.csv").write_text(text, encoding="utf-8")
        monkeypatch.setattr(cr_unread, "SRC", tmp_path), monkeypatch.setattr(cr_fresh, "SRC", tmp_path), monkeypatch.setattr(cr_figures, "SRC", tmp_path)
        for name, only in {"MUSE": ("shoe",), "DUTCH": {"bp2016": ("brick",)}, "ORDER_ONLY": {"tz2016": ("brick",)}, "TONGUES": ("hi",)}.items():
            monkeypatch.setattr(cr_unread, name, only)

    cr_unread.given.cache_clear(), cr_fresh.called.cache_clear()
    yield write
    cr_unread.given.cache_clear(), cr_fresh.called.cache_clear()


def test_what_nobody_had_read_is_pooled_by_language_and_object(unread_files, monkeypatch):
    """Three English studies and a Dutch one. Whose order is not known has no place, and one who took part in two is two people."""
    head = "response_id,respondent_id,object,translated_response,originality_rater0{0},utility_rater0{0}"
    dutch = {f"dutch_bp2016_brick_{n}": f"{head.format(n)}\n2,x,brick,a stone,2,1\n1,x,brick,a wall,1,1\n" for n in (1, 2)}
    unread_files(
        muse_shoe="for_user_id,idea_content\n1,a hat\n1,a boat\n", prolific_uses="id,participant_id,item_unified,response\n12,1,Brick,a dog\n9,1,brick,a cap\n10,1,shoe,a wall\n",
        benchmark_uses="AUT-response_id,participantnr,item_clean,response\n4,1,brick,a house\n", **dutch,
        dutch_tz2016_brick_1=f"{head.format(1)}\n30,y,brick,a hat,1,1\n31,z,brick,a cap,2,1\n",
    )
    words = {w: n for n, w in enumerate("hat boat dog cap wall house stone".split(), 1)}
    monkeypatch.setattr(cr_unread, "called", lambda object, m: object), monkeypatch.setattr(cr_fresh, "given", lambda: (cr_fresh.Given("students", "brick", "s", 1, "a hat"), cr_fresh.Given("dutch", "belt", "b", 1, "a hat")))
    monkeypatch.setattr(cr_unread, "names", lambda answer, object, m: (words[answer.removeprefix("a ")],))
    m = SimpleNamespace(find=words.get)
    got = cr_unread.fresh(m)
    assert {cell: sorted(a.things[0] for a in answers) for cell, answers in got.items()} == {("english", "shoe"): [1, 2, 5], ("english", "brick"): [3, 4, 6], ("dutch", "brick"): [5, 7]}
    assert [a.mark is not None for a in got["dutch", "brick"]] == [True, True] and not any(a.mark for a in got["english", "brick"])
    assert cr_unread.unread(("dutch", "brick"), m) and not cr_unread.unread(("dutch", "shoe"), m)
    things = {who: [(place, thing) for place, thing, _ in line] for who, line in cr_unread.lists(m).items()}
    assert things == {  # the students' order had been read, and nobody knows that of the first study
        ("brick", "english prolific 1"): [(1, 4), (2, 3)], ("shoe", "english prolific 1"): [(1, 5)], ("brick", "english benchmark 1"): [(1, 6)],
        ("brick", "dutch x"): [(1, 5), (2, 7)], ("brick", "dutch y"): [(1, 1)], ("brick", "dutch z"): [(1, 4)], ("belt", "dutch b"): [(1, 1)],
    }


def test_an_object_does_not_stand_beside_itself_by_a_shorter_name(monkeypatch):
    """Others were asked about a can, these about a tin can. In another language it is another object than those asked about."""
    before = {("english", "can"): ["old"], ("english", "belt"): ["old"], ("dutch", "can"): ["old"]}
    monkeypatch.setattr(cr_fresh, "said", lambda m: before)
    monkeypatch.setattr(cr_unread, "fresh", lambda m: {("english", "tin can"): ["new"], ("english", "belt"): ["new"], ("dutch", "fork"): ["new"]})
    assert cr_unread.said(None) == {("english", "tin can"): ["new"], ("english", "belt"): ["new"], ("dutch", "can"): ["old"], ("dutch", "fork"): ["new"]}


def test_what_new_people_liken_things_to_is_read_with_the_sentence_they_were_given(unread_files, likeness_file):
    unread_files(prolific_likes='Prompt,Response\nThe slow train is,"a snail, crawling along"\nThe slow train is,like an anvil\nThe slow train is,very late\nThe hard bread is,a stone\n')
    m = Memory(likeness_file)
    got = {start: [tuple(m.texts[t] for t in things) for things, _ in answers] for start, answers in cr_unread.likened(m).items()}
    assert got == {("hard", "bread"): [("stone",)], ("slow", "train"): [("snail",), ("anvil",), ()]}


def test_a_likeness_of_two_endings_is_so_when_the_right_one_says_it(unread_files, likeness_file):
    rows = ['The train is as slow as a snail.,The train is slow.,The train is fast.,0', 'The train is as slow as a tram.,The train is slow.,The train is not slow.,1', "The train went home.,It is slow.,It is fast.,0"]
    unread_files(figqa_hi="\n".join(["startphrase,ending1,ending2,labels", *rows]))
    m = Memory(likeness_file)
    assert [(m.texts[x.quality], m.texts[x.topic], m.texts[x.thing], x.so) for x in cr_unread.figures(m)] == [("slow", "train", "snail", True), ("slow", "train", "tram", False)]


def test_the_unread_likenesses_are_held_against_the_crowd_as_one(unread_files, likeness_file, monkeypatch):
    """One sentence somebody wrote, and two beginnings that many finished. Of these every answer counts."""
    unread_files(
        figqa_hi="startphrase,ending1,ending2,labels\nThe train is as slow as a snail.,The train is slow.,The train is fast.,0\nThe train is as slow as a tram.,The train is slow.,The train is fast.,1\n",
        prolific_likes="Prompt,Response\nThe slow train is,a snail\nThe slow train is,an anvil\nThe slow train is,very late\nThe hard bread is,a stone\nThe hard bread is,a stone\n",
    )
    m = Memory(likeness_file)
    monkeypatch.setattr(creative_fair, "memory", lambda: m), monkeypatch.setattr(cr_abroad, "LEAST", 2)
    creative_fair.likened.cache_clear()
    assert {start: [m.texts[t] for t in things] for start, things in creative_fair.figures("unread").items()} == {("hard", "bread"): ["stone", "stone"], ("slow", "train"): ["snail", "snail", "anvil"]}
    creative_fair.likened.cache_clear()


@pytest.fixture
def left_files(tmp_path, monkeypatch):
    """The answers of the ninth round, but made up. What had been read is a list of a bottle and one text for a box."""
    caches = (cr_left.merged, cr_left.in_order, cr_left.read, cr_left.new_lists, cr_left.given)

    def write(in_order, polish="", muce=()):
        (tmp_path / "in_order.csv").write_text("type,src,prompt,participant,response_num,response,target\n" + in_order, encoding="utf-8")
        (tmp_path / "polish_lists.tsv").write_text("study\tobject\tperson\tplace\tanswer\tmark\n" + polish, encoding="utf-8")
        with gzip.open(tmp_path / "muce_1.jsonl.gz", "wt", encoding="utf-8") as f:
            for prompt, text, mark in muce:
                f.write(json.dumps({"Language": "English", "TasksNamesFull": "Alternate Uses of Objects Task", "Prompt": prompt, "facsco_grm_scaled": mark, "messages": [{}, {"content": text}]}) + "\n")

    monkeypatch.setattr(cr_left, "SRC", tmp_path)
    for f in caches:
        f.cache_clear()
    before = {"bottle": ([collections.Counter(("a hat", "a boat", "a wall"))], {"a hat", "a boat", "a wall"}), "box": ([], {"a house"}), "rope": ([], set())}
    monkeypatch.setattr(cr_left, "read", lambda: before)
    words = {w: n for n, w in enumerate("hat boat dog cap wall house".split(), 1)}
    monkeypatch.setattr(cr_left, "called", lambda object, m: object)
    monkeypatch.setattr(cr_left, "names", lambda x, object, m: tuple(words[w] for w in x.answer.lower().split() if w in words))
    yield write
    for f in caches:
        f.cache_clear()


def test_a_list_that_shares_half_of_its_answers_with_one_that_had_been_read_is_none_that_nobody_had_read(left_files):
    """The first two people wrote what had been read, the second one more besides. The third shares one answer of three."""
    rows = [("1", "A hat!"), ("1", "a boat"), ("2", "a boat"), ("2", "a wall"), ("2", "a dog"), ("2", "a cap"), ("3", "a hat"), ("3", "a dog"), ("3", "a cap")]
    left_files("".join(f"uses,hass17,bottle,{person},{n},{text},{n}\n" for n, (person, text) in enumerate(rows, 1)) + "names,hass17,bottle,4,1,a dog,1\n")
    assert cr_left.new_lists() == {("bottle", "hass17 3")}
    assert [x.answer for x in cr_left.given()] == ["a hat", "a dog", "a cap"]


def test_of_a_large_collection_only_what_stands_nowhere_else_is_new(left_files):
    left_files("", muce=[("box", "A house.", 1.0), ("box", "a boat", 2.0), ("box", "a dog", 4.0), ("knife", "a dog", 4.0)])
    boat, dog = cr_left.given()
    assert (boat.object, boat.answer, dog.answer) == ("box", "a boat", "a dog") and boat.person == dog.person
    assert dog.mark == -boat.mark == pytest.approx(0.5**0.5)  # in spreads of those that are left
    assert {cell: [a.things for a in answers] for cell, answers in cr_left.fresh(None).items()} == {("english", "box"): [(2,), (3,)]}
    assert cr_left.unread(("english", "box"), None) and not cr_left.unread(("english", "knife"), None)


def test_the_lists_come_in_the_order_they_were_written_and_without_those_whose_order_had_been_read(left_files):
    left_files(
        "uses,s,Fork,1,2,a dog,5\nuses,s,Fork,1,1,nothing,1\nuses,s,fork,2,1,a cap,3\nuses,hass17,bottle,3,1,a dog,1\nuses,hass17,bottle,4,1,a hat,1\nuses,s,shovel,1,1,a dog,1\nuses,s,table,1,1,a dog,1\n",
        "polish_can\tcan\tx\t2\ta cap\t\npolish_can\tcan\tx\t1\ta boat\t2\n",
    )
    got = {who: [(place, thing) for place, thing, _ in line] for who, line in cr_left.lists(None).items()}
    assert got == {("fork", "english s 1"): [(1, None), (2, 3)], ("fork", "english s 2"): [(1, 4)], ("bottle", "english hass17 3"): [(1, 3)], ("can", "polish polish_can x"): [(1, 2), (2, 4)]}
    marks = [mark for who, line in cr_left.lists(None).items() if who[0] == "fork" for *_, mark in line]
    assert marks == pytest.approx([-1, 1, 0]) and cr_left.lists(None)["can", "polish polish_can x"][1][2] is None


@pytest.mark.parametrize("text, said", [
    ("Her hand was as cold as a stone in the snow. He ran as fast as a hare.", [("Her hand was", "cold", "a stone in the snow")]),
    ("It was late; the night was almost as dark\n as pitch! She is as good as gold.", [("the night was almost", "dark", "pitch"), ("She is", "good", "gold")]),
    ("as soon as he came", []),
])
def test_a_book_is_read_for_what_is_as_so_as_something(text, said):
    assert list(cr_books.sentences(text)) == said


@pytest.mark.parametrize("before, noun", [
    ("The train was", "train"), ("and the old slow train was almost", "train"), ("Train was", "train"), ("he laughed, when that train was", "train"), ("There stood a house, and train was", "train"),
    ("the speed of the train was", None), ("at that train was", None), ("he saw a tall old grey stone hat was", None), ("She was", None), ("the nothing was", None),
])
def test_a_clause_is_about_the_noun_before_the_verb_and_not_about_what_it_belongs_to(likeness_file, before, noun):
    m = Memory(likeness_file)
    assert cr_books.about(m, before) == (noun and m.find(noun))


@pytest.fixture
def book_files(tmp_path, monkeypatch):
    """Books of both halves, exams, and what had been read elsewhere, each beginning of these also in a book of the confirming half."""
    lines = [  # an even number is a book to confirm on
        ("10", "The train was", "slow", "a snail in the rain"), ("12", "The train was", "slow", "a snail in the rain"), ("10", "The slow train was", "slow", "a tram"),
        ("10", "Her bread was", "hard", "a stone"), ("11", "His bread was", "hard", "an anvil"), ("10", "The house was", "hard", "a brick"), ("10", "The wall was", "hard", "a brick"),
        ("10", "The hat was", "hard", "a hat of"), ("10", "The hat was", "hard", "Stone the lawyer"), ("10", "The hat was", "slow", "yours"), ("10", "The speed of the hat was", "slow", "a snail"),
    ]
    files = {
        "books.tsv": "".join("\t".join(line) + "\n" for line in lines), "similes_books.tsv": "x\thouse\thard\tstone\n",
        "similes_exams.csv": "topic,vehicle,option0,option1,option2,option3,ans_idx\ncake,hammer,slow,hard,big,old,1\ncake,cake,slow,hard,big,old,1\ntrain,snail,slow,hard,big,old,\n",
        "similes_corpus.csv": "topic,vehicle,option0,option1,option2,option3,ans_idx\nold hat,snail,slow,hard,big,old,0.0\nbread,stone,slow,hard,big,old,1\n",
        **{f"figqa_{name}.csv": "startphrase,ending1,ending2,labels\n" for name in ("train_xl", "dev")},
        "figqa_hi.csv": "startphrase,ending1,ending2,labels\nThe wall is as hard as a stone.,The wall is hard.,The wall is soft.,0\n",
    }
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    monkeypatch.setattr(cr_books, "SRC", tmp_path), monkeypatch.setattr(cr_figures, "SRC", tmp_path)
    monkeypatch.setattr(cr_books, "BOOKS", tmp_path / "books.tsv"), monkeypatch.setattr(cr_books, "TONGUES", ("hi",))


def test_a_likeness_out_of_a_book_or_an_exam_is_new_when_nobody_had_read_its_beginning(book_files, likeness_file):
    m, why = Memory(likeness_file), collections.Counter()
    names = lambda found: [(m.texts[x.quality], m.texts[x.topic], m.texts[x.thing]) for x in found]
    assert names(cr_books.books(m, True, why)) == [("slow", "train", "snail"), ("slow", "train", "tram"), ("hard", "bread", "stone"), ("hard", "house", "brick"), ("hard", "wall", "brick")]
    assert why == {"a likeness": 5, "no thing": 2, "a name": 1, "no topic": 1}  # "yours" is no thing, and a hat is none that a hat is like
    assert names(cr_books.books(m, False)) == [("hard", "bread", "anvil")]
    assert names(cr_books.quizzes(m)) == [("hard", "cake", "hammer"), ("slow", "hat", "snail"), ("hard", "bread", "stone")]
    assert names(cr_books.unread(m)) == [("slow", "train", "snail"), ("slow", "train", "tram"), ("hard", "cake", "hammer"), ("slow", "hat", "snail")]


def test_two_books_agree_by_whether_they_speak_of_the_same_topic():
    """Of three pairs about one topic two name another thing. What stands in one book, or in an exam, is no pair."""
    said = lambda book, topic, thing: cr_figures.Likeness(book, topic, 1, thing, True)
    got = cr_books.agree([said("a", 10, 5), said("b", 10, 5), said("c", 11, 5), said("c", 10, 6), said("similes_exams.csv", 10, 5)])
    assert got == {"the same topic": 1 / 3, "another topic": 1}


@pytest.mark.parametrize("ending, behind", [
    ("The train is hard.", ("hard", "train", "snail")), ("The train was really very hard!", ("hard", "train", "snail")), ("It is not hard.", None), ("The train is slow.", None), ("The train went home.", None),
])
def test_who_means_it_the_other_way_round_likens_the_thing_to_what_follows(likeness_file, ending, behind):
    """"As strong as a snail" is no likeness of what is strong. It tells what its writer takes for weak."""
    m = Memory(likeness_file)
    row = {"startphrase": "The train is as slow as a snail.", "ending1": "The train is slow.", "ending2": ending, "labels": "1"}
    got = cr_figures.behind(m, row)
    assert (got and (m.texts[got.quality], m.texts[got.topic], m.texts[got.thing])) == behind and (not got or got.so)
    assert cr_figures.behind(m, row | {"labels": "0"}) is None  # it is meant as it is said


@pytest.mark.parametrize("answer, named", [
    ("eating", None), ("popping balloons", None), ("eating with it", None), ("eating utensil", "utensil"), ("use it as a hat", "hat"), ("making a hat", "hat"), ("hat", "hat"),
])
def test_who_only_says_what_one_does_names_no_thing(monkeypatch, answer, named):
    things = {"hat": 1, "utensil": 2, "eating": 3, "balloon": 4}
    monkeypatch.setattr(cr_fresh, "doings", lambda: frozenset(("eating", "popping")))
    monkeypatch.setattr(cr_fresh, "thing", lambda answer, ids: next((t for t in things if t in answer.split() or t + "s" in answer.split()), None))
    monkeypatch.setattr(cr_fresh, "singular", lambda word: word.removesuffix("s"))
    m = SimpleNamespace(ids=things, things=frozenset(things.values()))
    assert cr_fresh.names(answer, "fork", m) == ((things[named],) if named else ())


def test_an_object_the_memory_has_no_such_thing_for_goes_by_the_word_the_command_finds():
    class Small:
        ids = {"sandal": 1, "sandals": 2, "pants": 3, "pant": 4}
        texts = {i: word for word, i in ids.items()}
        things = frozenset((1, 3))
        find = staticmethod(ids.get)
        served = staticmethod(lambda source, thing: {1: 1.0})
        vector = staticmethod(lambda i: None)

    assert [cr_fresh.called(object, Small()) for object in ("sandals", "sandal", "pants")] == ["sandal", "sandal", "pants"]


def test_a_workbook_is_read_by_the_names_in_its_first_row(tmp_path):
    book = tmp_path / "book.xlsx"
    cell = lambda at, value, kind="s": f'<c r="{at}" t="{kind}">' + (f"<is><t>{value}</t></is>" if kind == "inlineStr" else f"<v>{value}</v>") + "</c>"
    with zipfile.ZipFile(book, "w") as z:
        z.writestr("xl/sharedStrings.xml", f"<sst {OFFICE}><si><t>Fork</t></si><si><t>Table</t></si><si><r><t>a </t></r><r><t>comb &amp; more</t></r></si></sst>")
        z.writestr("xl/worksheets/sheet2.xml", f'<worksheet {OFFICE}><sheetData><row r="1">{cell("A1", 0)}{cell("C1", 1)}</row><row r="2">{cell("A2", 2)}{cell("C2", "a boat", "inlineStr")}</row></sheetData></worksheet>')
    assert [dict(r) for r in cr_data.table(book, 2)] == [{"Fork": "a comb & more", "Table": "a boat"}]


def test_the_judge_is_asked_in_the_words_of_its_card():
    assert cr_judge.asked("umbrella", " a boat, (small)! ") == "autscore question: What is a surprising use for an UMBRELLA </s> response: a boat small </s>"


def test_the_judge_agrees_with_people_when_it_does_so_within_the_objects():
    """An object with high marks throughout proves nothing."""
    rows = [("brick", "a", 1.0), ("brick", "b", 2.0), ("hat", "a", 4.0), ("hat", "b", 5.0)]
    judged = {("brick", "a"): 2.0, ("brick", "b"): 1.0, ("hat", "a"): 5.0, ("hat", "b"): 4.0}
    assert cr_judge.agreement(rows, judged) == {"answers": 4, "agreement within objects": pytest.approx(-1), "marks higher by": 0}


@pytest.fixture
def blind(tmp_path, monkeypatch):
    """Puts a list with its key and the marks of the raters where the bench looks for them."""
    monkeypatch.setattr(cr_data, "SRC", tmp_path)

    def put(part, key, *raters):
        path = blind_rating.folder(part)
        (path / "key.json").write_text(json.dumps(key), encoding="utf-8")
        for n, marks in enumerate(raters, 1):
            (path / f"rater{n}.tsv").write_text("".join(f"{i}\t{works}\t{new}\n" for i, (works, new) in enumerate(marks, 1)), encoding="utf-8")

    return put


def line(object, text, *sources, **known):
    return {"object": object, "text": text, "from": [[s, 0] for s in sources], **known}


def test_the_share_that_works_is_taken_by_source(blind):
    key = [line("brick", "a hat", "thinker", "the fixed list", thing="hat", sure=0.9), line("brick", "a boat", "the fixed list", thing="boat", sure=0.5),
           line("brick", "hit it", "people"), line("jar", "a drum", "thinker", thing="drum", sure=0.7)]
    blind("unasked", key, [(1, 3), (0, 2), (1, 1), (1, 5)], [(1, 4), (0, 3), (1, 1), (0, 4)])
    got = blind_rating.works_by("unasked")
    assert got["works"]["thinker"][:2] == [2, 0.75] and got["works"]["the fixed list"][:2] == [2, 0.5] and got["works"]["people"][:2] == [1, 1.0]
    assert got["by rater"]["thinker"] == [1.0, 0.5]
    assert got["how sure the engine is of its ideas, minus how many work"]["thinker"][0] == pytest.approx(0.05)
    assert got["the thinker minus"]["the fixed list"][0] == pytest.approx(0.5)  # only the brick has both
    assert [m[:2] for m in got["marks"]] == [["brick", "hat"], ["brick", "boat"], ["jar", "drum"]]  # what people wrote stays here


def test_a_list_with_a_line_nobody_marked_is_refused(blind):
    blind("unasked", [line("brick", "a hat", "thinker"), line("brick", "a boat", "thinker")], [(1, 3)])
    with pytest.raises(SystemExit, match="1 marks for 2 lines"):
        blind_rating.works_by("unasked")


def test_a_list_is_read_by_the_two_larger_raters_or_by_those_who_are_named_or_by_the_small_ones_that_count(blind, tmp_path, monkeypatch):
    """A small one counts whose marks go with those of people, unless it taught the engine."""
    monkeypatch.setattr(blind_rating, "OUT", tmp_path), monkeypatch.setattr(blind_rating, "TEACHERS", ("teacher",))
    agrees = {"small": [0.2, 0.1, 0.3], "guesses": [0.1, -0.1, 0.3], "teacher": [0.4, 0.3, 0.5]}
    (tmp_path / "raters.json").write_text(json.dumps({name: {"goes with people's marks for use": mark} for name, mark in agrees.items()}), encoding="utf-8")
    blind("unasked", [line("brick", "a hat", "thinker"), line("brick", "a boat", "thinker")], [(1, 3), (0, 2)], [(1, 4), (0, 2)])
    folder = blind_rating.folder("unasked")
    for name, marks in {"small": (-0.5, -1.5), "guesses": (1.0, 1.0), "teacher": (2.0, 2.0)}.items():
        (folder / f"rater_{name}.tsv").write_text("".join(f"{n}\t{int(y > 0)}\t{y}\n" for n, y in enumerate(marks, 1)), encoding="utf-8")
    assert [len(blind_rating.marked("unasked", by)[1]) for by in ((), ("small",))] == [2, 1]
    assert blind_rating.works_by("unasked", ["small"])["works"]["thinker"][1] == 0 and blind_rating.works_by("unasked")["works"]["thinker"][1] == 0.5
    assert blind_rating.between(blind_rating.marked("unasked", ["small"])[1]) == {}  # there is nobody to agree with
    for n in (1, 2):
        (folder / f"rater{n}.tsv").unlink()
    assert blind_rating.marked("unasked")[1] == [[(0.0, -0.5), (0.0, -1.5)]]


def test_the_thinker_stands_against_people_on_the_scale_of_the_published_judge(blind, monkeypatch):
    """Four answers to the brick are judged 1, 1, 3, 3: their mean is 2 and their spread 1. Two of them are in the list."""
    marks = {"stone": 1.0, "wall": 1.0, "hat": 3.0, "boat": 3.0, "a drum": 5.0, "a lamp": 1.5}
    monkeypatch.setattr(blind_rating, "told_by_people", lambda part: {"brick": ["stone", "wall", "hat", "boat"]})
    monkeypatch.setattr(cr_judge, "scores", lambda pairs: {(o, a): marks[a] for o, a in pairs})
    monkeypatch.setattr(cr_judge, "checked", dict)
    key = [line("brick", "a drum", "thinker", thing="drum"), line("brick", "a lamp", "thinker", thing="lamp"), line("brick", "stone", "people"), line("brick", "hat", "people")]
    blind("left", key, [(1, 5), (1, 2), (1, 1), (0, 3)], [(1, 4), (1, 2), (1, 2), (0, 3)])
    got = blind_rating.read_against("left")
    assert got["by source"]["thinker"]["original"][0] == pytest.approx((3 - 0.5) / 2) and got["by source"]["people"]["original"][0] == 0
    ahead = got["minus people"]["thinker"]
    assert ahead["works"][0] == 0.5 and ahead["original"][0] == pytest.approx(1.25) and ahead["works and more original than people's mean"][0] == 0.5
    assert [m[:2] for m in got["marks"]] == [["brick", "drum"], ["brick", "lamp"]]
    share = lambda part, source: blind_rating.read_against(part)["by source"][source]["works and more original than people's mean"][0]
    blind("left", key, [(1, 5), (1, 2), (1, 1), (0, 3)], [(0, 4), (1, 2), (1, 2), (1, 3)]), blind("both", key, [(1, 5), (1, 2), (1, 1), (0, 3)], [(0, 4), (1, 2), (1, 2), (1, 3)])
    assert share("left", "thinker") == share("left", "people") == 0  # they do not agree about the drum and the hat
    assert share("both", "thinker") == share("both", "people") == 0.25  # among several raters each counts for itself


def test_people_are_heard_on_the_objects_of_the_judge_when_nobody_had_read_them(monkeypatch):
    """In English and in full: not what a translator put into words, and nothing about an object the judge does not know."""
    given = [cr_fresh.Given("english", "sock", "1", 1, " a  puppet "), cr_fresh.Given("english", "sock", "2", 1, "a puppet"), cr_fresh.Given("english", "sock", "2", 2, "?"),
             cr_fresh.Given("dutch", "sock", "3", 1, "a glove"), cr_fresh.Given("english", "bucket", "4", 1, "a hat")]
    monkeypatch.setitem(blind_rating.AGAINST, "left", (lambda: given, 24, 48))
    monkeypatch.setattr(cr_judge, "answers", lambda *parts: [("sock", "a ball", 2.0)])
    assert blind_rating.told_by_people("left") == {"sock": ["a puppet"]}


def test_objects_of_two_words_are_drawn_where_too_few_of_one_are_left(monkeypatch):
    """Not the light bulb: people's answers for it had been read under "lightbulb". Nor what the engine was told uses of."""
    texts = dict(enumerate(["canteen", "piggy bank", "light bulb", "quill", "sock", "harp"], 1))
    known = SimpleNamespace(texts=texts, things=texts, cat=dict.fromkeys(texts, 6), conc=dict.fromkeys(texts, 5.0), noun=dict.fromkeys(texts, 1.0),
                            find=lambda name: next((i for i, t in texts.items() if t == name), None))
    monkeypatch.setattr(blind_rating, "memory", lambda: known)
    monkeypatch.setattr(blind_rating, "handled", lambda: set(texts.values()))
    monkeypatch.setattr(blind_rating, "read_before", lambda part: {"lightbulb", "sock"})
    monkeypatch.setattr(blind_rating.count_turned, "uses", lambda part: [(name, []) for name in texts.values() if name != "harp"])
    monkeypatch.setitem(blind_rating.CONFIRMS, "unasked", (2, 4))
    assert blind_rating.objects("unasked") == ["canteen", "quill"]
    monkeypatch.setitem(blind_rating.CONFIRMS, "unasked_again", (3, 4))
    assert blind_rating.objects("unasked_again") == ["canteen", "piggy bank", "quill"]


def test_the_last_list_takes_objects_the_engine_was_told_no_use_of(monkeypatch):
    """The canteen people had named uses for, of the quill it had read too little, and of the piggy bank the name is two words."""
    texts = dict(enumerate(["canteen", "piggy bank", "quill", "sock", "harp"], 1))
    known = SimpleNamespace(texts=texts, things=texts, cat=dict.fromkeys(texts, 6), conc=dict.fromkeys(texts, 5.0), noun=dict.fromkeys(texts, 1.0), find=lambda name: None,
                            served_by={"people": {1: {}}}, served=lambda source, i: range(29 if texts[i] == "quill" else 30))
    monkeypatch.setattr(blind_rating, "memory", lambda: known), monkeypatch.setattr(blind_rating, "handled", lambda: set(texts.values()))
    monkeypatch.setattr(blind_rating, "read_before", lambda part: {"sock"}), monkeypatch.setattr(blind_rating.count_turned, "uses", lambda part: [])
    monkeypatch.setitem(blind_rating.CONFIRMS, "unmet", (1, 8))
    assert blind_rating.objects("unmet") == ["harp"]


def test_the_share_of_likenesses_that_make_sense_is_taken_by_source(blind, monkeypatch):
    key = [line("The slow train is...", "a snail", "engine", blind_likes.THEIRS, thing="snail", sure=0.9), line("The slow train is...", "a hat", "engine", thing="hat", sure=0.7),
           line("The slow train is...", "a rocket", blind_likes.STRANGE, thing="rocket", sure=0.1)]
    blind("likes books", key, [(1, 2), (0, 2), (0, 1)], [(1, 1), (1, 3), (0, 1)])
    monkeypatch.setattr(blind_likes, "in_books", lambda part: ({"The slow train is..."}, {"snail"}))
    got = blind_likes.read("likes books")
    assert got["makes sense"]["engine"][:2] == [2, 0.75] and got["the engine minus"][blind_likes.STRANGE][0] == 0.75
    assert got["each rater tells people's things from those of another beginning"] == [1, 1]
    assert got["how sure the engine is of its ideas, minus how many make sense"][0] == pytest.approx(0.05)


def test_words_from_tables_without_a_licence_are_counted_and_not_written_down(blind, monkeypatch):
    """A beginning that no book holds is left out with all its lines, and so is a thing that only people said and no book holds."""
    key = [line("The slow train is...", "a snail", blind_likes.THEIRS, thing="snail", sure=0.9), line("The slow train is...", "a rocket", blind_likes.STRANGE, thing="rocket", sure=0.1),
           line("The slow train is...", "a hat", "engine", blind_likes.THEIRS, thing="hat", sure=0.7), line("The new shoe is...", "a snail", "engine", thing="snail", sure=0.8)]
    blind("likes books", key, [(1, 2)] * 4, [(1, 1)] * 4)
    monkeypatch.setattr(blind_likes, "memory", lambda: SimpleNamespace(texts={1: "slow", 2: "train", 3: "snail", 4: "new", 5: "shoe", 6: "rocket"}, ids={}))
    told = [cr_figures.Likeness("a book", 2, 1, 3, True), cr_figures.Likeness("similes_exams.csv", 5, 4, 6, True)]
    monkeypatch.setitem(blind_likes.PARTS, "likes books", lambda m: told)
    got = blind_likes.read("likes books")
    assert [row[1] for row in got["marks"]] == ["snail", "hat"] and got["lines left out of the marks below, their words are not free"] == 2
    assert got["lines"] == 4 and got["makes sense"]["engine"][:2] == [2, 1]


def test_raters_get_beginnings_of_different_qualities_that_are_about_no_person_and_were_not_rated(monkeypatch, tmp_path):
    """With each stands a thing somebody wrote for it and one that is out of another of the beginnings."""
    things = ["slow", "cold", "brave", "white", "train", "hand", "foot", "man", "snow", "snail", "stone", "ice", "lion", "milk", "turtle"]
    m = SimpleNamespace(texts=dict(enumerate(things)))
    wrote = [("slow", "train", "snail"), ("slow", "train", "turtle"), ("cold", "hand", "stone"), ("cold", "foot", "stone"), ("brave", "man", "lion"), ("white", "snow", "milk")]
    ids = {t: i for i, t in enumerate(things)}
    (tmp_path / "rated_likes.tsv").write_text("# marks\nwhite snow\tmilk 1\n", encoding="utf-8")
    monkeypatch.setattr(blind_likes, "RATED_LIKES", tmp_path / "rated_likes.tsv")
    monkeypatch.setattr(blind_likes, "memory", lambda: m)
    monkeypatch.setitem(blind_likes.PARTS, "likes books", lambda m: [cr_figures.Likeness("", ids[topic], ids[quality], ids[thing], True) for quality, topic, thing in wrote])
    got = blind_likes.beginnings("likes books")
    assert {quality for quality, _ in got} == {"slow", "cold"} and len(got) == 2  # nobody likens the man to a lion, and the snow had been rated
    for (quality, _), (right, strange) in got.items():
        assert (right in {"snail", "turtle"}, strange in {"snail", "turtle"}) == ((True, False) if quality == "slow" else (False, True))


def test_what_people_wrote_is_found_by_the_crowd_and_not_for_another_topic(monkeypatch):
    """One person's thing per beginning. The crowd says it half of the time, with the topic of another beginning never."""
    things = {"snail": 1, "rock": 2, "hat": 3}
    m = SimpleNamespace(texts={v: k for k, v in things.items()}, find=things.get)
    theirs = {("slow", "train"): [1], ("hard", "bread"): [2, 2]}
    monkeypatch.setattr(creative_fair, "memory", lambda: m)
    monkeypatch.setattr(creative_fair, "figures", lambda part: theirs)
    monkeypatch.setattr(creative_fair, "liked", lambda start: list(theirs[start]))
    monkeypatch.setattr(creative_fair, "likes", lambda job: collections.Counter({3: 5, **{t: 5 for t in theirs[job[0]]}} if job[1] == job[0][1] else {3: 10}))
    monkeypatch.setattr(creative_fair.liken, "nameable", lambda m: set(things.values()))
    monkeypatch.setattr(creative_fair, "tables", lambda quality, topic: dict.fromkeys(creative_fair.TABLES, {3: 1.0}))
    got = creative_fair.measure_figures(SimpleNamespace(map=map), "fresh")
    assert got["the crowd says it, two of the crowd agree"][0] == 0.5
    assert got["L4 the difference"][0] == 1.0 and set(got["L1 the crowd, more than"]) == {"with another topic", *creative_fair.TABLES}
    assert all(ahead[0] > 0.5 for ahead in got["L1 the crowd, more than"].values())


def test_a_beginning_is_held_against_the_topics_of_up_to_nine_others():
    starts = [("slow", f"topic {n}") for n in range(25)] + [("fast", "topic 3")]
    got = creative_fair.other_topics(starts)
    assert all(len(set(topics)) == 9 and s[1] not in topics for s, topics in got.items())
    assert creative_fair.other_topics(starts[:4])["slow", "topic 0"] == ["topic 1", "topic 2", "topic 3"]
    asked = creative_fair.asking(starts, True)
    assert {k: {(len(jobs), sum(people for *_, people in jobs)) for jobs in of.values()} for k, of in asked.items()} == {
        "crowd": {(1, creative_fair.CROWD)}, "with another topic": {(9, creative_fair.CROWD // 9 * 9)}, "without a topic": {(1, creative_fair.CROWD)}}
    many = creative_fair.asking([("slow", f"topic {n}") for n in range(creative_fair.MANY + 1)], False)
    assert {people for of in many.values() for jobs in of.values() for *_, people in jobs} == {creative_fair.FEWER, creative_fair.FEWER // 9}


def test_likenesses_without_marks_are_measured_by_what_people_said(monkeypatch):
    """Two beginnings, each with one thing that all people name. The crowd names it where the topic is its own."""
    things = {"snail": 1, "rock": 2, "hat": 3}
    m = SimpleNamespace(texts={v: k for k, v in things.items()}, find=things.get)
    told = {("slow", "train"): [((1,), "a snail", None)] * cr_abroad.LEAST, ("hard", "bread"): [((2,), "a rock", None)] * cr_abroad.LEAST}
    own = {start: answers[0][0][0] for start, answers in told.items()}
    monkeypatch.setattr(creative_fair, "memory", lambda: m)
    monkeypatch.setattr(creative_fair, "likened", lambda part: told)
    monkeypatch.setattr(creative_fair, "asked", lambda start: tuple(map(m.find, start)))
    monkeypatch.setattr(creative_fair, "liked", lambda start: [own[start]])
    monkeypatch.setattr(creative_fair, "likes", lambda job: collections.Counter({own[job[0]] if job[1] == job[0][1] else 3: job[2]}))
    monkeypatch.setattr(creative_fair.liken, "nameable", lambda m: set(things.values()))
    monkeypatch.setattr(creative_fair, "tables", lambda quality, topic: dict.fromkeys(creative_fair.TABLES, {3: 1.0}))
    got = creative_fair.measure_likes(SimpleNamespace(map=map), "unread")
    assert got["L1 likeness"]["crowd"][0] == 1 and got["L1 the crowd, more than"]["with another topic"][0] == 1
    assert got["L4 the difference"][0] == 1 and "marked answers" not in got


def test_the_crowd_is_held_against_every_list_with_an_answer_to_the_beginning(likeness_file, monkeypatch):
    m = Memory(likeness_file)
    monkeypatch.setattr(creative_fair, "memory", lambda: m)
    creative_fair.tables.cache_clear()
    got = {k: {m.texts[t] for t in shares} for k, shares in creative_fair.tables("slow", "train").items()}
    creative_fair.tables.cache_clear()
    assert got["makes"] == {"snail", "tram", "night train", "speed", "granny", "wetter"} and got["likened"] == {"anvil", "stone", "snail"}
    assert "snail" not in got["recalls"] and "tram" in got["recalls"] & got["known"] & got["texts"]


def test_the_thinker_is_held_against_things_picked_at_random_among_those_people_named(monkeypatch):
    """Ten things with the marks 0 to 9. The thinker has the three best, and one that nobody named."""
    cell, mark = ("dutch", "can"), lambda n: creative_crowd.Answer((n,), float(n), None)
    monkeypatch.setattr(creative_fair, "counted", lambda part: [cell])
    monkeypatch.setattr(creative_fair, "said", lambda part: {cell: [mark(n) for n in range(10)]})
    ahead = lambda *ideas: monkeypatch.setattr(creative_fair, "best", lambda object: list(ideas)) or creative_fair.measure_thinker(SimpleNamespace(map=map), "made up")
    got = ahead(7, 8, 9, 99)
    assert got["ideas people had, objects"] == [3, 1] and got["share of the ideas"] == 0.75
    assert got["U5 above any thing people named"][0] == pytest.approx(3.5 / statistics.stdev(range(10)))
    assert 0.004 < got["U5 as high by chance"] < 0.013  # one set of three in 120
    assert ahead(0, 1, 2)["U5 as high by chance"] == 1


def test_what_a_person_answers_lies_below_a_thing_picked_among_those_named(monkeypatch):
    """Of ten Dutch answers eight say what is marked 1, one what is marked 4 and one no thing. In Chinese nobody had the idea of the
    thinker that the Dutch had, but another one."""
    said = lambda *rows: [creative_crowd.Answer(things, float(mark), None) for things, mark in rows]
    parts = {("dutch, fresh", "can"): said(*[((1,), 1)] * 8, ((2,), 4), ((), 1)), ("chinese", "can"): said(((1,), 0), ((3,), 2), ((3,), 2)), ("polish", "cup"): said(((1,), 1), ((3,), 2))}
    monkeypatch.setattr(creative_fair, "counted", lambda part: list(parts))
    monkeypatch.setattr(creative_fair, "said", lambda part: parts)
    monkeypatch.setattr(creative_fair, "best", {"can": [2, 3], "cup": [2]}.get)
    got = creative_fair.measure_scale(SimpleNamespace(map=map), "scale")
    assert list(got) == ["all", "all but chinese", "chinese", "dutch"]  # nobody in Polish had the idea for a cup
    wide = statistics.stdev([1] * 9 + [4])
    keys = ("the thinker's ideas", "people's answers", "those that name a thing", "the thinker's ideas, more than people's answers")
    assert [got["dutch"][k][0] * wide for k in keys] == pytest.approx([1.5, 1.3 - 2.5, 12 / 9 - 2.5, 2.7]) and got["dutch"]["ideas people had, objects"] == [1, 1]
    assert got["all but chinese"] == got["dutch"] and got["all"]["ideas people had, objects"] == [2, 1]
    assert got["all"]["the thinker's ideas"][0] == pytest.approx((got["dutch"]["the thinker's ideas"][0] + got["chinese"]["the thinker's ideas"][0]) / 2)


def test_other_simulated_people_are_others_and_the_same_ones_each_time(memory_file, monkeypatch):
    m = Memory(memory_file)
    monkeypatch.setattr(creative_fair, "memory", lambda: m)
    monkeypatch.setattr(creative_fair, "CROWD", 40)
    first, second = creative_fair.voices("brick"), creative_fair.voices("brick", 1)
    assert creative_fair.crowd("brick") == collections.Counter(first) and first == creative_fair.voices("brick", 0)
    assert len(first) > 40 and second != first and second == creative_fair.voices("brick", 1) != creative_fair.voices("brick", 2)


def test_how_much_of_a_yardstick_is_the_draw_of_the_simulated_people(monkeypatch):
    """Half of the people make a hat (1) of the brick and half a boat (2). The crowd of U2 says both, but the boat late. The others say
    the hat only. Of the cup everybody makes a drum (3)."""
    people = {("english", "brick"): [(1,), (2,)] * 100, ("english", "cup"): [(3,)] * 100}
    says = {("brick", 0): [1] * 100 + [2] * 90, ("brick", 1): [1] * 190, ("brick", 2): [1] * 190} | {("cup", draw): [3] * 190 for draw in range(3)}
    monkeypatch.setattr(creative_fair, "naming", lambda part: people)
    monkeypatch.setattr(creative_fair, "counted", lambda part: list(people))
    monkeypatch.setattr(creative_fair, "voices", lambda object, draw: says[object, draw])
    monkeypatch.setattr(creative_fair, "OTHER", 2)
    monkeypatch.setattr(creative_fair, "HALF", 0.8)
    got = creative_fair.measure_draws(SimpleNamespace(map=map), "draws")
    whole, alike = got["as in U2"], got["on equal numbers"]
    brick = whole["by object, the crowd of U2 and the others: mean, least, most"]["brick"]
    assert brick[0] == 1 and brick[1:] == pytest.approx([0.5] * 3, abs=0.04) and whole["by object, the crowd of U2 and the others: mean, least, most"]["cup"] == [1] * 4
    assert whole["the crowd of U2"] == 1 and whole["others that reach it"] == 0 and whole["the others: mean, spread, least, most"][:2] == pytest.approx([(1 + brick[1]) / 2, 0])
    assert alike["the crowd of U2"] == pytest.approx(got["the others as one crowd"]) == pytest.approx((1 + brick[1]) / 2)  # a hundred answers, and so a hundred ideas


def test_the_marked_part_holds_what_nobody_had_read_beside_what_the_sixth_round_read(monkeypatch):
    answers = lambda mark: [creative_crowd.Answer((n,), mark, None) for n in range(cr_abroad.LEAST)]
    monkeypatch.setattr(creative_crowd, "memory", lambda: None)
    monkeypatch.setattr(cr_fresh, "said", lambda m: {("dutch", "can"): answers(1.0), ("students", "can"): answers(None), ("dutch", "brick"): answers(1.0)})
    monkeypatch.setattr(cr_fresh, "unread", lambda cell, m: cell[1] != "brick")
    monkeypatch.setattr(cr_unread, "said", lambda m: {("dutch", "can"): answers(1.0), ("dutch", "brick"): answers(3.0), ("english", "brick"): answers(None)})
    monkeypatch.setattr(cr_unread, "unread", lambda cell, m: cell[1] == "brick")
    monkeypatch.setattr(cr_left, "said", lambda m: {("english", "brick"): answers(4.0), ("english", "belt"): answers(5.0)})
    monkeypatch.setattr(cr_left, "unread", lambda cell, m: cell[1] == "brick")
    tenth = {("chinese", "tape"): answers(6.0), ("chinese", "belt"): answers(7.0)}
    monkeypatch.setitem(creative_crowd.NEW, "tenth", SimpleNamespace(said=lambda m: tenth, unread=lambda cell, m: cell[1] == "tape"))
    monkeypatch.setitem(creative_crowd.NEW, "eleventh", SimpleNamespace(said=lambda m: {("english", "frisbee"): answers(8.0), ("english", "hanger"): answers(None)}, unread=lambda cell, m: True))
    monkeypatch.setitem(creative_crowd.NEW, "control", SimpleNamespace(said=lambda m: {("english", "tape"): answers(None)}, unread=lambda cell, m: True))
    monkeypatch.setattr(cr_abroad, "said", lambda m, confirming: {("dutch", "can"): answers(2.0)} if confirming else {})
    creative_crowd.said.cache_clear()
    try:
        marked, unheard = ({cell: a[0].mark for cell, a in creative_crowd.said(part).items()} for part in ("marked", "unheard"))
    finally:
        creative_crowd.said.cache_clear()
    assert marked == {("dutch", "can"): 2.0, ("dutch, fresh", "can"): 1.0, ("dutch, unread", "brick"): 3.0, ("english, left", "brick"): 4.0, ("chinese, tenth", "tape"): 6.0, ("english, eleventh", "frisbee"): 8.0}
    assert unheard == {("english, left", "brick"): 4.0, ("chinese, tenth", "tape"): 6.0, ("english, eleventh", "frisbee"): 8.0}  # since the ninth round's thinker was made


def test_the_ways_of_made_up_lists_are_found_from_how_likely_each_brings_each_thing():
    """Three ways that bring ten things each with different chances. Drawn anew for every idea, or gone on with every other time."""
    np = pytest.importorskip("numpy")
    import creative_settings

    brings = np.array([[5, 5, 5, 1, 1, 1, 1, 1, 1, 1], [1, 1, 1, 5, 5, 5, 1, 1, 1, 1], [1, 1, 1, 1, 1, 1, 5, 5, 5, 5]], float)
    brings /= brings.sum(1, keepdims=True)
    often = [0.5, 0.3, 0.2]
    for sticks in (0.0, 0.5):
        rng, lists = random.Random(1), []
        for _ in range(3000):
            line, way = [], None
            for _ in range(rng.randint(2, 7)):
                if way is None or rng.random() >= sticks:
                    way = rng.choices(range(3), often)[0]
                line.append(brings[:, rng.choices(range(10), brings[way])[0]])
            lists.append(np.array(line))
        shares, first, again, chance = creative_settings.taken(lists)
        assert list(shares) == pytest.approx(often, abs=0.03) and chance == pytest.approx(0.38, abs=0.02)
        assert list(first) == pytest.approx(often, abs=0.05)
        assert again == pytest.approx(sticks + (1 - sticks) * 0.38, abs=0.04)


def test_what_a_stage_gives_is_taken_object_by_object_and_marks_only_where_there_are_any(monkeypatch):
    """Nobody marked anything for the box. Without the switch nothing marked is said of the brick, so the hat alone tells what was lost."""
    cells = [("english", "box"), ("english", "brick"), ("english", "hat")]
    marks = {("brick", "nothing"): 3.0, ("hat", "nothing"): 2.0, ("brick", "value"): 1.0, ("hat", "value"): 1.0, ("hat", "switch"): 0.5}
    monkeypatch.setattr(creative_crowd, "counted", lambda part: cells)
    monkeypatch.setattr(creative_crowd, "said", lambda part: {c: c[1] for c in cells})
    monkeypatch.setattr(creative_crowd, "two_minutes", lambda job: job[1])
    monkeypatch.setattr(creative_crowd, "gifts", lambda cut, object: {"overlap": 0.5, "had": 0.25} | ({"mark": marks[object, cut]} if (object, cut) in marks else {}))
    got = creative_crowd.measure_stages(SimpleNamespace(map=map), "made up")
    assert (got["objects"], got["objects with marks"]) == (3, 2)
    assert got["I3 mark lost without value"]["mean"] == 1.5 and got["I3 mark lost without value"]["objects, above 0"] == [2, 2]
    assert got["I3 mark lost without switch"]["mean"] == 1.5 and got["I3 mark lost without switch"]["objects, above 0"] == [1, 1]
    marks.clear()
    assert "I3 mark lost without value" not in creative_crowd.measure_stages(SimpleNamespace(map=map), "made up")


def test_the_two_readings_are_asked_of_the_blind_lists_objects_where_people_answered_about_few(monkeypatch, tmp_path):
    (listed := tmp_path / "blind" / "unasked").mkdir(parents=True)
    (listed / "key.json").write_text(json.dumps([{"object": "mast"}, {"object": "crib"}, {"object": "mast"}]), encoding="utf-8")
    monkeypatch.setattr(cr_data, "SRC", tmp_path)
    monkeypatch.setattr(creative_crowd, "counted", lambda part: [("english", "brick"), ("polish", "brick")])
    monkeypatch.setattr(creative_crowd, "minute", lambda job: [[(0.5, 1.0)] * (2 if job[1] else 3)])
    asked = lambda part: creative_crowd.measure_readings(SimpleNamespace(map=map), part)
    assert asked("fresh")["objects"] == 1
    assert asked("left")["objects"] == asked("tenth")["objects"] == 3
    assert asked("left")["K fewer, ideas left"] == pytest.approx([2 / 3] * 3, abs=1e-4)


def test_the_interval_over_objects_is_as_wide_as_the_objects_differ():
    """Fifty lists each, alike within an object. Over lists the interval is narrow, over objects it reaches from one to the other."""
    brick, hat = [1.0] * 50, [0.0] * 50
    assert creative_fair.anew([brick, hat], statistics.fmean) == [0.5, 0.0, 1.0]
    low, high = creative_fair.interval(brick + hat, statistics.fmean)[1:]
    assert 0.35 < low < 0.5 < high < 0.65


def test_simulated_people_write_as_much_for_every_object_as_people_do(monkeypatch):
    """People's ideas get no more original, those of simulated people do so by 1 each."""
    m = SimpleNamespace(ids={"a": 1, "b": 2, "c": 3}, find=lambda name: name, near=lambda a, b: 0.0)
    line = lambda *things: [(k, t, None) for k, t in enumerate(things, 1)]
    monkeypatch.setattr(creative_fair, "memory", lambda: m)
    monkeypatch.setattr(creative_fair, "written", lambda part: {("brick", "x"): line(1, 2, 3), ("brick", "y"): line(1, 2, 3), ("hat", "x"): line(1, 2, 3), ("hat", "y"): line(1, None)})
    monkeypatch.setattr(creative_fair.uses, "new", lambda m, object, thing: 0.0)
    monkeypatch.setattr(creative_fair.uses, "imagine", lambda m, object, mind, time, rng, enough: [SimpleNamespace(thing=t, new=k) for k, t in enumerate("abc"[:enough])])
    got = creative_fair.measure_order(SimpleNamespace(map=map), "made up")
    assert got["lists by object"] == {"brick": 2, "hat": 2}
    o1 = got["O1 change with every idea"]
    assert o1["people, the engine's estimate"] == {"over objects": [0, 0, 0], "over lists": [0, 0, 0], "objects, lists": [2, 3], "by object": {"brick": 0, "hat": 0}}
    assert o1["simulated people, the engine's estimate"] == {"over objects": [1, 1, 1], "over lists": [1, 1, 1], "objects, lists": [2, 60], "by object": {"brick": 1, "hat": 1}}


def test_simulated_lists_are_also_held_against_people_s_at_the_places_where_these_named_a_thing(monkeypatch):
    """Of four answers the second named no thing. The ideas of simulated people are worth 1, 4, 9 and 16: the first three in a
    row rise by 4 a place, those at the first, third and fourth place by less than five."""
    m = SimpleNamespace(ids=dict(zip("abcd", range(1, 5))), find=lambda name: name, near=lambda a, b: 0.0)
    monkeypatch.setattr(creative_fair, "memory", lambda: m)
    monkeypatch.setattr(creative_fair, "written", lambda part: {("brick", "x"): [(1, 1, None), (2, None, None), (3, 2, None), (4, 3, None)]})
    monkeypatch.setattr(creative_fair.uses, "new", lambda m, object, thing: 0.0)
    monkeypatch.setattr(creative_fair.uses, "imagine", lambda m, object, mind, time, rng, enough: [SimpleNamespace(thing=t, new=k * k) for k, t in enumerate("abcd"[:enough], 1)])
    o1 = creative_fair.measure_order(SimpleNamespace(map=map), "made up")["O1 change with every idea"]
    assert o1["simulated people, the engine's estimate"]["over lists"][0] == pytest.approx(4)
    there = [(1, 1), (3, 9), (4, 16)]
    x, y = (statistics.fmean(v) for v in zip(*there))
    assert o1["simulated people at people's places, the engine's estimate"]["over lists"][0] == pytest.approx(sum((a - x) * (b - y) for a, b in there) / sum((a - x) ** 2 for a, _ in there), abs=1e-4)


def test_an_older_engine_writes_as_many_lists_with_the_same_luck(monkeypatch):
    m = SimpleNamespace(ids=dict(zip("abcd", range(1, 5))), find=lambda name: name)
    monkeypatch.setattr(creative_fair, "memory", lambda: m), monkeypatch.setattr(creative_before, "remembered", lambda path: m)
    drawn = lambda m, object, mind, time, rng, enough: [SimpleNamespace(thing=rng.choice("abcd"), new=mind.gain + rng.random()) for _ in range(enough)]
    monkeypatch.setattr(creative_fair.uses, "imagine", drawn)
    places = ((1, 2, 3), (1, 3, 5), (1, 1, 2))  # in one set of lists some numbers stand twice
    lists = creative_before.speak("", ("wrote", ["brick", places], 20, 10 * creative_fair.MINUTE, 0))
    assert [[(k, m.ids[t], new) for k, (t, new) in enumerate(line, 1)] for line in lists] == creative_fair.wrote(("brick", places))
    assert [len(line) for line in lists[:3]] == [3, 5, 3]


def test_who_does_not_act_had_been_read_and_the_others_not(tmp_path, monkeypatch):
    head = [cr_tenth.GROUP, "Participant ID", *(o.capitalize() for o in cr_tenth.OBJECTS)]
    rows = [["1", "7", "a hat\n\n- a boat.\n"], ["2", "8", "a dog, a cap, a wall"], ["3", "9", "a dog, a cap"]]
    with open(tmp_path / "actors.csv", "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([head, *([*row, *[""] * 9] for row in rows)])
    monkeypatch.setattr(cr_tenth, "SRC", tmp_path)
    told = lambda control: [(x.object, x.person, x.place, x.answer) for x in cr_tenth.actors(control)]
    assert told(True) == [("book", "7", 1, "a hat"), ("book", "7", 2, "a boat")]
    assert told(False) == [("book", "8", 1, "a dog"), ("book", "8", 2, "a cap"), ("book", "8", 3, "a wall"), ("book", "9", 1, "a dog, a cap")]


def test_answers_of_the_chinese_study_come_in_their_order_with_the_marks_of_their_idea(tmp_path, monkeypatch):
    """The second answer was counted as the same idea as the first of the other person. A rater who gave no mark does not count."""
    files = {
        "responses": "original_answer_id,participant_id,task_id,response_text,idea_id\n12,a,AUT2,second,i1\n11,a,AUT2,first,i2\n13,b,AUT2,third,i1\n14,b,OTHER,none of these,i3\n",
        "human_ratings": "idea_id,dimension,rating\ni1,originality,2\ni1,originality,4\ni1,originality,NA\ni1,usefulness,5\ni2,originality,1\n",
    }
    with zipfile.ZipFile(tmp_path / "raters.zip", "w") as z:
        for name, text in files.items():
            z.writestr(f"Creativity_Study/data/{name}.csv", text)
    monkeypatch.setattr(cr_tenth, "SRC", tmp_path)
    assert [(x.asked, x.object, x.person, x.place, x.answer, x.mark) for x in cr_tenth.chinese()] == [("chinese", "bottle", "a", 1, "first", 1), ("chinese", "bottle", "a", 2, "second", 3), ("chinese", "bottle", "b", 1, "third", 3)]


@pytest.fixture
def eleventh(tmp_path, monkeypatch):
    """A few made-up answers in each of the files of the eleventh round."""
    monkeypatch.setattr(cr_eleventh, "SRC", tmp_path)
    box = "ResearchBox 568/Data/"
    files = {
        box + "study1_judgeA.csv": "Group.Number,Idea.Number,ideas,novelA,funcA\n10,1,a hat,1,7\n2,2,2. a boat,3,?\n2,1,1) a dish,5,3\n",
        box + "study1_judgeB.csv": "Group.Number,Idea.Number,ideas,novelB,funcB\n2,1,1) a dish,?,5\n2,2,2. a boat,4,1\n10,1,a hat,2,7\n",
        box + "all_ideas.csv": "Group.Number,Group.Size,idea,Idea.Number\n7,2,plate,1\n7,2,\"hat, small\",2\n8,4,plate,1\n",
        box + "judgeA.csv": 'idea,count,create_a,func_a\nplate,2,1,7\n"hat, small",1,4,2\n',
        box + "judgeB.csv": 'idea,count,create_b,func_b\nplate,2,2,5\n"hat, small",1,7,?\n',
        box + "study2_judgeA_novel.csv": "ideas,novelA\npillow,1\ndress,6\n",  # this judge left one out
        box + "study2_judgeB_novel.csv": "ideas,novelB\npillow,2\ndress,5\nstamp,?\n",
        box + "study2_judgeA_func.csv": "ideas,funcA\npillow,7\ndress,3\nstamp,4\n",
        box + "study2_judgeB_func.csv": "ideas,funcB\npillow,6\ndress,1\nstamp,4\n,\n",
    }
    for archive, these in {"pairs.zip": files, "wrap.zip": {"ResearchBox 282/ Data/study2_ideas.csv": "Group.Number,idea_1,idea_2,idea_3\n31,pillow,stamp,NA\n32,dress,,NA\n"}}.items():
        with zipfile.ZipFile(tmp_path / archive, "w") as z:
            for name, text in these.items():
                z.writestr(name, text)
    (tmp_path / "children.tsv").write_text("child\tplace\tanswer\n" + "".join(f"{n} 1\t{k}\t{a}\n" for n in range(9) for k, a in ((1, "kubek"), (2, "but"))), encoding="utf-8")
    monkeypatch.setattr(cr_data, "table", lambda path: [{"resp_ID": path.stem[-1], "1_Q9": "hook", "2_Q9": "", "3_Q9": "3. antenna"}])
    cr_eleventh.new.cache_clear(), cr_eleventh.alone.cache_clear()
    yield
    cr_eleventh.new.cache_clear(), cr_eleventh.alone.cache_clear()


def test_every_judge_of_the_pairs_ideas_counts_the_same_and_a_question_mark_is_no_mark(eleventh):
    dish, boat, hat = cr_eleventh.pairs()
    assert [(x.person, x.place, x.answer) for x in (dish, boat, hat)] == [("pair 2", 1, "a dish"), ("pair 2", 2, "a boat"), ("pair 10", 1, "a hat")]
    assert dish.mark == pytest.approx(1)  # (5 - 3) / 2, the other judge gave none
    assert boat.mark == pytest.approx((0 + 1 / math.sqrt(2)) / 2) and hat.mark == pytest.approx((-1 - 1 / math.sqrt(2)) / 2)
    assert (dish.useful, boat.useful, hat.useful) == (4, 1, 7)


def test_an_idea_that_several_groups_wrote_has_the_marks_it_got_once(eleventh):
    plate, small, again = cr_eleventh.groups()
    assert [(x.person, x.place, x.answer) for x in (plate, small, again)] == [("group 7", 1, "plate"), ("group 7", 2, "hat, small"), ("group 8", 1, "plate")]
    assert plate.mark == again.mark < 0 < small.mark and (plate.useful, small.useful) == (6, 2)
    pillow, stamp, dress = cr_eleventh.wrap()
    assert [(x.object, x.person, x.place, x.answer) for x in (pillow, stamp, dress)] == [("bubble wrap", "pair 31", 1, "pillow"), ("bubble wrap", "pair 31", 2, "stamp"), ("bubble wrap", "pair 32", 1, "dress")]
    assert pillow.mark < 0 < dress.mark and stamp.mark is None and stamp.useful == 4


def test_only_who_wrote_alone_counts_for_the_order_and_no_more_children_than_grown_ups(eleventh):
    assert collections.Counter(x.object for x in cr_eleventh.new()) == {"frisbee": 6, "bubble wrap": 3, "hanger": 6, "can": 18}
    alone = cr_eleventh.alone()
    assert [(x.person, x.place, x.answer) for x in alone if x.object == "hanger"][:2] == [("1 1", 1, "hook"), ("1 1", 3, "antenna")]
    assert {x.object for x in alone} == {"hanger", "can"} and len({x.person for x in alone if x.object == "can"}) == len({x.person for x in alone if x.object == "hanger"}) == 3
    assert alone == cr_eleventh.alone.__wrapped__()  # the same children every time


def test_the_marks_of_a_list_tell_whether_ideas_get_better_when_others_wrote_without_marks(monkeypatch):
    """Two studies asked about the brick, and only one of them had raters, who gave every answer one more than the last."""
    monkeypatch.setattr(creative_fair, "memory", lambda: SimpleNamespace(ids={"a": 1}, find=lambda name: name, near=lambda a, b: 0.0))
    monkeypatch.setattr(creative_fair, "written", lambda part: {("brick", "marked"): [(1, 1, 1.0), (2, 2, 2.0), (3, 3, None), (4, 4, 4.0)], ("brick", "not"): [(1, 1, None), (2, 2, None), (3, 3, None)]})
    monkeypatch.setattr(creative_fair.uses, "new", lambda m, object, thing: 0.0)
    monkeypatch.setattr(creative_fair.uses, "imagine", lambda m, object, mind, time, rng, enough: [SimpleNamespace(thing="a", new=0.0)] * enough)
    got = creative_fair.measure_order(SimpleNamespace(map=map), "made up")["O1 change with every idea"]["people, marks"]
    assert got["objects, lists"] == [1, 1] and got["over lists"][0] == pytest.approx(1 / statistics.stdev([1, 2, 4]))


class Nouns:
    """A memory of sixty made-up nouns, each of which reminds of the next."""

    def __init__(self):
        rng = random.Random(1)
        self.texts = {i: f"w{i}" for i in range(1, 61)}
        self.reminders = {i: 1 / i for i in self.texts}
        self.conc = self.noun = dict.fromkeys(self.texts, 5.0)
        ways = {i: [rng.gauss(0, 1) for _ in range(6)] for i in self.texts}
        self.meaning = {i: [x / math.hypot(*v) for x in v] for i, v in ways.items()}

    def vector(self, i):
        return self.meaning[i]

    def near(self, a, b):
        return math.sumprod(self.meaning[a], self.meaning[b])

    def out(self, kind, a):
        return {a % 60 + 1: 0.3}


def test_the_fast_twin_that_learns_the_population_says_what_the_brain_says(monkeypatch):
    """It draws by another generator, so only how often it says something can be held against the brain."""
    pytest.importorskip("numpy")
    import creative_settings

    nouns, setting = Nouns(), {"GAIN": 1.5, "GAIN_SPREAD": 0.2, "REACH": 2.0, "REACH_SPREAD": 0.6, "WIDER": 0.4, "PULL": 20.0}
    monkeypatch.setattr(creative_settings, "memory", lambda: nouns)
    creative_settings.nouns.cache_clear(), creative_settings.leads.cache_clear()
    for name, x in setting.items():
        monkeypatch.setattr(think if name in ("WIDER", "PULL") else people, name, x)
    twin, brain = [creative_settings.ten_words((tuple(setting.values()), n)) for n in range(3000)], []
    for n in range(3000):
        rng = random.Random(f"ten {n}")
        brain.append([int(w[1:]) for w in apart.name(nouns, people.person(rng), rng=rng)])
    creative_settings.nouns.cache_clear(), creative_settings.leads.cache_clear()
    shows = [
        lambda ls: creative_crowd.twice(collections.Counter(l[0] for l in ls)), lambda ls: creative_crowd.twice(collections.Counter(l[4] for l in ls)),
        lambda ls: statistics.fmean(b == a % 60 + 1 for l in ls for a, b in zip(l, l[1:])), lambda ls: statistics.fmean(1 - nouns.near(a, b) for l in ls for a, b in zip(l, l[1:])),
    ]
    assert [show(twin) for show in shows] == pytest.approx([show(brain) for show in shows], rel=0.08)
    assert shows[0](brain) > 1.5 * shows[1](brain)


@pytest.fixture
def useful(monkeypatch):
    """Four things by number that a made-up memory knows. What works and what is new the engine is told here."""
    words = {w: n for n, w in enumerate("hat boat drum brick frisbee".split(), 1)}
    works, new = {1: 0.9, 2: 0.02, 3: 0.8}, {1: 0.4, 2: 0.9, 3: 0.6}
    m = SimpleNamespace(find=words.get, ids=words, texts={n: w for w, n in words.items()}, freq=dict.fromkeys(words.values(), 1.0), near=lambda a, b: 0.0)
    monkeypatch.setattr(creative_useful, "memory", lambda: m)
    monkeypatch.setattr(creative_useful, "called", lambda object, m: object)
    monkeypatch.setattr(cr_fresh, "names", lambda answer, object, m: tuple(words[w] for w in answer.split() if w in words))
    monkeypatch.setattr(creative_useful.uses, "itself", lambda m, object, thing: object == thing)
    odds = {thing: math.log(x / (1 - x)) for thing, x in works.items()}
    for name, told in {"works": works, "odds": odds, "sure": works, "original": new, "new": new}.items():
        monkeypatch.setattr(creative_useful.uses, name, lambda m, object, thing, told=told: told[thing])
    monkeypatch.setattr(creative_useful.uses, "beforehand", lambda m, thing: 0.0)
    return words


def marked(things, useful, new, good):
    return creative_useful.Marked(things, useful, new, good, good)


@pytest.mark.parametrize("object, good", [("brick", [True, False, False, False]), ("frisbee", [False, False, False, False])])
def test_an_answer_is_good_when_it_has_the_middle_of_the_scale_for_use_and_is_more_original_than_the_mean(useful, object, good):
    """Useful and original, useful and not original, original and of little use, and no use at all. Of the last one nobody knows how
    original it is. The marks for a frisbee go up to 7, so that 3 is below their middle."""
    given = [("a hat", 1.0, 3.0), ("a boat", -1.0, 5.0), ("a brick or a hat", 1.0, 2.0), ("nonsense", None, 0.0), ("a drum", None, 4.5)]
    got = creative_useful.on_one_scale(("english", object), [cr_fresh.Given("english", object, "p", n, *x) for n, x in enumerate(given, 1)])
    assert [a.good for a in got] == good and [a.above for a in got] == [True, False, False, False]
    assert [a.things for a in got] == [(1,), (2,), (1,) if object == "brick" else (4, 1), ()]  # the brick itself is no use of a brick
    assert got[3].new is None and got[0].new == pytest.approx(0.5**0.5) and got[1].useful == pytest.approx(2.1 / statistics.pstdev([3, 5, 2, 0, 4.5]))


def test_every_thing_counts_the_same_however_many_name_it(useful):
    named = creative_useful.by_thing([marked((1,), 0.0, 1.0, True), marked((1,), 0.0, None, False), marked((1, 2), 1.0, 2.0, True)])
    assert {t: len(got) for t, got in named.items()} == {1: 3, 2: 1}
    assert creative_useful.over(named, named, "good") == pytest.approx((2 / 3 + 1) / 2) and creative_useful.over([1], named, "new") == 1.5


def test_the_thinker_picks_from_what_people_named_and_either_question_can_be_left_out(useful):
    """The boat is worth too little to be said. Without one of the questions there are as many picks and no more."""
    assert creative_useful.pick(("brick", (1, 2, 3))) == {
        "the thinker": [3, 1], "without asking whether it works": [2, 3], "without asking whether it is new": [1, 3],
    }
    assert set(map(len, creative_useful.pick(("brick", (2,))).values())) == {0}


def test_what_the_thinker_picks_and_what_it_says_itself_is_held_against_all_that_people_named(useful, monkeypatch):
    """The drum is good, the hat in one answer of two, the boat is not. The thinker says a drum and something nobody said."""
    given = {("english", "brick"): [marked((3,), 1.0, 1.0, True), marked((1,), 0.0, 1.0, True), marked((1,), 0.0, -1.0, False), marked((2,), -1.0, -1.0, False)]}
    where = {c: creative_useful.by_thing(theirs) for c, theirs in given.items()}
    pool = SimpleNamespace(map=map)
    ahead = creative_useful.measure_picks(pool, where, given)["W2 the thinker's picks are good more often than"]
    assert {k: v[0] for k, v in ahead.items()} == pytest.approx({"without asking whether it works": 0.25, "without asking whether it is new": 0, "all things people named": 0.25, "a person's answer": 0.25})
    monkeypatch.setattr(creative_useful, "best", lambda object: [3, 5])
    own = creative_useful.measure_own(pool, where, given)
    assert own["ideas people had, objects"] == [1, 1] and own["W3 good more often than what people named"][0] == own["than a person's answer"][0] == 0.5
    assert own["ideas"] == {"english brick": [["drum", 1, 1.0, 1.0, 1.0]]}


def test_the_judge_agrees_with_people_within_every_object(useful):
    """That one object is more useful than another tells nothing."""
    where = {
        ("english", "brick"): {1: [marked((1,), 5.0, 0.0, False)], 3: [marked((3,), 4.0, 0.0, False)], 2: [marked((2,), 3.0, 0.0, False)]},
        ("dutch", "brick"): {1: [marked((1,), -5.0, 0.0, False)], 3: [marked((3,), -4.0, 0.0, False)], 2: [marked((2,), -3.0, 0.0, False)]},
    }
    assert creative_useful.measure_judge({c: where[c] for c in list(where)[:1]})["W1 agreement with people about use"]["the engine"][0] > 0.7
    assert creative_useful.measure_judge(where)["W1 agreement with people about use"]["the engine"][0] == pytest.approx(0)


def test_what_two_raters_say_of_a_thing_is_taken_from_all_lists_but_those_of_likenesses(useful, blind, monkeypatch):
    blind("one", [line("brick", "a hat", "thinker"), line("brick", "a boat", "people")], [(1, 3), (0, 2)], [(1, 4), (1, 3)])
    blind("two", [line("brick", "make a hat", "thinker")], [(0, 3)], [(0, 3)])
    blind("likes one", [line("brick", "a drum", "thinker")], [(1, 3)], [(1, 3)])
    assert creative_useful.heard() == {("brick", 1): 0.5, ("brick", 2): 0.5}


def test_the_eleven_objects_are_read_once(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(creative_useful, "OUT", tmp_path)
    monkeypatch.setattr(creative_useful, "answers", lambda confirm: pytest.fail("read again"))
    (tmp_path / "useful.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["creative_useful.py", "--confirm"])
    assert creative_useful.main() == 1 and "already read once" in capsys.readouterr().err


def test_what_is_measured_once_more_goes_into_a_file_of_its_own(tmp_path, monkeypatch):
    """With the engine as it is now. What a reading found stays, and so does what was measured once more of the others."""
    for bench in (creative_fair, creative_useful, creative_alike):
        monkeypatch.setattr(bench, "OUT", tmp_path)
    monkeypatch.setitem(creative_fair.PARTS, "lists", (("order", "uses"), "lists.json"))
    read = {name: tmp_path / f"{name}.json" for name in ("useful", "alike", "lists", "again")}
    read["useful"].write_text('"the twelfth"', encoding="utf-8"), read["alike"].write_text('"the thirteenth"', encoding="utf-8"), read["lists"].write_text('{"order": "the eleventh"}', encoding="utf-8")
    monkeypatch.setitem(creative_fair.MEASURES, "order", lambda pool, part: {"rise": 1.0}), monkeypatch.setitem(creative_fair.MEASURES, "uses", lambda pool, part: {"part": 0.5})
    monkeypatch.setattr(creative_useful, "answers", lambda others: {("english", "hat"): []} if others else pytest.fail("the first four")), monkeypatch.setattr(creative_useful, "measure_judge", lambda where: {"r": 0.1})
    monkeypatch.setattr(creative_useful, "measure_picks", lambda *_: {"good": 0.2, "ideas": "of people"}), monkeypatch.setattr(creative_useful, "measure_own", lambda *_: {"good": 0.3, "ideas": "of people"})
    monkeypatch.setattr(creative_alike, "measure", lambda pool, names: {"known": {"off": 0.4}} if names == creative_alike.UNREAD else pytest.fail("the first ones"))
    for bench, args in ((creative_fair, ["order", "--part", "lists"]), (creative_useful, []), (creative_alike, []), (creative_fair, ["uses", "--part", "lists"]), (creative_fair, ["order", "--part", "lists"])):
        monkeypatch.setattr(sys, "argv", ["bench", *args, "--now"])
        assert bench.main() == 0
    again = json.loads(read["again"].read_text(encoding="utf-8"))
    assert again.pop("useful") == {"answers, those that name a thing, things": {"english hat": [0, 0, 0]}, "judge": {"r": 0.1}, "picks": {"good": 0.2}, "own": {"good": 0.3}}
    assert again == {"lists": {"order": {"rise": 1.0}, "uses": {"part": 0.5}}, "alike": {"known": {"off": 0.4}}}
    assert [json.loads(read[name].read_text(encoding="utf-8")) for name in ("useful", "alike", "lists")] == ["the twelfth", "the thirteenth", {"order": "the eleventh"}]


def test_marks_for_use_are_read_from_every_set_and_the_first_four_objects_stay_apart(useful, monkeypatch):
    one = lambda asked, object, useful: [cr_fresh.Given(asked, object, "p", n, "a hat", n, useful) for n in (1, 2)]
    monkeypatch.setattr(cr_fresh, "given", lambda: (*one("dutch", "hat", 4.0), *one("students", "drum", None)))
    monkeypatch.setattr(cr_unread, "given", lambda: one("dutch", "brick", 4.0))
    monkeypatch.setattr(cr_tenth, "chinese", lambda: one("chinese", "boat", 4.0)), monkeypatch.setattr(cr_eleventh, "wrap", lambda: one("english", "drum", 4.0))
    monkeypatch.setattr(cr_eleventh, "pairs", lambda: one("english", "frisbee", 4.0)), monkeypatch.setattr(cr_eleventh, "groups", lambda: one("english", "frisbee", 4.0))
    monkeypatch.setattr(creative_useful, "on_one_scale", lambda cell, given: len(given))
    assert creative_useful.answers(False) == {("dutch", "brick"): 2}
    assert creative_useful.answers(True) == {("chinese", "boat"): 2, ("dutch", "hat"): 2, ("english", "drum"): 2, ("english", "frisbee"): 4}


def test_a_thing_is_worth_what_the_marked_answers_that_name_it_are_worth():
    """The hat (1) was named by two and one of them had no mark for originality, the boat (2) by one. An answer that can mean two things
    means the one that was named."""
    named = {1: [marked((1,), 1.0, 0.5, True), marked((1,), 3.0, None, False)], 2: [marked((2,), -1.0, 1.5, False)]}
    useful, original, good, known, both = creative_alike.by_marks([(9, 1), (1,), (2, 1), (8,)], named)
    assert (useful, known) == (1.0, 0.75) and original == pytest.approx(2.5 / 3) and good == pytest.approx(1 / 3) and both == pytest.approx(0.25)
    assert creative_alike.by_marks([(8,), (9,)], named) == [None, None, None, 0, 0]  # nobody knows what these are worth, and none is known to be good
    assert creative_alike.columns([[1.0, None, None], [3.0, 5.0, None]]) == [2.0, 5.0, None] and creative_alike.off([None, 1.0], [[2.0, 3.0], [2.0, 5.0]]) == [None, -3.0]


def test_a_group_is_held_against_the_others_object_by_object():
    """The brick was marked by two studies and counts as much as the hat. Who spoke about one object only is one of the others there,
    but does not tell how far apart groups are."""
    rows = lambda **groups: {g: [x] * 5 for g, x in groups.items()}
    people = {("s", "brick"): rows(x=1, y=3, w=5, z=7), ("t", "brick"): rows(x=2, y=2, w=2), ("s", "hat"): rows(x=0, y=3, w=6)}
    beside = {("s", "brick"): rows(simulated=5), ("t", "brick"): rows(simulated=3), ("s", "hat"): rows(simulated=3)}
    got = creative_alike.held(people, beside)
    assert list(got) == list(creative_alike.MEASURES) and got["useful"] == got["known and good"]
    assert got["useful"]["groups"] == pytest.approx({"x": -3.25, "y": -1 / 3, "w": 31 / 12}) and got["useful"]["beside people"] == {"simulated": 0.5}
    assert got["useful"]["lowest and highest group"] == pytest.approx([-3.25, 31 / 12]) and got["useful"]["one more group of people"][1] == pytest.approx(4.303 * 35 / 12)


def test_simulated_people_name_as_many_things_as_those_they_stand_beside(memory_file, monkeypatch):
    m = Memory(memory_file)
    monkeypatch.setattr(creative_alike, "memory", lambda: m), monkeypatch.setattr(creative_alike, "CROWD", 30)
    says = lambda *lengths, cut="nothing": creative_alike.simulated(("brick", lengths, cut))
    assert (len(says(1)), len(says(2)), says(0)) == (30, 60, []) and 0 < len(says(0, 1)) < 30
    assert says(2) == says(2) and all(m.ids["brick"] not in things for things in says(2)) and says(2, cut="judge") != says(2)


@pytest.fixture
def alike(monkeypatch):
    """Two Dutch studies of a brick, of which each rater's file holds the same answers, and what the other groups said."""
    words = {"a hat": 1, "a boat": 2, "a drum": 3, "half a brick": "brick"}
    monkeypatch.setattr(creative_alike, "memory", lambda: SimpleNamespace(find=lambda name: name)), monkeypatch.setattr(creative_alike, "called", lambda object, m: object)
    monkeypatch.setattr(creative_alike.uses, "itself", lambda m, object, thing: object == thing)
    monkeypatch.setattr(cr_fresh, "names", lambda answer, object, m: (words[answer],) if answer in words else ())
    monkeypatch.setattr(creative_alike, "FIRST", ("brick",)), monkeypatch.setattr(creative_alike, "DUTCH", {"one": ("brick",), "two": ("brick",)}), monkeypatch.setattr(creative_alike, "LEAST", 2)
    given = lambda asked, *rows: [cr_fresh.Given(asked, object, person, n, answer, 0.5, use) for n, (object, person, answer, use) in enumerate(rows, 1)]
    files = {"one": given("dutch", ("brick", "a", "a hat", 4.0), ("brick", "a", "a boat", None), ("brick", "b", "nothing", 1.0)), "two": given("dutch", ("brick", "c", "a drum", 3.0))}
    asked = []
    monkeypatch.setattr(cr_fresh, "scored", lambda who, *names: asked.append(names) or files[names[0].split("_")[1]])
    monkeypatch.setattr(cr_fresh, "given", lambda: given("english", ("brick", "d", "a hat", 2.0), ("brick", "d", "half a brick", 1.0), ("brick", "d", "a drum", 5.0)) + given("dutch", ("belt", "e", "a hat", 2.0)))
    monkeypatch.setattr(cr_unread, "given", lambda: given("english", ("brick", "muse 1", "a hat", None), ("brick", "prolific 1", "a hat", None), ("brick", "prolific 2", "a hat", None), ("shoe", "prolific 2", "a hat", None)))
    monkeypatch.setattr(cr_tenth, "new", lambda: given("chinese", ("brick", "f", "a hat", None))), monkeypatch.setattr(cr_tenth, "old", tuple)
    creative_alike.groups.cache_clear()
    yield asked
    creative_alike.groups.cache_clear()


def test_no_group_shares_people_with_another_and_small_ones_do_not_count(alike):
    """Who may have seen what others wrote is in no group, and who wrote in Chinese neither. Who named nothing is counted as well.
    Who says that a brick would do as a brick has named nothing."""
    assert creative_alike.groups() == {"brick": {
        "one": {"a": [(1,), (2,)], "b": []}, "two": {"c": [(3,)]}, "nath": {"d": [(1,), (3,)]}, "prolific": {"prolific 1": [(1,)], "prolific 2": [(1,)]},
    }}
    assert creative_alike.others("one", "brick") == {"nath": [(1,), (3,)], "prolific": [(1,), (1,)]}
    assert alike == [("dutch_one_brick_1.csv",), ("dutch_two_brick_1.csv",)]  # what people named is told by one file, no mark for use is looked at


def test_marks_for_use_come_from_the_studies_that_are_asked_for_and_from_both_raters(alike, monkeypatch):
    monkeypatch.setattr(creative_alike, "on_one_scale", lambda cell, given: (cell, [x.answer for x in given]))
    assert creative_alike.marked(["one"]) == {("one", "brick"): (("dutch", "brick"), ["a hat", "nothing"])}
    assert alike == [("dutch_one_brick_1.csv", "dutch_one_brick_2.csv")]
    assert creative_alike.marked(["nath"]) == {("nath", "brick"): (("english", "brick"), ["a hat", "half a brick", "a drum"])}


def test_the_two_dutch_studies_are_read_once(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(creative_alike, "OUT", tmp_path), monkeypatch.setattr(creative_alike, "measure", lambda pool, names: pytest.fail("read again"))
    (tmp_path / "alike.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["creative_alike.py", "--confirm"])
    assert creative_alike.main() == 1 and "already read once" in capsys.readouterr().err
    assert not {*creative_alike.READ} & {*creative_alike.UNREAD} and {*creative_alike.READ, *creative_alike.UNREAD} == {*creative_alike.DUTCH, "nath"}


@pytest.fixture
def model():
    """Stands in for the language model: its tokens are letters, "." ends a text, and what it expects next is told by `expects` out of
    all that this one has read. Whoever reads something out of its place or asks for more than was wanted fails."""
    pytest.importorskip("numpy")
    import creative_model

    read, wanted, sizes = collections.defaultdict(dict), {}, []

    def take(_, batch):
        sizes.append(batch.n_tokens)
        wanted.clear()
        for i in range(batch.n_tokens):
            theirs, place = read[batch.seq_id[i][0]], batch.pos[i]
            assert place == len(theirs) and batch.n_seq_id[i] == 1
            theirs[place] = batch.token[i]
            if batch.logits[i]:
                wanted[i] = "".join(chr(theirs[n]) for n in range(len(theirs)))
        return 0

    def remove(_, whose, start, end):
        read[whose] = {n: t for n, t in read[whose].items() if n < max(start, 0)}

    made = creative_model.Model.__new__(creative_model.Model)
    made.c = SimpleNamespace(
        llama_decode=take, llama_memory_seq_rm=remove, llama_memory_seq_cp=lambda _, a, b, start, end: read[b].update(read[a]),
    )
    made.whole = SimpleNamespace(
        tokenize=lambda text, add_bos, special: list(text), detokenize=lambda tokens: bytes(tokens), token_eos=lambda: ord("."),
    )
    made.batch = SimpleNamespace(n_tokens=0, token={}, pos={}, n_seq_id={}, seq_id=collections.defaultdict(dict), logits={})
    made.width, made.held, made.memory, made.context = 2, [], None, None
    made.tokens = lambda text: list(text.encode())
    made.after = lambda item: made.expects(wanted[item])
    made.sizes = sizes
    return made


def test_every_pair_is_read_whole_and_what_they_share_only_once(model, monkeypatch):
    """The model says how long what it read is, and how often there is an "a" in it. The second object begins as the first one ends."""
    import numpy as np

    import creative_model

    monkeypatch.setitem(creative_model.ASKED, "works", ("One {} as {}!", ("Yes", "No")))
    model.expects = lambda text: np.array([len(text) if n == ord("Y") else text.count("a") if n == ord("N") else -1.0 for n in range(128)])
    pairs = [("brick", "hat"), ("jar", "a"), ("brick", "banana"), ("brick", "h"), ("brick", "hat")]
    assert model.marks("works", pairs) == [[len(t := f"One {o} as {i}!"), t.count("a")] for o, i in pairs]
    assert model.sizes == [len("One brick as "), len("banana!h!"), len("hat!"), len("jar as a"), len("!")]


def test_a_small_model_goes_through_a_blind_list_as_a_rater(blind):
    import creative_model

    blind("unasked", [line("brick", "a hat", "thinker"), line("jar", "drum", "thinker")])
    folder = blind_rating.folder("unasked")
    (folder / "list.tsv").write_text("1\tbrick\ta hat\n2\tjar\tdrum\n", encoding="utf-8")
    said = {("brick", "a hat"): [1.0, -1.0], ("jar", "drum"): [-1.0, 0.5]}
    creative_model.rate(SimpleNamespace(marks=lambda question, pairs: [said[p] for p in pairs if question == "works"]), "small", "unasked")
    assert blind_rating.marked("unasked", ["small"])[1] == [[(1.0, 2.0), (0.0, -1.5)]]


@pytest.mark.parametrize("said, marks", [([3.0, 1.0, -1.0, 2.0], [1, 1, 0, 1]), ([-1.0, -3.0, -2.0, -4.0], [1, 0, 1, 0]), ([40.0, 14.0, 30.0, 20.0], [1, 0, 1, 0])])
def test_a_rater_who_says_the_same_of_all_lines_is_read_at_its_own_middle(blind, said, marks):
    import creative_model

    blind("unasked", [line("brick", str(n), "thinker") for n in range(4)])
    (blind_rating.folder("unasked") / "list.tsv").write_text("".join(f"{n + 1}\tbrick\t{n}\n" for n in range(4)), encoding="utf-8")
    creative_model.rate(SimpleNamespace(marks=lambda question, pairs: [[y, 0.0] for y in said]), "small", "unasked")
    assert [works for works, _ in blind_rating.marked("unasked", ["small"])[1][0]] == marks


def test_a_rater_is_checked_by_what_people_find_useful(monkeypatch):
    """Of three things one was named and marked by people for each of two objects, the more useful the longer its name. The model
    says so of the brick, and the other way round of the fork."""
    pytest.importorskip("numpy")
    import creative_model

    words = {1: "hat", 2: "boat", 3: "paperweight", 4: "brick", 5: "fork"}
    m = SimpleNamespace(texts=words, find=lambda name: next(i for i, w in words.items() if w == name), near=lambda a, b: a, freq=collections.defaultdict(float))
    monkeypatch.setattr(creative_model, "memory", lambda: m), monkeypatch.setattr(creative_useful, "memory", lambda: m)
    monkeypatch.setattr(creative_useful.uses, "odds", lambda m, o, t: t)
    named = {t: [marked((t,), float(len(words[t])), 0.0, False)] for t in (1, 2, 3)}
    monkeypatch.setattr(creative_model, "things_people_named", lambda: {("english", "brick"): named, ("english", "fork"): named})
    says = lambda question, pairs: [[len(t) if o == "brick" else -len(t), 0.0] for o, t in pairs if question == "works"]
    got = creative_model.check(SimpleNamespace(marks=says))
    assert got["things"] == 6 and got["says yes to"] == 0.5 and got["goes with people's marks for use"][0] == pytest.approx(0) and got["the engine does"][0] > 0.8
    both = creative_model.check(SimpleNamespace(marks=lambda question, pairs: [[len(t), 0.0] for _, t in pairs]))
    assert both["goes with people's marks for use"] == pytest.approx([1, 1, 1])


def test_the_model_writes_as_many_lines_as_it_is_asked_for_and_stops_when_it_is_done(model):
    """Three texts, two at a time. What each goes on with is certain, but for one letter that is drawn."""
    import numpy as np

    says = {"uses for a: ": "hat\nbox\nbed\n", "uses for b: ": "?.", "uses for c: ": "x" * 99}

    def expects(text):
        (asked, whole), = [(k, v) for k, v in says.items() if text.startswith(k)]
        letter = whole[len(text) - len(asked)] if len(text) - len(asked) < len(whole) else "."
        return np.array([5.0 if chr(n) in ("mn" if letter == "?" else letter) else -99.0 for n in range(128)])

    model.expects = expects
    wrote = [model.writes(list(says), [2, 3, 1], np.random.default_rng(n)) for n in range(8)]
    assert {a for a, _, _ in wrote} == {"hat\nbox\n"} and {c for _, _, c in wrote} == {"x" * 15} and {b for _, b, _ in wrote} == {"m", "n"}


def test_the_model_is_asked_only_what_it_has_not_said_yet(tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    import creative_model

    monkeypatch.setattr(cr_data, "SRC", tmp_path)
    asks, asked = {"raters": ("works", [("brick", "hat"), ("jar", "boat")])}, []
    monkeypatch.setattr(creative_model, "questions", lambda pool: asks), monkeypatch.setattr(creative_model.alike, "FIRST", ("brick", "fork"))
    monkeypatch.setattr(creative_model, "takers", lambda object: [(2, f"{object}, two uses"), (1, f"{object}, one use")])
    made = SimpleNamespace(
        marks=lambda question, pairs: asked.append(question) or [[len(o), len(t)] for o, t in pairs], writes=lambda texts, lines, rng: asked.append(lines) or [t.upper() for t in texts],
    )
    monkeypatch.setattr(creative_model, "Model", lambda path: made)
    with pytest.raises(SystemExit, match="nothing is there of small on raters"):
        creative_model.answers("small", None, ["raters"])
    said = {"raters": {("brick", "hat"): [5, 3], ("jar", "boat"): [3, 4]}, "taker": {o: [f"{o}, two uses".upper(), f"{o}, one use".upper()] for o in ("brick", "fork")}}
    assert creative_model.answers("small", Path("small.gguf"), ["raters", "taker"]) == said and asked == ["works", [2, 1], [2, 1]]
    assert creative_model.answers("small", None, ["raters", "taker"]) == said and len(asked) == 3
    asks["raters"][1].pop()  # another list than before
    assert creative_model.answers("small", Path("small.gguf"), ["raters"]) == {"raters": {("brick", "hat"): [5, 3]}} and len(asked) == 4


def test_the_models_marks_become_numbers():
    pytest.importorskip("numpy")
    import creative_model

    assert creative_model.odds([3.0, 1.0]) == 2 and creative_model.odds([99.0, 1.0]) == -creative_model.odds([1.0, 99.0]) == creative_model.SURE
    assert creative_model.expected([0.0] * 5) == pytest.approx(3) and creative_model.expected([-99, -99, -99, 1.0, 1.0]) == pytest.approx(4.5)
    assert creative_model.shared([[1, 2, 3], [1, 2, 4, 5]]) == 2 and creative_model.shared([[1, 2], [1, 2, 3]]) == 1 and creative_model.shared([[1, 2, 3]]) == 2


def test_what_is_useful_whatever_the_object_is_told_from_what_is_useful_for_one(monkeypatch):
    """The hat is of less use than the drum in both sets, as the one judge says and the other does not. The boat was named once."""
    pytest.importorskip("numpy")
    import creative_model

    said = lambda **use: {t: [marked((t,), use[w], 0.0, False)] for t, w in enumerate("hat drum boat lamp".split(), 1) if w in use}
    monkeypatch.setattr(creative_model, "OFTEN", 2)
    monkeypatch.setattr(creative_model, "memory", lambda: SimpleNamespace(find=lambda name: name, texts={1: "hat", 2: "drum", 3: "boat", 4: "lamp"}))
    monkeypatch.setattr(creative_model, "things_people_named", lambda: {("s", "brick"): said(hat=1.0, drum=3.0), ("t", "fork"): said(hat=1.0, drum=5.0, boat=3.0)})
    got = creative_model.whatever_the_object({"right": lambda o, t: {1: 0.0, 2: 4.0, 3: 2.0}[t], "wrong": lambda o, t: -t})
    assert got["things"] == 2 and got["agreement with people"] == pytest.approx({"right": 1, "wrong": -1}) and "what gives light" not in got
    assert got["what one puts on"] == pytest.approx({"people": -(1 + 1.5**0.5) / 2, "right": -(1 + 1.5**0.5) / 2, "wrong": (1 + 1.5**0.5) / 2})


def test_two_opinions_are_weighed_as_the_raters_marks_want_it():
    np = pytest.importorskip("numpy")
    import creative_model

    rows = np.random.default_rng(1).normal(size=(4000, 2))
    share = 1 / (1 + np.exp(-(rows @ [2.0, -0.5] + 0.3)))
    assert creative_model.weights(rows, share) == pytest.approx([2.0, -0.5, 0.3], abs=0.01)


def test_the_model_as_a_rater_stands_beside_the_two(tmp_path, monkeypatch):
    """The thinker has three lines about a brick, the fixed list one of these and one about a jar, which it gave twice. The model says no to
    the boat only."""
    pytest.importorskip("numpy")
    import creative_model

    marks = [["brick", "hat", [["thinker", 0], ["the fixed list", 0]], [1, 3], [1, 3]], ["brick", "boat", [["thinker", 1]], [1, 3], [0, 3]],
             ["brick", "drum", [["thinker", 2]], [0, 3], [0, 3]], ["jar", "lamp", [["the fixed list", 0], ["the fixed list", 1]], [0, 2], [1, 2]]]
    (tmp_path / creative_model.LIST).write_text(json.dumps({"marks": marks}), encoding="utf-8")
    monkeypatch.setattr(creative_model, "OUT", tmp_path)
    useful = {pair: [0.0 if n == mark else -99 for n in range(1, 6)] for pair, mark in {("brick", "hat"): 4, ("brick", "boat"): 1, ("brick", "drum"): 1, ("jar", "lamp"): 5}.items()}
    got = creative_model.measure_raters({("brick", "hat"): [2, 0], ("brick", "boat"): [0, 1], ("brick", "drum"): [1, 0], ("jar", "lamp"): [3, 0]}, useful)
    assert {k: v[0] for k, v in got["how useful, it says, 1 to 5"].items()} == pytest.approx({"thinker": 2, "the fixed list": 4.5})
    assert got["lines, says yes to"] == [4, 0.75] and got["tells what both take from what both turn down"] == 1
    assert got["works, it says"]["thinker"][0] == pytest.approx(2 / 3) and got["the two raters"]["thinker"][0] == 0.5
    assert got["works, it says"]["the fixed list"][0] == 1 and got["the two raters"]["the fixed list"][0] == 0.75
    only = got["the thinker minus"]["the fixed list"]  # over the objects that both have, and the jar has no line of the thinker
    assert only["it says"][0] == pytest.approx(-1 / 3) and only["the two raters"][0] == -0.5


def test_the_engines_judge_is_replaced_for_the_pairs_that_were_asked_and_put_back(tmp_path, monkeypatch):
    """The engine's odds are 1 for the hat and -1 for the boat, the model's the other way round, and the raters side with the model.
    The lamp was not asked about. How useful a thing is the model finds the same for both."""
    pytest.importorskip("numpy")
    import creative_model

    ids = {"brick": 1, "hat": 2, "boat": 3, "lamp": 4}
    m = SimpleNamespace(find=ids.get, ids=ids)
    odds = lambda memory, object, thing: {2: 1.0, 3: -1.0, 4: 0.5}[thing]
    lines = [["brick", "hat", [["thinker", 0]], [0, 3], [0, 3]], ["brick", "boat", [["thinker", 1]], [1, 3], [1, 3]], ["brick", "hat", [["thinker", 0]], [0, 3], [1, 3]]]
    monkeypatch.setattr(creative_model, "memory", lambda: m), monkeypatch.setattr(creative_model, "listed", lambda: lines)
    monkeypatch.setattr(creative_model.uses, "guessed", odds)
    monkeypatch.setattr(creative_model, "closer", lambda pool: {t: creative_model.uses.guessed(m, 1, ids[t]) for t in ("hat", "boat", "lamp")})
    does, useful = {("brick", "hat"): [0.0, 1.0], ("brick", "boat"): [1.0, 0.0]}, {("brick", "hat"): [0.0] * 5, ("brick", "boat"): [0.0] * 5}
    got = creative_model.measure_judge({"raters": does, "judge": does, "raters, how useful": useful, "judge, how useful": useful})
    creative_model.uses.works.cache_clear()
    assert creative_model.uses.guessed is odds
    assert got["the engine"] == {"weights": [1, 0, 0], "hat": 1.0, "boat": -1.0, "lamp": 0.5}
    alone, same = got["the model alone"], got["the model alone, how useful"]
    assert alone["weights"][0] == 0 and alone["boat"] > 2 and alone["hat"] < 0.01 and alone["lamp"] == got["both"]["lamp"] == 0.5
    assert same["boat"] == same["hat"] == pytest.approx(0, abs=0.01) and got["both, how useful"]["boat"] > 2  # half of the marks are a yes, and the engine is heard, too


def test_the_model_takes_the_test_and_stands_among_the_groups_of_people(monkeypatch):
    """Beside the study whose marks count three groups of people named a hat (1), a boat (2) or a drum (3) for the brick, simulated people
    mostly a drum. One of the model's people names a hat and a boat, one in a list with numbers a hat and what nobody can read, and one
    says to use the brick as a brick."""
    pytest.importorskip("numpy")
    import creative_model

    words = {"a hat": (1,), "a boat": (2,), "a drum": (3,), "a brick": (9,), "hat stand": (4,)}
    groups = {"brick": {"one": {"a": [(1,), (2,)]}, "x": {"b": [(1,)], "c": [(1,)]}, "y": {"d": [(2,)], "e": [(3,)]}, "z": {"f": [(1,), (2,)]}}}
    m = SimpleNamespace(find=lambda name: 9, ids={"hat": 1, "boat": 2, "drum": 3, "stand": 4, "brick": 9, "the": 10}, texts={1: "hat", 2: "boat", 3: "drum", 4: "stand", 9: "brick"}, things={1, 2, 3, 4, 9})
    monkeypatch.setattr(creative_model, "memory", lambda: m), monkeypatch.setattr(creative_model.uses, "itself", lambda m, object, thing: object == thing)
    monkeypatch.setattr(cr_fresh, "names", lambda answer, object, m: words.get(answer, ())), monkeypatch.setattr(cr_fresh, "called", lambda object, m: object)
    monkeypatch.setattr(creative_model, "singular", lambda word: word.removesuffix("s"))
    monkeypatch.setattr(creative_alike, "groups", lambda: groups), monkeypatch.setattr(creative_alike, "LEAST", 2), monkeypatch.setattr(creative_alike, "OFTEN", 1)
    monkeypatch.setattr(creative_alike, "marked", lambda names: {("one", "brick"): [marked((1,), 1.0, 0.0, True), marked((2,), 3.0, 1.0, False)]})
    monkeypatch.setattr(creative_alike, "simulated", lambda job: [(3,), (3,), (1,)] if job == ("brick", (2,), "nothing") else pytest.fail(str(job)))
    told = {"x": ["hats", "the brick", "a drum"], "y": ["boats and hats", "drums"], "z": ["a boat", "a hat"], "w": ["a hat"]}
    monkeypatch.setattr(creative_fair, "crowd", lambda object: collections.Counter({3: 40, 2: 20})), monkeypatch.setattr(creative_model, "in_common", lambda lists: lists)
    monkeypatch.setattr(creative_alike, "told", lambda: [(g, cr_fresh.Given("dutch", object, g, 1, x, None, None)) for g, xs in told.items() for x in xs for object in ("brick", "jar")])
    got = creative_model.measure_taker(SimpleNamespace(map=map), {"brick": ["a hat\n a boat \nhat stand", "1. a hat\n\n- so many things", "a brick"]})
    assert got["uses, those that name a thing"] == {"brick": [6, 4]}
    same = got["two ideas are the same"]["brick"]
    assert same["groups of people"] == [0, 0, 0, 1] and same["simulated people"] == pytest.approx(1 / 3) and same["the model"] == pytest.approx(1 / 6)
    assert got["known"]["beside people"] == pytest.approx({"simulated people": 1 / 3 - 5 / 6, "the model": 3 / 4 - 5 / 6}) and "groups" not in got["known"]
    assert got["useful"]["beside people"] == pytest.approx({"simulated people": 1 - 2, "the model": 5 / 3 - 2})
    assert got["known, when every word of an answer may name the thing"]["beside people"] == pytest.approx({"simulated people": 1 / 3 - 2 / 3, "the model": 1 - 2 / 3})
    lists = {name: by["brick"] for name, by in got[creative_model.COMMON].items()}
    assert lists == {"simulated people": [3, 2], "the model": [1, 2, 4], "the model, by every word": [1, 2, 4], "both, half and half": [3, 2, 1, 4]}


def test_a_list_is_held_against_all_answers_there_are_to_its_object(monkeypatch):
    """Two parts have answers to a brick, one of them too few. In the other a jar was asked about, too. Half of the people cover of the
    other half everything, the list says one of two things."""
    pytest.importorskip("numpy")
    import creative_model

    named = {"tenth": {("a", "brick"): [(1,), (2,)] * 60, ("a", "jar"): [(3,)] * 120}, "left": {("a", "brick"): [(1,)] * 3, ("a", "jar"): [(3,)] * 120}}
    monkeypatch.setattr(creative_model, "naming", lambda part: named.get(part, {})), monkeypatch.setattr(creative_model, "counted", lambda part: list(named.get(part, {})))
    monkeypatch.setattr(creative_model, "LARGE", 100)
    share, objects = creative_model.in_common({"brick": [1]})
    assert objects == 1 and share == pytest.approx(0.5, abs=0.02)
    assert creative_model.in_common({"brick": [1, 2], "jar": [9]}) == [pytest.approx(1 / 3), 3]  # all of the brick, and of the jar nothing in both parts


def test_the_model_is_asked_for_as_many_uses_as_people_named(monkeypatch):
    pytest.importorskip("numpy")
    import creative_model

    monkeypatch.setattr(creative_model, "memory", lambda: None), monkeypatch.setattr(cr_fresh, "called", lambda object, m: object)
    given = lambda person, n, object="brick": [("one", cr_fresh.Given("dutch", object, person, i, "a hat", None, None)) for i in range(n)]
    monkeypatch.setattr(creative_alike, "told", lambda: [*given("a", 2), *given("b", 5), *given("c", 30), *given("d", 9, "fork")])
    asked = creative_model.takers("brick")
    assert len(asked) == creative_model.TAKERS and {k for k, _ in asked} == {2, 5, creative_model.MOST} and asked == creative_model.takers("brick")
    assert all(f"Object: brick\nHow many uses: {k}\n" in text for k, text in asked) and len({text for _, text in asked}) > 100


def test_what_people_named_is_told_from_the_rest_of_what_simulated_people_weigh(monkeypatch):
    """Of four things that simulated people weigh for the brick people named the hat often and the boat once in 300 answers. The model is
    right about both, and the crowd says the lamp more often than the boat."""
    pytest.importorskip("numpy")
    import creative_model

    ids = {w: n for n, w in enumerate("hat boat lamp drum".split(), 1)}
    monkeypatch.setattr(creative_model, "memory", lambda: SimpleNamespace(ids=ids, texts={n: w for w, n in ids.items()})), monkeypatch.setattr(creative_alike, "FIRST", ("brick",))
    monkeypatch.setattr(creative_alike, "groups", lambda: {"brick": {"one": {"a": [(1,)] * 299}, "x": {"b": [(2,)]}}})
    monkeypatch.setattr(creative_model.fair, "crowd", lambda object: collections.Counter({1: 9, 2: 1, 3: 4}))
    got = creative_model.measure_named({("brick", "hat"): [2, 0], ("brick", "boat"): [1, 0], ("brick", "lamp"): [0, 1], ("brick", "drum"): [0, 2]})
    assert {k: v["mean"] for k, v in got.items()} == {
        "the model: named at all": 1, "the model: named in one of 200 answers": 1,
        "the engine, how many simulated people say it: named at all": 0.75, "the engine, how many simulated people say it: named in one of 200 answers": 1,
    }


def test_everything_that_simulated_people_weigh_is_asked_about(memory_file, monkeypatch):
    """What some of them say is among it, and what the judge turns down, too."""
    pytest.importorskip("numpy")
    import creative_model

    m = Memory(memory_file)
    monkeypatch.setattr(creative_model, "memory", lambda: m), monkeypatch.setattr(creative_alike, "memory", lambda: m)
    weighed, said = set(creative_model.weighed("brick")), {m.texts[t] for things in creative_alike.simulated(("brick", (4,), "nothing")) for t in things}
    assert said and said < weighed and "brick" not in weighed


@pytest.fixture
def teachers(tmp_path, monkeypatch, memory_file):
    """The small memory, a table of one object, and two models: the first says yes to what is longer, the second mostly no."""
    pytest.importorskip("numpy")
    import creative_teachers

    monkeypatch.setattr(cr_data, "SRC", tmp_path)
    monkeypatch.setattr(creative_teachers, "RATED_MORE", tmp_path / "rated_more.tsv")
    monkeypatch.setattr(creative_teachers, "memory", lambda m=Memory(memory_file): m)
    (tmp_path / "rated_more.tsv").write_text("# marks\nbrick\that 0.50, coffee table 0.25\n", encoding="utf-8")
    asked = []

    def open_model(path):
        says = {"long": lambda thing: [len(thing), 5.0], "no": lambda thing: [0.1 * len(thing), 9.0]}[path.stem]
        return SimpleNamespace(marks=lambda question, pairs: asked.extend(pairs) or [says(thing) for _, thing in pairs])

    monkeypatch.setattr(creative_teachers.creative_model, "Model", open_model)
    creative_teachers.asked = asked
    return creative_teachers


def test_a_model_marks_the_pairs_of_the_table_and_the_new_ones_and_none_twice(teachers):
    teachers.keep("teach", {"stone": ["hat", "wall"]})
    teachers.mark(Path("long.gguf"))
    assert teachers.asked == [("brick", "hat"), ("brick", "coffee table"), ("stone", "hat"), ("stone", "wall")]
    assert teachers.kept("teach long") == {"brick": {"hat": -2, "coffee table": 7}, "stone": {"hat": -2, "wall": -1}}
    teachers.keep("teach", {"stone": ["hat", "wall"], "jar": ["drum"]})
    teachers.mark(Path("long.gguf"))
    assert teachers.asked[4:] == [("jar", "drum")]


def test_the_table_holds_what_the_models_say_on_the_mean_each_on_its_own_scale(teachers):
    """What the second says is never a yes, and in the order of the first. Of a thing that only one was asked about nothing is told."""
    teachers.keep("teach", {"stone": ["hat", "wall"]})
    for name in ("long", "no"):
        teachers.mark(Path(f"{name}.gguf"))
    teachers.keep("teach", {"stone": ["hat", "wall"], "jar": ["drum"]})
    teachers.mark(Path("no.gguf"))
    teachers.table()
    lines = [line.split("\t") for line in teachers.RATED_MORE.read_text(encoding="utf-8").splitlines() if not line.startswith("#")]
    got = {o: {idea.rpartition(" ")[0]: float(idea.rpartition(" ")[2]) for idea in ideas.split(", ")} for o, ideas in lines}
    assert list(got) == ["brick", "stone"] and list(got["brick"]) == ["coffee table", "hat"]
    assert got["brick"]["coffee table"] > 0.9 and got["brick"]["hat"] == got["stone"]["hat"] < 0.5 and got["stone"]["wall"] == pytest.approx(0.5, abs=0.1)


def test_objects_to_teach_with_were_in_no_test_and_before_no_rater(teachers, monkeypatch):
    monkeypatch.setattr(teachers.blind_rating, "read_before", lambda part: {"brick", "stone"})
    monkeypatch.setattr(teachers, "KEPT", {"hammer"})
    m = teachers.memory()
    monkeypatch.setattr(m, "cat", collections.defaultdict(lambda: 6, {m.ids["cake"]: 13, m.ids["dog"]: 5}))
    monkeypatch.setattr(m, "conc", collections.defaultdict(lambda: 5.0, {m.ids["wall"]: 4.0}))
    monkeypatch.setattr(m, "noun", collections.defaultdict(lambda: 1.0, {m.ids["cap"]: 0.5}))
    things = {m.texts[t] for t in m.things}
    fit = things - {"brick", "stone", "hammer", "hat", "wall", "cap", "dog"}
    got = teachers.objects(8, {"hat"})
    assert len(set(got)) == 8 and set(got) <= fit and got[-1] == "cake"  # one of eight was not made by people


def test_a_teacher_is_asked_what_the_engine_would_say_and_about_things_of_all_kinds(teachers, monkeypatch):
    """The thinker is asked once, and six simulated people."""
    asked = []

    def imagine(m, object, mind, rng=None, enough=None):
        asked.append((rng is None, enough))
        return [SimpleNamespace(thing=t) for t in ("hat", "wall" if rng else "doorstop", "someone")]

    monkeypatch.setattr(teachers.uses, "imagine", imagine)
    monkeypatch.setattr(teachers, "UNSAID", {"someone"})
    assert teachers.said("brick") == ["hat", "doorstop", "wall"]
    assert asked == [(True, teachers.FIRST)] + [(False, teachers.EACH)] * teachers.PEOPLE


def test_things_of_all_kinds_are_each_there_once_and_never_the_object_itself(teachers, monkeypatch):
    m = teachers.memory()
    monkeypatch.setattr(teachers, "ANY", 3), monkeypatch.setattr(teachers, "BEST", 1), monkeypatch.setattr(teachers, "DRAWN", 1), monkeypatch.setattr(teachers, "AROUND", 1)
    things = teachers.anything("brick")
    assert len(things) == len(set(things)) == 3 and "brick" not in things and {*things} <= {m.texts[t] for t in m.things}
    assert teachers.anything("brick") == things != teachers.anything("stone")


# ---- what is known by heart of common objects

@pytest.fixture
def stock(teachers, monkeypatch):
    """The bench of the common objects on the small memory. To WordNet the first five are things one can handle, a house is a building."""
    import creative_stock

    kinds = {**dict.fromkeys(("brick", "stone", "bread", "hat", "cake"), ("article",)), "house": ("article", "building"), "dog": ("animal",)}
    first = {name: [name] for name in kinds}
    senses = {name: ([name], [("@", above) for above in over]) for name, over in kinds.items()} | {above: ([above], []) for over in kinds.values() for above in over}
    monkeypatch.setattr(creative_stock, "memory", teachers.memory), monkeypatch.setattr(creative_stock, "TOLD", 1), monkeypatch.setattr(creative_stock, "TRIED", teachers.RATED_MORE.parent / "tried.tsv")
    monkeypatch.setattr(creative_stock, "noun_senses", lambda z: (first, senses)), monkeypatch.setattr(creative_stock.zipfile, "ZipFile", lambda path: None)
    monkeypatch.setattr(teachers.memory(), "conc", collections.defaultdict(lambda: 5.0))
    return creative_stock


def test_the_commonest_objects_are_those_that_served_as_most(stock):
    """How many texts tell of them decides, and nothing one cannot handle is among them."""
    m = stock.memory()
    told = {name: sum(m.served("text", m.ids[name]).values()) for name in ("brick", "stone", "hat", "bread")}
    assert stock.objects(9) == sorted(told, key=lambda name: -told[name]) and stock.objects(2) == stock.objects(9)[:2]


def test_what_is_asked_about_an_object_is_what_the_engine_might_say_of_it(stock):
    m, things = stock.memory(), stock.pool("brick")
    fields = {m.texts[t] for field in stock.uses.fields(m, m.find("brick")).values() for t in field}
    assert things and len(things) == len(set(things)) and set(things) <= fields and "brick" not in things


def test_the_second_model_is_asked_what_the_first_says_yes_to(stock, teachers):
    stock.keep("stock", {"brick": ["hat", "wall", "doorstop"], "stone": ["hat"]})
    stock.mark(Path("long.gguf"), None, False)
    assert stock.kept("tried long") == {"brick": {"hat": -2, "wall": -1, "doorstop": 3}, "stone": {"hat": -2}} and len(teachers.asked) == 4
    stock.mark(Path("no.gguf"), "long", False)
    assert teachers.asked[4:] == [("brick", "doorstop")] and list(stock.kept("tried no")) == ["brick"]
    stock.mark(Path("no.gguf"), "long", False)
    assert len(teachers.asked) == 5  # nothing is asked twice
    stock.table("long", "no")
    lines = [line for line in stock.TRIED.read_text(encoding="utf-8").splitlines() if not line.startswith("#")]
    assert lines == ["brick\tdoorstop:3.0/-8.2\that:-2.0\twall:-1.0", "stone\that:-2.0"]
    with pytest.raises(SystemExit, match="brick as doorstop"):  # the third has not been asked
        stock.table("long", "no", "third")
    stock.keep("tried third", {"brick": {"doorstop": 1.5}})
    stock.table("long", "no", "third")
    assert "brick\tdoorstop:3.0/-8.2/1.5\that:-2.0\twall:-1.0\n" in stock.TRIED.read_text(encoding="utf-8")


def test_of_the_rest_of_the_stock_only_what_the_thinker_might_say_is_asked(stock, teachers, monkeypatch):
    monkeypatch.setattr(stock, "OWN", 2)
    stock.keep("stock", {"brick": ["hat", "wall", "doorstop"], "stone": ["hat"]})
    stock.mark(Path("long.gguf"), None, True)
    assert teachers.asked == [("brick", "hat"), ("brick", "wall"), ("stone", "hat")]


def test_the_second_time_it_is_asked_what_the_judge_is_sure_of_and_people_would_find_new(stock, monkeypatch):
    """Of the things nobody was asked about, and of the crowd's in the first list, which stand behind those of the thinker."""
    m = stock.memory()
    brick, name = m.find("brick"), m.texts.__getitem__
    monkeypatch.setattr(stock, "OWN", 1), monkeypatch.setattr(stock, "MORE", 2)
    monkeypatch.setattr(stock.uses, "new", lambda m, object, thing: -1.0 if name(thing) in ("wall", "rack") else 1.0)
    monkeypatch.setattr(stock.uses, "guessed", lambda m, object, thing: {"rack": 9.0, "anvil": 8.0, "shelf": 7.0, "house": 6.0}.get(name(thing), 0.0))
    monkeypatch.setattr(m, "tried", lambda object: {m.ids["anvil"]: 1.0} if object == brick else {})
    assert stock.anew("brick", ["doorstop", "hammer", "wall", "no thing"]) == ["shelf", "house", "hammer"]


def test_who_was_asked_again_goes_on_with_the_pairs_not_yet_marked(stock, teachers):
    stock.keep("stock again", {"brick": ["hat", "doorstop"], "stone": ["hat", "coffee table"]})
    stock.keep("tried long", {"brick": {"doorstop": 3.0}, "stone": {}})
    stock.mark(Path("long.gguf"), None, False, True)
    assert teachers.asked == [("brick", "hat"), ("stone", "hat"), ("stone", "coffee table")]
    assert stock.kept("tried long") == {"brick": {"doorstop": 3.0, "hat": -2}, "stone": {"hat": -2, "coffee table": 7}}
    stock.keep("tried long", {"brick": {"doorstop": 1.5, "hat": -2}, "stone": {"hat": -2, "coffee table": 7}})
    stock.mark(Path("no.gguf"), "long", False, True)
    assert teachers.asked[3:] == [("stone", "coffee table")]  # the second time a yes has to be a clear one


def test_where_peoples_answers_lie_is_told_in_the_odds_of_the_judge(stock, monkeypatch):
    """The three say of them what they said of the stock's pairs, one of which a guess of 0 gets on the mean, and the other one of 3."""
    stock.TRIED.write_text("brick\thouse:0.0/0.0/0.0\tdoorstop:3.0/6.0/9.0\n", encoding="utf-8"), monkeypatch.setattr(sys.modules["build_creative"], "TRIED", stock.TRIED)
    m = stock.memory()
    monkeypatch.setitem(m.about, "tried", [-1.0, 2 / 3])  # on the scale of the three these two are -1 and 1
    key = [{"object": o, "from": [[s, 0] for s in sources]} for o, sources in (("stone", ["people"]), ("stone", ["thinker"]), ("hat", ["people", "thinker"]))]
    marks = [(0.0, 0.0, 0.0), (1.0, 2.0, 3.0), (3.0, 6.0, 9.0)]
    monkeypatch.setattr(stock.blind_rating, "marked", lambda part, by: (key, [[(0.0, row[n]) for row in marks] for n in range(3)]))
    got = stock.beside_people("both")
    assert got["odds on the mean by who said it"] == pytest.approx({"people": 1.5, "thinker": 2.0}) and got["people, by object"] == pytest.approx({"stone": 0.0, "hat": 3.0})
    mean, steep = got["their odds on the mean, and how steeply the share of them rises that is less sure"]
    assert mean == pytest.approx(1.5) and steep == pytest.approx(math.pi / math.sqrt(3) / 1.5)


def test_how_often_people_find_what_they_name_original_is_told_by_what_the_judge_says(stock, monkeypatch):
    """Of eight things for which the judge says 1 seven are above the mean, of eight for which it says 0 three, and the objects of the reading are left out."""
    m = stock.memory()
    names = sorted(m.texts[t] for t in m.things if t != m.find("brick"))[:16]
    high = [*[True] * 7, False, *[True] * 3, *[False] * 5]
    monkeypatch.setattr(stock, "KEPT", {"brick", "stone"}), monkeypatch.setattr(stock, "OBJECTS", ["stone"])
    monkeypatch.setattr(stock, "ratings", lambda unseen=False: [] if unseen else [("brick", w, 5.0 if up else 1.0) for w, up in zip(names, high)] + [("stone", "hat", 1.0)])
    monkeypatch.setattr(stock, "named_by", lambda answer, ids: answer)
    monkeypatch.setattr(stock.uses, "new", lambda m, object, thing: float(names.index(m.texts[thing]) < 8))
    got = stock.beside_the_mean()
    assert got["objects, things"] == [1, 16] and got["above the mean"] == 0.625
    start, steep = got["odds where the judge says 0, and how steeply they rise"]
    assert [1 / (1 + math.exp(-x)) for x in (start, start + steep)] == pytest.approx([3 / 8, 7 / 8], abs=0.01)


# ---- are its ideas as good as people's

@pytest.fixture
def good(tmp_path, monkeypatch, memory_file):
    """The bench of the sixteenth round on two objects of the small memory, the second one the engine had learned about from people."""
    pytest.importorskip("numpy")
    import creative_good
    import creative_useful

    m = Memory(memory_file)
    for module in (creative_good, creative_useful, blind_rating):
        monkeypatch.setattr(module, "memory", lambda: m)
    monkeypatch.setattr(cr_data, "SRC", tmp_path), monkeypatch.setattr(blind_rating, "scale", lambda: ""), monkeypatch.setattr(blind_rating, "former", lambda before, objects, n: {"brick": ["hat"]})
    monkeypatch.setattr(creative_good, "commonest", lambda: [m.ids["cake"], m.ids["dog"]]), monkeypatch.setattr(creative_good.cr_fresh, "doings", lambda: frozenset())
    monkeypatch.setattr(creative_good, "told", lambda: {"brick": {"a doorstop": 1.5, "use it as a wall": 1.0, "hat for a dog": 4.5, "an anvil": 3.0}, "stone": {"paperweight": 2.0, "a hammer": 3.0}})
    for name, value in {"OBJECTS": ["brick", "stone"], "CLEAN": ["brick"], "HEARD": 2, "CROWD": 2, "FIXED": 1, "FIRST": 3, "OWN": 2}.items():
        monkeypatch.setattr(creative_good, name, value)
    return creative_good


def test_the_list_holds_what_everybody_said_and_not_who(good):
    good.draw(None)
    folder = blind_rating.folder("good")
    key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
    from_ = collections.Counter(source for k in key for source in {s for s, _ in k["from"]})
    assert from_["named"] == 6 and from_["people"] == 4 and from_["the fixed list"] == 2 and from_["the engine before"] == 1 and from_["thinker"] >= 2
    lines = [line.split("\t") for line in (folder / "list.tsv").read_text(encoding="utf-8").splitlines()]
    assert [(object, text) for _, object, text in lines] == [(k["object"], k["text"]) for k in key] and all(len(line) == 3 for line in lines)
    asked = json.loads((folder / "original.json").read_text(encoding="utf-8"))
    alone = {(k["object"], k["text"]) for k in key if {s for s, _ in k["from"]} == {"named"}}
    assert {(o, t) for _, o, t in asked} == {(k["object"], good.put(k["object"], k["text"], k.get("thing"))) for k in key if (k["object"], k["text"]) not in alone}  # of these people's own marks tell


def test_the_judge_of_originality_gets_the_name_of_a_thing_the_same_way_whoever_said_it(good, monkeypatch):
    """A person who writes no more than "an anvil" is marked like the engine's anvil. Whoever says more than the name keeps their words, and the
    raters get every line as it was said."""
    phrase = "use it as an anvil"
    assert [good.put("brick", a) for a in ("an anvil", "Anvil", "the anvil", "an anvil for elves", "use it as a wall", "a brick")] == [phrase] * 3 + ["an anvil for elves", "use it as a wall", "a brick"]
    assert good.put("brick", "anvil", "anvil") == good.put("brick", phrase, "anvil") == phrase
    monkeypatch.setattr(good, "told", lambda: {"brick": {"an anvil": 3.0, "hat for a dog": 4.5}, "stone": {"a hammer": 3.0}})
    good.draw(None)
    folder = blind_rating.folder("good")
    key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
    original = [(o, t) for _, o, t in json.loads((folder / "original.json").read_text(encoding="utf-8"))]
    assert original.count(("brick", phrase)) == 1 and {("brick", "hat for a dog"), ("stone", "use it as a hammer")} <= {*original}
    assert ("brick", "an anvil") in {(k["object"], k["text"]) for k in key} and ("brick", "an anvil") not in original
    rows = good.by_source(key, [[(1.0, 0.0)] * len(key)], {pair: 4.0 if pair[1] == phrase else 2.0 for pair in original})
    assert sorted(ahead for _, ahead, _ in rows["people"]["brick"]) == [-1.0, 1.0]


def mark_good(good, says, new):
    folder = blind_rating.folder("good")
    key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
    (folder / "rater_it.tsv").write_text("".join(f"{n}\t{int(says(k))}\t0.0\n" for n, k in enumerate(key, 1)), encoding="utf-8")
    (folder / "original.out.json").write_text(json.dumps([["uses", k["object"], good.put(k["object"], k["text"], k.get("thing")), new(k)] for k in key]), encoding="utf-8")
    return key


def test_ideas_are_held_against_answers_by_whether_they_work_and_how_original_they_are(good):
    """Every idea of the engine works and is original, and none of people's answers does or is."""
    good.draw(None)
    ours = lambda k: any(s == "thinker" for s, _ in k["from"])
    key = mark_good(good, ours, lambda k: 5.0 if ours(k) else 1.0)
    also = sum(ours(k) for k in key if any(s == "people" for s, _ in k["from"])) / 4  # the thinker may say word by word what somebody wrote
    got = good.read(["it"])
    assert got["lines, objects, untaught"][1:] == [2, 1] and got["raters"] == ["it"]
    ahead = got["all objects"]["minus people"]["thinker"]
    assert ahead["works"][0] == pytest.approx(1 - also) and ahead["works and is more original than people's mean answer"][0] == pytest.approx(1 - also) and also < 0.5
    assert got["all objects"]["by source"]["thinker"]["lines"] <= 2 * 2  # the first ideas only
    assert got["those it had learned nothing about from people"]["by source"]["people"]["lines"] == 2
    assert good.criteria(got)["works as often as people's answers"]


def test_an_object_the_engine_has_no_idea_for_counts_as_one_with_none_that_works(good):
    good.draw(None)  # the engine before has a hat for the brick and nothing for the stone
    key = mark_good(good, lambda k: any(s == "the engine before" for s, _ in k["from"]), lambda k: 1.0)
    rows = good.by_source(key, [[(1.0, 0.0) if any(s == "the engine before" for s, _ in k["from"]) else (0.0, 0.0) for k in key]], good.judged())
    assert [x[0] for x in rows["the engine before"]["brick"]] == [1.0] and rows["the engine before"]["stone"] == [(0.0, 0.0, 0.0)] * good.OWN
    none = good.by_source([k | {"from": [x for x in k["from"] if x[0] != "the engine before"]} for k in key], [[(0.0, 0.0)] * len(key)], good.judged())
    assert not none["the engine before"], "it was not asked at all"


def test_the_verdict_on_the_uses_goes_by_the_ends_of_the_intervals(good):
    ours = lambda works, both: {"minus people": {"thinker": {"works": [0.0, works, 0.1], "works and is more original than people's mean answer": [0.1, both, 0.2]}}}
    picks = {"without the judge": [0.1, 0.01, 0.2], "all things people named": [0.1, 0.02, 0.2]}
    got = {"the judge of originality goes with people": [0.3, 0.1, 0.4], "all objects": ours(-0.09, -1), "those it had learned nothing about from people": ours(-1, 0.01),
           "named": {"the thinker's picks are good more often than": picks, "these are good more often than what people named": [0.1, -0.01, 0.2]}}
    assert list(good.criteria(got).values()) == [True, True, True, False]
    got["the judge of originality goes with people"][1] = -0.1
    picks["without the judge"][1], got["all objects"] = 0.0, ours(-0.1, 1)
    got["named"]["these are good more often than what people named"] = None
    assert list(good.criteria(got).values()) == [False, None, False, None]


def test_what_the_thinker_picks_is_worth_what_the_answers_that_name_it_are(good):
    """Good is what works and what people themselves found more original than their mean answer, whatever the judge says."""
    good.draw(None)
    mark_good(good, lambda k: k.get("thing") != "doorstop", lambda k: float(len(k["text"])))
    named = good.read(["it"])["named"]
    assert named["things named, objects"] == [4, 1]  # the other object had taught the engine
    assert named["good"]["all things people named"][0] == pytest.approx(2 / 4)  # "hat" and "anvil" work and are above 2.5


# ---- does it pick what is good out of what people named

@pytest.fixture
def picks(tmp_path, monkeypatch, memory_file):
    """Two objects of the small memory. People answered in German, and what they call the brick and the stone are bricks and stones to the memory."""
    pytest.importorskip("numpy")
    import creative_pick

    m = Memory(memory_file)
    for module in (creative_pick, blind_rating):
        monkeypatch.setattr(module, "memory", lambda: m)
    monkeypatch.setattr(cr_data, "SRC", tmp_path), monkeypatch.setattr(blind_rating, "scale", lambda: ""), monkeypatch.setattr(creative_pick, "OUT", tmp_path)
    said = {"Ziegel": [("Amboss", 1), ("Amboss", 5), ("Hut", 5), ("Mauer", 1), ("nichts", 1), ("ein Ziegel", 5)], "Stein": [("Hammer", 4), ("Mauer", 2)], "Topf": [("Hut", 9)]}
    words = {"Amboss": "anvil", "Hut": "hat", "Mauer": "wall", "Hammer": "hammer", "ein Ziegel": "brick"}
    monkeypatch.setattr(creative_pick, "OBJECTS", {"german": ("brick", "stone")})
    monkeypatch.setattr(creative_pick.cr_abroad, "objects", lambda language: {"Ziegel": "brick", "Stein": "stone", "Topf": "pot"})
    monkeypatch.setattr(creative_pick.cr_abroad, "rows", lambda task: [("german", o, a, float(mark)) for o, some in said.items() for a, mark in some] + [("dutch", "Stein", "Hut", 1.0)])
    monkeypatch.setattr(creative_pick.cr_abroad, "names", lambda code, answer, m: (m.ids[words[answer]], m.ids["dog"]) if answer in words else ())
    creative_pick.told.cache_clear()
    yield creative_pick
    creative_pick.told.cache_clear()


def test_the_things_people_named_are_read_out_of_their_answers_with_their_marks(picks):
    told = picks.told()
    assert {o: [t for things, _ in some for t in things] for o, some in told.items()} == {"brick": ["anvil", "anvil", "hat", "wall"], "stone": ["hammer", "wall"]}
    assert [mark for _, mark in told["brick"]] == [1, 5, 5, 1, 1, 5]  # an answer that names no thing, or the object itself, still counts for the mean
    assert picks.named(told["brick"]) == {"anvil": 0.5, "hat": 1.0, "wall": 0.0} and picks.named(told["stone"]) == {"hammer": 1.0, "wall": 0.0}


def test_what_it_picks_is_held_against_all_that_was_named(picks, monkeypatch):
    picks.draw()
    folder = blind_rating.folder("picks")
    key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
    assert {(k["object"], k["thing"]) for k in key} == {("brick", "anvil"), ("brick", "hat"), ("brick", "wall"), ("stone", "hammer"), ("stone", "wall")}
    monkeypatch.setattr(blind_rating, "counting", lambda: ["it", "another"])
    with pytest.raises(SystemExit, match="nobody"):
        blind_rating.marked("picks")
    (folder / "rater_it.tsv").write_text("".join(f"{n}\t{int(k['thing'] != 'wall')}\t0.0\n" for n, k in enumerate(key, 1)), encoding="utf-8")
    assert blind_rating.asked("picks") == ["it"]
    monkeypatch.setattr(picks, "BEST", 1), monkeypatch.setattr(picks, "ProcessPoolExecutor", lambda n: contextlib.nullcontext(SimpleNamespace(map=map)))
    monkeypatch.setattr(picks, "pick", lambda job: {k: ["hat" if job[0] == "brick" else "hammer"] if n == 0 else ["wall"] for n, k in enumerate(picks.ASKS)})
    got = picks.read()
    assert got["raters"] == ["it"] and got["objects, things named"] == [2, 5]
    assert got["good"]["the thinker"][0] == 1.0 and got["good"][picks.EVERY][0] == pytest.approx((1.5 / 3 + 1 / 2) / 2) and got["the best picks there are"][0] == 1.0
    ahead = got["the thinker's picks are good more often than"]
    assert set(ahead) == {picks.EVERY, *list(picks.ASKS)[1:]} and ahead["without asking whether it is new"][0] == 1.0 and all(picks.criteria(got).values())
    assert not any(picks.criteria({"the thinker's picks are good more often than": ahead | {picks.EVERY: [0.1, 0.0, 0.2]}}).values())


def test_it_says_as_many_whatever_it_leaves_out_of_account(picks):
    said = picks.pick(("brick", ("anvil", "hat", "wall")))
    assert set(said) == set(picks.ASKS) and all(sorted(things) == ["anvil", "hat", "wall"] for things in said.values())
