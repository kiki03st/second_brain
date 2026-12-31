"""Another title for a story that many know by name: the table, how one asks for it, and what comes of it, on the small world of `conftest.py`."""

import random

import pytest

from brain.calc.creative import title, works
from brain.calc.creative.hangul import HANGUL
from brain.calc.creative.memory import Memory
from brain.calc.creative.words import PEOPLES, tokens

EVERY = {w.name: w for w in works.works().values()}


@pytest.mark.parametrize("name", sorted(EVERY))
def test_every_story_is_told_in_a_few_sentences(name):
    known = EVERY[name]
    assert 2 <= sum(known.told.count(mark) for mark in ".!?") <= 4 and known.told.endswith(".") and len(known.told.split()) >= 18
    assert known.korean and all(HANGUL.search(said) or said.isupper() for said in known.korean)
    assert not set(tokens(known.told)) & PEOPLES
    assert all(works.work(said) is known for said in (name, *known.korean))  # no two stories go by one name


@pytest.mark.parametrize("said, name", [
    ("Titanic", "Titanic"), ("the film Titanic", "Titanic"), ("영화 타이타닉", "Titanic"), ("'로미오와  줄리엣'", "Romeo and Juliet"), ("little prince", "The Little Prince"), ("동화 신데렐라", "Cinderella"), ("shoe", None), ("a boy", None),
])
def test_a_name_is_known_however_it_is_written(said, name):
    assert works.work(said) is (EVERY[name] if name else None)


@pytest.mark.parametrize("said, name", [
    ("로미오와 줄리엣의 다른 제목을 지어 줘", "Romeo and Juliet"), ("'로미오와 줄리엣'에 새 제목을 붙인다면?", "Romeo and Juliet"), ("로미오와줄리엣 새 제목", "Romeo and Juliet"), ("영화 타이타닉에 어울리는 새 제목은?", "Titanic"),
    ("동화 신데렐라 제목을 재미있게 바꿔 줘", "Cinderella"), ("흥부와 놀부 다른 제목 지어줘", "Heungbu and Nolbu"), ("어린 왕자라는 책의 새로운 제목을 생각해 보자", "The Little Prince"),
    ("《노인과 바다》의 제목을 다시 짓는다면", "The Old Man and the Sea"), ("another title for Romeo and Juliet", "Romeo and Juliet"), ("Give me ten new titles for the film Titanic", "Titanic"), ("What else could Cinderella be called?", "Cinderella"),
    ("괴물 이야기의 새 제목을 지어 줘", None), ("변신 로봇 이야기의 다른 제목", None), ("고양이가 달에 갔다. 이 이야기의 제목은?", None), ("신곡 제목을 지어 줘", None), ("앨리스가 숲에서 길을 잃었다. 제목을 지어 줘", None),
    ("titles for this story: a cat goes to the moon", None), ("What could a cat be called?", None), ("another title for my book about bees", None),
])
def test_who_asks_for_another_title_names_the_story(said, name):
    assert (works.asked(said) or None) == (EVERY[name] if name else None)


def test_a_title_that_has_the_words_of_the_old_one_is_no_other_title():
    old, sea = EVERY["Romeo and Juliet"], EVERY["The Old Man and the Sea"]
    assert old.named("Romeo and Juliet") and old.named("If Juliet Could Talk") and not old.named("The Last Ball")
    assert sea.named("The Old Man and the Fish") and not sea.named("The Secret of the Sea")


def test_the_titles_come_from_what_happens(world_file):
    memory, known = Memory(world_file), EVERY["Don Quixote"]
    by_name = [m.text for m in title.made(memory, "Don Quixote", random.Random(1))]
    assert by_name == [m.text for m in title.made(memory, known.told, random.Random(1)) if not known.named(m.text)]


@pytest.mark.parametrize("args", [("title", "신데렐라"), ("title", "Cinderella"), ("question", "신데렐라의 다른 제목을 지어 줘"), ("question", "another title for Cinderella")])
def test_the_command_says_what_it_knows_of_the_story(cli, world_file, args):
    out = "".join(cli("create", "--memory", str(world_file), *args)[1:])
    assert f"줄거리  {EVERY['Cinderella'].told}" in out and "영어로" not in out
