"""The command `create` on the small memory and the real structure."""

import argparse
import collections
import itertools
import math
import re
import sqlite3
import statistics
import tomllib
from dataclasses import replace

import pytest

from brain.calc.creative import apart, korean, link, people, uses
from brain.calc.creative.korean import Sense
from brain.calc.creative.memory import Memory
from brain.calc.creative.think import Mind
from brain.calc.creative.words import PEOPLES, PERSONS
from brain.create import BELITTLING, IDEAL, MEMORY, NAMED_AFTER, WHAT, WHOM, candidates, cues, meant, spelled, subject, thinker


@pytest.fixture
def create(cli, memory_file, monkeypatch):
    """In the small world hardly anything is worth as much as the thinker asks of a use."""
    monkeypatch.setitem(IDEAL, "uses", replace(IDEAL["uses"], strict=0.4))
    return lambda *args: cli("create", "--memory", str(memory_file), *args)


@pytest.fixture
def memory(memory_file):
    return Memory(memory_file)


@pytest.fixture
def ask(cli, likeness_file):
    """The command on the memory that knows what a slow train is like."""
    return lambda *args: cli("create", "--memory", str(likeness_file), *args)


def ideas(out):
    return [line.split("  ")[2] for line in out.split("생각  ")[1].splitlines()[1:]]


def numbers(out, name):
    return [float(x) for x in re.findall(name + r" ([+-]?[0-9.]+)", out)]


def test_a_korean_question_gets_ideas_with_reasons_and_the_way_they_took(create):
    code, out, err = create("uses", "벽돌")
    assert (code, err) == (0, "")
    assert out.startswith("물음  벽돌(brick)의 새 쓰임\n  뜻  brick  집을 짓는 네모난 돌.\n역할  creative_thinking  창의 사고  근거=")
    assert "  단계 5  기본 모드 네트워크로 돌아가 다른 방향을 찾음  ctx-a9-46v → ctx-9a\n" in out
    assert "계산  떠올리기=켜짐  쓸모 평가=켜짐  가치 매기기=켜짐  방향 바꾸기=켜짐\n" in out
    rack, anvil, paperweight = (next(line for line in out.split("생각  ")[1].splitlines() if thing in line) for thing in ("rack", "anvil", "paperweight"))
    assert rack.endswith("  벽돌(brick)이 그렇게 쓰였다는 글 40편, 닮은 돌(stone)이 그렇게 쓰였다는 글 20편")
    assert anvil.endswith("  닮은 돌(stone)을 그렇게 바꿔 쓴 답 90개, 벽돌(brick)이 그렇게 쓰였다는 글 4편")
    assert paperweight.endswith("  여러 물건을 그렇게 바꿔 쓴 답 35개, 벽돌(brick)을 그렇게 바꿔 쓴 답 30개")  # each came another way


def test_a_use_that_looks_like_the_object_says_so(create, seen):
    """After what brought it to mind, and before anything else that speaks for it."""
    seen(brick=[1.0, 0.0], rack=[3.0, 4.0], anvil=[1.0, 9.0])
    rack, anvil = (next(line for line in create("uses", "벽돌")[1].split("생각  ")[1].splitlines() if thing in line) for thing in ("rack", "anvil"))
    assert rack.endswith("  벽돌(brick)이 그렇게 쓰였다는 글 40편, 생김새가 비슷함") and "생김새" not in anvil


def test_the_numbers_beside_an_idea_are_those_of_the_calculation(create, memory):
    out, brick = create("uses", "벽돌")[1], memory.find("brick")
    things = [memory.find(re.sub(r".*\((.*)\)", r"\1", name)) for name in ideas(out)]
    assert len(things) == 5
    assert numbers(out, "쓸모") == [round(uses.sure(memory, brick, t), 2) for t in things]
    assert numbers(out, "독창성") == [round(uses.original(memory, brick, t), 2) for t in things]
    assert numbers(out, "뜻밖임") == [round(1 - uses.beforehand(memory, t), 2) for t in things]
    worth = lambda t: uses.original(memory, brick, t) ** (1 / 2) * (1 - uses.beforehand(memory, t)) ** (1 / 3) * uses.sure(memory, brick, t) ** (1 / 6)
    assert min(map(worth, things)) >= IDEAL["uses"].strict > 0


def test_the_same_question_in_english_gets_the_same_ideas(create):
    assert ideas(create("uses", "벽돌")[1]) == ideas(create("uses", "brick")[1]) != []


def test_an_idea_that_goes_by_the_name_of_the_object_or_of_an_earlier_one_is_not_said(create, monkeypatch):
    assert ideas(create("uses", "벽돌")[1]) == ["걸이(rack)", "anvil", "paperweight", "블록(block)", "선반(shelf)"]
    monkeypatch.setattr(korean, "hand", lambda: {"names": {"anvil": "선 반"}, "asked": {}, "wrong": {}})  # and the memory calls the rack so, too, and the block a 벽돌
    assert ideas(create("uses", "벽돌")[1]) == ["선반(rack)", "paperweight"]
    assert ideas(create("uses", "벽돌", "-n", "2")[1]) == ["선반(rack)", "paperweight"]  # still as many as were asked for
    assert ideas(create("uses", "brick", "-n", "1")[1]) == ["선반(rack)"]


def test_the_question_keeps_the_name_it_was_asked_by(create):
    out = create("uses", "전돌")[1]
    assert out.startswith("물음  전돌(brick)의 새 쓰임\n  뜻  brick  바닥에 까는 벽돌.\n  같이 묶인 말  벽돌  (영어로는 brick 한 낱말이라서 기억이 가르지 못합니다)\n역할  ")
    assert "전돌(brick)이 그렇게 쓰였다는 글 4편" in out and "벽돌(brick)" not in out
    assert ideas(out) == ideas(create("uses", "벽돌")[1])


def test_a_word_with_several_senses_says_which_one_it_took(create, monkeypatch):
    assert "  뜻  hat  머리에 쓰는 것.\n  다른 뜻  cap  (" in create("uses", "모자")[1]
    monkeypatch.setattr("brain.create.UNSAID", frozenset({"cap"}))
    out = create("uses", "모자")[1]
    assert "  뜻  hat  머리에 쓰는 것.\n" in out and "다른 뜻" not in out


def test_the_number_of_ideas_can_be_chosen(create):
    whole = ideas(create("uses", "벽돌")[1])
    assert len(whole) == 5
    assert ideas(create("uses", "벽돌", "-n", "2")[1]) == whole[:2]


@pytest.mark.parametrize("n", ["0", "-1", "1.5", "many"])
def test_the_number_of_ideas_has_to_be_one(create, capsys, n):
    with pytest.raises(SystemExit) as stop:
        create("uses", "벽돌", "-n", n)
    assert stop.value.code == 2 and f"{n}: a number from 1 on" in capsys.readouterr().err


def test_a_cut_connection_takes_only_the_stage_that_needs_it(create):
    code, out, _ = create("--cut", "ctx-10d:ctx-10v", "uses", "벽돌")
    assert code == 0
    assert "끊김  ctx-10d에서 ctx-10v로 지나갈 수 있는 연결이 구조에 없습니다" in out
    assert "계산  떠올리기=켜짐  쓸모 평가=켜짐  가치 매기기=꺼짐  방향 바꾸기=켜짐" in out
    assert ideas(out)[0] == "문 버팀쇠(doorstop)" != ideas(create("uses", "벽돌")[1])[0]  # the first that works, not the best


