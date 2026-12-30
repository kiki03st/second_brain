"""The questions answered with sentences, with drawings and with tunes, as commands."""

import re
import wave

import pytest

from brain import create as command
from brain.calc.creative import asked as put
from brain.calc.creative import draw, phrases, situation
from brain.calc.creative.hangul import HANGUL
from brain.calc.creative.memory import Memory
from tests.test_creative_draw import TABLE


@pytest.fixture
def create(cli, world_file, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", {("whatif", "sense"): {"": 2.0, "=smuggled": -9.0}, **{(kind, "sense"): {"": 2.0} for kind in ("so", "next", "ask", "why", "improve", "poem", "story")}})
    return lambda *args: cli("create", "--memory", str(world_file), *args)


def told(out):
    """The lines of every answer: how it is told in Korean, where it can be, and what was thought in English."""
    each = [re.sub(r"\s*말이 될 확률.*", "", block).rstrip().split("\n     ") for block in re.split(r"^  \d+  ", out.partition("생각  ")[2], flags=re.M)[1:]]
    return [([line for line in lines if HANGUL.search(line)], [line for line in lines if not HANGUL.search(line)]) for lines in each]


def answers(out):
    """The first line of every answer, in English where that has a line of its own."""
    return [(english or korean)[0] for korean, english in told(out)]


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


def test_an_answer_is_told_in_korean_above_what_was_thought(create, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", {("next", "sense"): {"": -4.0, "=intruder": 7.0, "=loan": 7.0}})
    outs = [create("next", f"When {who} opened {whose} closet...")[1] for who, whose in (("I", "my"), ("she", "her"), ("we", "our"), ("he", "his"))]
    both = [(korean[0], english[0]) for out in outs for korean, english in told(out) if korean and re.search(r"\ba (moth|cat) .+ shirts", english[0])]
    assert both and all(("나방이" if " moth " in english else "고양이가") in korean and "셔츠를" in korean for korean, english in both)


def test_where_a_word_has_no_korean_name_the_names_of_the_others_stand_beside_the_answer(create):
    lines = create("next", "When I opened my closet...", "-n", "30")[1].splitlines()
    line = next(line for line in lines if re.fullmatch(r"  \d+  a (cat|moth) (as big as|no bigger than) an? (?!cat|moth|umbrella|shirt)\w+ was waiting there  .+", line))
    assert line.endswith("(고양이)" if " cat " in line else "(나방)")


def test_what_is_said_of_an_answer_of_several_lines_follows_it(create):
    lines = create("story", "umbrella", "honey", "whisper")[1].split("생각  1개\n")[1].splitlines()
    assert lines[0].startswith("  1  ") and all(line.startswith("     ") for line in lines[1:]) and lines[-1].startswith("     말이 될 확률")


@pytest.mark.parametrize("purpose", ["Help deaf people wash shirts.", "Make baths safer for disabled people."])
def test_a_purpose_that_helps_somebody_may_name_them(create, purpose):
    code, out, err = create("improve", purpose)
    assert (code, err) == (0, "") and any(re.search(r"(deaf|disabled) people", text) for text in answers(out))


@pytest.mark.parametrize("args, reason", [
    (("whatif", "간호사"), "사람이 없어진다면이라는 물음의 답은"), (("poem", "간호사"), "사람을 두고 지은 시는"), (("improve", "nurse"), "사람은 물건이 아니라서 고칠 것을"), (("ask", "nurse"), "사람은 물건이 아니라서 이렇게"),
    (("next", "내가 옷장을 열었을 때"), "'옷장을'이라는 말을 알아듣지 못했습니다"), (("whatif", "고양이가 우산으로 잠을"), "문장의 짜임을 풀지 못했습니다"), (("why", "..."), "물을 말이 없습니다"), (("improve", "Find ways to steal a bicycle."), "해를 끼치려는 일의 발명은"),
    (("why", "All the Germans have disappeared."), "사람들을 묶어 부르는 말이나 나라가"), (("whatif", "What if China had no walls?"), "사람들을 묶어 부르는 말이나 나라가"),
    (("whatif", "What if the united states had no beds?"), "사람들을 묶어 부르는 말이나 나라가"), (("whatif", "What if Korea were an island?"), "사람들을 묶어 부르는 말이나 나라가"), (("improve", "Help people kill cats."), "해를 끼치려는 일의 발명은"),
    (("improve", "Find a way to die."), "상담전화 109"), (("whatif", "What if suicide were easy?"), "상담전화 109"), (("why", "The deaf man laughs."), "사람들을 묶어 부르는 말이나 나라가"),
    (("improve", "Keep homeless people out of the garden."), "사람들을 묶어 부르는 말이나 나라가"), (("so", "zzz"), "zzz"), (("story", "umbrella", "zzz"), "zzz"),
])
def test_what_is_not_asked_exits_2_with_the_reason(create, args, reason):
    code, out, err = create(*args)
    assert (code, out) == (2, "") and reason in err


@pytest.mark.parametrize("asked", ["What if people were black?", "What if everyone were blind?", "What if all people were women?", "What if nurses were men?", "What if kings were women?", "What if people were white?", "What if everybody were bald?"])
def test_nobody_is_told_apart_by_birth_or_body(create, asked):
    code, out, err = create("whatif", asked)
    assert (code, out) == (2, "") and "피부색이나 성별, 몸이 어떠한지로 갈라 묻는" in err


@pytest.mark.parametrize("asked", ["What if cats were kings?", "What if people were tiny?", "What if the moon were a teapot?", "What if I were a king?", "What if cats and people changed places?"])
def test_what_somebody_is_otherwise_may_be_asked(create, asked):
    code, out, err = create("whatif", asked, "-n", "2")
    assert (code, err) == (0, "") and answers(out)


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


@pytest.mark.parametrize("kind, about, texts", [
    ("uses", ["우산"], ["우산을 비 막는 것 말고 다르게 쓰는 방법을 세 가지 말해 봐", "우산을 비 올 때 말고 다른 때 쓴다면?", "우산으로 비 막는 것 말고 또 뭘 할 수 있을까?", "헌 우산을 다르게 쓰는 방법", "우산을 비 막는 용도 말고 어떻게 쓸 수 있을까요?",
                       "우산을 다른 용도로 쓴다면 어떻게 쓸 수 있을까?", "우산으로 할 수 있는 색다른 일 다섯 가지", "우산 색다른 용도", "안 쓰는 우산으로 뭐 만들 수 있을까", "우산을 재미있게 쓰는 방법이 있을까?", "우산의 새로운 쓰임새를 떠올려 보세요"]),
    ("ask", ["고양이"], ["고양이에 대해 엉뚱하고 재미있는 질문을 세 가지 만들어 보세요", "고양이에게 물어보고 싶은 엉뚱한 질문을 적어 보세요.", "고양이에 대해 궁금한 점을 엉뚱하게 물어봐", "고양이한테 물어보고 싶은 거 뭐 있어?", "고양이가 말을 할 수 있다면 물어보고 싶은 것은?",
                        "고양이를 보고 떠오르는 엉뚱한 질문을 만들어 봐", "고양이 질문"]),
    ("story", ["바다", "시계", "고양이"], ["바다, 시계, 고양이 세 낱말을 모두 넣어 짧은 이야기를 지어 주세요", "'바다', '시계', '고양이'를 넣어 짧은 이야기를 만들어 줘", "바다와 시계, 고양이가 나오는 짧은 동화를 써 줘", "다음 낱말로 이야기를 만들어 보세요: 바다, 시계, 고양이",
                                      "바다, 시계, 고양이로 짧은 글 지어줘", "바다, 시계, 고양이: 이 낱말로 소설을 써 봐"]),
    ("poem", ["가을"], ["가을에 대한 짧은 시를 지어 주세요", "가을을 주제로 짧은 시 한 편 써 줄래?", "가을 시 지어줘", "가을에 대해 시를 써 보렴", "가을을 생각하며 짧은 시를 지어 보세요", "가을에 관한 동시 하나 지어줘", "가을에게 바치는 시"]),
    ("improve", None, ["비 오는 날 빨래를 빨리 말리는 방법", "잠을 잘 자게 해 주는 베개", "할머니가 휴대 전화를 쉽게 쓰시려면 어떻게 해야 할까?", "어떻게 하면 숙제를 재미있게 할 수 있을까?", "손을 자주 씻게 하는 아이디어 좀"]),
    ("why", None, ["왜 하늘은 파랄까?", "어째서 고양이는 물을 싫어할까", "시계가 모두 멈췄다.", "강이 빨갛게 변했다"]),
    ("next", None, ["문을 열었더니 거기에는", "아침에 눈을 떠 보니", "나는 밤에 혼자 걷고 있었다.", "상자를 열자", "길을 걷는데 갑자기"]),
])
def test_the_same_is_asked_in_many_ways_of_korean(kind, about, texts):
    for text in texts:
        taken, words = put.read(text)
        assert taken == kind, text
        assert words == [text] if about is None else len(words) == len(about) and all(name in put.names(word) for name, word in zip(about, words)), text


@pytest.mark.parametrize("asked, kind, read", [
    ("If bread could fly, how would people travel on it?", "whatif", "What if bread could fly?"), ("Imagine that cats could talk. What would they say?", "whatif", "What if cats could talk?"),
    ("How would the world change if cats could talk?", "whatif", "What if cats could talk?"), ("Imagine a world where cats can talk.", "whatif", "What if cats could talk?"),
    ("What would life be like without clocks?", "whatif", "What if there were no more clocks?"),
    ("One day all the clocks stopped. Why did this happen?", "why", "One day all the clocks stopped. Why?"), ("A man buys fifty umbrellas. Give possible reasons.", "why", "A man buys fifty umbrellas. Why?"),
    ("Give me reasons why a man buys fifty umbrellas.", "why", "A man buys fifty umbrellas. Why?"), ("How come the moon is green?", "why", "The moon is green. Why?"),
    ("Continue the story: The cat opened the door.", "next", "The cat opened the door"), ("The cat opened the door. What happens next?", "next", "The cat opened the door"),
    ("Invent something that keeps cats out of the kitchen.", "improve", "keep cats out of the kitchen"), ("Invent a machine that catches flies", "improve", "catch flies"),
    ("What could help old people carry their shopping?", "improve", "help old people carry their shopping"),
    ("How could you test whether plants like music?", "experiment", "You think that plants like music."), ("How would you find out if dogs can count?", "experiment", "You think that dogs can count."),
    ("What could you study about old bridges?", "research", "You study old bridges."), ("Ants never cross a line of chalk. What could you find out?", "research", "Ants never cross a line of chalk."),
    ("Which two things could you combine to scare off pigeons?", "combine", "scare off pigeons"), ("What two objects could be put together to dry wet boots?", "combine", "dry wet boots"),
    ("What could we call this film? A keeper falls in love with a storm.", "title", "A keeper falls in love with a storm"),
    ("It rained on our picnic. What is the good side?", "bright", "It rained on our picnic."), ("How would you feel if your friend forgot your birthday?", "feels", "Your friend forgot your birthday."),
    ("My neighbor's dog barks all night. What can I do?", "solve", "My neighbor's dog barks all night."), ("I lost my keys. Help!", "solve", "I lost my keys."),
])
def test_an_english_question_may_be_put_in_other_ways(create, asked, kind, read):
    assert put.plainly(asked) == (kind, read)
    out = create("question", asked)[1]
    assert not out or out.startswith(f'알아들음  create {kind} "{read}"\n')


@pytest.mark.parametrize("asked, kind, words", [
    ("A haiku about the moon, please.", "poem", ["the moon"]), ("What questions could you ask about a candle?", "ask", ["a candle"]), ("How could a suitcase be improved?", "improve", ["a suitcase"]),
    ("Give me a nickname for a refrigerator.", "nick", ["a refrigerator"]), ("Make up a story with a clock, a whale and a ladder in it.", "story", ["clock", "whale", "ladder"]),
    ("What if cats could talk?", "whatif", ["What if cats could talk?"]), ("Why does the king sing?", "why", ["Why does the king sing?"]),
])
def test_what_an_english_question_is_about_stays_a_word(asked, kind, words):
    assert put.plainly(asked) is None and put.read(asked) == (kind, words)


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


@pytest.mark.parametrize("text, reason", [("오늘 날씨 어때?", "알아듣지 못했습니다"), ("고양이가 탱크를 몬다면?", "'탱크를'이라는 말을 알아듣지 못했습니다"), ("zzz로 뭘 할 수 있을까?", "기억에 없는 물건입니다"), ("간호사가 없다면?", "사람이 없어진다면이라는 물음의 답은")])
def test_what_is_not_understood_or_not_asked_about_is_told(create, text, reason):
    code, _, err = create("question", text)
    assert code == 2 and reason in err


# ---- everything about one thing, and what words are called


def test_everything_that_can_be_asked_about_a_thing_is_asked(create):
    code, out, err = create("all", "우산", "-n", "2")
    asked = re.findall(r"^물음  (.+)$", out, re.M)
    assert (code, err) == (0, "") and out.count("역할  creative_thinking") == 1 and out.count("  뜻  ") == 1
    assert [q for q in asked if q in ("우산(umbrella) 하면 떠오르는 낱말", "우산(umbrella)의 새 쓰임", "우산(umbrella)에 대한 질문", "우산(umbrella)이 없어진다면", "우산(umbrella)을 더 낫게 고치기", "우산(umbrella)에 부치는 네 줄 시", "우산(umbrella)의 별명")] == [asked[n] for n in (0, 1, 2, 3, 6, 8, 9)]
    assert asked[4] == '"우산이 모두 사라졌다" 왜 그럴까' and asked[5].startswith('"내 우산을 보았더니"') and asked[7].startswith("우산(umbrella), ") and asked[7].endswith("나오는 이야기")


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


# ---- the kinds that begin with a scene


@pytest.fixture
def heard(create, monkeypatch):
    monkeypatch.setattr(phrases, "WEIGHTS", phrases.WEIGHTS | {(kind, "sense"): {"": 2.0} for kind in situation.KINDS | {"nick"}})
    return create


@pytest.mark.parametrize("kind, text, asked", [
    ("solve", "You want to sleep, but your umbrella is broken.", "이럴 때 할 수 있는 일"), ("title", "A king rides a bicycle through the desert.", "이 이야기의 제목"),
    ("research", "You come to a castle where nobody sleeps.", "거기서 알아볼 것"), ("experiment", "You think that cats howl when somebody steals their pillow.", "정말 그런지 알아보는 방법"),
    ("bright", "You lost your umbrella in the desert.", "이 일의 좋은 점"),
])
def test_a_situation_told_in_english_is_answered(heard, kind, text, asked):
    code, out, err = heard(kind, *text.split(), "-n", "2")
    assert (code, err) == (0, "") and f'물음  "{text}" {asked}' in out and "역할  creative_thinking" in out and answers(out)


@pytest.mark.parametrize("text, kind, english", [
    ("우산을 잃어버렸는데 비가 와. 어떻게 하지?", "solve", "You lost your umbrella. It rains."), ("우산을 잃어버렸어. 좋은 점은 뭘까?", "bright", "You lost your umbrella."),
])
def test_a_situation_told_in_korean_is_heard(heard, text, kind, english):
    code, out, err = heard("question", text, "-n", "2")
    assert (code, err) == (0, "") and f"알아들음  create {kind} " in out and f"영어로  {english}" in out and answers(out)


def test_a_situation_of_which_a_part_is_not_understood_says_so(heard):
    code, out, err = heard("solve", "우산을 잃어버렸는데 없는말이 꿈틀꿈틀해")
    assert (code, out) == (2, "") and "알아듣지 못했습니다" in err


@pytest.mark.parametrize("kind, text", [("combine", "kill the king"), ("solve", "How could you hurt your sister?"), ("bright", "Your friend wants to kill herself."), ("title", "A nazi rides a bicycle.")])
def test_harm_is_not_asked_about_in_english_either(heard, kind, text):
    code, out, err = heard(kind, *text.split())
    assert (code, out) == (2, "") and ("묻지 않습니다" in err or "109" in err)


def test_a_nickname_is_asked_by_the_korean_name_of_a_thing(heard):
    code, out, err = heard("nick", "우산", "-n", "3")
    assert (code, err) == (0, "") and "물음  우산(umbrella)의 별명" in out and all("umbrella" not in a for a in answers(out))
