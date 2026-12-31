"""The bench that measures the Korean of `create`: what is asked of the raters and how their marks are read."""

import gzip
import json
import random
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "bench")]

import cr_korean
import creative_korean as bench

from brain.calc.creative import kinds

PRINTED = '''알아들음  create whatif "우산이 말을 한다면?"
물음  "우산이 말을 한다면?"
영어로  What if umbrellas could talk?
생각  40가지에서

  1  우산이 비에게 말을 건다  말이 될 확률 0.8
     umbrellas would talk to the rain
  2  우산이여, 지붕아  말이 될 확률 0.7
     꿈꾸는 대나무
     umbrella, roof
     a dreaming bamboo
'''


def put(path, what):
    path.write_text(json.dumps(what, ensure_ascii=False), encoding="utf-8")
    return path


def got(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_what_the_command_printed_is_taken_apart():
    said = bench.said(PRINTED)
    assert (said["took"], said["english"], said["whole"]) == ("whatif", "What if umbrellas could talk?", True)
    assert said["answers"] == [{"ko": "우산이 비에게 말을 건다", "en": "umbrellas would talk to the rain"}, {"ko": "우산이여, 지붕아 / 꿈꾸는 대나무", "en": "umbrella, roof / a dreaming bamboo"}]
    assert bench.said("") == {"took": None, "english": None, "whole": False, "answers": []}
    alone = bench.said('알아들음  create whatif 힘\n물음  힘 (strength), 고양이 (cat)이 없어진다면')
    assert (alone["took"], alone["english"], alone["whole"]) == ("whatif", "strength, cat", False)


JUDGED = """알아들음  create as 우산 화분
물음  화분(flowerpot) 노릇은 우산(umbrella)도 할 수 있는가
  뜻  umbrella  비가 올 때 쓰는 도구.
판단  그렇게 쓰기 어렵습니다  쓸모 0.15  독창성 0.77  뜻밖임 0.85  닮은 가방(bag)이 그렇게 쓰였다는 글 2편
더 나은 것  화분(flowerpot)으로 더 잘 쓰일 것  벽돌(brick), 병(bottle)
생각  1개  쓸모는 사람들의 답 가운데 이보다 덜 통할 몫
  1  지팡이(walking stick)  쓸모 0.79  독창성 0.68
"""


def test_of_a_use_that_somebody_thought_of_the_verdict_is_the_answer():
    """Half of those who are to ask what else a thing could be used for ask whether it could be used as this or that."""
    said = bench.said(JUDGED)
    assert (said["took"], said["english"]) == ("as", "as a flowerpot: umbrella") and bench.told(said | {"text": ""}) == "Can this thing be used as a flowerpot: umbrella"
    assert said["answers"] == [{"ko": "그렇게 쓰기 어렵습니다. 이것들이 더 낫습니다: 벽돌, 병", "en": ""}]
    alone = bench.said("".join(line for line in JUDGED.splitlines(True) if not line.startswith("더 나은 것")).replace("  뜻", "  하는 일  clean windows  (이 일에 쓰는 것은 천(cloth))\n  뜻", 1))
    assert alone["english"] == "to clean windows: umbrella" and alone["answers"][0]["ko"] == "그렇게 쓰기 어렵습니다"
    instead = bench.said("알아들음  create instead 의자\n물음  의자(chair) 대신 쓸 수 있는 것\n생각  1개\n  1  그루터기(stump)  쓸모 0.67  독창성 0.72\n")
    assert bench.told(instead | {"text": ""}) == "What could be used instead of this thing: chair" and instead["answers"] == [{"ko": "그루터기(stump)", "en": ""}]


def test_a_story_known_by_name_is_told_to_the_raters_by_what_happens_in_it():
    said = bench.said('알아들음  create title "신데렐라"\n물음  "신데렐라" 이 이야기의 제목\n줄거리  A girl loses a shoe.\n생각  1개\n  1  마지막 신발\n     The Last Shoe  말이 될 확률 0.7\n')
    assert (said["took"], said["english"], said["whole"]) == ("title", "A girl loses a shoe.", True) and bench.told(said | {"text": ""}) == "Give this story a title: A girl loses a shoe."
    assert said["answers"] == [{"ko": "마지막 신발", "en": "The Last Shoe"}]


@pytest.mark.parametrize("kinds_", ["KINDS", "NEW"])
def test_the_writer_is_asked_for_as_many_of_every_kind(tmp_path, monkeypatch, kinds_):
    kinds_ = getattr(bench, kinds_)
    fake = type("Fake", (), {"__init__": lambda self, path: None, "writes": lambda self, texts, lines, rng, heat: [f"1. {t.split('갈래: ')[1][:20]}" for t in texts]})
    monkeypatch.setitem(sys.modules, "creative_model", type(sys)("creative_model"))
    sys.modules["creative_model"].Model = fake
    monkeypatch.setattr(bench, "topics", lambda rng: [f"낱말{n}" for n in range(100)])
    bench.write(tmp_path / "model", tmp_path / "out.json", 1, 3, kinds_)
    rows = got(tmp_path / "out.json")
    assert [r["kind"] for r in rows] == [k for k in kinds_ for _ in range(3)] and all(r["text"] == kinds_[r["kind"]][:20].strip() for r in rows)
    assert bench.kinds_of(rows) == list(kinds_)


@pytest.mark.parametrize("wrote, line", [("\n1. \"비가 오면?\"\n설명", "비가 오면?"), ("- 우산으로  무엇을 할까?", "우산으로 무엇을 할까?"), ("**시를 써 줘**", "시를 써 줘"), ("", "")])
def test_of_what_the_writer_wrote_the_first_line_counts(wrote, line):
    assert bench.line(wrote) == line


@pytest.mark.parametrize("took, english, whole, text, told", [
    ("whatif", "What if cats could talk?", True, "고양이가 말을 할 수 있다면?", "What if cats could talk? What would happen?"),
    ("whatif", "strength", False, "힘이 갑자기 사라지면?", "What if there were no strength any more? What would happen?"),
    ("improve", "help people open cans", True, "캔을 쉽게 따는 방법 없을까?", "Give ideas for how to do this: help people open cans"),
    ("improve", "umbrella", False, "우산을 더 좋게 고칠 방법", "Give ideas for how to make this thing better: umbrella"),
    ("next", "The door opened. Suddenly", True, "문이 열렸다. 갑자기", "The door opened."),
    ("poem", "may", False, "오월을 주제로 짧은 시를 지어 줘", "Write a short poem about this: May"),
    ("poem", "monday", False, "월요일에 대한 시", "Write a short poem about this: Monday"),
    ("why", "Cats may sleep in the snow in march.", True, "세월이 흘러도 왜 그럴까?", "Cats may sleep in the snow in march. Why is that?"),
    ("bright", "Your umbrella broke.", True, "우산이 부러졌어. 좋은 점이 뭘까?", "Your umbrella broke. What is good about it?"),
    ("nick", "umbrella", False, "우산에 별명을 지어 줘", "Give this thing a nickname: umbrella"),
])
def test_what_was_understood_is_told_as_the_command_takes_it(took, english, whole, text, told):
    assert bench.told({"took": took, "english": english, "whole": whole, "text": text}) == told


def test_every_kind_is_told_to_the_writer_and_to_the_raters():
    every = {*bench.KINDS, *bench.NEW}
    assert every == set(bench.SORT) and set(bench.MEANT) == {*every, *bench.WORDS} and set(bench.OF_ONE) < set(bench.MEANT) and not set(bench.KINDS) & set(bench.NEW)
    assert every - {"uses"} <= set(kinds.MAKERS)
    assert all(name in cr_korean.ASKED and cr_korean.ASKED[name].count("{}") == 2 for name in (*bench.ASKED, "task"))
    assert all(text.count("{}") == 1 for text in cr_korean.INTO.values())


def test_only_what_all_raters_are_sure_of_is_kept_in_the_order_it_was_written(tmp_path):
    rows = [{"kind": "poem", "text": t} for t in ("가", "나", "다", "나", "라", "마")] + [{"kind": "why", "text": "가"}]
    questions = put(tmp_path / "q.json", rows)
    bench.doubt(questions, tmp_path / "asked.json")
    asked = [tuple(a) for a in got(tmp_path / "asked.json")]
    assert len(asked) == 6 and ("task", bench.SORT["why"], "가") in asked
    sure = {t: bench.SURE + 1 for t in "가나다라마"}
    one = put(tmp_path / "one.json", [[*a, (sure | {"가": 0.5})[a[2]]] for a in asked])
    two = put(tmp_path / "two.json", [[*a, (sure | {"라": -3.0})[a[2]]] for a in asked])
    bench.sort(questions, tmp_path / "kept.json", 2, [one, two])
    assert [(r["kind"], r["text"]) for r in got(tmp_path / "kept.json")] == [("poem", "나"), ("poem", "다")]


def test_words_thrown_about_are_the_same_words():
    rng = random.Random(1)
    for text in ("비가 오면 우산을 쓴다", "비가 비가 온다", "비가"):
        other = bench.thrown(text, rng)
        assert sorted(other.split()) == sorted(text.split()) and (other != text or len(set(text.split())) == 1)


def test_one_particle_goes_with_the_wrong_sound():
    said = {bench.slipped("고양이가 창밖을 오래 바라본다", random.Random(n)) for n in range(20)}
    assert said == {"고양이이 창밖을 오래 바라본다", "고양이가 창밖를 오래 바라본다"}
    assert bench.slipped("밤에 자는 곰", random.Random(1)) is None and bench.slipped("빨리 달린다", random.Random(1)) is None  # 자는 is a verb


def test_of_every_page_one_plain_sentence_is_taken(tmp_path):
    pages = ["오늘은 비가 많이 왔습니다. 그래서 우산을 쓰고 나갔습니다.", "Hello there, this is English.", "고양이가 창밖을 오래 바라보고 있었다. 010-1234 전화 주세요.", "짧다."]
    web = tmp_path / "web.json.gz"
    with gzip.open(web, "wt", encoding="utf-8") as f:
        f.writelines(json.dumps({"text": t}, ensure_ascii=False) + "\n" for t in pages)
    found = bench.sentences(web, 5, random.Random(1))
    assert len(found) == 2 and "고양이가 창밖을 오래 바라보고 있었다" in found and all(not s.endswith(".") for s in found)


@pytest.fixture
def folder(tmp_path):
    """Four questions, three of them answered, with yardsticks, and two raters who know what is right but for what is said in `wrong`."""
    answers = [{"ko": f"답{n}{k}", "en": f"answer {n}{k}"} for n in range(3) for k in range(2)]
    rows = [{"kind": "why", "text": f"물음{n}", "took": "why", "english": f"It is {n}.", "whole": True, "answers": answers[2 * n: 2 * n + 2]} for n in range(3)]
    rows += [{"kind": "poem", "text": "물음3", "took": None, "english": None, "whole": False, "answers": []}]
    questions = put(tmp_path / "answers.json", rows)
    where = tmp_path / "read"
    bench.ask(questions, where)
    assert got(where / "to_ko.json") == [f"Because {a['en']}" for a in answers] and got(where / "to_en.json") == [r["text"] for r in rows]
    put(where / "in_en.json", [[r["text"], f"The question {n}."] for n, r in enumerate(rows)])
    put(where / "in_ko.json", [[f"Because {a['en']}", f"옮김{n}"] for n, a in enumerate(answers)])
    put(where / "in_own.json", [[r["text"], f"대답{n}"] for n, r in enumerate(rows)])
    web = tmp_path / "web.json.gz"
    with gzip.open(web, "wt", encoding="utf-8") as f:
        f.writelines(json.dumps({"text": f"오늘은 {w} 많이 왔습니다."}, ensure_ascii=False) + "\n" for w in ("비가", "눈이", "손님이", "편지가", "나비가"))
    bench.lists(questions, where, web)
    key = got(where / "key.json")

    def marked(name, wrong=()):
        """The marks of a rater who takes everything of the engine, of the model and of people for right, but for the lines in `wrong`."""
        right = {tuple(k["asked"]): k["whose"] in ("engine", "model", "people") and (k["asked"][0], k["question"], k["whose"]) not in wrong for k in key["lines"]}
        put(where / f"marks_{name}.json", [[*a, 2.0 if right.get(tuple(a)) else -2.0] for a in got(where / "asked.json")])

    return where, key, marked


def test_every_line_stands_beside_its_yardsticks(folder):
    where, key, _ = folder
    count = lambda what, whose: sum(k["asked"][0] == what and k["whose"] == whose for k in key["lines"])
    assert (count("asks", "engine"), count("asks", "model"), count("asks", "other")) == (3, 4, 3)  # what is not answered has the yardsticks only
    assert (count("natural", "engine"), count("natural", "model"), count("natural", "people"), count("natural", "thrown about")) == (6, 6, 4, 4)
    assert (count("same", "engine"), count("same", "model"), count("same", "other")) == (6, 6, 3)
    assert {tuple(a) for k in key["lines"] for a in (k["asked"], k.get("turned", k["asked"]))} == {tuple(a) for a in got(where / "asked.json")}
    said = {tuple(k["asked"]) for k in key["lines"] if k["asked"][0] == "natural" and k["whose"] == "engine"}
    assert said == {("natural", f"답{n}{k}", "") for n in range(3) for k in range(2)}  # whether it is Korean is asked of it alone
    assert {k["asked"][1] for k in key["lines"] if k["asked"][0] == "same"} == {f"Because answer {n}{k}" for n in range(3) for k in range(2)}


def test_the_raters_choose_between_two_answers_in_either_order(folder):
    where, key, _ = folder
    pairs = {(k["question"], k["whose"], k["place"]): (k["asked"], k["turned"]) for k in key["lines"] if k["asked"][0] == "belongs"}
    assert sum(whose == "engine" for _, whose, _ in pairs) == 3 and sum(whose == "model" for _, whose, _ in pairs) == 3  # to the one poem there is no other to choose from
    first, second = pairs[1, "engine", 0]
    assert first[:2] == second[:2] == ["belongs", "물음1"] and first[2].startswith("First answer: 답10\nSecond answer: ") and second[2].endswith("\nSecond answer: 답10")
    another = first[2].rpartition(": ")[2]
    assert another not in ("답10", "답11") and second[2].startswith(f"First answer: {another}\n")
    asked = {tuple(a) for a in got(where / "asked.json")}
    marks = {a: (2.0 if a[2].startswith(f"First answer: 답{a[1][-1]}") else 1.0) if a[0] == "belongs" else 1.0 for a in asked}  # says yes to all, and louder where the own answer is first
    put(where / "marks_one.json", [[*a, x] for a, x in marks.items()])
    assert bench.read(where, None)["belongs"]["engine"]["one"][0] == 1.0
    put(where / "marks_one.json", [[*a, 1.0] for a in marks])  # whoever says yes to whatever is first is right in none
    assert bench.read(where, None)["belongs"]["engine"]["one"][0] == 0.0


@pytest.mark.parametrize("question, tale, own", [
    ("토끼가 졸고 있었어요. 갑자기 이상한 소리가 들렸어요.", "토끼가 졸고 있었어요. 갑자기 이상한 소리가 들렸어요. 그런데 램프에 날개가 돋았다", "램프에 날개가 돋았다"),
    ("옷장을 열었을 때...", "옷장을 열었을 때 나방이 내 셔츠를 다리고 있었다", "나방이 내 셔츠를 다리고 있었다"),
    ("문이 열렸다! 뭐가 있었을까?", "문이 열렸다! 그런데 벽이 춤추기 시작했다", "벽이 춤추기 시작했다"),
    ("전혀 다른 말", "벽이 춤추기 시작했다", "벽이 춤추기 시작했다"),
])
def test_of_a_tale_that_goes_on_the_raters_see_what_was_added(question, tale, own):
    assert bench.added(question, tale) == own
    assert bench.korean({"took": "next", "text": question}, {"ko": tale}) == own and bench.korean({"took": "why", "text": question}, {"ko": tale}) == tale


def test_a_question_counts_as_understood_when_it_is_answered_and_every_rater_says_so(folder):
    where, _, marked = folder
    marked("one")
    marked("two", wrong={("asks", 1, "engine")})
    found = bench.read(where, None)
    assert found["questions"] == 4 and found["answered"] == 0.75 and found["understood"][0] == 0.5  # two of the four
    assert found["asks"]["engine"]["one"][0] == 1.0 and found["asks"]["engine"]["every"][0] == round(2 / 3, 3) and found["asks"]["engine"]["all"][0] == round(5 / 6, 3)
    assert found["asks"]["other"]["every"][0] == 0.0 and found["natural"]["people"]["every"][0] == 1.0
    assert found["by kind"] == {"why": {"answered": 3, "understood": 2.0, "of": 3}, "poem": {"answered": 0, "understood": 0, "of": 1}}
    assert found["beside the model"]["asks"]["one"][0] == 0.0 and found["beside the model"]["asks"]["two"][0] == round(-1 / 3, 3)  # the model's line of what is not answered does not count
    assert found["yardsticks apart"]["asks"]["one"] == [1.0, 1.0, 1.0] and found["who counts"]["asks"] == ["one", "two"]


def test_what_an_earlier_command_understood_is_asked_about_beside_what_this_one_did(folder, tmp_path):
    where, _, marked = folder
    marked("one")
    assert "the kinds known before" not in bench.read(where, None)
    rows = got(tmp_path / "answers.json")
    before = [rows[0], rows[1] | {"english": "It is another."}, rows[2] | {"answers": []}, rows[3]]
    bench.lists(tmp_path / "answers.json", where, tmp_path / "web.json.gz", put(tmp_path / "before.json", before))
    key = got(where / "key.json")
    assert [(k["question"], k["asked"][2]) for k in key["lines"] if k["whose"] == "before"] == [(0, bench.told(rows[0])), (1, "It is another. Why is that?")]
    right = {tuple(k["asked"]) for k in key["lines"] if k["whose"] in ("engine", "model", "people")}
    put(where / "marks_one.json", [[*a, 2.0 if tuple(a) in right else -2.0] for a in got(where / "asked.json")])
    found = bench.read(where, None)
    assert [found["the kinds known before"][name][0] for name in ("now", "before", "more often than before")] == [0.75, 0.25, 0.5]
    assert [x["met"] for name, x in found["criteria"].items() if name.startswith("KO6")] == [False]  # two of four are too few to be sure
    bench.shown(found)


def test_who_cannot_tell_right_from_wrong_has_no_say(folder):
    where, key, marked = folder
    marked("one")
    put(where / "marks_two.json", [[*a, 1.0] for a in got(where / "asked.json")])  # says yes to whatever it is asked
    found = bench.read(where, None)
    assert all(found["who counts"][what] == ["one"] for what in ("asks", "natural", "same")) and found["yardsticks apart"]["asks"]["two"][0] == 0.0 and found["asks"]["model"]["all"][0] == 1.0
    (where / "marks_one.json").unlink()
    found = bench.read(where, None)
    assert found["understood"] is None and all(x["met"] is None for x in found["criteria"].values())
    bench.shown(found)


def test_the_bench_says_what_is_met(folder):
    where, _, marked = folder
    marked("one")
    met = lambda: [x["met"] for x in bench.read(where, None)["criteria"].values()]
    assert met()[1:4] == [True, True, True]
    marked("one", wrong={("natural", 0, "engine"), ("same", 0, "engine"), ("same", 1, "engine"), ("asks", 2, "engine")})
    assert met()[1:4] == [False, False, False]


def test_who_says_yes_to_nearly_all_is_read_where_the_yardsticks_come_apart():
    assert bench.cut([2.0, 3.0, -1.0], [-2.0, -3.0, 1.0]) == 0.0
    at = bench.cut([5.0, 6.0, 7.0, 8.0], [1.0, 2.0, 3.0, 5.5])
    assert sum(x > at for x in (5.0, 6.0, 7.0, 8.0)) >= 3 and sum(x > at for x in (1.0, 2.0, 3.0, 5.5)) <= 1


def test_marking_goes_on_where_it_stopped(tmp_path, monkeypatch, capsys):
    asked = [["asks", f"물음{n}", "what"] for n in range(3)]
    put(tmp_path / "asked.json", asked)
    put(tmp_path / "out.json", [[*asked[0], 1.25]])
    seen = []

    class Model:
        def __init__(self, path):
            pass

        def marks(self, what, pairs):
            seen.extend(pairs)
            return [np.log([0.1, 0.8, 0.1]) for _ in pairs]

    monkeypatch.setattr(cr_korean, "Model", Model)
    monkeypatch.setattr(cr_korean, "odds", lambda mark: 2.0)
    monkeypatch.setattr(sys, "argv", ["cr_korean", str(tmp_path / "model"), str(tmp_path / "asked.json"), str(tmp_path / "out.json")])
    assert cr_korean.main() == 0
    assert sorted(seen) == [("물음1", "what"), ("물음2", "what")] and [row[-1] for row in got(tmp_path / "out.json")] == [1.25, 2.0, 2.0]