def test_without_the_judge_what_does_not_work_is_said_too(create, memory):
    out = create("--cut", "ctx-10r:ctx-10d", "uses", "벽돌")[1]
    assert "쓸모 평가=꺼짐" in out and min(numbers(out, "쓸모")) < 0.1
    out = create("--cut", "ctx-10r:ctx-10d", "link", "cottage", "swiss", "cake")[1]
    goes, _ = link.known(memory, ["cottage", "swiss", "cake"])
    names = [re.sub(r".*\((.*)\)", r"\1", name) for name in ideas(out)]
    assert names != [w for w, _ in link.answers(memory, ["cottage", "swiss", "cake"], 5)]
    assert numbers(out, "맞을 확률") == [round(link.chance(goes, memory.find(w)), 2) for w in names]


ANGULAR, MEDIAL = "ctx-TF:ctx-H", "ctx-33pr:ctx-a24"  # a connection of two parts that only help the search


def by_reading(out):
    """What is said below every line about readings."""
    return {part.split("\n")[0]: "생각  " + part.split("생각  ")[1] for part in out.split("읽기  ")[1:]}


def test_without_a_part_that_helps_the_search_every_side_of_the_dispute_is_shown(create):
    whole = create("uses", "벽돌", "-n", "4")[1]
    code, out, _ = create("--cut", ANGULAR, "uses", "벽돌", "-n", "4")
    assert code == 0 and "계산  떠올리기=약해짐  쓸모 평가=켜짐  가치 매기기=켜짐  방향 바꾸기=켜짐" in out
    fewer, plainer = by_reading(out).items()
    assert fewer[0] == "number=생각의 수가 준다 (Shofty 2022)  place=자리마다 다르다 (두 연구를 함께)"
    assert ideas(fewer[1]) == ideas(whole)[:3]  # a quarter of the turns are empty, the ideas are the same
    assert plainer[0] == "originality=독창성이 떨어진다 (Bartoli 2024)"
    assert len(ideas(plainer[1])) == 4 and ideas(plainer[1]) != ideas(whole)
    assert sum(numbers(plainer[1], "독창성")) < sum(numbers(whole, "독창성"))


def test_the_medial_part_takes_the_stages_behind_it_along(create):
    out = create("--cut", MEDIAL, "uses", "벽돌", "-n", "4")[1]
    assert "계산  떠올리기=약해짐  쓸모 평가=꺼짐  가치 매기기=꺼짐  방향 바꾸기=꺼짐" in out
    number, both = by_reading(out)
    assert number.startswith("number=") and both == "originality=독창성이 떨어진다 (Bartoli 2024)  place=자리마다 다르다 (두 연구를 함께)"


def test_one_side_of_the_dispute_can_be_chosen(create):
    everything = by_reading(create("--cut", ANGULAR, "uses", "벽돌")[1])
    out = create("--cut", ANGULAR, "--reading", "originality", "uses", "벽돌")[1]
    assert by_reading(out) == {"originality=독창성이 떨어진다 (Bartoli 2024)": everything["originality=독창성이 떨어진다 (Bartoli 2024)"]}
    assert create("--reading", "number", "uses", "벽돌") == create("uses", "벽돌")  # nothing is missing
    for wrong in ("both", ""):
        assert create("--reading", wrong, "uses", "벽돌")[::2] == (2, f"--reading {wrong!r}: number, originality, place 가운데 하나를 적습니다\n")


def test_where_nothing_is_judged_newness_is_lost_already(create):
    """Every way to the judge leads through the medial prefrontal cortex, so a break before it takes the judge along."""
    out = create("--cut", "ctx-EC:ctx-RSC", "uses", "벽돌", "-n", "4")[1]
    fewer, same = out.split("읽기  ")[1:]
    assert "쓸모 평가=꺼짐" in out and same.startswith("originality=독창성이 떨어진다 (Bartoli 2024)  place=")
    assert "더 잃는 것이 없습니다" in same and "더 잃는 것이 없습니다" not in fewer
    whole = ideas(create("--cut", "ctx-10r:ctx-10d", "uses", "벽돌", "-n", "4")[1])
    assert ideas(same) == whole and ideas(fewer) == whole[:3]


def test_a_person_whose_search_is_weak_has_fewer_ideas_and_no_others(create):
    said = lambda *more: [ideas(create(*more, "--person", str(n), "uses", "벽돌", "-n", "4")[1]) for n in range(12)]
    whole, weak, plain = said(), said("--cut", ANGULAR, "--reading", "number"), said("--cut", ANGULAR, "--reading", "originality")
    assert all(few == all_[: len(few)] for few, all_ in zip(weak, whole))
    assert sum(map(len, plain)) >= sum(map(len, whole)) > sum(map(len, weak))


def test_where_nothing_comes_to_mind_the_answer_says_so_on_every_side(create, monkeypatch):
    monkeypatch.setitem(IDEAL, "uses", Mind(reach=10**9, strict=2.0))
    code, out, _ = create("--cut", ANGULAR, "uses", "벽돌")
    assert code == 0 and out.count("생각  0개  말이 된다고 볼 만큼 확실한 것이 떠오르지 않았습니다\n") == 2


def test_a_simulated_person_has_only_so_much_time(create, monkeypatch):
    whole = ideas(create("--person", "3", "uses", "벽돌")[1])
    monkeypatch.setattr("brain.create.TURNS", 1)
    assert len(whole) > 1 >= len(ideas(create("--person", "3", "uses", "벽돌")[1]))


@pytest.mark.parametrize("question", [("link", "cottage", "swiss", "cake"), ("apart",), ("free", "벽돌")])
def test_what_the_studies_did_not_ask_is_not_weakened(create, question):
    out = create("--cut", ANGULAR, *question)[1]
    assert "떠올리기=약해짐" in out and "\n읽기  없음  " in out
    assert out.split("생각  ", 1)[1] == create(*question)[1].split("생각  ", 1)[1]


def test_a_likeness_shows_how_well_it_goes_how_far_it_is_and_who_says_so(ask):
    code, out, err = ask("like", "느린", "기차")
    assert (code, err) == (0, "")
    assert out.startswith("물음  느린(slow) 기차(train)의 비유\n  뜻  slow  움직임이 빠르지 않다.\n  뜻  train  선로 위를 달리는 차.\n역할  ")
    assert "  1  snail  어울릴 확률 0.87  거리 1.00  웹 글이 그렇게 견준 횟수 80, 웹 글이 이것에 빗댄 횟수 12\n" in out
    assert "  2  tram  어울릴 확률 0.89  거리 0.30  웹 글이 그렇게 견준 횟수 80, 그렇다고 설명한 사람 60%\n" in out


def test_as_many_likenesses_as_were_asked_for(ask):
    assert [ideas(ask("like", "느린", "기차", "-n", n)[1]) for n in "12"] == [["snail"], ["snail", "tram"]]


def test_a_reason_too_weak_to_print_is_none(cli, likeness_file, alter):
    weak = "update edge set w = 0.004 where kind = 'assoc' and a = (select id from word where text = 'slow') and b = (select id from word where text = 'snail')"
    unlikened = "delete from edge where kind = 'sim' and b = (select id from word where text = 'snail')"
    out = cli("create", "--memory", str(alter(likeness_file, weak, unlikened)), "like", "느린", "기차")[1]
    assert "  1  snail  어울릴 확률 0.87  거리 1.00  웹 글이 그렇게 견준 횟수 80, 뜻이 가까움 0.30\n" in out


