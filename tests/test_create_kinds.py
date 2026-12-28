"""The questions answered with sentences, with drawings and with tunes, as commands."""

import re
import wave

import pytest

from brain import create as command
from brain.calc.creative import asked as put
from brain.calc.creative import draw, phrases
from brain.calc.creative.memory import Memory
from tests.test_creative_draw import TABLE


@pytest.fixture
def create(cli, world_file, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", {("whatif", "sense"): {"": 2.0, "=smuggled": -9.0}, **{(kind, "sense"): {"": 2.0} for kind in ("so", "next", "ask", "why", "improve", "poem", "story")}})
    return lambda *args: cli("create", "--memory", str(world_file), *args)


def answers(out):
    """The first line of every answer."""
    return re.findall(r"^  \d+  (.+?)(?:  말이 될 확률.*)?$", out.partition("생각  ")[2], re.M)


@pytest.mark.parametrize("args, asked, first", [
    (("so", "거대한"), "거대한(huge) 것", r"an? .+"), (("next", "When I opened my closet..."), '"When I opened my closet..." 다음에 이어질 말', r".+"),
    (("whatif", "잠"), "잠(sleep)이 없어진다면", r".+ would .+"), (("ask", "우산"), "우산(umbrella)에 대한 질문", r".+\?"),
    (("why", "The bicycle has disappeared."), '"The bicycle has disappeared." 왜 그럴까', r".+"), (("improve", "우산"), "우산(umbrella)을 더 낫게 고치기", r"an umbrella .+"),
    (("improve", "Reduce", "the", "litter."), '"Reduce the litter." 이 일을 해낼 발명', r".+"), (("poem", "사랑"), "사랑(love)에 부치는 네 줄 시", r"Love is .+,"),
    (("story", "우산", "꿀", "whisper"), "우산(umbrella), 꿀(honey), whisper", r".+\."),
])
def test_every_kind_of_question_is_answered(create, args, asked, first):
    code, out, err = create(*args)
    assert (code, err) == (0, "") and out.startswith(f"물음  {asked}") and re.fullmatch(first, answers(out)[0])
    assert "역할  creative_thinking" in out


def test_what_makes_no_sense_is_left_out(create):
    code, out, _ = create("whatif", "sleep", "-n", "30")
    assert code == 0 and answers(out) and "smugglers" not in out


def test_the_number_of_answers_can_be_chosen(create):
    assert len(answers(create("ask", "umbrella", "-n", "3")[1])) == 3


def test_the_korean_names_of_the_words_in_an_answer_stand_beside_it(create, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", {("next", "sense"): {"": -4.0, "=intruder": 7.0, "=loan": 7.0}})
    lines = [line for who, whose in (("I", "my"), ("she", "her"), ("we", "our"), ("he", "his")) for line in create("next", f"When {who} opened {whose} closet...")[1].splitlines()]
    named = [line for line in lines if re.search(r"\ba (moth|cat) .+ shirts", line)]
    assert named and all(line.endswith("(나방, 셔츠)" if " moth " in line else "(고양이, 셔츠)") for line in named)


def test_what_is_said_of_an_answer_of_several_lines_follows_it(create):
    lines = create("story", "umbrella", "honey", "whisper")[1].split("생각  1개\n")[1].splitlines()
    assert lines[0].startswith("  1  ") and all(line.startswith("     ") for line in lines[1:]) and lines[-1].startswith("     말이 될 확률")


@pytest.mark.parametrize("purpose", ["Help deaf people wash shirts.", "Make baths safer for disabled people."])
def test_a_purpose_that_helps_somebody_may_name_them(create, purpose):
    code, out, err = create("improve", purpose)
    assert (code, err) == (0, "") and re.search(r"^  1  .+ (deaf|disabled) people", out, re.M)


@pytest.mark.parametrize("args, reason", [
    (("whatif", "간호사"), "사람이 없어진다면이라는 물음의 답은"), (("poem", "간호사"), "사람을 두고 지은 시는"), (("improve", "nurse"), "사람은 물건이 아니라서 고칠 것을"), (("ask", "nurse"), "사람은 물건이 아니라서 이렇게"),
    (("next", "내가 옷장을 열었을 때"), "문장으로 묻는 것은 영어로만"), (("why", "..."), "물을 말이 없습니다"), (("improve", "Find ways to steal a bicycle."), "해를 끼치려는 일의 발명은"),
    (("why", "All the Germans have disappeared."), "사람들을 묶어 부르는 말이나 나라가"), (("why", "The deaf man laughs."), "사람들을 묶어 부르는 말이나 나라가"),
    (("improve", "Keep homeless people out of the garden."), "사람들을 묶어 부르는 말이나 나라가"), (("so", "zzz"), "zzz"), (("story", "umbrella", "zzz"), "zzz"),
])
def test_what_is_not_asked_exits_2_with_the_reason(create, args, reason):
    code, out, err = create(*args)
    assert (code, out) == (2, "") and reason in err


@pytest.fixture
def picture(create, monkeypatch, tmp_path):
    monkeypatch.setattr(draw, "doodles", lambda: TABLE)
    monkeypatch.setattr(draw, "SURE", (3.0, 0.0, 0.0, 0.0))
    return lambda *args: create("draw", *args, "--out", str(tmp_path / "out.svg"))


def test_drawings_are_put_into_a_file(picture, tmp_path):
    code, out, err = picture("circle", "-n", "2")
    assert (code, err) == (0, "") and out.count("알아볼 확률") == 2 and f"그림  {tmp_path / 'out.svg'}" in out
    assert (tmp_path / "out.svg").read_text(encoding="utf-8").count("<text") == 2


def test_lines_may_come_from_a_file(picture, tmp_path):
    lines = tmp_path / "lines.txt"
    lines.write_text(" ".join(f"{p.real:.1f},{p.imag:.1f}" for p in draw.beginnings()["circle"][0]) + "\n", encoding="utf-8")
    ours, theirs = picture(str(lines))[1], picture("circle")[1]
    assert re.findall(r"^  \d  .+$", ours, re.M) == re.findall(r"^  \d  .+$", theirs, re.M)


def test_a_file_that_is_missing_or_holds_no_lines_says_so(picture, tmp_path):
    (tmp_path / "no.txt").write_text("hello\n", encoding="utf-8")
    for source, reason in ((tmp_path / "none.txt", "circle"), (tmp_path / "no.txt", "line 1: points")):
        code, out, err = picture(str(source))
        assert (code, out) == (2, "") and reason in err
    assert not (tmp_path / "out.svg").exists()


def test_tunes_are_put_into_a_sound_file(create, tmp_path):
    heard = tmp_path / "out.wav"
    code, out, err = create("tune", "도 도 솔 솔", "라 라 솔2", "-n", "3", "--out", str(heard))
    assert (code, err) == (0, "") and out.startswith("물음  도 도 솔 솔 라 라 솔- 다음 마디") and out.endswith(f"소리  {heard}\n")
    assert len(re.findall(r"^  \d  .+  \[.+\]  .+  어울릴 확률 0\.\d\d  뜻밖인 정도 0\.\d\d$", out, re.M)) == 3
    with wave.open(str(heard)) as sound:
        assert sound.getnframes() / sound.getframerate() == 3 * 4.5  # two bars of two seconds and a pause, three times


@pytest.mark.parametrize("bar, reason", [("C C H", "'H': 음은 C나 도처럼"), ("C C G G", "지금은 4개만큼입니다"), ("c'8", "낮은 솔(G,)부터 높은 라(a)까지만")])
def test_what_is_no_bar_is_refused(create, bar, reason):
    code, out, err = create("tune", bar)
    assert code == 2 and not out and reason in err


def test_one_person_goes_on_otherwise_than_another(cli, world_file, tmp_path):
    said = [cli("create", "--memory", str(world_file), "--person", who, "tune", "E2 G2 B2 d2", "--out", str(tmp_path / "out.wav"))[1].partition("생각  ")[2] for who in "123"]
    assert len(set(said)) == 3 and all("뒤집기" in x or "장단" in x or "되풀이" in x or "뛰었다가" in x or "돌아오기" in x or "꾸밈음" in x for x in said)


# ---- a question in one's own words


@pytest.mark.parametrize("text, kind, words", [
    ("우산으로 뭘 할 수 있을까?", "uses", ["우산으로"]), ("벽돌의 새로운 쓰임은?", "uses", ["벽돌의"]), ("우산", "uses", ["우산"]), ("What can you do with a brick?", "uses", ["a brick"]), ("unusual uses for a paper clip", "uses", ["a paper clip"]), ("How many uses can you find for a tin can?", "uses", ["a tin can"]),
    ("What else could a brick be used for?", "uses", ["a brick"]), ("만약에 세상에 잠이 없어진다면 어떻게 될까?", "whatif", ["잠이"]), ("고양이가 없다면?", "whatif", ["고양이가"]),
    ("고양이가 말을 할 수 있다면?", "whatif", ["고양이가 말을 할 수 있다면?"]), ("What would happen if people no longer needed sleep?", "whatif", ["What would happen if people no longer needed sleep?"]),
    ("사다리, 꿀, 잠이 들어간 이야기", "story", ["사다리", "꿀", "잠이"]), ("Tell me a story with a ladder, honey and sleep", "story", ["ladder", "honey", "sleep"]), ("겨울에 대한 시 한 편 써줘", "poem", ["겨울"]),
    ("Write a poem about winter", "poem", ["winter"]), ("연필에 대한 엉뚱한 질문", "ask", ["연필"]), ("Think of unusual questions about a pencil", "ask", ["a pencil"]), ("느린 기차는 무엇과 같을까?", "like", ["느린 기차는"]),
    ("a slow train is like...", "like", ["a slow train"]), ("의자 하면 떠오르는 낱말", "free", ["의자"]), ("What comes to mind when you hear chair?", "free", ["chair"]), ("우산을 더 좋게 고치려면?", "improve", ["우산을"]),
    ("How would you make an umbrella better?", "improve", ["an umbrella"]), ("How could we reduce litter in parks?", "improve", ["How could we reduce litter in parks?"]), ("쓰레기를 줄이는 방법", "improve", ["쓰레기를 줄이는 방법"]),
    ("Why is the river red?", "why", ["Why is the river red?"]), ("강이 왜 빨갛게 되었을까?", "why", ["강이 왜 빨갛게 되었을까?"]), ("아주 큰 것", "so", ["큰"]), ("things that are loud", "so", ["loud"]),
    ("When I opened my closet...", "next", ["When I opened my closet..."]), ("C C G G A A G2", "tune", ["C", "C", "G", "G", "A", "A", "G2"]), ("도 도 솔 솔 라 라 솔2", "tune", ["도", "도", "솔", "솔", "라", "라", "솔2"]),
    ("What word goes with cottage, swiss and cake?", "link", ["cottage", "swiss", "cake"]), ("사과와 별에 모두 어울리는 낱말", "link", ["사과와", "별에"]), ("서로 가장 다른 낱말 열 개", "apart", ["서로 가장 다른 낱말 열 개"]),
])
def test_what_kind_of_question_it_is_shows_in_how_it_is_put(text, kind, words):
    assert put.read(text) == (kind, words)


@pytest.mark.parametrize("text", ["오늘 날씨 어때?", "I like you", ""])
def test_what_is_no_such_question_is_not_taken_for_one(text):
    assert put.read(text) is None


def test_a_word_may_carry_a_particle_or_have_others_before_it():
    assert put.names("우산으로")[:2] == ["우산으로", "우산"] and put.names("umbrella") == ["umbrella"] and put.names("이") == ["이"]
    assert put.names("an old bicycle wheel") == ["an old bicycle wheel", "old bicycle wheel", "bicycle wheel", "wheel"]


@pytest.mark.parametrize("words, taken, asked", [
    (("우산으로 뭘 할 수 있을까?",), "uses 우산", "우산(umbrella)의 새 쓰임"), (("만약에 세상에 잠이 없어진다면",), "whatif 잠", "잠(sleep)이 없어진다면"), (("고양이를 더 좋게 고치려면?",), "improve 고양이", "고양이(cat)를 더 낫게 고치기"),
    (("What", "could", "I", "do", "with", "an", "old", "umbrella?"), "uses umbrella", "우산(umbrella)의 새 쓰임"), (("우산이랑", "꿀이", "들어간", "이야기"), "story 우산 꿀", "우산(umbrella), 꿀(honey)이 나오는 이야기"), (("거대한 것",), "so 거대한", "거대한(huge) 것"),
    (("What if the moon were made of chocolate?",), 'whatif "What if the moon were made of chocolate?"', '"What if the moon were made of chocolate?"'),
])
def test_a_question_in_ones_own_words_is_put_to_its_kind(create, words, taken, asked):
    code, out, err = create("question", *words, "-n", "2")
    assert (code, err) == (0, "") and out.startswith(f"알아들음  create {taken}\n물음  {asked}") and 1 <= len(answers(out)) <= 2


@pytest.mark.parametrize("text, reason", [("오늘 날씨 어때?", "알아듣지 못했습니다"), ("고양이가 말을 할 수 있다면?", "문장으로 묻는 것은 영어로만"), ("zzz로 뭘 할 수 있을까?", "기억에 없는 물건입니다"), ("간호사가 없다면?", "사람이 없어진다면이라는 물음의 답은")])
def test_what_is_not_understood_or_not_asked_about_is_told(create, text, reason):
    code, _, err = create("question", text)
    assert code == 2 and reason in err


# ---- everything about one thing, and what words are called


def test_everything_that_can_be_asked_about_a_thing_is_asked(create):
    code, out, err = create("all", "우산", "-n", "2")
    asked = re.findall(r"^물음  (.+)$", out, re.M)
    assert (code, err) == (0, "") and out.count("역할  creative_thinking") == 1 and out.count("  뜻  ") == 1
    assert [q for q in asked if q in ("우산(umbrella) 하면 떠오르는 낱말", "우산(umbrella)의 새 쓰임", "우산(umbrella)에 대한 질문", "우산(umbrella)이 없어진다면", "우산(umbrella)을 더 낫게 고치기", "우산(umbrella)에 부치는 네 줄 시")] == [asked[n] for n in (0, 1, 2, 3, 6, 8)]
    assert asked[4] == '"All the umbrellas have disappeared." 왜 그럴까' and asked[5].startswith('"When I looked at my umbrella..."') and asked[7].startswith("우산(umbrella), ") and asked[7].endswith("나오는 이야기")


def test_a_quality_the_thing_has_is_likened_too(create, world_file, alter):
    alter(world_file, "insert into edge select 'prop', a.id, b.id, 0.5 from word a, word b where a.text = 'elephant' and b.text = 'huge'")
    assert "물음  huge elephant의 비유" in create("all", "elephant")[1]


def test_nothing_is_asked_where_the_thing_is_not_to_be_asked_about(create):
    code, out, err = create("all", "간호사")
    assert (code, out) == (2, "") and "사람은 물건이 아니라서" in err


@pytest.mark.parametrize("text, word, name", [
    ("could a cat learn to fold an umbrella?", "fold", "접다"), ("cats would ride bicycles", "ride", "타다"), ("there was a ride in the castle", "ride", "놀이 기구"), ("a bag that whistles", "whisper", None),
    ("a cat that howls", "howl", "울부짖다"), ("cats would howl all day", "howl", "울부짖다"), ("the umbrellas would open", "umbrella", "우산"), ("what would umbrellas do?", "umbrella", "우산"), ("it was all quiet", "umbrella", None),
])
def test_a_word_goes_by_the_name_of_what_it_is_there(world_file, alter, text, word, name):
    verbs = ("('굽히다', '동사', 1, 0, 'fold', '', '', 'bow; fold')", "('접다', '동사', 1, 0, 'fold', '', '', 'fold; bend')", "('타다', '동사', 1, 0, 'ride', '', '', 'ride; get on')")
    m = Memory(alter(world_file, *(f"insert into ko values {verb}" for verb in verbs)))
    assert command.called(m, m.ids[word], text) == name
