"""The command `create` on the small memory and the real structure."""

import tomllib

import pytest

from brain.calc.creative import korean
from brain.calc.creative.memory import Memory
from brain.create import MEMORY


@pytest.fixture
def create(cli, memory_file):
    return lambda *args: cli("create", "--memory", str(memory_file), *args)


def ideas(out):
    return [line.split()[1] for line in out.split("생각  ")[1].splitlines()[1:]]


def test_a_korean_question_gets_ideas_with_reasons_and_the_way_they_took(create):
    code, out, err = create("uses", "벽돌")
    assert (code, err) == (0, "")
    assert out.startswith("물음  벽돌(brick)의 새 쓰임\n  뜻  brick  집을 짓는 네모난 돌.\n역할  creative_thinking  창의 사고  근거=")
    assert "  단계 5  기본 모드 네트워크로 돌아가 다른 방향을 찾음  ctx-a9-46v → ctx-9a\n" in out
    assert "계산  떠올리기=켜짐  쓸모 평가=켜짐  가치 매기기=켜짐  방향 바꾸기=켜짐\n" in out
    doorstop = next(line for line in out.splitlines() if "(doorstop)" in line)
    assert doorstop.endswith("벽돌이 그렇게 쓰였다는 글 7편, 닮은 돌(stone)이 그렇게 쓰였다는 글 5편")


def test_the_same_question_in_english_gets_the_same_ideas(create):
    assert ideas(create("uses", "벽돌")[1]) == ideas(create("uses", "brick")[1]) != []


def test_a_word_with_several_senses_says_which_one_it_took(create):
    assert "  뜻  hat  머리에 쓰는 것.\n  다른 뜻  cap  (" in create("uses", "모자")[1]


def test_the_number_of_ideas_can_be_chosen(create):
    whole = ideas(create("uses", "벽돌")[1])
    assert ideas(create("uses", "벽돌", "-n", "2")[1]) == whole[:2]


def test_a_cut_connection_takes_only_the_stage_that_needs_it(create):
    code, out, _ = create("--cut", "ctx-10d:ctx-10v", "uses", "벽돌")
    assert code == 0
    assert "끊김  ctx-10d에서 ctx-10v로 지나갈 수 있는 연결이 구조에 없습니다" in out
    assert "계산  떠올리기=켜짐  쓸모 평가=켜짐  가치 매기기=꺼짐  방향 바꾸기=켜짐" in out
    assert ideas(out)


@pytest.mark.parametrize("question", [("uses", "벽돌"), ("link", "cottage", "swiss", "cake"), ("apart",), ("free", "벽돌")])
def test_without_the_search_nothing_comes_to_mind(create, question):
    code, out, _ = create("--cut", "ctx-TF:ctx-H", *question)
    assert code == 0
    assert "계산  떠올리기=꺼짐  쓸모 평가=꺼짐  가치 매기기=꺼짐  방향 바꾸기=꺼짐" in out
    assert out.endswith("생각  없음  떠올리는 단계가 끊겨 재료가 나오지 않습니다\n")


def test_one_word_for_three_cues_with_how_it_goes_with_each(create):
    code, out, _ = create("link", "cottage", "swiss", "cake")
    first = out.split("생각  ")[1].splitlines()[1]
    assert code == 0
    assert first.startswith("  1  치즈(cheese)  맞을 확률 ")
    assert first.endswith("  cottage+cheese  swiss+cheese  cheese+cake")


def test_korean_cues_stay_korean_and_are_marked_as_unchecked(create):
    code, out, _ = create("link", "김치", "된장", "부대")
    assert code == 0
    assert "확인하지 않은 시연" in out and "맞을 확률" not in out
    assert out.split("시연입니다\n")[1].startswith("  1  찌개  김치+찌개  된장+찌개  부대+찌개\n")