def test_what_goes_by_the_name_of_the_thing_is_no_likeness_of_it(ask, monkeypatch):
    monkeypatch.setattr(korean, "hand", lambda: {"names": {"snail": "기차", "train": "기차"}, "asked": {}, "wrong": {}, "before": {}})
    assert ideas(ask("like", "느린", "기차")[1]) == ["tram"]


def test_a_quality_alone_asks_what_has_it(ask):
    alone = ask("like", "느린")[1]
    assert alone.startswith("물음  느린(slow) 것\n") and "거리" not in alone and ideas(alone) == ["tram", "snail"]
    for more in ("것", "거", "물건", "물건들"):
        assert ask("like", "느린", more)[1] == alone
    assert ideas(ask("like", "slow", "Things")[1]) == ideas(ask("like", "slow")[1]) == ideas(alone)


def test_a_likeness_is_asked_the_way_people_write(ask):
    plain = ask("like", "느린", "기차")[1]
    for words in (("느린기차",), ("느린 기차",), ("아주", "느린", "기차"), ("너무", "너무", "느린기차")):
        assert ask("like", *words)[1] == plain
    many = ask("like", "느린", "기차들")[1]
    assert many.startswith("물음  느린(slow) 기차들(train)의 비유\n") and ideas(many) == ideas(plain)


def test_the_quality_is_as_many_words_as_make_one_but_leaves_one_for_the_thing(ask, monkeypatch):
    table = {"names": {}, "asked": {}, "wrong": {}, "before": {"느린": "slow", "느린 밤": "hard"}}
    monkeypatch.setattr(korean, "hand", lambda: table)
    assert ask("like", "느린", "밤", "기차")[1].startswith("물음  느린 밤(hard) 기차(train)의 비유\n")
    table["before"]["느린 기차"] = "hard"
    assert ask("like", "느린", "기차")[1].startswith("물음  느린(slow) 기차(train)의 비유\n")
    del table["before"]["느린 기차"]
    table["before"]["느"], table["asked"]["린기차"] = "hard", ["hat"]
    assert ask("like", "느린기차")[1].startswith("물음  느린(slow) 기차(train)의 비유\n")


@pytest.mark.parametrize("change", ["delete from about where key = 'layout'", "update about set value = '6' where key = 'layout'", "alter table thing drop column rare"])
def test_a_memory_of_an_older_engine_says_so(cli, likeness_file, alter, change):
    old = str(alter(likeness_file, change))
    for question in (("like", "느린", "기차"), ("uses", "벽돌"), ("apart",)):
        code, out, err = cli("create", "--memory", old, *question)
        assert (code, out) == (2, "") and ("예전 엔진" in err or "읽을 수 없습니다" in err) and "tools/build_creative.py" in err


def test_an_english_likeness_is_asked_without_its_articles(ask):
    out = ask("like", "the", "slow", "train")[1]
    assert out.startswith("물음  slow train의 비유\n역할  ")
    assert out == ask("like", "slow train")[1] and ideas(out) == ideas(ask("like", "느린 기차")[1])


@pytest.mark.parametrize("cut, gone, left", [("ctx-10d:ctx-10v", "가치 매기기", "snail"), ("ctx-10r:ctx-10d", "쓸모 평가", "night train")])
def test_a_likeness_takes_the_same_stages_as_a_use(ask, cut, gone, left):
    whole, out = (ask(*more, "like", "느린", "것", "-n", "30")[1] for more in ((), ("--cut", cut)))
    assert f"{gone}=꺼짐" in out and ideas(whole) == ["tram", "snail"] and left in (ideas(out) if left == "night train" else ideas(out)[0])


@pytest.mark.parametrize("args, reason", [
    (("뷁", "기차"), "'뷁': 어떤 성질인지 기억에 없는 말입니다. 영어로"),
    (("fluffy", "train"), "'fluffy': 어떤 성질인지 기억에 없는 말입니다"),
    (("느린", "뷁"), "'뷁': 기억에 없는 말입니다"),
    (("hard", "slow"), "'slow': 기억에 없는 말입니다"),  # no noun and no thing
    (("느린", "석공"), "'석공': 사람을 무엇에 빗대면"),
    (("slow", "granny"), "'granny': 사람을 무엇에 빗대면"),
])
def test_what_cannot_be_likened_exits_2_with_the_reason(ask, args, reason):
    code, out, err = ask("like", *args)
    assert (code, out) == (2, "") and reason in err


@pytest.mark.parametrize("kind, words, first", [
    ("uses", ["벽돌"], "anvil"), ("uses", ["벽돌"], "stone"), ("like", ["느린", "기차"], "snail"), ("link", ["cottage", "swiss", "cake"], "cheese"), ("free", ["벽돌"], "wall"), ("apart", [], "speed"),
])
def test_what_is_never_said_is_left_out_of_every_answer_and_of_the_reasons(ask, monkeypatch, kind, words, first):
    said = lambda: ask(kind, *words)[1].split("생각  ", 1)[1]
    assert first in said()
    monkeypatch.setattr("brain.create.UNSAID", frozenset({first}))
    assert first not in said()


def test_what_is_left_out_of_the_answer_is_made_up_for(create, monkeypatch):
    everything = lambda: ideas(create("link", "cottage", "stone", "cottage")[1])
    monkeypatch.setattr(link, "answers", lambda memory, cues, n: [(w, 0.5) for w in ("cheese", "house", "army", "cake", "bread", "hat", "dog")[:n]])
    assert len(everything()) == 5
    monkeypatch.setattr("brain.create.UNSAID", frozenset({"cheese", "army"}))
    assert len(everything()) == 5 and "집(house)" in everything()


def test_one_word_for_three_cues_with_how_it_goes_with_each(create):
    code, out, _ = create("link", "cottage", "swiss", "cake")
    first = out.split("생각  ")[1].splitlines()[1]
    assert code == 0
    assert first.startswith("  1  치즈(cheese)  맞을 확률 ")
    assert first.endswith("  cottage+cheese  swiss+cheese  cheese+cake")


def test_the_chance_is_printed_for_three_cues_only_because_it_was_learned_on_three(create):
    assert numbers(create("link", "cottage", "swiss", "cake")[1], "맞을 확률")
    two = create("link", "cottage", "swiss", "cottage")[1]
    assert two.startswith("물음  cottage, 스위스(swiss)에 모두 어울리는") and "맞을 확률은 낱말이 셋일 때만" in two and not numbers(two, "맞을 확률")


def test_korean_cues_stay_korean_and_are_marked_as_unchecked(create):
    code, out, _ = create("link", "김치", "된장", "부대")
    assert code == 0
    assert "확인하지 않은 시연" in out and "맞을 확률" not in out
    assert out.split("시연입니다\n")[1].startswith("  1  찌개  김치+찌개  된장+찌개  부대+찌개\n")


def test_a_korean_word_that_belittles_is_no_answer_either(create, monkeypatch):
    monkeypatch.setattr("brain.create.UNSAID_KO", frozenset({"찌개"}))
    out = create("link", "김치", "된장", "부대")[1]
    assert ideas(out) == ["배추"]


def test_ten_words_and_how_far_apart_they_are(create, memory):
    out = create("apart")[1]
    words = [re.sub(r".*\((.*)\)", r"\1", w) for w in re.search(r"생각  10개  (.*)", out)[1].split(", ")]
    assert len(set(words)) == 10
    assert numbers(out, "거리 ") == [round(apart.score(memory, words), 1)]


