"""How well whole Korean questions are understood, and how the answers are told in Korean.

The questions are written by an open Korean language model that is told only what kind of task it is to write, a way of speaking and a word to start from
(learners' nouns of the National Institute's dictionary, by chance). They are put to the command as a person would, `python -m brain create question "..."`.

    python bench/creative_korean.py write MODEL.gguf QUESTIONS.json SEED EACH [--new]    a model writes the questions, EACH for every kind
    python bench/creative_korean.py doubt QUESTIONS.json ASKED.json              what the raters are asked of the questions themselves (`bench/cr_korean.py`)
    python bench/creative_korean.py sort QUESTIONS.json KEPT.json EACH MARKS.json ...    the first EACH of every kind that all raters are sure is a complete request of it
    python bench/creative_korean.py answer KEPT.json ANSWERS.json                the command answers them; what it printed is kept
    python bench/creative_korean.py ask ANSWERS.json FOLDER                      what the writer is to translate and to answer itself (`bench/cr_korean.py --into`)
    python bench/creative_korean.py lists ANSWERS.json FOLDER WEB.json.gz        what the raters are asked (`bench/cr_korean.py`), with the yardsticks beside it
    python bench/creative_korean.py read FOLDER [OUT.json]                       what came out

Four things are asked of every question: does the English that was understood ask for the same, is the Korean of the answers correct, does it say the same as
the English that was thought, and which of two answers was given to this question, its own or one to another question of the same kind. Beside the first three
stand yardsticks that have to come out well (what the writer itself translates, sentences of people from the Korean web) and yardsticks that have to come out
badly (what was understood of another question, the Korean of another answer, the same sentences with their words thrown about; with one wrong particle they tell
how fine the ear of a rater is); beside the last one the writer's own answers, and who only guesses is right in half of all. Whether it is Korean is asked of a
sentence alone: shown with the question, half of what is right was taken for wrong. Nothing a model wrote is committed, only the numbers.
"""

import argparse
import collections
import contextlib
import functools
import gzip
import io
import json
import random
import re
import sqlite3
import statistics
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "bench")]

from brain.calc.creative.forms import an