def test_ten_words_and_first_words(create):
    assert "생각  " in create("apart")[1]
    out = create("free", "벽돌")[1]
    assert "생각  흔한 쪽  " in out and "생각  드문 쪽  " in out
    assert create("free", "dog")[1].endswith("생각  없음  연상 자료에 없는 말입니다\n")


def test_a_simulated_person_is_the_same_one_every_time(create):
    asked = ("--person", "3", "uses", "벽돌")
    assert create(*asked) == create(*asked)


@pytest.mark.parametrize("args, reason", [
    (("uses", "없는말"), "'없는말': 기억에 없는 말입니다. 영어로"),
    (("uses", "zzz"), "'zzz': 기억에 없는 말입니다"),
    (("link", "김치"), "둘 이상"),
    (("link", "김치", "cake"), "모두 한국어로 적거나 모두 영어로"),
    (("link", "김치", "뷁뷁"), "'뷁뷁'"),
    (("--cut", "ctx-H:ctx-4", "uses", "벽돌"), "--cut ctx-H:ctx-4: 구조에 없는 연결입니다"),
    (("--cut", "ctx-H", "uses", "벽돌"), "--cut ctx-H: 구조에 없는 연결입니다"),
])
def test_what_cannot_be_asked_exits_2_with_the_reason(create, args, reason):
    code, out, err = create(*args)
    assert (code, out) == (2, "")
    assert reason in err


def test_a_missing_memory_says_how_to_make_one(cli, tmp_path):
    code, out, err = cli("create", "--memory", str(tmp_path / "none.sqlite"), "uses", "벽돌")
    assert (code, out) == (2, "")
    assert "tools/fetch_creative.py" in err and "tools/build_creative.py" in err


# ---- Korean names


def test_the_name_made_by_hand_goes_before_the_dictionary(memory_file):
    memory = Memory(memory_file)
    assert korean.korean(memory, memory.find("doorstop")) == "문 버팀쇠"
    assert korean.korean(memory, memory.find("stone")) == "돌"
    assert korean.korean(memory, memory.find("dog")) is None
    assert [memory.texts[s.word] for s in korean.senses(memory, "문버팀쇠")] == ["doorstop"]
    assert [memory.texts[s.word] for s in korean.senses(memory, "빵")] == ["bread"]  # only the other dictionary has it


def test_of_two_things_with_one_name_the_better_known_comes_first_unless_the_table_says_otherwise(memory_file, monkeypatch):
    memory, table = Memory(memory_file), {"names": {"doorstop": "물건", "stone": "물건"}, "asked": {}}
    monkeypatch.setattr(korean, "hand", lambda: table)
    found = lambda: [memory.texts[s.word] for s in korean.senses(memory, "물건")]
    assert found() == ["stone", "doorstop"]  # texts say what a stone served as, and nothing of the doorstop
    table["asked"]["물건"] = "doorstop"
    assert found() == ["doorstop", "stone"]


@pytest.mark.parametrize("word, right", [("벽돌", "벽돌이"), ("의자", "의자가"), ("벽돌(brick)", "벽돌(brick)이"), ("의자(chair)", "의자(chair)가"), ("tarp", "tarp이"), ("shoe", "shoe가")])
def test_the_particle_follows_the_last_sound(word, right):
    assert korean.with_particle(word, "이", "가") == right


def test_the_table_made_by_hand_is_korean_and_says_nothing_twice():
    table = tomllib.loads(korean.HAND.read_text(encoding="utf-8"))
    assert set(table) == {"names", "asked"}
    assert all(korean.HANGUL.search(ko) for ko in [*table["names"].values(), *table["asked"]])
    assert not any(korean.HANGUL.search(en) for en in [*table["names"], *table["asked"].values()])


@pytest.mark.skipif(not MEMORY.exists(), reason="no memory file; run tools/fetch_creative.py and tools/build_creative.py")
def test_the_real_memory_knows_every_word_of_the_table():
    memory, table = Memory(MEMORY), korean.hand()
    assert [en for en in [*table["names"], *table["asked"].values()] if en not in memory.ids] == []