def test_the_uncommon_side_of_free_association_says_the_weaker_links_more_often(create):
    said = {"흔한 쪽": 0, "드문 쪽": 0}
    for seed in range(12):
        for line in create("--person", str(seed), "free", "벽돌")[1].splitlines():
            for side in said:
                said[side] += line.startswith(f"생각  {side}  ") and "집(house)" in line
    assert said["드문 쪽"] > said["흔한 쪽"] + 3


def test_somebody_looks_for_a_first_word_until_one_can_be_said_and_says_so_when_there_is_none(create, monkeypatch):
    firsts = lambda: [line.split("  ", 2)[2] for line in create("free", "벽돌")[1].splitlines() if line.startswith("생각  ")]
    assert firsts()[0] == "벽(wall)"
    monkeypatch.setattr("brain.create.UNSAID", frozenset({"wall"}))
    assert all(firsts()) and "벽(wall)" not in " ".join(firsts())
    comes = itertools.chain(["wall"] * 20, itertools.repeat("house"))
    monkeypatch.setattr("brain.create.free.say", lambda *_: next(comes))
    assert firsts() == ["집(house)"] * 3
    monkeypatch.setattr("brain.create.free.say", lambda *_: "wall")
    assert firsts() == ["말로 옮길 만한 낱말이 떠오르지 않았습니다"] * 3


def test_a_first_word_is_not_the_name_that_was_asked_about(create, monkeypatch):
    monkeypatch.setattr(korean, "hand", lambda: {"names": {"wall": "벽돌"}, "asked": {"벽돌": ["brick"]}, "wrong": {}})
    assert "벽돌(wall)" in create("free", "brick")[1] and "벽돌(wall)" not in create("free", "벽돌")[1]


def test_a_person_who_follows_the_strongest_links_says_them_on_every_side(create, monkeypatch):
    monkeypatch.setattr("brain.create.person", lambda rng, known: Mind(gain=50.0))
    assert [line.split("  ", 2)[2] for line in create("--person", "1", "free", "벽돌")[1].splitlines() if line.startswith("생각  ")] == ["벽(wall)"] * 3


def test_one_person_has_one_memory_however_often_they_are_asked(create, memory, monkeypatch):
    house = memory.find("house")
    monkeypatch.setattr("brain.create.person", lambda rng, known: Mind(gain=50.0, own=collections.defaultdict(lambda: 1.0, {house: 100.0})))
    assert [line.split("  ", 2)[2] for line in create("--person", "1", "free", "벽돌")[1].splitlines() if line.startswith("생각  ")] == ["집(house)"] * 3


def test_a_simulated_person_is_the_same_one_every_time_and_not_the_ideal_thinker(create):
    said = {seed: ideas(create("--person", str(seed), "uses", "벽돌")[1]) for seed in range(6)}
    assert said[3] == ideas(create("--person", "3", "uses", "벽돌")[1])
    assert any(one != ideas(create("uses", "벽돌")[1]) for one in said.values())


def test_a_simulated_person_keeps_their_nature_and_their_memory_from_one_question_to_the_next():
    who = lambda seed, kind: thinker(argparse.Namespace(person=seed, kind=kind))[0]
    here, there = who(3, "uses"), who(3, "free")
    assert [here.own[t] for t in range(50)] == [there.own[t] for t in reversed(range(50))][::-1]  # in whatever order the things are asked for
    assert here.own != who(4, "uses").own and here.gain != there.gain
    assert statistics.pstdev(math.log(x) for x in map(here.own.__getitem__, range(4000))) == pytest.approx(people.OWN, abs=0.05)
    gains = [[math.log(who(seed, kind).gain) for seed in range(2000)] for kind in ("uses", "free")]
    assert statistics.correlation(*gains) == pytest.approx(people.SHARED, abs=0.07)


@pytest.mark.parametrize("args, reason", [
    (("uses", "없는말"), "'없는말': 기억에 없는 물건입니다. 영어로"),
    (("uses", "zzz"), "'zzz': 기억에 없는 물건입니다"),
    (("uses", "석공"), "'석공': 사람은 물건이 아니라서"),
    (("uses", "mason"), "'mason': 사람은 물건이 아니라서"),
    (("uses", "힘"), "'힘': 기억에 없는 물건입니다"),
    (("free", "mason"), "'mason': 연상 자료에 없는 말입니다"),
    (("link", "김치"), "둘 이상"),
    (("link", "김치", "김치"), "서로 다른 낱말이 둘 이상"),
    (("link", "김치", "cake"), "모두 한국어로 적거나 모두 영어로"),
    (("link", "김치", "뷁뷁"), "'뷁뷁'"),
    (("--cut", "ctx-H:ctx-4", "uses", "벽돌"), "--cut ctx-H:ctx-4: 구조에 없는 연결입니다"),
    (("--cut", "ctx-H", "uses", "벽돌"), "--cut ctx-H: 구조에 없는 연결입니다"),
])
def test_what_cannot_be_asked_exits_2_with_the_reason(create, args, reason):
    code, out, err = create(*args)
    assert (code, out) == (2, "")
    assert reason in err


@pytest.mark.parametrize("name, holds, reason", [("none.sqlite", None, "없습니다"), ("text.sqlite", b"not a memory", "읽을 수 없습니다"), ("empty.sqlite", b"", "읽을 수 없습니다")])
def test_a_missing_or_broken_memory_says_how_to_make_one(cli, tmp_path, name, holds, reason):
    if holds is not None:
        (tmp_path / name).write_bytes(holds)
    code, out, err = cli("create", "--memory", str(tmp_path / name), "uses", "벽돌")
    assert (code, out) == (2, "")
    assert reason in err and "tools/fetch_creative.py" in err and "tools/build_creative.py" in err


@pytest.mark.parametrize("table, question", [("edge", ("uses", "벽돌")), ("ko", ("uses", "벽돌")), ("served", ("uses", "brick")), ("name", ("link", "cottage", "cake")), ("edge", ("apart",)), ("edge", ("free", "brick"))])
def test_a_memory_that_turns_out_damaged_while_it_is_read_says_so(cli, memory_file, alter, table, question):
    code, _, err = cli("create", "--memory", str(alter(memory_file, f"drop table {table}")), *question)
    assert code == 2 and f"기억 파일이 상해서 읽다가 멈췄습니다 (no such table: {table})" in err and "tools/build_creative.py" in err


def test_the_memory_may_lie_anywhere(cli, memory_file, tmp_path):
    odd = tmp_path / "a#b?c %41"
    odd.mkdir()
    memory_file.rename(odd / "memory.sqlite")
    assert cli("create", "--memory", str(odd / "memory.sqlite"), "uses", "벽돌")[0] == 0
    assert sorted(p.name for p in odd.iterdir()) == ["memory.sqlite"]


@pytest.mark.parametrize("more", [(), ("--reading", "number")])
def test_without_the_role_the_command_says_which_file_is_missing(cli, data, memory_file, more):
    (data / "roles" / "creative_thinking.toml").unlink()
    code, out, err = cli("create", "--memory", str(memory_file), *more, "uses", "벽돌", data=data)
    assert (code, out) == (2, "") and "roles/creative_thinking.toml" in err


# ---- what a question is about


@pytest.mark.parametrize("asked, word", [("brick", "brick"), ("Bricks", "brick"), ("door stop", "doorstop"), ("door-stops", "doorstop"), ("hat", "hat"), ("cheese", "cheese"), ("nothing", None)])
def test_a_question_finds_its_word_however_it_is_spelled(memory, asked, word):
    found = spelled(memory, asked, subject(memory, "uses"))
    assert (memory.texts[found] if found else None) == word


