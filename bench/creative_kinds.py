"""Do the engine's answers to other kinds of questions than uses make sense as often as people's, and are they as original?

    python bench/creative_kinds.py draw built|once      the lists for the raters: people's answers, the same spoilt, the thinker's
    python bench/cr_sense.py MODEL.gguf LISTS/sense.json LISTS/sense.MODEL.json                          does it make sense, once for each rater
    python bench/cr_sense.py MODEL.gguf LISTS/original.json LISTS/original.MODEL.json --original         and how original is it
    python bench/cr_ocsai.py BASE.gguf ADD_ON.gguf LISTS/original.json LISTS/original.published.json     the published judge of originality
    python bench/cr_sense.py MODEL.gguf LISTS/belongs.json LISTS/belongs.MODEL.json --belongs            and which of two answers belongs to a question
    python bench/creative_kinds.py read built|once      what comes out: runs/creative/kinds_*.json

"built" are the questions the engine was built by, "once" those whose answers were read when everything was fixed (`cr_kinds`), both of the sixteenth
round; "new" and "again" are the same for the kinds of the seventeenth. LISTS is .cache/creative/test/kinds/built, once, new or again; nothing of it is
in this repository. What people wrote in other languages than English is put into English first (`cr_english`).

A rater sees the task and one answer and not whose it is. For sense it counts only where it says yes to people's own answers more often than to
spoilt ones: people's answers to another question of that kind, and for stories and poems also what is put together from pieces of several.
One that says yes to nearly all lines of a kind, or to hardly any, is read at the point where it tells people's own from the spoilt ones best.
For originality it counts only where its marks go with those that people gave the answers. An answer is good that makes sense and is more
original than people's mean answer to the question. Where the thinker has no answer to a question it counts as if none were good. The published judge learned from marks of people and taught the engine, the raters did neither,
so what is good is read twice, by the one and by the others, and a criterion is met only when both say so. Beside the thinker stands what comes to
mind first: the same phrases without its judge and without its value.

An answer that fits any question is no answer to this one. So since the seventeenth round a rater also gets answers in pairs, one given to the
question and one that the same people, or the thinker, gave to another question of the kind, and says which is which.
"""

import argparse
import json
import math
import random
import re
import statistics
import sys
from collections.abc import Callable, Iterator, Sequence
from itertools import combinations
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]

import cr_data
import cr_kinds
from cr_sense import Asked
from run_creative import OUT, memory

from brain.calc.creative.kinds import imagine
from brain.calc.creative.phrases import forms, words_of
from brain.calc.creative.think import IDEAL
from brain.calc.creative.words import tokens

ENGINE = {  # our kinds by the command that answers them
    "things that are so": "so", "how it goes on": "next", "what if": "whatif", "questions": "ask", "why": "why", "designs": "improve", "stories": "story", "poems": "poem",
}
NEW = {  # and those of the seventeenth round
    "what to find out": "research", "how to test it": "experiment", "what to do": "solve", "two things for a goal": "combine", "nicknames": "nick", "titles of a plot": "title",
    "words for a feeling": "feeling", "another view": "bright", "feelings": "feels", "moving people": "evoke", "trials": "feelings",
}
MORE = {f"{kind}, {language}": command for kind, command in (("what if", "whatif"), ("what to do", "solve")) for language in ("English", "German", "Italian", "Russian") if f"{kind}, {language}" in cr_kinds.KINDS}
LAST = {"other titles": "title"}  # made when the answers to the others had been drawn, so it is drawn after them
PARTS = {"built": (ENGINE, False), "once": (ENGINE, True), "new": (NEW | LAST, False), "again": (NEW | MORE | LAST, True)}  # which kinds are asked, and which part of their questions
OWN, PEOPLE, SPOILT, FIRST = 10, 30, 10, 10  # answers to a question: the thinker's, people's, spoilt ones, and the first to come to mind
FEWER = {"again": (20, 8, 5)}  # of people's, of the spoilt ones and of the first to mind where there are many questions
ASKED = {"again": (15, 6)}  # and of those that were drawn of people's and spoilt so many are asked about: the first ones, so that what was put into English for them still serves
LEFT = {"nicknames": ("Wiese",)}  # not asked: an example of an answer to it stood in the engine's code. It is drawn for like the others, so that their draws stay as they were
PIECES = {"stories": r"(?<=[.!?])\s+", "poems": r",\s+"}  # where one sentence or line ends and the next begins, as people's answers are written down there
ALONE = {"new", "again"}  # where the raters that count tell alone what is good if the marks of the published judge do not go with people's
FEW = 0.15  # who says yes to less than this share of the lines of a kind, or to all but this share, is read at another point
JUDGE = "published"
GOOD = "good by the published judge", "good by the raters"
PAIRS = 5  # of the answers to a question so many are held against one to another question
MARGIN = 0.10  # as often as people is less often by no more than this
ALIKE, LIKE = "likeness of two answers", 0.05  # and as varied as people's is nearer to each other by no more than this
DRAWS = 2000
FREE = "choice"  # poems about whatever one likes; the thinker is given themes of our own
THEMES = ("friendship", "winter", "music")


