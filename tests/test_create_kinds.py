"""The questions answered with sentences, with drawings and with tunes, as commands."""

import re
import wave

import pytest

from brain.calc.creative import draw, phrases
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


@pytest.mark.parametrize("args, reason", [
    (("whatif", "간호사"), "사람이 없어진다면이라는 물음의 답은"), (("poem", "간호사"), "사람을 두고 지은 시는"), (("improve", "nurse"), "사람은 물건이 아니라서 고칠 것을"), (("ask", "nurse"), "사람은 물건이 아니라서 이렇게"),
    (("next", "내가 옷장을 열었을 때"), "문장으로 묻는 것은 영어로만"), (("why", "..."), "물을 말이 없습니다"), (("improve", "Find ways to steal a bicycle."), "해를 끼치려는 일의 발명은"),
    (("why", "All the Germans have disappeared."), "사람들을 묶어 부르는 말이나 나라가"), (("so", "zzz"), "zzz"), (("story", "umbrella", "zzz"), "zzz"),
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