def test_of_two_spellings_the_one_with_more_to_tell_counts_and_a_plural_stands_for_itself_if_it_can(memory_file):
    db = sqlite3.connect(memory_file)
    row = db.execute("select noun, cat, freq, conc, vec from word where text = 'brick'").fetchone()
    db.executemany("insert into word values (?, ?, ?, ?, ?, ?, ?)", [(901, "sto ne", *row), (902, "stones", *row), (903, "bricks", *row)])
    db.execute("insert into served values ('text', 902, (select id from word where text = 'hat'), 1)")
    db.commit()
    memory = Memory(memory_file)
    find = lambda text: memory.texts[spelled(memory, text, subject(memory, "uses"))]
    assert find("sto ne") == find("stone") == "stone"
    assert find("stones") == "stones" and find("bricks") == "brick"


@pytest.mark.parametrize("lacks", ["vec = null", "conc = 2.0", "cat = 18"])
def test_a_question_about_uses_needs_an_object_with_a_meaning(cli, memory_file, lacks):
    db = sqlite3.connect(memory_file)
    db.execute(f"update word set {lacks} where text = 'cheese'")
    db.commit()
    assert cli("create", "--memory", str(memory_file), "uses", "cheese")[0] == 2


PUT = "insert into word select max(id) + 1, ?, 1, ?, 3, 4.5, (select vec from word where text = 'bread') from word"  # a word and WordNet's field
TIE = "insert into edge select ?, a.id, b.id, ? from word a, word b where a.text = ? and b.text = ?"  # kind of link, strength, from, to


def test_a_plural_in_es_goes_by_its_singular(memory_file, alter):
    memory = Memory(alter(memory_file, (PUT, ("potato", 13))))
    assert memory.texts[spelled(memory, "potatoes", subject(memory, "uses"))] == "potato"


def test_a_question_is_asked_without_its_article_unless_that_is_part_of_the_name(cli, memory_file, alter):
    file = str(alter(memory_file, (PUT, ("a lot", 23)), (TIE, ("assoc", 0.5, "a lot", "house"))))
    ask = lambda *words: cli("create", "--memory", file, *words)
    assert ask("uses", "a brick") == ask("uses", "The", "brick") == ask("uses", "brick") and ask("uses", "brick")[0] == 0
    assert ask("free", "a brick") == ask("free", "brick") and ask("free", "a lot")[1].startswith("물음  a lot 하면")


# ---- Korean names


def test_the_name_made_by_hand_goes_before_the_dictionary(memory):
    known = subject(memory, "uses")
    assert korean.korean(memory, memory.find("doorstop")) == "문 버팀쇠"
    assert korean.korean(memory, memory.find("stone")) == "돌"
    assert korean.korean(memory, memory.find("dog")) is None
    assert [memory.texts[s.word] for s in korean.senses(memory, "문버팀쇠", known)] == ["doorstop"]
    assert [memory.texts[s.word] for s in korean.senses(memory, "빵", known)] == ["bread"]  # only the other dictionary has it


def test_of_two_things_with_one_name_the_better_known_comes_first_unless_the_table_says_otherwise(memory, monkeypatch):
    table = {"names": {"doorstop": "물건", "stone": "물건"}, "asked": {}, "wrong": {}}
    monkeypatch.setattr(korean, "hand", lambda: table)
    found = lambda: [memory.texts[s.word] for s in korean.senses(memory, "물건", subject(memory, "uses"))]
    assert found() == ["stone", "doorstop"]  # texts say what a stone served as, and nothing of the doorstop
    table["asked"]["물건"] = ["build", "doorstop"]
    memory.conc[memory.find("build")] = 1.0
    assert found() == ["doorstop", "stone"]  # the first that the question can be about
    table["asked"]["물건"] = ["build"]
    assert found() == []  # what the table says is final


def test_first_words_can_be_asked_of_what_is_no_thing(create, memory, monkeypatch):
    memory.conc[memory.find("cheese")] = 1.0
    assert subject(memory, "uses")(memory.find("cheese")) is None and subject(memory, "free")(memory.find("cheese"))
    code, out, _ = create("free", "치즈")
    assert code == 0 and out.startswith("물음  치즈(cheese) 하면 떠오르는 낱말\n") and "생각  흔한 쪽  " in out
    monkeypatch.setattr(korean, "hand", lambda: {"names": {"cheese": "말", "house": "말", "stone": "말"}, "asked": {}, "wrong": {}})
    assert [memory.texts[s.word] for s in korean.senses(memory, "말", subject(memory, "free"), nouns=False)] == ["house", "cheese"]  # more words lead to a house, none to a stone


@pytest.mark.parametrize("word, right", [("벽돌", "벽돌이"), ("의자", "의자가"), ("벽돌(brick)", "벽돌(brick)이"), ("의자(chair)", "의자(chair)가"),
                                         ("brick", "brick이(가)"), ("shoe", "shoe이(가)")])
def test_the_particle_follows_the_last_sound(word, right):
    assert korean.with_particle(word, "이", "가") == right


@pytest.mark.parametrize("word, base", [
    ("높은", "높다"), ("추운", "춥다"), ("느린", "느리다"), ("긴", "길다"), ("빨간", "빨갛다"), ("낭만적인", "낭만적"), ("조용한", "조용하다"), ("재미있는", "재미있다"),
])
def test_a_word_before_a_noun_leads_to_its_dictionary_form(word, base):
    assert base in korean.bases(word)
    assert all(form.endswith("다") for form in korean.bases(word) if form != base)


ENTRY = "insert into ko (rowid, text, pos, level, sense, en, gloss_en, gloss_ko, english) values ({}, ?, ?, 1, ?, ?, '', ?, '')"
SAYS = ENTRY.format("null")  # Korean, part of speech, which sense of the entry, English, what it means


@pytest.fixture
def no_table(monkeypatch):
    """Without the names made by hand."""
    monkeypatch.setattr(korean, "hand", lambda: {"names": {}, "asked": {}, "wrong": {}, "before": {}})


def test_what_the_table_says_of_a_word_before_a_noun_is_final(likeness_file, monkeypatch):
    memory = Memory(likeness_file)
    found = lambda text: [memory.texts[s.word] for s in korean.described(memory, text, subject(memory, "quality"))]
    assert found("빨간") == [] and found("느린") == ["slow"]  # it knows red, but this memory does not
    monkeypatch.setattr(korean, "hand", lambda: {"names": {}, "asked": {}, "wrong": {}, "before": {"느린": "hard"}})
    assert found("느린") == found("느 린") == ["hard"]


def test_what_a_word_before_a_noun_says_is_an_adjective_first_and_no_other_noun_than_a_colour(likeness_file, alter, no_table):
    memory = Memory(alter(
        likeness_file, (SAYS, ("느리다", "동사", 0, "harden", "")), (ENTRY.format(-1), ("느리다", "형용사", 1, "hard", "(비유적으로) 둔하다.")),
        (SAYS, ("더디다", "형용사", 1, "slow", "")), (SAYS, ("더디다", "동사", 0, "harden", "")), (SAYS, ("회색", "명사", 0, "slow", "재의 색.")), (SAYS, ("회사", "명사", 0, "slow", "")),
    ))
    known = subject(memory, "quality")
    found = lambda text: [memory.texts[s.word] for s in korean.described(memory, text, known)]
    assert found("느린") == ["slow", "hard"]  # the first sense of the adjective before its later one, and no verb
    assert found("더딘") == []  # a later sense never stands alone, and what is an adjective is no verb
    assert found("회색") == ["slow"] and found("회사") == found("날") == []


