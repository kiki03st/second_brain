"""How well whole Korean questions are understood, and how the answers are told in Korean.

The questions are written by an open Korean language model that is told only what kind of task it is to write, a way of speaking and a word to start from
(learners' nouns of the National Institute's dictionary, by chance). They are put to the command as a person would, `python -m brain create question "..."`.

    python bench/creative_korean.py write MODEL.gguf QUESTIONS.json SEED EACH    a model writes the questions, EACH for every kind
    python bench/creative_korean.py answer QUESTIONS.json ANSWERS.json           the command answers them; what it printed is kept
    python bench/creative_korean.py ask ANSWERS.json FOLDER                      what the writer is to translate and to answer itself (`bench/cr_korean.py --into`)
    python bench/creative_korean.py lists ANSWERS.json FOLDER WEB.json.gz        what the raters are asked (`bench/cr_korean.py`), with the yardsticks beside it
    python bench/creative_korean.py read FOLDER [OUT.json]                       what came out

Four things are asked of every question: does the English that was understood ask for the same, is the Korean of the answers correct, does it say the same as
the English that was thought, and does the answer make sense for the question. Beside each stand yardsticks that have to come out well (what the writer itself
translates or answers, sentences of people from the Korean web) and yardsticks that have to come out badly (what was understood of another question, the Korean
of another answer, the same sentences with their words thrown about). Nothing a model wrote is committed, only the numbers.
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
WAYS = ("초등학생이 읽을 시험 문제처럼", "친구에게 편하게 말하듯이", "선생님이 아이에게 말하듯이", "인터넷 검색창에 치듯이 짧게", "인공지능에게 부탁하듯이")
WRITE = ("상상력을 발휘해 답하는 프로그램이 있습니다. 사람들이 이 프로그램에 써넣을 만한 말을 모으고 있습니다. 답하는 말이 아니라 묻거나 부탁하는 말입니다. "
         "아래 갈래에 맞는 말을 한국어로 하나만 써 주세요. 한 문장이나 두 문장으로, 스무 낱말 안쪽으로, 흔한 말로 쓰세요. 제목, 설명, 번호, 따옴표, 답은 붙이지 말고 그 말만 쓰세요.\n\n"
         "갈래: {}\n말투: {}\n떠올릴 실마리: {} (어울리지 않으면 다른 것으로 바꾸어도 됩니다)")
MEANT = {"uses": "Name unusual uses for this thing: {}", "ask": "Ask unusual questions about this thing: {}", "story": "Write a very short story that contains these words: {}", "poem": "Write a short poem about this: {}",
         "whatif": "{} What would happen?", "why": "{} Why is that?", "improve": "Invent something for this purpose: {}", "next": "Go on with this story: {}"}
"""What is understood of a question is told to the raters as one of these."""
HEAT = 0.7  # below 1 the writer keeps to what it finds likely
FEW, READ = 4, 2  # answers asked for to each question, and how many of them the raters read
RIGHT, WRONG = ("model", "people"), ("other", "thrown about")  # whose lines have to come out well, and whose badly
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


def write(model_file: Path, out: Path, seed: int, each: int) -> None:
    import numpy as np
    from creative_model import Model
    rng = random.Random(f"questions {seed}")
    nouns = iter(topics(rng))
    asked = [(kind, WAYS[n % len(WAYS)], next(nouns)) for kind in KINDS for n in range(each)]
    wrote = Model(model_file).writes([WRITE.format(KINDS[k], w, t) for k, w, t in asked], [8] * len(asked), np.random.default_rng(seed), HEAT)
    rows = [{"kind": k, "way": w, "topic": t, "text": line(x)} for (k, w, t), x in zip(asked, wrote)]
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
    print(len(rows), "asked for,", sum(bool(r["text"]) for r in rows), "written")


def said(printed: str) -> dict:
    """What the command understood and what it answered, out of what it printed."""
    kind = m[1] if (m := re.search(r"^알아들음  create (\S+)(.*)", printed, re.M)) else None
    english = m[1] if (m := re.search(r"^영어로  (.*)", printed, re.M)) else ", ".join(re.findall(r"([^\s(),]+(?: [^\s(),]+)*)\)", (re.search(r"^물음  (.*)", printed, re.M) or [""])[0])) if kind else None
    answers = []
    for block in re.split(r"^  \d+  ", printed.partition("\n생각  ")[2], flags=re.M)[1:]:
        lines = [re.sub(r"\s*(?:말이 될 확률|쓸모 0?\.\d|쓸모 1).*", "", x).strip() for x in block.rstrip().split("\n     ")]
        lines = [x for x in lines if x]
        korean = [x for x in lines if re.search(r"[가-힣]", x)]
        answers.append({"ko": " / ".join(korean), "en": " / ".join(x for x in lines if x not in korean)})
    return {"took": kind, "english": english, "answers": answers}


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
    for kind in KINDS:
        mine = [r for r in rows if r["kind"] == kind]
        print(f"{kind:8} {len(mine):3} asked, {sum(bool(r['answers']) for r in mine):3} answered, {sum(r['took'] == kind and bool(r['answers']) for r in mine):3} as the kind it was written for")


def told(row: dict) -> str:
    """What was understood of a question, as the raters see it."""
    return MEANT[row["took"]].format(row["english"])


def ask(answers: Path, folder: Path) -> None:
    """What the writer of the questions is asked for besides: the questions in English, the answers in Korean, and its own answers."""
    rows = json.loads(answers.read_text(encoding="utf-8"))
    folder.mkdir(parents=True, exist_ok=True)
    thought = sorted({a["en"] for r in rows if r["took"] != "uses" for a in r["answers"][:READ] if a["ko"]})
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


def lists(answers: Path, folder: Path, web: Path) -> None:
    rows, rng = json.loads(answers.read_text(encoding="utf-8")), random.Random("korean lists")
    english, korean, own = (dict(json.loads((folder / f"in_{name}.json").read_text(encoding="utf-8"))) for name in ("en", "ko", "own"))
    key: list[dict] = []
    answered = [r for r in rows if r["answers"] and r["took"] in MEANT]
    for n, r in enumerate(rows):
        def put(what: str, first: str, second: str, whose: str, place: int = 0) -> None:
            key.append({"question": n, "kind": r["kind"], "asked": [what, first, second], "whose": whose, "place": place})

        put("fits", r["text"], own[r["text"]], "model")
        put("asks", r["text"], english[r["text"]], "model")
        if r not in answered:
            continue
        others = [o for o in answered if o["took"] == r["took"] and o["english"] != r["english"]] or [o for o in answered if o is not r]
        put("asks", r["text"], told(r), "engine")
        put("asks", r["text"], told(rng.choice(others)), "other")
        for place, a in enumerate(r["answers"][:READ]):
            other = rng.choice([x for x in rng.choice(others)["answers"][:READ] if x["ko"]] or r["answers"])
            put("fits", r["text"], a["ko"] or a["en"], "engine", place)
            put("fits", r["text"], other["ko"] or other["en"], "other", place)
            if r["took"] != "uses" and a["ko"]:
                put("natural", a["ko"], "", "engine", place)
                put("natural", korean[a["en"]], "", "model", place)
                put("same", a["en"], a["ko"], "engine", place)
                put("same", a["en"], korean[a["en"]], "model", place)
                put("same", a["en"], other["ko"], "other", place)
    for n, text in enumerate(sentences(web, len(rows), rng), len(rows)):
        for whose, said_ in (("people", text), ("thrown about", thrown(text, rng))):
            key.append({"question": n, "kind": "web", "asked": ["natural", said_, ""], "whose": whose, "place": 0})
    (folder / "key.json").write_text(json.dumps({"asked": len(rows), "lines": key}, ensure_ascii=False), encoding="utf-8")
    (folder / "asked.json").write_text(json.dumps(sorted({tuple(k["asked"]) for k in key}), ensure_ascii=False), encoding="utf-8")
    print(len(rows), "questions,", len(answered), "answered,", len({tuple(k["asked"]) for k in key}), "lines for each rater")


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
        for what in ("asks", "natural", "same", "fits"):
            good, bad = ([marks[tuple(k["asked"])] for k in key["lines"] if k["asked"][0] == what and k["whose"] in whose] for whose in (RIGHT, WRONG))
            at = cut(good, bad)
            found.setdefault("cuts", {}).setdefault(what, {})[name] = round(at, 3)
            for k in key["lines"]:
                if k["asked"][0] == what:
                    yes.setdefault(name, {})[tuple(k["asked"])] = float(marks[tuple(k["asked"])] > at)
    judges: dict[str, Callable[[tuple], float]] = {name: said.__getitem__ for name, said in yes.items()} | {"all": lambda a: statistics.fmean(said[a] for said in yes.values()), "every": lambda a: min(said[a] for said in yes.values())}
    for what in ("asks", "natural", "same", "fits"):
        lines = [k for k in key["lines"] if k["asked"][0] == what]
        for name, says in judges.items():
            for whose in dict.fromkeys(k["whose"] for k in lines):
                some = [(k["question"], says(tuple(k["asked"]))) for k in lines if k["whose"] == whose]
                found.setdefault(what, {}).setdefault(whose, {})[name] = spread(share(some), sorted({q for q, _ in some}))
    every = judges["every"]
    right = {k["question"]: every(tuple(k["asked"])) for k in key["lines"] if k["asked"][0] == "asks" and k["whose"] == "engine"}
    found["understood"] = spread(share([(n, right.get(n, 0.0)) for n in range(key["asked"])]), range(key["asked"]))
    kinds = {k["question"]: k["kind"] for k in key["lines"] if k["kind"] != "web"}
    found["by kind"] = {kind: {"answered": sum(q in right for q in mine), "understood": sum(right.get(q, 0.0) for q in mine), "of": len(mine)} for kind in KINDS if (mine := [q for q, x in kinds.items() if x == kind])}
    if out:
        out.write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return found


def shown(found: dict) -> None:
    said_ = lambda x: "-" if x is None else f"{x[0]:.2f} [{x[1]:.2f}, {x[2]:.2f}]"
    print(f"{found['questions']} questions, {found['answered']:.2f} answered, rightly understood by all raters {said_(found['understood'])}")
    for kind, x in found["by kind"].items():
        print(f"  {kind:8} of {x['of']:3}: {x['answered']:3} answered, {x['understood']:4.0f} rightly understood")
    for what in ("asks", "natural", "same", "fits"):
        print(what, "  read from", found["cuts"][what])
        for whose, by in found[what].items():
            print(f"  {whose:12} " + "  ".join(f"{name}: {said_(x)}" for name, x in by.items()))


def main_() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="what", required=True)
    w = sub.add_parser("write"); w.add_argument("model", type=Path); w.add_argument("out", type=Path); w.add_argument("seed", type=int); w.add_argument("each", type=int)
    a = sub.add_parser("answer"); a.add_argument("questions", type=Path); a.add_argument("out", type=Path)
    for name, places in (("ask", ("answers", "folder")), ("lists", ("answers", "folder", "web")), ("read", ("folder",))):
        step = sub.add_parser(name)
        for place in places:
            step.add_argument(place, type=Path)
    sub.choices["read"].add_argument("out", type=Path, nargs="?")
    args = parser.parse_args()
    if args.what == "write":
        write(args.model, args.out, args.seed, args.each)
    elif args.what == "answer":
        answer(args.questions, args.out)
    elif args.what == "ask":
        ask(args.answers, args.folder)
    elif args.what == "lists":
        lists(args.answers, args.folder, args.web)
    else:
        shown(read(args.folder, args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main_())
