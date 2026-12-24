"""The command `create` on the small memory and the real structure."""

import argparse
import random
import re
import sqlite3
import tomllib

import pytest

from brain.calc.creative import apart, korean, link, uses
from brain.calc.creative.memory import Memory
from brain.calc.creative.people import person
from brain.calc.creative.think import Mind
from brain.create import IDEAL, MEMORY, spelled, subject, thinker


@pytest.fixture
def create(cli, memory_file):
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
    anvil, doorstop = (next(line for line in out.split("생각  ")[1].splitlines() if thing in line) for thing in ("anvil", "doorstop"))
    assert anvil.endswith("  벽돌(brick)이 그렇게 쓰였다는 글 4편, 돌(stone)을 그렇게 바꿔 쓴 답 90개")
    assert doorstop.endswith("  돌(stone)을 그렇게 바꿔 쓴 답 9개, 벽돌(brick)이 그렇게 쓰였다는 글 7편")  # it was found along the way of people


def test_the_numbers_beside_an_idea_are_those_of_the_calculation(create, memory):
    out, brick = create("uses", "벽돌")[1], memory.find("brick")
    things = [memory.find(re.sub(r".*\((.*)\)", r"\1", name)) for name in ideas(out)]
    assert len(things) == 5
    assert numbers(out, "될 확률") == [round(uses.works(memory, brick, t), 2) for t in things]
    assert numbers(out, "독창성") == [round(uses.clues(memory, brick, t)["new"], 1) for t in things]
    assert min(numbers(out, "될 확률")) >= IDEAL["uses"].strict > 0


def test_the_same_question_in_english_gets_the_same_ideas(create):
    assert ideas(create("uses", "벽돌")[1]) == ideas(create("uses", "brick")[1]) != []


def test_an_idea_that_goes_by_the_name_of_the_object_or_of_an_earlier_one_is_not_said(create, monkeypatch):
    assert ideas(create("uses", "벽돌")[1]) == ["걸이(rack)", "anvil", "문 버팀쇠(doorstop)", "블록(block)", "선반(shelf)"]
    monkeypatch.setattr(korean, "hand", lambda: {"names": {"anvil": "선 반"}, "asked": {}})  # and the memory calls the rack so, too, and the block a 벽돌
    assert ideas(create("uses", "벽돌")[1]) == ["선반(rack)", "doorstop"]
    assert ideas(create("uses", "벽돌", "-n", "2")[1]) == ["선반(rack)", "doorstop"]  # still as many as were asked for
    assert ideas(create("uses", "brick", "-n", "1")[1]) == ["선반(rack)"]


def test_the_question_keeps_the_name_it_was_asked_by(create):
    out = create("uses", "전돌")[1]
    assert out.startswith("물음  전돌(brick)의 새 쓰임\n  뜻  brick  바닥에 까는 벽돌.\n  같이 묶인 말  벽돌  (영어로는 모두 brick이라서 기억이 가르지 못합니다)\n역할  ")
    assert "전돌(brick)이 그렇게 쓰였다는 글 7편" in out and "벽돌(brick)" not in out
    assert ideas(out) == ideas(create("uses", "벽돌")[1])


def test_a_word_with_several_senses_says_which_one_it_took(create):
    assert "  뜻  hat  머리에 쓰는 것.\n  다른 뜻  cap  (" in create("uses", "모자")[1]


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
    assert "쓸모 평가=꺼짐" in out and min(numbers(out, "될 확률")) < 0.1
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
    assert create("--reading", "both", "uses", "벽돌")[::2] == (2, "--reading both: number, originality, place 가운데 하나를 적습니다\n")


def test_a_person_whose_search_is_weak_has_fewer_ideas(create):
    count = lambda *more: sum(len(ideas(create(*more, "--person", str(n), "uses", "벽돌", "-n", "4")[1])) for n in range(12))
    assert count("--cut", ANGULAR, "--reading", "originality") >= count() > count("--cut", ANGULAR, "--reading", "number")


@pytest.mark.parametrize("question", [("link", "cottage", "swiss", "cake"), ("apart",), ("free", "벽돌")])
def test_what_the_studies_did_not_ask_is_not_weakened(create, question):
    out = create("--cut", ANGULAR, *question)[1]
    assert "떠올리기=약해짐" in out and "\n읽기  없음  " in out
    assert out.split("생각  ", 1)[1] == create(*question)[1].split("생각  ", 1)[1]