def test_a_verb_before_a_noun_says_what_goes_on_or_is_over(likeness_file, alter, no_table):
    row = "insert into word select max(id) + 1, ?, 0, 0, 3, 4.5, (select vec from word where text = 'hard') from word"
    tie = "insert into edge select 'as', (select id from word where text = ?), id, ? from word where text = 'anvil'"
    more = [(row, (w,)) for w in ("running", "flowing", "open", "burn")] + [(tie, (w, 50)) for w in ("open", "burn")] + [(tie, ("running", 50)), (tie, ("flowing", 50))]
    says = [("달리다", "동사", 0, "run", "빨리 뛰다."), ("흐르다", "동사", 0, "run", "물이 움직이다."), ("흐르다", "동사", 0, "flow", "물이 움직이다."),
            ("타다", "동사", 0, "burn", "불이 붙다."), ("벌리다", "동사", 0, "open", "사이를 넓히다."), ("넓다", "형용사", 0, "open", "")]
    memory = Memory(alter(likeness_file, *more, "insert into edge select 'as', a.id, b.id, 9 from word a, word b where a.text = 'flowing' and b.text = 'stone'",
                          *((SAYS, line) for line in says)))
    known = subject(memory, "quality")
    found = lambda text: [memory.texts[s.word] for s in korean.described(memory, text, known)]
    assert found("굳은") == found("굳 은") == ["hardened"] and found("굳는") == []  # nothing is known of "hardening"
    assert found("달리는") == ["running"] and found("달린") == []
    assert found("흐르는") == ["running"]  # one word for one sense, the first of the dictionary
    assert found("타는") == [] and found("벌리는") == ["open"]  # "burn" is a bare verb, "open" is an adjective, too


@pytest.mark.parametrize("gloss, called", [
    ("공을 던지는 선수.", ["선수"]), ("배에서 일하는 사람들.", ["사람"]), ("남자로 태어난 자식. 아들.", ["자식", "아들"]), ("(비유적으로) 음흉한 사람.", ["사람"]),
    ("일을 돕는 사람이나 물건.", ["물건", "사람"]), ("무리 또는 짝.", ["짝", "무리"]), ("돌을 깎아 만든 것(주로 사람).", ["것"]),
])
def test_what_the_dictionary_calls_a_word(gloss, called):
    assert korean.kinds(gloss) == called


def test_who_is_a_person_and_who_only_may_be_one(likeness_file, alter, monkeypatch):
    memory = Memory(alter(
        likeness_file, "update word set cat = 18 where text in ('snail', 'tram', 'anvil', 'cake')",  # for WordNet
        "insert into name select id, '과자' from word where text = 'cake'",
        (SAYS, ("과자", "명사", 0, "cake", "(비유적으로) 어수룩한 사람.")), (SAYS, ("과자", "명사", 0, "cake", "구운 음식.")),
    ))
    ask = lambda word, gloss="": [korean.somebody(memory, Sense(memory.find(word), gloss), unsure) for unsure in (False, True)]
    assert ask("train", "남의 집에서 일하는 사람.") == [True, True]  # the dictionary decides
    assert ask("tram", "개와 비슷한 동물.") == [False, False]
    assert ask("tram", "사람들의 무리.") == [False, True] and ask("train", "사람들의 무리.") == [False, False]  # it leaves open who
    assert ask("tram", "일을 돕는 사람이나 물건.") == [True, True] and ask("train", "일을 돕는 사람이나 물건.") == [False, False]
    assert ask("snail") == [False, True]  # the dictionary knows nothing of it
    assert ask("anvil") == [False, False]  # people turned stones into it
    assert ask("mason") == [True, True] and ask("stone") == [False, False]  # by what their Korean names mean
    assert korean.korean(memory, memory.find("cake")) == "과자" and ask("cake") == [False, False]  # a figure of speech does not count
    monkeypatch.setattr(korean, "PERSONS", frozenset({"train", "stone"}))
    assert ask("train") == ask("stone") == [True, True] and ask("train", "사람들의 무리.") == [True, True] and ask("train", "선로 위를 달리는 차.") == [False, False]


@pytest.mark.parametrize("question, persons, peoples, reason", [
    (("like", "hard", "train"), "", "hard", "'hard': 사람을 가리키는 말입니다"), (("like", "hard"), "", "hard", "'hard': 사람을 가리키는 말입니다"),
    (("like", "tram", "train"), "tram", "", "'tram': 사람을 가리키는 말입니다"), (("like", "slow", "brick"), "brick", "", "'brick': 사람을 무엇에 빗대면"),
    (("like", "느린", "석공"), "", "", "'석공': 사람을 무엇에 빗대면"), (("uses", "brick"), "brick", "", "'brick': 사람은 물건이 아니라서"),
    (("free", "벽돌"), "", "brick", "'벽돌': 사람들을 묶어 부르는 말입니다"), (("free", "brick"), "", "brick", "'brick': 사람들을 묶어 부르는 말입니다"),
])
def test_nobody_is_used_or_likened_whatever_the_question(ask, monkeypatch, question, persons, peoples, reason):
    assert ask(*question)[0] == (2 if "석공" in question else 0)
    monkeypatch.setattr("brain.create.PEOPLES", frozenset(peoples.split()))
    monkeypatch.setattr("brain.create.PERSONS", frozenset((persons + " " + peoples).split()))
    monkeypatch.setattr(korean, "PERSONS", frozenset((persons + " " + peoples).split()))
    code, out, err = ask(*question)
    assert (code, out) == (2, "") and err.startswith(reason)


def says(*rows):
    """Entries of the dictionary: a Korean noun, the English for it, what it means."""
    return [(SAYS, (ko, "명사", 0, en, gloss)) for ko, en, gloss in rows]


@pytest.mark.parametrize("question, name, why", [
    (("uses", "아내"), "아내", WHOM["uses"]), (("uses", "farm-worker"), "farm-worker", WHOM["uses"]), (("uses", "the farm workers"), "farm workers", WHOM["uses"]),
    (("uses", "코"), "코", WHAT["uses"][0][1]), (("uses", "손들"), "손들", WHAT["uses"][0][1]), (("uses", "Skin"), "Skin", WHAT["uses"][0][1]), (("uses", "가슴"), "가슴", WHAT["uses"][0][1]),
    (("uses", "China"), "China", WHAT["uses"][1][1]), (("uses", "중국"), "중국", WHAT["uses"][1][1]), (("uses", "china"), "china", "기억에 없는 물건입니다"),
    (("like", "느린", "아내"), "아내", WHOM["topic"]), (("like", "slow", "youth"), "youth", WHOM["topic"]), (("like", "slow", "blacks"), "blacks", WHOM["topic"]),
    (("like", "느린", "중국"), "중국", WHAT["topic"][0][1]), (("like", "slow", "China"), "China", WHAT["topic"][0][1]), (("like", "slow", "france"), "france", WHAT["topic"][0][1]),
    (("free", "nazis"), "nazis", WHOM["free"]), (("free", "greek"), "greek", WHOM["free"]),
])
def test_what_is_not_asked_about_is_refused_with_the_reason_even_where_the_memory_does_not_know_it(cli, likeness_file, alter, question, name, why):
    file = str(alter(likeness_file, (PUT, ("black", 7)), (PUT, ("breast", 8)), *says(("아내", "wife", "결혼한 여자."), ("코", "nose", "숨을 쉬는 몸의 부분."), ("코", "bread", "뜨개질한 고리."), ("가슴", "stone", "몸의 앞부분."))))
    code, out, err = cli("create", "--memory", file, *question)
    assert (code, out) == (2, "") and err.startswith(f"'{name}': {why}")