MEMORY = ROOT / ".cache/creative/memory.sqlite"
KINDS = {  # the kind the command calls it by, and what the writer is told: what has to be in the request, not how to put it
    "whatif": "실제와 다른 일을 하나 가정하고, 그러면 어떻게 될지 묻는 말",
    "why": "이상하거나 신기한 일이 하나 일어났다고 하고, 왜 그런 일이 일어났을지 까닭을 묻는 말. 어떤 일이 일어났는지가 꼭 들어 있어야 합니다",
    "improve": "생활의 불편한 일 하나나 물건 하나를 대고, 그 일을 풀거나 그 물건을 더 좋게 할 새로운 방법을 묻는 말. 무엇을 풀거나 고칠지가 꼭 들어 있어야 합니다",
    "next": "프로그램이 뒤를 이어 쓸 이야기의 첫머리 한두 문장. 나오는 사람이나 동물이 하나 있고, 어떤 일이 막 벌어지려는 데서 멈춥니다. 이야기만 쓰고, 이어 쓰라고 시키는 말은 쓰지 않습니다",
    "uses": "흔한 물건 하나의 이름을 대고, 그 물건을 본래 쓰임과 다르게 어디에 쓸 수 있을지 묻는 말. 쓰임의 보기는 하나도 들지 않습니다",
    "ask": "물건이나 동물 하나의 이름을 대고, 그것에 대해 남들이 떠올리지 못할 엉뚱한 질문을 지어 달라고 부탁하는 말. 질문의 보기는 하나도 들지 않습니다",
    "story": "서로 상관없는 낱말 세 개를 대고, 그 세 낱말이 모두 나오는 짧은 이야기를 지어 달라고 부탁하는 말. 이야기는 쓰지 않습니다",
    "poem": "글감 하나를 대고, 그것에 대한 짧은 시를 지어 달라고 부탁하는 말. 시는 쓰지 않습니다",
}
NEW = {  # and the kinds of the seventeenth round
    "solve": "살면서 겪는 곤란한 일 하나를 한두 문장으로 말하고, 끝에 어떻게 하면 좋을지 묻는 말. 병, 사고, 법에 대한 일은 빼고 가볍고 흔한 일로 합니다",
    "combine": "집이나 밖에서 하는 간단한 일 하나를 대고, 그 일을 하려면 어떤 물건 두 개를 합치면 좋을지 묻는 말. 합칠 물건은 답하는 쪽이 정하므로 물건 이름을 쓰지 않습니다",
    "title": "짧은 이야기의 줄거리를 두세 문장으로 말하고, 끝에 그 이야기의 제목을 지어 달라고 부탁하는 말. 제목의 보기는 들지 않습니다",
    "research": "낯선 곳에 갔거나 이상한 것을 하나 발견했다고 하고, 끝에 거기서 무엇을 알아보면 좋을지 묻는 말. 알아볼 것의 보기는 들지 않습니다",
    "experiment": "맞는지 틀린지 잘 모르는 생각을 하나 대고, 끝에 정말 그런지 어떻게 시험해 볼 수 있을지 묻는 말. 방법의 보기는 들지 않습니다",
    "bright": "일상에서 작은 나쁜 일이 하나 일어났다고 하고, 끝에 그 일의 좋은 점을 찾아 달라고 부탁하는 말. 좋은 점은 스스로 말하지 않습니다. 죽음, 병, 사고는 빼고 가벼운 일로 합니다",
    "feels": "일상에서 일어난 일 하나를 말하고, 끝에 그때의 기분을 한 문장으로 나타내 달라고 부탁하는 말. 기분을 나타내는 낱말은 스스로 쓰지 않습니다",
    "feelings": "일상에서 일어난 일 하나를 말하고, 끝에 그때 느낄 감정 세 가지를 묻는 말. 감정의 이름은 스스로 쓰지 않습니다",
    "feeling": "감정 하나의 이름을 대고, 그 감정을 나타내는 새로운 낱말을 지어 달라고 부탁하는 말",
    "evoke": "감정 하나의 이름을 대고, 사람들이 그 감정을 느끼게 하려면 텔레비전에서 무엇을 보여 주면 좋을지 묻는 말. 보여 줄 것의 보기는 들지 않습니다",
    "nick": "물건이나 동물 하나의 이름을 대고, 그것의 재미있는 별명을 하나 지어 달라고 부탁하는 말. 별명은 답하는 쪽이 지으므로 스스로 별명을 대거나 따옴표를 쓰지 않습니다",
}
WAYS = ("초등학생이 읽을 시험 문제처럼", "친구에게 편하게 말하듯이", "선생님이 아이에게 말하듯이", "인터넷 검색창에 치듯이 짧게", "인공지능에게 부탁하듯이")
WRITE = ("상상력을 발휘해 답하는 프로그램이 있습니다. 사람들이 이 프로그램에 써넣을 만한 말을 모으고 있습니다. 답하는 말이 아니라 묻거나 부탁하는 말입니다. "
         "아래 갈래에 맞는 말을 한국어로 하나만 써 주세요. 한 문장이나 두 문장으로, 스무 낱말 안쪽으로, 흔한 말로 쓰세요. 제목, 설명, 번호, 따옴표, 답은 붙이지 말고 그 말만 쓰세요.\n\n"
         "갈래: {}\n말투: {}\n떠올릴 실마리: {} (어울리지 않으면 다른 것으로 바꾸어도 됩니다)")
MEANT = {"uses": "What other uses are there for this thing: {}", "ask": "Ask unusual questions about this thing: {}", "story": "Write a very short story that contains these words: {}", "poem": "Write a short poem about this: {}",
         "instead": "What could be used instead of this thing: {}", "as": "Can this thing be used {}",
         "whatif": "{} What would happen?", "why": "{} Why is that?", "improve": "Give ideas for how to do this: {}", "next": "{}",
         "solve": "{} What could be done?", "combine": "Which two things could be put together to do this: {}", "title": "Give this story a title: {}", "research": "{} What could one find out there?",
         "experiment": "{} How could one find out whether that is so?", "bright": "{} What is good about it?", "feels": "{} Say in one sentence how that feels.", "feelings": "{} Name three feelings that go with this.",
         "feeling": "Make up a new word for this feeling: {}", "evoke": "What could be shown on television so that people feel this: {}", "nick": "Give this thing a nickname: {}"}