def folder(part: str) -> Path:
    path = cr_data.SRC / "kinds" / part
    path.mkdir(parents=True, exist_ok=True)
    return path


def pieced(kind: str, answers: Sequence[str], rng: random.Random) -> str:
    """As many sentences or lines as one of the answers has, each from another of them and from the same place in it."""
    apart = [re.split(PIECES[kind], a.strip()) for a in answers]
    length = min(len(rng.choice(apart)), len(apart))
    some = rng.sample(sorted(apart, key=len)[-max(length, len(apart) // 2) :], length)
    return (", " if kind == "poems" else " ").join(pieces[min(k, len(pieces) - 1)] for k, pieces in enumerate(some))


def spoilt(kind: str, question: str, some: Sequence[cr_kinds.Said], others: Sequence[str], rng: random.Random, n: int = SPOILT) -> list[tuple[str, str]]:
    """The question and the answer: people's answers to this one given to another, and where these have parts, answers put together from several."""
    moved = [(rng.choice(others), x.answer) for x in some[:n]] if others else []
    mixed = [(question, pieced(kind, [x.answer for x in some], rng)) for _ in range(n)] if kind in PIECES else []
    return [*moved[: n // 2], *mixed[: n - len(moved[: n // 2])]] if mixed else moved


def of_people(part: str) -> Iterator[tuple[str, str, list[cr_kinds.Said], list[tuple[str, str]]]]:
    """By question what people answered and the same spoilt, both drawn by chance and as they stand there: the kind, the question, the answers."""
    rng = random.Random(f"kinds {part}")
    engine, confirm = PARTS[part]
    people, bad, _ = FEWER.get(part, (PEOPLE, SPOILT, FIRST))
    most, worst = ASKED.get(part, (people, bad))
    for kind in engine:
        questions = [q for q in cr_kinds.questions(kind, confirm) if cr_kinds.asked(kind, q) is not None]
        by = {q: [x for x in cr_kinds.said(kind, confirm) if x.question == q] for q in questions}
        for q in questions:
            asked = "anything you like" if kind == "poems" and q == FREE else q
            some = rng.sample(by[q], min(people, len(by[q])))
            row = kind, q, some[:most], spoilt(kind, asked, some, [p for p in questions if p != q], rng, bad)[:worst]
            if not any(piece in q for piece in LEFT.get(kind, ())):
                yield row


def foreign(part: str) -> list[tuple[str, str, str]]:
    """The answers of the round that are not in English yet, with their kind and question."""
    said = ((kind, q, a) for kind, q, some, bad in of_people(part) for a in (*(x.answer for x in some), *(a for _, a in bad)))
    return sorted({x for x in said if cr_kinds.in_english(x[0], x[2]) is None})


def drawn(part: str) -> list[dict]:
    """Every line with its kind, question, answer and whose it is, all in English."""
    out, m = [], memory()
    for kind, q, some, bad in of_people(part):
        name, command = cr_kinds.OF[kind], PARTS[part][0][kind]
        asked = "anything you like" if kind == "poems" and q == FREE else cr_kinds.asked(kind, q)
        out += [{"kind": name, "question": asked, "answer": cr_kinds.in_english(kind, x.answer), "whose": "people", "mark": x.mark} for x in some]
        out += [{"kind": name, "question": cr_kinds.asked(kind, p), "answer": cr_kinds.in_english(kind, a), "whose": "spoilt"} for p, a in bad]
        for cue in THEMES if kind == "poems" and q == FREE else (asked,):
            for whose, many, cut in (("thinker", OWN, ()), ("first", FEWER.get(part, (PEOPLE, SPOILT, FIRST))[2], ("judge", "value"))):
                said = imagine(m, command, cue, IDEAL[command], enough=many, cut=cut)
                out += [{"kind": name, "question": asked, "answer": laid(kind, a.text), "whose": whose, "way": a.made.way, "place": n, "sure": round(a.sure, 3)} for n, a in enumerate(said, 1)]
        print(kind, "|", asked[:60], "|", len(some), "of people,", sum(x["whose"] == "thinker" and x["question"] == asked and x["kind"] == name for x in out), "of the thinker", flush=True)
    return out


def laid(kind: str, text: str) -> str:
    """Written down as people's answers are: the lines of a poem with commas between them."""
    return re.sub(r",? / ", ", ", text) if kind == "poems" else text


def paired(lines: list[dict]) -> list[dict]:
    """Some answers of people and of the thinker, each beside one that the same gave to another question of the kind."""
    rng, out = random.Random("belongs"), []
    for name in dict.fromkeys(x["kind"] for x in lines):
        for whose in ("people", "thinker"):
            some = [x for x in lines if x["kind"] == name and x["whose"] == whose]
            for q in dict.fromkeys(x["question"] for x in some):
                own, others = ([x["answer"] for x in some if (x["question"] == q) == here] for here in (True, False))
                out += [{"whose": whose, "asked": [name, q, a, rng.choice(others)]} for a in rng.sample(own, min(PAIRS, len(own)))] if others else []
    return out


def save(part: str) -> None:
    lines, to = drawn(part), folder(part)
    (to / "key.json").write_text(json.dumps(lines, ensure_ascii=False, indent=0), encoding="utf-8")
    pairs = paired(lines)
    (to / "pairs.json").write_text(json.dumps(pairs, ensure_ascii=False, indent=0), encoding="utf-8")
    (to / "belongs.json").write_text(json.dumps(sorted({tuple(x["asked"]) for x in pairs}), ensure_ascii=False), encoding="utf-8")
    for name, whose in (("sense", ("people", "spoilt", "thinker", "first")), ("original", ("people", "thinker", "first"))):
        asked = sorted({(x["kind"], x["question"], x["answer"]) for x in lines if x["whose"] in whose})  # in the order of the alphabet, whoever said it
        (to / f"{name}.json").write_text(json.dumps(asked, ensure_ascii=False), encoding="utf-8")


def marks(path: Path) -> dict[Asked, float]:
    return {tuple(a): x for *a, x in json.loads(path.read_text(encoding="utf-8"))}


def spread(whole: Callable[[Callable[[list[float]], list[float]]], float]) -> list[float]:
    """The estimate and its interval of 95%. `whole` makes the number, given what is done with each list of values that is drawn anew."""
    rng = random.Random(0)
    drawn = sorted(whole(lambda v: rng.choices(v, k=len(v))) for _ in range(DRAWS))
    return [round(x, 3) for x in (whole(lambda v: v), drawn[int(0.025 * DRAWS)], drawn[int(0.975 * DRAWS) - 1])]


class Kind:
    """The lines of one kind, and what is said of them."""

    def __init__(self, lines: list[dict]):
        self.lines = lines
        self.questions = sorted({x["question"] for x in lines if x["whose"] == "people"})

    def of(self, whose: str, value: Callable[[dict], float], silent: float | None = None) -> list[list[float]]:
        """The answers to every question by their value. Who has none to a question gets `silent` for it, if that is given."""
        rows = [[value(x) for x in self.lines if x["whose"] == whose and x["question"] == q] for q in self.questions]
        return rows if silent is None else [v or [silent] for v in rows]

    def share(self, whose: str, value: Callable[[dict], float], silent: float | None = None) -> float:
        return round(statistics.fmean(statistics.fmean(v) for v in self.of(whose, value, silent) if v), 3)

    def pair(self, value: Callable[[dict], float], one: str = "thinker", other: str = "people", silent: float | None = None) -> dict:
        """What each has on the mean, and by how much the first has more: the answers to every question drawn anew, and question by question."""
        mine, theirs = ([v for v in self.of(whose, value, silent) if v] for whose in (one, other))
        mean = lambda rows, pick: statistics.fmean(statistics.fmean(pick(v)) for v in rows)
        return {other: self.share(other, value, silent), one: self.share(one, value, silent), "difference": spread(lambda pick: mean(mine, pick) - mean(theirs, pick)),
                "by question": [round(statistics.fmean(a) - statistics.fmean(b), 3) for a, b in zip(self.of(one, value, silent), self.of(other, value, silent)) if a and b]}

    def good(self, value: Callable[[dict], float]) -> dict:
        """The thinker beside people, and beside what comes to mind first. Of a question that it has no answer to none is good."""
        first = {"first to mind": self.pair(value, other="first", silent=0.0)} if any(x["whose"] == "first" for x in self.lines) else {}
        return self.pair(value, silent=0.0) | first


def key(x: dict) -> Asked:
    return x["kind"], x["question"], x["answer"]


def originality(kind: Kind, said: dict[Asked, float], works: Callable[[dict], float] | None) -> dict:
    """What one judge says of all answers, in standard deviations of people's marks above the mean answer of people to the question."""
    mean, own = {q: statistics.fmean(v) for q, v in zip(kind.questions, kind.of("people", lambda x: said[key(x)]))}, []
    for x in kind.lines:
        if x["whose"] == "people":
            own.append(said[key(x)] - mean[x["question"]])
    wide = statistics.pstdev(own) or 1.0
    new = lambda x: (said[key(x)] - mean[x["question"]]) / wide
    return {
        "with people's marks": agree([(said[key(x)], x["mark"], x["question"]) for x in kind.lines if x["whose"] == "people"]),
        "mean mark": {w: kind.share(w, lambda x: said[key(x)]) for w in ("people", "thinker")},
        "more than people's mean answer": kind.pair(new)["difference"],
        "good": kind.good(lambda x: works(x) * (new(x) > 0)) if works else None,
    }


def varied(kind: Kind) -> dict:
    """How alike two answers to one question are on the mean, 0 to 1: how near in meaning, and which share of the shorter one's words the other
    has, too. The words of the question are left out in whatever form they come. Who says the same over and over is near."""
    m = memory()
    said = {(whose, q): [[t for t in tokens(x["answer"]) if words_of(q).isdisjoint(forms(t))] for x in kind.lines if x["whose"] == whose and x["question"] == q][:OWN]
            for whose in ("people", "thinker") for q in kind.questions}

    def meaning(texts: list[list[str]]) -> list[float]:
        return [math.sumprod(a, b) for a, b in combinations(filter(None, map(m.phrase, texts)), 2)]

    def words(texts: list[list[str]]) -> list[float]:
        return [len(a & b) / min(len(a), len(b)) for a, b in combinations(filter(None, map(set, texts)), 2)]

    out = {}
    for name, alike in (("in meaning", meaning), ("in words", words)):
        rows = [[statistics.fmean(near) for whose in ("people", "thinker") if (near := alike(said[whose, q]))] for q in kind.questions]
        rows = [r for r in rows if len(r) == 2]
        out[name] = {"people": round(statistics.fmean(r[0] for r in rows), 3), "thinker": round(statistics.fmean(r[1] for r in rows), 3), "by question": [round(b - a, 3) for a, b in rows]} if rows else None
    return out


def belonging(name: str, questions: Sequence[str], pairs: Sequence[dict], said: dict[str, dict[Asked, float]]) -> dict | None:
    """How often one can tell which question an answer was given to. A rater counts that tells it of people's answers more often than by chance.
    Where the thinker has no answer nothing can be told."""
    pairs = [x for x in pairs if x["asked"][0] == name]

    def of(whose: str, value: Callable[[Asked], float]) -> list[list[float]]:
        return [[value(tuple(x["asked"])) for x in pairs if x["whose"] == whose and x["asked"][1] == q] or [0.0] for q in questions]

    told = lambda rows: spread(lambda pick: statistics.fmean(statistics.fmean(pick(v)) for v in rows))
    yes = {rater: (lambda a, marks=marks: float(marks[a] > 0)) for rater, marks in said.items()}
    people = {rater: told(of("people", f)) for rater, f in yes.items()} if pairs else {}
    if not (count := [rater for rater, share in people.items() if share[1] > 0.5]):
        return None
    right = lambda a: statistics.fmean(yes[rater](a) for rater in count)
    theirs, own = of("people", right), of("thinker", right)
    return {"raters that count": count, "by rater, people and thinker": {rater: [people[rater][0], told(of("thinker", yes[rater]))[0]] for rater in yes}, "people": told(theirs), "thinker": told(own),
            "by question": [round(statistics.fmean(a) - statistics.fmean(b), 3) for a, b in zip(own, theirs)]}


def over_all(kinds: Sequence[Sequence[float]]) -> list[float] | None:
    """The mean over the kinds of the mean over their questions, and its interval, the questions of every kind drawn anew."""
    return spread(lambda pick: statistics.fmean(statistics.fmean(pick(row)) for row in kinds)) if kinds else None


def knows(x: dict) -> bool:
    """Whether the marks of the published judge go with people's in this kind."""
    marks = (x["judges of originality"].get(JUDGE) or {}).get("with people's marks")
    return bool(marks and marks[1] > 0)


def together_with(found: dict, alone: bool = False) -> dict:
    """All kinds at once: by how much more often the thinker's answers are good than people's, and than what comes to mind first, and how much more two of them are alike.
    With `alone` the published judge is heard only where its marks go with people's."""
    reads = {name: [x[name] for x in found.values() if x[name] and (name != GOOD[0] or not alone or knows(x))] for name in GOOD}
    return {name: {"than people's": over_all([x["by question"] for x in some]), "than what comes to mind first": over_all([x["first to mind"]["by question"] for x in some if "first to mind" in x])}
            for name, some in reads.items()} | {"more alike than people's": {name: over_all([a["by question"] for x in found.values() if (a := x[ALIKE][name])]) for name in ("in meaning", "in words")}} \
        | {"told to belong to the question, more often than people's": over_all([a["by question"] for x in found.values() if (a := x.get("belongs"))])}


def criteria(found: dict, whole: dict, alone: bool = False) -> dict[str, bool | None]:
    """What the sixteenth round of docs/bench/creativity_criteria.md asks: met or not, and None where no rater can tell, or where the marks of
    the published judge do not go with people's. (That it checks the judge, too, was added after the reading: the text asks for it.) In the
    seventeenth round, with `alone`, the raters whose marks do go with people's tell it alone there."""
    both = lambda of, least: all(x[k] > least for x, k in of) if all(x for x, _ in of) else None
    out = {}
    for name, x in found.items():
        heard = GOOD if knows(x) else GOOD[1:] if alone else ()
        out[f"{name}: good as often as people's"] = both([((x[g] or {}).get("difference"), 1) for g in heard], -MARGIN) if heard else None
        out[f"{name}: makes sense as often as people's"] = both([((x["sense"] or {}).get("difference"), 0)], -MARGIN)
    for beside in ("than people's", "than what comes to mind first"):
        out[f"all kinds: good more often {beside}"] = both([(whole[g][beside], 1) for g in GOOD], 0.0)
    near = whole["more alike than people's"]["in meaning"]
    out["all kinds: two answers differ in meaning as much as people's"] = near[2] < LIKE if near else None
    if belong := whole.get("told to belong to the question, more often than people's"):
        out["all kinds: one can tell as often as with people's which question an answer belongs to"] = belong[1] > -MARGIN
    return out


def measure(part: str) -> dict:
    to = folder(part)
    lines = json.loads((to / "key.json").read_text(encoding="utf-8"))
    sense, original, belong = ({p.name.split(".", 1)[1].removesuffix(".json"): marks(p) for p in sorted(to.glob(f"{what}.*.json"))} for what in ("sense", "original", "belongs"))
    pairs = json.loads((to / "pairs.json").read_text(encoding="utf-8")) if belong else []
    out: dict = {}
    for name in dict.fromkeys(cr_kinds.OF[kind] for kind in PARTS[part][0]):
        kind = Kind([x for x in lines if x["kind"] == name])
        own = [x for x in kind.lines if x["whose"] == "thinker"]
        if not own:
            continue
        least = {rater: point(kind, said) for rater, said in sense.items()}
        yes = {rater: (lambda x, said=said, least=least[rater]: float(said[key(x)] > least)) for rater, said in sense.items()}
        apart = {rater: kind.pair(f, "people", "spoilt")["difference"] for rater, f in yes.items()}
        count = [rater for rater in yes if apart[rater][1] > 0]
        works = (lambda x: statistics.fmean(yes[rater](x) for rater in count)) if count else None
        found = {judge: originality(kind, said, works) for judge, said in original.items()}
        fit = [judge for judge, x in found.items() if judge != JUDGE and x["with people's marks"] and x["with people's marks"][1] > 0]
        out[name] = {
            "questions": len(kind.questions), "answers": {"people": sum(x["whose"] == "people" for x in kind.lines), "thinker": len(own), "thinker's, by question": [sum(x["question"] == q for x in own) for q in kind.questions]},
            "raters of sense that count": count, "people's own answers more often than spoilt ones": apart, "read at": {rater: round(x, 2) for rater, x in least.items()},
            "sense": kind.good(works) if works else None, "sense by rater, people and thinker": {rater: [kind.share("people", f), kind.share("thinker", f, silent=0.0)] for rater, f in yes.items()},
            "judges of originality": found, "raters of originality that count": fit,
            "good by the published judge": found[JUDGE]["good"] if JUDGE in found else None,
            "good by the raters": together(kind, [original[judge] for judge in fit], works) if fit and works else None,
            ALIKE: varied(kind), "belongs": belonging(name, kind.questions, pairs, belong),
            "by question": {q[:80]: {w: round(statistics.fmean(v), 2) if (v := [works(x) for x in kind.lines if x["whose"] == w and x["question"] == q]) else None for w in ("people", "thinker")}
                            for q in kind.questions} if works else None,
            "frames": dict(sorted(((w, sum(x.get("way") == w for x in own)) for w in {x["way"] for x in own if "way" in x}), key=lambda kv: (-kv[1], kv[0]))),
        }
    return out


def point(kind: Kind, said: dict[Asked, float]) -> float:
    """From where on a mark is a yes: at even odds, and for who says the same of nearly all lines where people's own answers are told best from the spoilt ones."""
    if FEW <= statistics.fmean(said[key(x)] > 0 for x in kind.lines) <= 1 - FEW:
        return 0.0
    own, bad = ([said[key(x)] for x in kind.lines if x["whose"] == whose] for whose in ("people", "spoilt"))
    return max(sorted({*own, *bad}), key=lambda least: statistics.fmean(y > least for y in own) - statistics.fmean(y > least for y in bad))


def together(kind: Kind, judges: list[dict[Asked, float]], works: Callable[[dict], float]) -> dict:
    """What is good by several judges of originality, each of which says for itself what is above people's mean answer."""
    mean = [{q: statistics.fmean(v) for q, v in zip(kind.questions, kind.of("people", lambda x: said[key(x)]))} for said in judges]
    return kind.good(lambda x: works(x) * statistics.fmean(said[key(x)] > m[x["question"]] for said, m in zip(judges, mean)))


def agree(rows: list[tuple[float, float, str]]) -> list[float] | None:
    """How closely two marks go together within the questions, with the interval of 95% that comes from drawing the answers again."""
    by: dict[str, list[tuple[float, float]]] = {}
    for a, b, q in rows:
        by.setdefault(q, []).append((a, b))

    def r(some: list[list[tuple[float, float]]]) -> float:
        x, y = [], []
        for pairs in some:
            ma, mb = (statistics.fmean(p[k] for p in pairs) for k in (0, 1))
            x += [a - ma for a, _ in pairs]
            y += [b - mb for _, b in pairs]
        return statistics.correlation(x, y) if len(set(x)) > 1 and len(set(y)) > 1 else math.nan

    whole, rng = r(list(by.values())), random.Random(0)
    if math.isnan(whole):
        return None
    drawn = sorted(x for _ in range(DRAWS) if not math.isnan(x := r([rng.choices(pairs, k=len(pairs)) for pairs in by.values()])))
    return [round(x, 3) for x in (whole, drawn[int(0.025 * len(drawn))], drawn[max(0, int(0.975 * len(drawn)) - 1)])]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("do", choices=("draw", "read"))
    parser.add_argument("part", choices=tuple(PARTS))
    args = parser.parse_args()
    if args.do == "draw" and (some := foreign(args.part)):
        print(f"{len(some)} answers are not in English yet: python bench/cr_english.py MODEL.gguf {args.part}")
        return 1
    if args.do == "draw":
        save(args.part)
        return 0
    found = measure(args.part)
    whole = together_with(found, args.part in ALONE)
    asked = criteria(found, whole, args.part in ALONE)
    (OUT / f"kinds_{args.part}.json").write_text(json.dumps({"kinds": found, "all kinds": whole, "criteria": asked}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for kind, x in found.items():
        show = lambda name: "{people} {thinker} {difference}".format(**x[name]) if x[name] else "-"
        first = lambda name: x[name].get("first to mind", {}).get("difference") if x[name] else "-"
        print(f"{kind:20s} sense {show('sense')}   good {show('good by the published judge')}   by the raters {show('good by the raters')}   likeness {[list(a.values())[:2] for a in x[ALIKE].values() if a]}"
              f"   more than what comes first {first('good by the published judge')} {first('good by the raters')}")
    print("all kinds, good more often", json.dumps(whole))
    for name, met in asked.items():
        print(f"  {name}: {'nobody can tell' if met is None else 'met' if met else 'missed'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