def test_the_word_a_name_leads_to_may_be_no_object_either(cli, memory_file, alter):
    file = str(alter(memory_file, (PUT, ("nose", 8)), *says(("코주부", "nose", "큰 코."), ("매부리", "nose", "굽은 코."), ("매부리", "bread", "빵."))))
    ask = lambda *words: cli("create", "--memory", file, *words)
    assert ask("uses", "코주부")[2] == f"'코주부': {WHAT['uses'][0][1]}\n"
    assert ask("uses", "매부리")[1].startswith("물음  매부리(bread)의 새 쓰임\n")  # its other sense is one
    assert ask("uses", "noses")[2] == f"'noses': {WHAT['uses'][0][1]}\n"


def test_nobody_is_likened_by_the_colour_of_their_skin(cli, likeness_file, alter):
    file = str(alter(likeness_file, (PUT, ("black", 7)), (PUT, ("skin", 8)), (TIE, ("as", 90, "black", "anvil")), *says(("피부", "skin", "몸의 겉."))))
    like = lambda *words: cli("create", "--memory", file, "like", *words)
    assert like("slow", "skin")[0] == like("black", "train")[0] == like("느린", "피부")[0] == 0
    assert like("black", "skin")[::2] == (2, f"'black skin': {WHOM['topic']}\n")


@pytest.mark.parametrize("word, noun, listed, asked", [
    ("father", 1.0, True, False), ("father", 0.6, True, False), ("father", 0.4, True, True),  # texts say "as .. as" of it, and it is seldom a noun
    ("expert", 0.9, False, True), ("fathers", 0.0, True, False), ("experts", 0.0, False, False),  # and a plural is never what somebody is like
])
def test_a_word_for_a_person_is_a_quality_only_where_texts_say_what_is_so(cli, likeness_file, alter, monkeypatch, word, noun, listed, asked):
    monkeypatch.setattr(korean, "PERSONS", frozenset({"father"}))
    monkeypatch.setattr("brain.create.PERSONS", frozenset({"father"}))
    people = [(PUT, (w, 18)) for w in ("father", "expert", "fathers", "experts")] + ["insert into name select id, '전문가' from word where text = 'expert'"]
    file = alter(likeness_file, *people, *says(("전문가", "expert", "어떤 일을 잘 아는 사람.")), ("update word set noun = ? where text = ?", (noun, word)), (TIE, ("assoc", 0.9, "anvil", word)))
    like = lambda: cli("create", "--memory", str(file), "like", word)
    assert like()[::2] == (2, f"'{word}': {WHOM['quality']}\n")  # nothing is "as expert as" yet
    alter(file, (TIE, ("as", 90, word, "anvil")))
    assert (like()[0] == 0) == asked and (asked or like()[2] == f"'{word}': {WHOM['quality']}\n")


@pytest.mark.parametrize("cue, more", [("jew", ()), ("jews", ()), ("blackface", ()), ("유대인", says(("유대인", "jew", "유대교를 믿는 사람."))), ("놈", ())])
def test_a_people_is_no_cue_of_a_word_problem(cli, memory_file, alter, cue, more):
    file = str(alter(memory_file, (PUT, ("jew", 18)), (PUT, ("blackface", 6)), (PUT, ("유대인", 0)), (PUT, ("놈", 0)), *more))
    code, out, err = cli("create", "--memory", file, "link", cue, "김치" if korean.HANGUL.search(cue) else "cake")
    assert (code, out, err) == (2, "", f"'{cue}': {WHOM['link']}\n")


def test_with_a_people_that_things_are_named_after_only_such_things_are_said_and_nobody(cli, memory_file, alter):
    """Swiss cheese, but neither what lies near the word nor whom or what somebody once called Swiss."""
    more = [(TIE, ("comp", 1, "swiss", w)) for w in ("mason", "dog", "wall")] + [(TIE, ("assoc", 0.9, "swiss", "house")), (TIE, ("comp", 1, "cake", "house"))]
    out = cli("create", "--memory", str(alter(memory_file, *more)), "link", "swiss", "cake")[1]
    assert {"초콜릿", "치즈"} & {i.partition("(")[0] for i in ideas(out)} and {"cheese", "chocolate", "wall"} <= set(re.findall(r"\((\w+)\)  swiss", out.replace("chocolate  swiss", "(chocolate)  swiss")))
    assert not any(w in out.split("생각  ")[1] for w in ("mason", "dog", "house"))


def test_a_slip_of_the_dictionary_is_not_repeated(create, memory, monkeypatch):
    brick = memory.find("brick")
    assert "같이 묶인 말  벽돌  (" in create("uses", "전돌")[1] and create("uses", "벽돌")[1].startswith("물음  벽돌(brick)의 새 쓰임\n") and korean.korean(memory, brick) == "벽돌"
    monkeypatch.setattr(korean, "hand", lambda: {"names": {}, "asked": {}, "wrong": {"벽돌": ["brick"]}, "before": {}})
    assert "같이 묶인 말" not in create("uses", "전돌")[1] and create("uses", "벽돌")[1].startswith("물음  벽돌(block)의 새 쓰임\n") and korean.korean(memory, brick) is None


def test_what_only_may_be_somebody_is_used_like_a_thing_but_never_likened(cli, likeness_file, alter):
    file = str(alter(likeness_file, "update word set cat = 18 where text = 'snail'"))  # a person first for WordNet, and no dictionary knows better
    assert cli("create", "--memory", file, "uses", "snail")[0] == 0
    code, out, err = cli("create", "--memory", file, "like", "slow", "snail")
    assert (code, out) == (2, "") and err.startswith("'snail': 사람을 무엇에 빗대면")


def test_a_word_is_a_quality_when_somebody_or_some_text_says_that_something_is_so(likeness_file):
    m = Memory(likeness_file)
    known = subject(m, "quality")
    assert known(m.find("slow")) > known(m.find("hard")) > 0 and known(m.find("mason")) is None  # that masons come to mind easily makes nothing so


def test_a_quality_that_is_seldom_a_person_can_be_asked_about(ask, monkeypatch):
    monkeypatch.setattr("brain.create.PERSONS", frozenset({"hard"}))  # hard is no noun
    assert ask("like", "hard", "train")[0] == 0


def test_the_first_sense_of_a_name_decides_whether_somebody_is_meant(cli, memory_file, alter, monkeypatch):
    says = lambda name, *senses: [(SAYS, (name, "명사", 0, en, gloss)) for en, gloss in senses]
    file = str(alter(memory_file, *says("포수", ("hammer", "짐승을 잡는 사람."), ("stone", "돌.")), *says("망치", ("hammer", "못을 박는 연장."), ("stone", "돌을 다루는 사람."), ("bread", "빵."))))
    uses = lambda name: cli("create", "--memory", file, "uses", name)
    code, _, err = uses("포수")
    assert code == 2 and "'포수': 사람은 물건이 아니라서" in err
    out = uses("망치")[1]
    assert out.startswith("물음  망치(hammer)의 새 쓰임\n") and "  다른 뜻  bread  (" in out  # and no word on the one who works stones
    monkeypatch.setattr(korean, "PERSONS", frozenset({"hammer", "bread"}))
    monkeypatch.setattr("brain.create.PERSONS", frozenset({"hammer", "bread"}))
    code, _, err = uses("망치")
    assert code == 2 and "'망치': 기억에는 hammer라는 낱말 하나로 들어 있어서 사람을 가리키는 뜻과 갈리지 않습니다" in err