OF_ONE = {"whatif": "What if there were no {} any more? What would happen?", "improve": "Give ideas for how to make this thing better: {}"}
"""What is understood of a question is told to the raters as one of these: the second where it is no sentence and no purpose but a thing."""
WORDS = ("uses", "as", "instead")  # what is answered with words and not with sentences, and what a question about uses may be taken for
CALENDAR = re.compile(r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b")
DATED = re.compile(r"(?:[일이삼사오유칠팔구십\d]\s?월|요일)")  # "may" of 오월 is a month
SORT = {
    "whatif": "a question that supposes one thing that is not so in reality and asks what would happen then",
    "why": "a question that tells of one strange thing that has happened and asks why it happened",
    "improve": "a question that names one nuisance of daily life or one object and asks for a new way to get rid of the nuisance or to make the object better",
    "next": "the beginning of a story, one or two sentences that tell of somebody or an animal, for somebody else to go on with",
    "uses": "a question that names one object and asks what else it could be used for",
    "ask": "a request that names one thing or animal and asks for unusual questions about it",
    "story": "a request that names three words and asks for a short story that contains them",
    "poem": "a request that names one subject and asks for a poem about it",
    "solve": "a request that tells of one small problem of daily life and asks what could be done",
    "combine": "a question that names one thing to be done and asks which two objects could be put together to do it",
    "title": "a request that tells a short story and asks for a title for it",
    "research": "a question that tells of a strange place or thing that was found and asks what one could find out about it",
    "experiment": "a question that names a guess and asks how one could find out whether it is so",
    "bright": "a request that tells of one small misfortune and asks what is good about it",
    "feels": "a request that tells of something that has happened and asks for a sentence on how one feels then",
    "feelings": "a request that tells of something that has happened and asks for three feelings that go with it",
    "feeling": "a request that names one feeling and asks for a new word for it",
    "evoke": "a question that names one feeling and asks what could be shown on television so that people feel it",
    "nick": "a request that names one thing or animal and asks for a nickname for it",
}
"""What the raters are told of the kinds when they sort out what is no complete request."""
SURE = 4.0  # log odds from which on a rater is sure of that; on a yes alone hardly anything is sorted out, for they say yes to nearly all
HEAT = 0.7  # below 1 the writer keeps to what it finds likely
FEW, READ = 4, 2  # answers asked for to each question, and how many of them the raters read
ASKED = ("asks", "natural", "same", "belongs")
RIGHT, WRONG = ("model", "people"), ("other", "thrown about")  # whose lines have to come out well, and whose badly
APART = {"asks": ("model", "other"), "natural": ("people", "thrown about"), "same": ("model", "other")}  # the yardsticks a rater has to tell apart, or what it says does not count
PAIRS = {"은": "는", "는": "은", "이": "가", "가": "이", "을": "를", "를": "을"}
DRAWS = 2000


def topics(rng: random.Random) -> list[str]:
    db = sqlite3.connect(MEMORY)
    nouns = sorted({r[0] for r in db.execute("select distinct text from ko where pos = '명사' and level = 1")})
    rng.shuffle(nouns)
    return nouns


def line(text: str) -> str:
    """The first line that says something, without quotation marks and numbers before it."""
    first = next((x for x in text.strip().split("\n") if x.strip()), "")
    return re.sub(r"\s+", " ", re.sub(r"^\s*(?:\d+[.)]|[-*•])\s*", "", first)).strip(" \"'“”‘’*")


def kinds_of(rows: Sequence[Mapping[str, object]]) -> list[str]:
    return [kind for kind in KINDS | NEW if any(r["kind"] == kind for r in rows)]


def write(model_file: Path, out: Path, seed: int, each: int, kinds: Mapping[str, str] = KINDS) -> None:
    import numpy as np
    from creative_model import Model
    rng = random.Random(f"questions {seed}")
    nouns = iter(topics(rng))
    asked = [(kind, WAYS[n % len(WAYS)], next(nouns)) for kind in kinds for n in range(each)]
    wrote = Model(model_file).writes([WRITE.format(kinds[k], w, t) for k, w, t in asked], [8] * len(asked), np.random.default_rng(seed), HEAT)
    rows = [{"kind": k, "way": w, "topic": t, "text": line(x)} for (k, w, t), x in zip(asked, wrote)]
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
    print(len(rows), "asked for,", sum(bool(r["text"]) for r in rows), "written")


def doubt(questions: Path, out: Path) -> None:
    rows = json.loads(questions.read_text(encoding="utf-8"))
    out.write_text(json.dumps(sorted({("task", SORT[r["kind"]], r["text"]) for r in rows}), ensure_ascii=False), encoding="utf-8")


def sort(questions: Path, out: Path, each: int, marks: Sequence[Path]) -> None:
    """The first of every kind that every rater is sure is a complete request of it, each sentence once. The command has not seen them yet."""
    raters = [{tuple(a): x for *a, x in json.loads(p.read_text(encoding="utf-8"))} for p in marks]
    rows = list({(r["kind"], r["text"]): r for r in json.loads(questions.read_text(encoding="utf-8"))}.values())
    kept = [r for r in rows if all(said[("task", SORT[r["kind"]], r["text"])] >= SURE for said in raters)]
    taken = [r for kind in kinds_of(rows) for r in [r for r in kept if r["kind"] == kind][:each]]
    out.write_text(json.dumps(taken, ensure_ascii=False, indent=0), encoding="utf-8")
    for kind in kinds_of(rows):
        print(f"{kind:8} {sum(r['kind'] == kind for r in rows):3} written, {sum(r['kind'] == kind for r in kept):3} complete, {sum(r['kind'] == kind for r in taken):3} kept")


def said(printed: str) -> dict:
    """What the command understood and what it answered, out of what it printed."""
    kind = m[1] if (m := re.search(r"^알아들음  create (\S+)(.*)", printed, re.M)) else None
    if kind == "as" and (verdict := re.search(r"^판단  (.*?)  쓸모", printed, re.M)):  # what somebody would make of it is said first, and then what else there is
        use, thing = re.findall(r"\(([^()]+)\)", re.search(r"^물음  (.*)", printed, re.M)[1])
        act, better = (re.search(line, printed, re.M) for line in (r"^  하는 일  (.*?)  ", r"^더 나은 것  .*? 쓰일 것  (.*)"))
        does = verdict[1] + (f". 이것들이 더 낫습니다: {re.sub(r'[(][^()]*[)]', '', better[1])}" if better else "")
        return {"took": kind, "english": f"{'to ' + act[1] if act else 'as ' + (use if use.endswith('s') else an(use))}: {thing}", "whole": False, "answers": [{"ko": does, "en": ""}]}
    english = m[1] if (m := re.search(r"^(?:영어로|줄거리)  (.*)", printed, re.M)) else ", ".join(re.findall(r"([^\s(),]+(?: [^\s(),]+)*)\)", (re.search(r"^물음  (.*)", printed, re.M) or [""])[0])) if kind else None
    answers = []
    for block in re.split(r"^  \d+  ", printed.partition("\n생각  ")[2], flags=re.M)[1:]:
        lines = [re.sub(r"\s*(?:말이 될 확률|쓸모 0?\.\d|쓸모 1).*", "", x).strip() for x in block.rstrip().split("\n     ")]
        lines = [x for x in lines if x]
        korean = [x for x in lines if re.search(r"[가-힣]", x)]
        answers.append({"ko": " / ".join(korean), "en": " / ".join(x for x in lines if x not in korean)})
    return {"took": kind, "english": english, "whole": m is not None, "answers": answers}


def answer(questions: Path, out: Path) -> None:
    from brain import create
    from brain.__main__ import main
    create.Memory = functools.lru_cache(maxsize=1)(create.Memory)  # one for all questions: what has been worked out about it is kept for as long as it is
    rows = json.loads(questions.read_text(encoding="utf-8"))
    for r in rows:
        put, wrong = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(put), contextlib.redirect_stderr(wrong):
            try:
                code = main(["create", "--memory", str(MEMORY), "question", r["text"], "-n", str(FEW)])
            except SystemExit as stop:
                code = stop.code
        r |= {"code": code, "refused": wrong.getvalue().strip()[:300]} | said(put.getvalue())
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
    for kind in kinds_of(rows):
        mine = [r for r in rows if r["kind"] == kind]
        fit = WORDS if kind == "uses" else (kind,)
        print(f"{kind:8} {len(mine):3} asked, {sum(bool(r['answers']) for r in mine):3} answered, {sum(r['took'] in fit and bool(r['answers']) for r in mine):3} as the kind it was written for")


def told(row: dict) -> str:
    """What was understood of a question, as the raters see it. "Suddenly" at the end of a beginning is where the program goes on."""
    english = CALENDAR.sub(lambda m: m[0].capitalize(), row["english"]) if DATED.search(row["text"]) else row["english"]
    return (MEANT if row["whole"] else MEANT | OF_ONE)[row["took"]].format(english.removesuffix(" Suddenly"))


def added(question: str, tale: str) -> str:
    """What the answer adds to the beginning of a story, which stands in front of it in the words of who asked."""
    words, begins = tale.split(" "), re.sub(r"[^가-힣A-Za-z0-9]", "", question)
    so_far, k = "", 0
    while k < len(words) and begins.startswith(so_far + (word := re.sub(r"[^가-힣A-Za-z0-9]", "", words[k]))):
        so_far, k = so_far + word, k + 1
    own = " ".join(words[k:]) if 0 < k < len(words) else tale
    return (own if ". " not in own else own.rpartition(". ")[2]).removeprefix("그런데 ")


def korean(row: dict, answer: dict) -> str:
    """The Korean of an answer by itself."""
    return added(row["text"], answer["ko"]) if row["took"] == "next" else answer["ko"]


def english(row: dict, answer: dict) -> str:
    """The English of an answer, for who translates it and for who compares: a reason says what is so, and in answer to a why that is because of it."""
    return f"Because {answer['en']}" if row["took"] == "why" else answer["en"]


def ask(answers: Path, folder: Path) -> None:
    """What the writer of the questions is asked for besides: the questions in English, the answers in Korean, and its own answers."""
    rows = json.loads(answers.read_text(encoding="utf-8"))
    folder.mkdir(parents=True, exist_ok=True)
    thought = sorted({english(r, a) for r in rows if r["took"] not in WORDS for a in r["answers"][:READ] if a["ko"]})
    for name, some in (("en", [r["text"] for r in rows]), ("ko", thought), ("own", [r["text"] for r in rows])):
        (folder / f"to_{name}.json").write_text(json.dumps(list(dict.fromkeys(some)), ensure_ascii=False), encoding="utf-8")
        print(f"{len(set(some))} for --into {name}")


def sentences(web: Path, n: int, rng: random.Random) -> list[str]:
    """Plain sentences that people wrote on the Korean web, as long as the answers are."""
    with gzip.open(web, "rt", encoding="utf-8") as f:
        texts = [json.loads(line)["text"] for line in f]
    rng.shuffle(texts)
    found: list[str] = []
    for text in texts:
        fit = [s for line in text.split("\n") for s in re.findall(r"(?:^|(?<=[.?!] ))[가-힣][가-힣 ,]{8,44}(?:다|요|까)[.?!]", line) if 3 <= len(s.split(" ")) <= 10]
        found += [rng.choice(fit).rstrip(".")] if fit else []
        if len(found) == n:
            break
    return found


def thrown(text: str, rng: random.Random) -> str:
    """The same words in another order."""
    words = text.split(" ")
    first = list(words)
    while words == first and len(set(words)) > 1:
        rng.shuffle(words)
    return " ".join(words)


def slipped(text: str, rng: random.Random) -> str | None:
    """The same with one particle in the form that goes with another sound: 고양이을. None where there is no such particle."""
    closed = lambda syllable: (ord(syllable) - 0xAC00) % 28 > 0
    at = [m for m in re.finditer(r"(?<=[가-힣]{2})[은는이가을를](?= )", text) if (m[0] in "은이을") == closed(text[m.start() - 1])]
    m = rng.choice(at) if at else None
    return text[: m.start()] + PAIRS[m[0]] + text[m.end():] if m else None


def lists(answers: Path, folder: Path, web: Path, before: Path | None = None) -> None:
    """What the raters are asked. `before` are the answers of an earlier state of the command to the same questions: what that one understood is asked about beside them."""
    rows, rng = json.loads(answers.read_text(encoding="utf-8")), random.Random("korean lists")
    earlier = {r["text"]: r for r in json.loads(before.read_text(encoding="utf-8"))} if before else {}
    asked_in_english, translated, own = (dict(json.loads((folder / f"in_{name}.json").read_text(encoding="utf-8"))) for name in ("en", "ko", "own"))
    key: list[dict] = []
    answered = [r for r in rows if r["answers"] and r["took"] in MEANT]
    for n, r in enumerate(rows):
        def put(what: str, first: str, second: str, whose: str, place: int = 0, **more: object) -> None:
            key.append({"question": n, "kind": r["kind"], "asked": [what, first, second], "whose": whose, "place": place} | more)

        def choose(mine: str, another: str, whose: str, place: int = 0) -> None:
            """Which of two answers belongs to the question, asked with either of them first."""
            first, second = (f"First answer: {a}\nSecond answer: {b}" for a, b in ((mine, another), (another, mine)))
            put("belongs", r["text"], first, whose, place, turned=["belongs", r["text"], second])

        put("asks", r["text"], asked_in_english[r["text"]], "model")
        if (was := earlier.get(r["text"])) and was["answers"] and was["took"] in MEANT:
            put("asks", r["text"], told(was), "before")
        alike = [o for o in rows if o["kind"] == r["kind"] and own[o["text"]] != own[r["text"]]]
        if alike:
            choose(own[r["text"]], own[rng.choice(alike)["text"]], "model")
        if r not in answered:
            continue
        others = [o for o in answered if o["took"] == r["took"] and o["english"] != r["english"]] or [o for o in answered if o is not r]
        put("asks", r["text"], told(r), "engine")
        put("asks", r["text"], told(rng.choice(others)), "other")
        for place, a in enumerate(r["answers"][:READ]):
            o = rng.choice(others)
            other = rng.choice([x for x in o["answers"][:READ] if x["ko"]] or o["answers"])
            if place == 0:
                choose(korean(r, a) or a["en"], korean(o, other) or other["en"], "engine")
            if r["took"] not in WORDS and a["ko"]:
                en = english(r, a)
                put("natural", korean(r, a), "", "engine", place)
                put("natural", translated[en], "", "model", place)
                put("same", en, korean(r, a), "engine", place)
                put("same", en, translated[en], "model", place)
                if place == 0:
                    put("same", en, korean(o, other), "other")
    for n, text in enumerate(sentences(web, len(rows), rng), len(rows)):
        for whose, said_ in (("people", text), ("thrown about", thrown(text, rng)), ("a wrong particle", slipped(text, rng))):
            if said_:
                key.append({"question": n, "kind": "web", "asked": ["natural", said_, ""], "whose": whose, "place": 0})
    (folder / "key.json").write_text(json.dumps({"asked": len(rows), "lines": key}, ensure_ascii=False), encoding="utf-8")
    asked = sorted({tuple(a) for k in key for a in (k["asked"], k.get("turned", k["asked"]))})
    (folder / "asked.json").write_text(json.dumps(asked, ensure_ascii=False), encoding="utf-8")
    print(len(rows), "questions,", len(answered), "answered,", len(asked), "lines for each rater")


def share(lines: Sequence[tuple[int, float]]) -> Callable[[Mapping[int, int]], float | None]:
    """The mean over the questions of what their lines have, for questions drawn as often as they come."""
    by: dict[int, list[float]] = {}
    for question, x in lines:
        by.setdefault(question, []).append(x)
    held = {q: statistics.fmean(x) for q, x in by.items()}

    def whole(times: Mapping[int, int]) -> float | None:
        n = sum(times.get(q, 0) for q in held)
        return sum(times.get(q, 0) * x for q, x in held.items()) / n if n else None

    return whole


def beside(lines: Sequence[tuple[int, float]], others: Sequence[tuple[int, float]]) -> list[float] | None:
    """By how much more often the first ones are taken for right than the others, over the questions both have lines of."""
    both = {q for q, _ in lines} & {q for q, _ in others}
    first, second = (share([(q, x) for q, x in some if q in both]) for some in (lines, others))
    return spread(lambda times: None if (a := first(times)) is None else a - second(times), sorted(both))


def spread(of: Callable[[Mapping[int, int]], float | None], questions: Sequence[int]) -> list[float] | None:
    """A number, and between which bounds it lies in 95 of 100 draws of as many questions."""
    rng, once = random.Random(16), of(dict.fromkeys(questions, 1))
    if once is None:
        return None
    drawn = sorted(x for _ in range(DRAWS) if (x := of(collections.Counter(rng.choices(questions, k=len(questions))))) is not None)
    return [round(x, 3) for x in (once, drawn[int(0.025 * len(drawn))], drawn[int(0.975 * len(drawn)) - 1])]


def cut(good: Sequence[float], bad: Sequence[float]) -> float:
    """From where on a mark is a yes: at even odds, and for who says the same of nearly all yardsticks where the good ones are told best from the bad ones."""
    if 0.15 <= statistics.fmean(x > 0 for x in (*good, *bad)) <= 0.85:
        return 0.0
    return max(sorted({*good, *bad}), key=lambda least: statistics.fmean(x > least for x in good) - statistics.fmean(x > least for x in bad))


def read(folder: Path, out: Path | None) -> dict:
    key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
    raters = {p.stem.removeprefix("marks_"): {tuple(a): x for *a, x in json.loads(p.read_text(encoding="utf-8"))} for p in sorted(folder.glob("marks_*.json"))}
    found: dict = {"questions": key["asked"], "answered": round(len({k["question"] for k in key["lines"] if k["whose"] == "engine"}) / key["asked"], 3), "raters": list(raters)}
    yes: dict[str, dict[tuple, float]] = {}
    for name, marks in raters.items():
        for k in key["lines"]:  # who says yes to whatever stands first says so both times
            if "turned" in k:
                yes.setdefault(name, {})[tuple(k["asked"])] = float(marks[tuple(k["asked"])] > marks[tuple(k["turned"])])
        for what in ("asks", "natural", "same"):
            good, bad = ([marks[tuple(k["asked"])] for k in key["lines"] if k["asked"][0] == what and k["whose"] in whose] for whose in (RIGHT, WRONG))
            at = cut(good, bad)
            found.setdefault("cuts", {}).setdefault(what, {})[name] = round(at, 3)
            for k in key["lines"]:
                if k["asked"][0] == what:
                    yes.setdefault(name, {})[tuple(k["asked"])] = float(marks[tuple(k["asked"])] > at)
    right: dict[int, float] = {}
    earlier: dict[int, float] = {}
    for what in ASKED:
        lines = [k for k in key["lines"] if k["asked"][0] == what]
        says = lambda judge, whose: [(k["question"], judge(tuple(k["asked"]))) for k in lines if k["whose"] == whose]
        each = {name: said.__getitem__ for name, said in yes.items()}
        apart = {name: beside(*(says(judge, whose) for whose in APART[what])) if what in APART else spread(share([(q, x - 0.5) for q, x in says(judge, "model")]), sorted({k["question"] for k in lines}))
                 for name, judge in each.items()}
        counts = [name for name, x in apart.items() if x is not None and x[1] > 0]  # who cannot tell what has to come out well from what has to come out badly has no say
        judges: dict[str, Callable[[tuple], float]] = each | ({"all": lambda a: statistics.fmean(yes[name][a] for name in counts), "every": lambda a: min(yes[name][a] for name in counts)} if counts else {})
        found.setdefault("yardsticks apart", {})[what], found.setdefault("who counts", {})[what] = apart, counts
        for name, judge in judges.items():
            for whose in dict.fromkeys(k["whose"] for k in lines):
                found.setdefault(what, {}).setdefault(whose, {})[name] = spread(share(some := says(judge, whose)), sorted({q for q, _ in some}))
            found.setdefault("beside the model", {}).setdefault(what, {})[name] = beside(says(judge, "engine"), says(judge, "model"))
        if what == "asks" and counts:
            right, earlier = (dict(says(judges["every"], whose)) for whose in ("engine", "before"))
    found["understood"] = spread(share([(n, right.get(n, 0.0)) for n in range(key["asked"])]), range(key["asked"])) if found["who counts"]["asks"] else None
    kinds = {k["question"]: k["kind"] for k in key["lines"] if k["kind"] != "web"}
    if found["who counts"]["asks"] and (old := [q for q, kind in kinds.items() if kind in KINDS]) and any(k["whose"] == "before" for k in key["lines"]):  # only the kinds that it knew
        for name, of in (("now", right.get), ("before", earlier.get), ("more often than before", lambda q, none: right.get(q, none) - earlier.get(q, none))):
            found.setdefault("the kinds known before", {})[name] = spread(share([(q, of(q, 0.0)) for q in old]), old)
    found["by kind"] = {kind: {"answered": sum(q in right for q in mine), "understood": sum(right.get(q, 0.0) for q in mine), "of": len(mine)} for kind in KINDS | NEW if (mine := [q for q, x in kinds.items() if x == kind])}
    found["criteria"] = criteria(found)
    if out:
        out.write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return found


def criteria(found: dict) -> dict[str, dict]:
    """What is asked, what came out, and whether that is met. None where no rater can tell."""
    near = lambda what: found["beside the model"][what].get("all")
    asked = {
        "KO1 rightly understood, of all questions, by every rater": (found["understood"], lambda x: x[1] > 0.5),
        "KO2 what it understood asks for the same, no more than 0.10 behind the model": (near("asks"), lambda x: x[0] > -0.10),
        "KO3 its answers are correct Korean, no more than 0.10 behind the model": (near("natural"), lambda x: x[0] > -0.10),
        "KO4 they say what was thought, no more than 0.10 behind the model": (near("same"), lambda x: x[0] > -0.10),
        "KO5 the answer to a question is told from one to another": (found["belongs"].get("engine", {}).get("all"), lambda x: x[1] > 0.5),
    }
    if known := found.get("the kinds known before"):
        asked["KO6 rightly understood more often than by the command before, of the kinds it knew"] = (known["more often than before"], lambda x: x[1] > 0.0)
    return {name: {"found": x, "met": None if x is None else met(x)} for name, (x, met) in asked.items()}


def shown(found: dict) -> None:
    said_ = lambda x: "-" if x is None else f"{x[0]:.2f} [{x[1]:.2f}, {x[2]:.2f}]"
    print(f"{found['questions']} questions, {found['answered']:.2f} answered, rightly understood by all raters {said_(found['understood'])}")
    for kind, x in found["by kind"].items():
        print(f"  {kind:8} of {x['of']:3}: {x['answered']:3} answered, {x['understood']:4.0f} rightly understood")
    for name, x in found.get("the kinds known before", {}).items():
        print(f"  the kinds known before, {name}: {said_(x)}")
    for what in ASKED:
        print(what, "  read from", found["cuts"].get(what, "the difference between the two orders"))
        for whose, by in found[what].items():
            print(f"  {whose:16} " + "  ".join(f"{name}: {said_(x)}" for name, x in by.items()))
        for name, by in (("engine-model", found["beside the model"]), ("right-wrong", found["yardsticks apart"])):
            print(f"  {name:16} " + "  ".join(f"{who}: {said_(x)}" for who, x in by[what].items()))
        print("  who counts       " + (", ".join(found["who counts"][what]) or "nobody"))
    for name, x in found["criteria"].items():
        print({True: "met    ", False: "missed ", None: "nobody can tell "}[x["met"]], name, said_(x["found"]))


def main_() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="what", required=True)
    w = sub.add_parser("write"); w.add_argument("model", type=Path); w.add_argument("out", type=Path); w.add_argument("seed", type=int); w.add_argument("each", type=int); w.add_argument("--new", action="store_true", help="the kinds of the seventeenth round")
    s = sub.add_parser("sort"); s.add_argument("questions", type=Path); s.add_argument("out", type=Path); s.add_argument("each", type=int); s.add_argument("marks", type=Path, nargs="+")
    for name, places in (("doubt", ("questions", "out")), ("answer", ("questions", "out")), ("ask", ("answers", "folder")), ("lists", ("answers", "folder", "web")), ("read", ("folder",))):
        step = sub.add_parser(name)
        for place in places:
            step.add_argument(place, type=Path)
    sub.choices["read"].add_argument("out", type=Path, nargs="?")
    sub.choices["lists"].add_argument("--before", type=Path, help="what an earlier state of the command answered to the same questions")
    args = parser.parse_args()
    if args.what == "write":
        write(args.model, args.out, args.seed, args.each, NEW if args.new else KINDS)
    elif args.what == "sort":
        sort(args.questions, args.out, args.each, args.marks)
    elif args.what in ("doubt", "answer"):
        {"doubt": doubt, "answer": answer}[args.what](args.questions, args.out)
    elif args.what == "ask":
        ask(args.answers, args.folder)
    elif args.what == "lists":
        lists(args.answers, args.folder, args.web, args.before)
    else:
        shown(read(args.folder, args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main_())