def test_a_likeness_shows_how_well_it_goes_how_far_it_is_and_who_says_so(ask):
    code, out, err = ask("like", "느린", "기차")
    assert (code, err) == (0, "")
    assert out.startswith("물음  느린(slow) 기차(train)의 비유\n  뜻  slow  움직임이 빠르지 않다.\n  뜻  train  선로 위를 달리는 차.\n역할  ")
    assert "  1  snail  어울릴 확률 0.99  거리 1.00  책이 그렇게 견준 횟수 80, 그 성질에서 이것을 떠올린 사람 5%\n" in out
    assert "  2  tram  어울릴 확률 1.00  거리 0.30  책이 그렇게 견준 횟수 80, 그렇다고 설명한 사람 60%\n" in out


def test_a_quality_alone_asks_what_has_it(ask):
    alone = ask("like", "느린")[1]
    assert alone.startswith("물음  느린(slow) 것\n") and "거리" not in alone and ideas(alone)[:2] == ["tram", "snail"]
    for more in ("것", "거", "물건"):
        assert ask("like", "느린", more)[1] == alone
    assert ideas(ask("like", "slow", "things")[1]) == ideas(ask("like", "slow")[1]) == ideas(alone)


def test_an_english_likeness_is_asked_without_its_articles(ask):
    out = ask("like", "the", "slow", "train")[1]
    assert out.startswith("물음  slow train의 비유\n역할  ")
    assert out == ask("like", "slow train")[1] and ideas(out) == ideas(ask("like", "느린 기차")[1])


@pytest.mark.parametrize("cut, gone, left", [("ctx-10d:ctx-10v", "가치 매기기", "tram"), ("ctx-10r:ctx-10d", "쓸모 평가", "night train")])
def test_a_likeness_takes_the_same_stages_as_a_use(ask, cut, gone, left):
    out = ask("--cut", cut, "like", "느린", "것" if left == "night train" else "기차")[1]
    assert f"{gone}=꺼짐" in out and left in ideas(out)[0]


