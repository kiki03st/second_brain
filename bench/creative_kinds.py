"""Do the engine's answers to other kinds of questions than uses make sense as often as people's, and are they as original?

    python bench/creative_kinds.py draw built|once      the lists for the raters: people's answers, the same given to another question, the thinker's
    python bench/cr_sense.py MODEL.gguf LISTS/sense.json LISTS/sense.MODEL.json                   a rater, once for each
    python bench/cr_ocsai.py BASE.gguf ADD_ON.gguf LISTS/original.json LISTS/original.out.json    the judge of originality
    python bench/creative_kinds.py read built|once      what comes out: runs/creative/kinds_*.json

"built" are the questions the engine was built by, "once" those whose answers were read when everything was fixed (`cr_kinds`). LISTS is
.cache/creative/test/kinds/built or once; nothing of it is in this repository.

A rater sees the task and one answer and not whose it is. It counts for a kind only where it says yes to people's own answers more often than
to the same answers given to another question of that kind. Where a kind has one question, nothing can be moved, and it counts if it does for the others.
How original an answer is the judge says, for people and the engine alike, and an answer is good that makes sense and is more original than
people's mean answer to the question.
"""

import argparse
import json
import random
import statistics
import sys
from collections.abc import Callable
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]

import cr_data
import cr_kinds
from cr_sense import Asked
from run_creative import OUT, memory

from brain.calc.creative.kinds import imagine
from brain.calc.creative.think import IDEAL

ENGINE = {  # our kinds by the command that answers them, and how many answers the thinker gives to a question
    "things that are so": ("so", 10), "how it goes on": ("next", 10), "what if": ("whatif", 10), "questions": ("ask", 10), "why": ("why", 10), "designs": ("improve", 10),
    "stories": ("story", 5), "poems": ("poem", 5),
}
PEOPLE = 30  # answers of people to a question
DRAWS = 2000
FREE = "choice"  # poems about whatever one likes; the thinker is given themes of our own
THEMES = ("friendship", "winter", "music")


def folder(part: str) -> Path:
    path = cr_data.SRC / "kinds" / part
    path.mkdir(parents=True, exist_ok=True)
    return path


def drawn(part: str) -> list[dict]:
    """Every line with its kind, question, answer and whose it is."""
    rng, out, m = random.Random(f"kinds {part}"), [], memory()
    for kind, (command, many) in ENGINE.items():
        questions = cr_kinds.questions(kind, part == "once")
        by = {q: [x for x in cr_kinds.said(kind, part == "once") if x.question == q] for q in questions}
        for q in questions:
            asked = "anything you like" if kind == "poems" and q == FREE else q
            some = rng.sample(by[q], min(PEOPLE, len(by[q])))
            out += [{"kind": kind, "question": asked, "answer": x.answer, "whose": "people", "mark": x.mark} for x in some]
            if others := [p for p in questions if p != q]:
                out += [{"kind": kind, "question": rng.choice(others), "answer": x.answer, "whose": "moved"} for x in some]
            for cue in THEMES if kind == "poems" and q == FREE else (q,):
                said = imagine(m, command, cue, IDEAL[command], enough=many)
                out += [{"kind": kind, "question": asked, "answer": a.text, "whose": "thinker", "way": a.made.way, "place": n, "sure": round(a.sure, 3)} for n, a in enumerate(said, 1)]
            print(kind, "|", q[:60], "|", len(some), "of people,", sum(x["whose"] == "thinker" and x["question"] == asked and x["kind"] == kind for x in out), "of the thinker", flush=True)
    return out


def save(part: str) -> None:
    lines, to = drawn(part), folder(part)
    (to / "key.json").write_text(json.dumps(lines, ensure_ascii=False, indent=0), encoding="utf-8")
    for name, whose in (("sense", ("people", "moved", "thinker")), ("original", ("people", "thinker"))):
        asked = sorted({(x["kind"], x["question"], x["answer"]) for x in lines if x["whose"] in whose})  # in the order of the alphabet, whoever said it
        (to / f"{name}.json").write_text(json.dumps(asked, ensure_ascii=False), encoding="utf-8")


def marks(path: Path) -> dict[Asked, float]:
    return {tuple(a): x for *a, x in json.loads(path.read_text(encoding="utf-8"))}


def spread(groups: list[list[list[float]]], of: Callable[[list[list[float]]], float]) -> list[float]:
    """The estimate and its interval of 95%, answers drawn again within every question and source. `groups` has for every question the
    values of the sources, `of` makes a number of the means of the sources, each the mean over the questions."""
    rng = random.Random(0)
    whole = lambda pick: of([statistics.fmean(statistics.fmean(pick(g[k])) for g in groups if g[k]) for k in range(len(groups[0]))])
    drawn = sorted(whole(lambda v: rng.choices(v, k=len(v))) for _ in range(DRAWS))
    return [round(x, 3) for x in (whole(lambda v: v), drawn[int(0.025 * DRAWS)], drawn[int(0.975 * DRAWS) - 1])]