def test_a_name_that_leads_only_to_what_is_not_said_is_unknown(create, memory, monkeypatch):
    monkeypatch.setattr("brain.create.UNSAID", frozenset({"brick", "hat"}))
    assert create("uses", "전돌")[::2] == (2, "'전돌': 기억에 없는 물건입니다. 영어로 적으면 찾을 수도 있습니다\n")
    assert create("uses", "모자")[1].startswith("물음  모자(cap)의 새 쓰임\n")  # its other sense
    assert create("uses", "brick")[0] == 0  # somebody who asks for it in English is answered
    monkeypatch.setattr("brain.create.PEOPLES", frozenset({"brick"}))
    assert [memory.texts[s.word] for s in candidates(memory, "전돌", "uses")] == ["brick"]  # and is refused with the reason


def test_a_korean_plural_goes_by_its_singular_unless_it_is_a_word_itself(memory):
    found = lambda text: [memory.texts[s.word] for s in candidates(memory, text, "uses")]
    assert found("벽돌들") == found("벽돌") != [] == found("뷁들")
    (_, name), _ = meant(memory, "벽돌들", "uses")
    assert name == "벽돌들"


def test_a_name_that_belittles_is_not_given(create, memory, monkeypatch):
    stone = memory.find("stone")
    assert korean.korean(memory, stone) == "돌" and "같이 묶인 말  벽돌  (" in create("uses", "전돌")[1]
    monkeypatch.setattr(korean, "UNSAID_KO", frozenset({"돌"}))
    monkeypatch.setattr("brain.create.UNSAID_KO", frozenset({"벽돌"}))
    assert korean.korean(memory, stone) is None and "같이 묶인 말" not in create("uses", "전돌")[1]


def test_a_single_letter_is_no_first_word_to_ask_for(cli, memory_file, alter):
    tie = "insert into edge select 'assoc', a.id, b.id, 0.5 from word a, word b where a.text = 'b' and b.text = 'brick'"
    file = str(alter(memory_file, "insert into word select max(id) + 1, 'b', 1, 10, 3, 4.5, null from word", tie))
    assert cli("create", "--memory", file, "free", "b")[::2] == (2, "'b': 연상 자료에 없는 말입니다\n")


def test_the_table_made_by_hand_is_korean_and_says_nothing_twice():
    table = tomllib.loads(korean.HAND.read_text(encoding="utf-8"))
    assert set(table) == {"names", "asked", "wrong", "before", "verbs"}
    assert all(korean.HANGUL.search(ko) for ko in [*table["names"].values(), *table["asked"], *table["wrong"], *table["before"]])
    assert not any(korean.HANGUL.search(en) for en in [*table["names"], *sum([*table["asked"].values(), *table["wrong"].values()], []), *table["before"].values()])
    assert table["names"]["doorstop"] == "문 버팀쇠" and {"열린": "open", "고장난": "broken"}.items() <= table["before"].items()


real = pytest.mark.skipif(not MEMORY.exists(), reason="no memory file; run tools/fetch_creative.py and tools/build_creative.py")
EVERYDAY = {  # what the whole memory takes a question to be about; a question on somebody is refused
    "uses": "벽돌=brick 신발=shoe 배=boat 사과=apple 다리=bridge 차=car 휴지=toilet_paper 핸드폰=mobile_phone 인형=doll 로봇=robot 허수아비=scarecrow shoes=shoe scissors=scissors potatoes=potato "
            "눈=snow 병=bottle 풀=glue 종=bell 우리=hutch 무덤=grave 감옥=prison china=china turkey=turkey nail=nail palm=palm chest=chest patient= "
            "사람= 의사= 군인= 경찰= 흑인= 유대인= 남자= 여자= 아내= 학생= 아기= 장님= 나= doctor= gypsy= jew= jimmy= babysitter= farm-worker= foster-family= gunfighter= "
            "피부= 육체= 가슴= 손= 손톱= 뼈= 암= 감기= 시체= 죽음= skin= bodies= cancer= 중국= 터키= 미국= China= france= ghetto=",
    "topic": "기차=train 기차들=train 꽃=flower 하늘=sky 사랑=love 인생=life 수업=class 영화=movie 음식=food 도시=city china=china 피부=skin 남자= 여자= 아이= 의사= 경찰= 학생= 흑인= 유대인= 너= man= "
             "teacher= youth= army= kids= blacks= 중국= 일본= China= india= 빈민가=",
    "quality": "느린=slow 빨간=red 검은=black 늙은=old 날카로운=sharp 시끄러운=noisy 가벼운=light 쓴=bitter 텅빈=empty 고장난=broken 열린=open 떨어지는=falling 얼어붙은=frozen 녹색=green "
               "black=black rich=rich poor=poor expert=expert patient=patient 흑인= 유대인= jewish= blacks= women= children= girls= father= friend=",
    "free": "의자=chair 사랑=love 엄마=mom 의사=doctor 왕=king 군인=soldier 손=hand 중국=china 흑인= 유대인= 집시= jew= greeks= nazis= deaf= b=",
}


@real
@pytest.mark.parametrize("kind", EVERYDAY)
def test_everyday_questions_are_taken_the_way_they_are_meant(kind):
    memory, got = Memory(MEMORY), {}
    for name in (asked := dict(pair.split("=") for pair in EVERYDAY[kind].split())):
        try:
            (word, _), _ = meant(memory, name, kind)
            got[name] = memory.texts[word].replace(" ", "_")
        except ValueError:
            got[name] = ""
    assert got == asked


@real
def test_the_real_memory_knows_every_word_of_the_table():
    memory, table = Memory(MEMORY), korean.hand()
    assert [en for en in [*table["names"], *sum([*table["asked"].values(), *table["wrong"].values()], []), *table["before"].values()] if en not in memory.ids] == []


@real
def test_whoever_is_on_a_list_is_not_asked_about_however_they_are_written():
    """Every person and people of the lists, their plurals and their other spellings. Left are words of their own."""
    memory, through = Memory(MEMORY), set()

    def finds(name, kind):
        try:
            return cues(memory, [name, "cake"]) and name if kind == "link" else memory.texts[meant(memory, name, kind)[0][0]]
        except ValueError:
            return None

    for who in PERSONS:
        plural = who[:-1] + "ies" if who.endswith("y") else who + "es" if who.endswith(("s", "x", "z", "ch", "sh")) else who + "s"
        for name in {who, who + "s", plural, who.replace(" ", ""), who.replace(" ", "-"), who.capitalize()}:
            for kind in ("uses", "topic", *(("quality", "free") if who in PEOPLES else ()), *(("link",) if who in PEOPLES - NAMED_AFTER else ())):
                through |= {word} if (word := finds(name, kind)) else set()
    assert through == {"humanities", "riches"}


def test_things_are_named_after_peoples_and_what_belittles_is_none():
    assert NAMED_AFTER < PEOPLES and not BELITTLING & PEOPLES and {"swiss", "french"} <= NAMED_AFTER and not {"jew", "gypsy", "muslim", "black"} & NAMED_AFTER