@pytest.mark.parametrize("args, reason", [
    (("뷁", "기차"), "'뷁': 어떤 성질인지 기억에 없는 말입니다. 영어로"),
    (("fluffy", "train"), "'fluffy': 어떤 성질인지 기억에 없는 말입니다"),
    (("느린", "뷁"), "'뷁': 기억에 없는 말입니다"),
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


def test_a_person_who_follows_the_strongest_links_says_them_on_every_side(create, monkeypatch):
    monkeypatch.setattr("brain.create.person", lambda rng: Mind(gain=50.0))
    assert [line.split("  ", 2)[2] for line in create("--person", "1", "free", "벽돌")[1].splitlines() if line.startswith("생각  ")] == ["벽(wall)"] * 3


def test_a_simulated_person_is_the_same_one_every_time_and_not_the_ideal_thinker(create):
    said = {seed: ideas(create("--person", str(seed), "uses", "벽돌")[1]) for seed in range(6)}
    assert said[3] == ideas(create("--person", "3", "uses", "벽돌")[1])
    assert any(one != ideas(create("uses", "벽돌")[1]) for one in said.values())
    assert thinker(argparse.Namespace(person=3, kind="uses"))[0] == person(random.Random("person 3"))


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


def test_the_memory_may_lie_anywhere(cli, memory_file, tmp_path):
    odd = tmp_path / "a#b?c %41"
    odd.mkdir()
    memory_file.rename(odd / "memory.sqlite")
    assert cli("create", "--memory", str(odd / "memory.sqlite"), "uses", "벽돌")[0] == 0
    assert sorted(p.name for p in odd.iterdir()) == ["memory.sqlite"]


def test_without_the_role_the_command_says_which_file_is_missing(cli, data, memory_file):
    (data / "roles" / "creative_thinking.toml").unlink()
    code, out, err = cli("create", "--memory", str(memory_file), "uses", "벽돌", data=data)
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


# ---- Korean names


def test_the_name_made_by_hand_goes_before_the_dictionary(memory):
    known = subject(memory, "uses")
    assert korean.korean(memory, memory.find("doorstop")) == "문 버팀쇠"
    assert korean.korean(memory, memory.find("stone")) == "돌"
    assert korean.korean(memory, memory.find("dog")) is None
    assert [memory.texts[s.word] for s in korean.senses(memory, "문버팀쇠", known)] == ["doorstop"]
    assert [memory.texts[s.word] for s in korean.senses(memory, "빵", known)] == ["bread"]  # only the other dictionary has it


def test_of_two_things_with_one_name_the_better_known_comes_first_unless_the_table_says_otherwise(memory, monkeypatch):
    table = {"names": {"doorstop": "물건", "stone": "물건"}, "asked": {}}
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
    monkeypatch.setattr(korean, "hand", lambda: {"names": {"cheese": "말", "house": "말", "stone": "말"}, "asked": {}})
    assert [memory.texts[s.word] for s in korean.senses(memory, "말", subject(memory, "free"), nouns=False)] == ["house", "cheese"]  # more words lead to a house, none to a stone


@pytest.mark.parametrize("word, right", [("벽돌", "벽돌이"), ("의자", "의자가"), ("벽돌(brick)", "벽돌(brick)이"), ("의자(chair)", "의자(chair)가"),
                                         ("brick", "brick이"), ("Bottle", "Bottle이"), ("ring", "ring이"), ("ruler", "ruler가"), ("box", "box가"), ("belt", "belt가"), ("shoe", "shoe가")])
def test_the_particle_follows_the_last_sound(word, right):
    assert korean.with_particle(word, "이", "가") == right


@pytest.mark.parametrize("word, base", [
    ("높은", "높다"), ("추운", "춥다"), ("느린", "느리다"), ("긴", "길다"), ("빨간", "빨갛다"), ("낭만적인", "낭만적"), ("조용한", "조용하다"), ("재미있는", "재미있다"),
])
def test_a_word_before_a_noun_leads_to_its_dictionary_form(word, base):
    assert base in korean.bases(word)


def test_what_a_word_before_a_noun_says_is_an_adjective_first_and_never_a_noun(likeness_file):
    memory = Memory(likeness_file)
    known = subject(memory, "quality")
    found = lambda text: [memory.texts[s.word] for s in korean.described(memory, text, known)]
    assert found("느린") == ["slow"]
    assert found("굳는") == found("굳 는") == ["hard"]  # there is only a verb
    assert found("날") == []  # the day is a noun
    assert found("빨간") == []  # the table knows it, this memory does not


def test_who_is_a_person_and_who_only_may_be_one(likeness_file, monkeypatch):
    db = sqlite3.connect(likeness_file)
    db.execute("update word set cat = 18 where text in ('snail', 'tram', 'anvil')")  # for WordNet
    db.executemany("insert into ko values (?, '명사', 1, 0, ?, '', ?, ?)", [(ko, en, gloss, en) for ko, en, gloss in [
        ("하인", "tram", "남의 집에서 일하는 사람."), ("늑대", "tram", "개와 비슷한 동물."), ("늑대", "tram", "(비유적으로) 음흉한 사람."), ("선원", "block", "배에서 일하는 사람들."),
    ]])
    db.commit()
    memory = Memory(likeness_file)
    ask = lambda test, word, name=None: test(memory, memory.find(word), name)
    assert ask(korean.somebody, "tram", "하인") and not ask(korean.somebody, "tram", "늑대") and not ask(korean.somebody, "block", "선원")
    assert ask(korean.people, "tram", "하인") and not ask(korean.people, "tram", "늑대") and ask(korean.people, "block", "선원")
    assert ask(korean.people, "snail") and not ask(korean.somebody, "snail")  # the dictionary knows nothing of it
    assert not ask(korean.people, "anvil")  # people turned stones into it
    assert not ask(korean.people, "train")
    monkeypatch.setattr(korean, "PERSONS", frozenset({"train"}))
    assert ask(korean.people, "train") and ask(korean.somebody, "train")


def test_the_table_made_by_hand_is_korean_and_says_nothing_twice():
    table = tomllib.loads(korean.HAND.read_text(encoding="utf-8"))
    assert set(table) == {"names", "asked", "before"}
    assert all(korean.HANGUL.search(ko) for ko in [*table["names"].values(), *table["asked"], *table["before"]])
    assert not any(korean.HANGUL.search(en) for en in [*table["names"], *sum(table["asked"].values(), []), *table["before"].values()])


@pytest.mark.skipif(not MEMORY.exists(), reason="no memory file; run tools/fetch_creative.py and tools/build_creative.py")
def test_the_real_memory_knows_every_word_of_the_table():
    memory, table = Memory(MEMORY), korean.hand()
    assert [en for en in [*table["names"], *sum(table["asked"].values(), []), *table["before"].values()] if en not in memory.ids] == []