def measure(part: str) -> dict:
    to = folder(part)
    lines = json.loads((to / "key.json").read_text(encoding="utf-8"))
    raters = {p.name.removeprefix("sense.").removesuffix(".json"): marks(p) for p in sorted(to.glob("sense.*.json"))}
    judge = marks(to / "original.out.json")
    key: Callable[[dict], Asked] = lambda x: (x["kind"], x["question"], x["answer"])
    out: dict = {}
    minus = lambda means: means[0] - means[1]
    for kind in ENGINE:
        mine = [x for x in lines if x["kind"] == kind]
        if not any(x["whose"] == "thinker" for x in mine):
            continue
        questions = sorted({x["question"] for x in mine if x["whose"] == "people"})
        of = lambda whose, value: [[value(x) for x in mine if x["whose"] == whose and x["question"] == q] for q in questions]
        yes = {name: (lambda x, said=said: float(said[key(x)] > 0)) for name, said in raters.items()}
        apart = {name: spread(list(map(list, zip(of("people", f), of("moved", f)))), minus) for name, f in yes.items()} if any(x["whose"] == "moved" for x in mine) else {}
        count = [name for name in raters if not apart or apart[name][1] > 0]
        works = lambda x: statistics.fmean(yes[name](x) for name in count)
        mean = {q: statistics.fmean(judge[key(x)] for x in mine if x["whose"] == "people" and x["question"] == q) for q in questions}
        new = lambda x: judge[key(x)] - mean[x["question"]]
        good = lambda x: statistics.fmean(yes[name](x) for name in count) * (new(x) > 0)
        pair = lambda value: spread(list(map(list, zip(of("thinker", value), of("people", value)))), minus)
        share = lambda whose, value: round(statistics.fmean(statistics.fmean(v) for v in of(whose, value) if v), 3)
        out[kind] = {
            "questions": len(questions), "answers": {w: sum(x["whose"] == w for x in mine) for w in ("people", "thinker")},
            "raters that count": count, "people's own answers more often than moved ones": apart,
            "sense": {"people": share("people", works), "moved": share("moved", works) if apart else None, "thinker": share("thinker", works), "difference": pair(works)} if count else None,
            "sense by rater, people and thinker": {name: [share("people", f), share("thinker", f)] for name, f in yes.items()},
            "original, 1 to 5": {"people": share("people", lambda x: judge[key(x)]), "thinker": share("thinker", lambda x: judge[key(x)]), "difference": pair(new)},
            "good": {"people": share("people", good), "thinker": share("thinker", good), "difference": pair(good)} if count else None,
            "the judge with people's marks": agree([(judge[key(x)], x["mark"], x["question"]) for x in mine if x["whose"] == "people"]),
            "by question": {q[:80]: {"sense": [round(statistics.fmean(v), 2) if (v := [works(x) for x in mine if x["whose"] == w and x["question"] == q]) and count else None for w in ("people", "thinker")],
                                     "original": [round(statistics.fmean(v), 2) if (v := [judge[key(x)] for x in mine if x["whose"] == w and x["question"] == q]) else None for w in ("people", "thinker")]}
                            for q in questions},
            "frames": dict(sorted(((w, sum(x.get("way") == w for x in mine)) for w in {x["way"] for x in mine if "way" in x}), key=lambda kv: -kv[1])),
        }
    return out


def agree(rows: list[tuple[float, float, str]]) -> float | None:
    """How closely two marks go together within the questions."""
    by: dict[str, list[tuple[float, float]]] = {}
    for a, b, q in rows:
        by.setdefault(q, []).append((a, b))
    x, y = [], []
    for pairs in by.values():
        ma, mb = (statistics.fmean(p[k] for p in pairs) for k in (0, 1))
        x += [a - ma for a, _ in pairs]
        y += [b - mb for _, b in pairs]
    return round(statistics.correlation(x, y), 3) if len(set(x)) > 1 and len(set(y)) > 1 else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("do", choices=("draw", "read"))
    parser.add_argument("part", choices=("built", "once"))
    args = parser.parse_args()
    if args.do == "draw":
        save(args.part)
        return 0
    found = measure(args.part)
    (OUT / f"kinds_{args.part}.json").write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for kind, x in found.items():
        show = lambda name: "{people} {thinker} {difference}".format(**x[name]) if x[name] else "-"
        print(f"{kind:20s} sense {show('sense')}   original {show('original, 1 to 5')}   good {show('good')}   judge r {x["the judge with people's marks"]}   raters {len(x['raters that count'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
