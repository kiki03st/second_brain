"""Are the answers of this engine better than those of an earlier one, where both can answer?

`creative_kinds.py` holds the engine against people. Where no unread question with people's answers is left, an earlier state of the engine is the
yardstick: both get the same questions, and raters that know of neither say of every answer whether it makes sense.

    python bench/creative_since.py write MODEL.gguf QUESTIONS.json SEED                 an open language model writes odd things to explain
    python bench/creative_since.py say QUESTIONS.json OUT.json [--root CHECKOUT]       what the engine of a checkout answers, this one if none is named
    python bench/creative_since.py lists NOW.json BEFORE.json FOLDER                   the lists for the raters
    python bench/cr_sense.py MODEL.gguf FOLDER/sense.json FOLDER/sense.MODEL.json       does it make sense, once for each rater
    python bench/cr_ocsai.py BASE.gguf ADD_ON.gguf FOLDER/original.json FOLDER/original.published.json      and how original is it
    python bench/creative_since.py read FOLDER [OUT.json]                              what comes out

QUESTIONS.json holds the questions, in English, by the command that answers them: {"why": ["The stars go out one by one."], "whatif": [...]}.

The lists stand in the order of the alphabet, whoever said it. Among the answers are such as were given to another question of the kind. A rater counts
only if it says yes to answers that were given to their question more often than to these, by an interval above 0 over the questions. One that says yes
to less than 0.15 or more than 0.85 of all lines of a kind is read at its own middle. Who has no answer to a question has none that makes sense.
"""

import argparse
import json
import random
import re
import statistics
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "bench")]
NAMES = {"why": "why", "whatif": "what if", "next": "how it goes on", "ask": "questions"}  # what a rater is told, `cr_sense.TASKS`
MANY = 5  # answers to a question from either engine
FEW = 0.15
DRAWS = 2000
SIDES = "now", "before"
Row = dict[str, object]
ODD = ("Write ten different short statements of something odd that somebody notices, so that one could ask people for all the reasons they can think of. Each is one plain sentence that tells what is odd "
       "and gives no reason. Make them {}. None of them names a real person, a country or a religion, and none is about killing, sex or drugs. Write one on each line, no numbers and nothing else.")
SORTS = ("as different from each other as you can", "about things people do every day", "about people's bodies, feelings and abilities", "about nature, animals and the weather",
         "about work, money and how people live together", "about things people own and use", "about towns, houses and travel", "about food, clothes and games")


def write(model_file: Path, out: Path, seed: int) -> None:
    import numpy as np
    from creative_model import Model
    wrote = Model(model_file).writes([ODD.format(sort) for sort in SORTS], [24] * len(SORTS), np.random.default_rng(seed), 0.8)
    odd = [re.sub(r"^\s*(?:\d+[.)]|[-*•])\s*", "", line).strip().strip('"') for text in wrote for line in text.splitlines()]
    kept = list(dict.fromkeys(line for line in odd if len(line) > 8 and line.endswith(".")))
    out.write_text(json.dumps({"why": kept}, ensure_ascii=False, indent=0), encoding="utf-8")
    print(len(kept), "written")


def say(questions: Path, out: Path, root: Path) -> None:
    sys.path[:0] = [str(root)]
    from brain.calc.creative.kinds import imagine
    from brain.calc.creative.memory import Memory
    from brain.calc.creative.think import IDEAL
    memory = Memory(root / ".cache/creative/memory.sqlite")
    rows = [{"kind": kind, "question": q, "answers": [a.text for a in imagine(memory, kind, q, IDEAL[kind], enough=MANY)]}
            for kind, some in json.loads(questions.read_text(encoding="utf-8")).items() for q in some]
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
    print(len(rows), "questions,", sum(bool(r["answers"]) for r in rows), "answered,", sum(len(r["answers"]) for r in rows), "answers")


def lines(now: Sequence[Row], before: Sequence[Row]) -> list[Row]:
    """Every answer with its question and whose it is, and beside those to a question one of either engine that was given to another."""
    rng, out = random.Random("before"), []
    for whose, rows in zip(SIDES, (now, before)):
        for r in rows:
            mine = {"kind": NAMES[r["kind"]], "question": r["question"]}
            out += [mine | {"answer": a, "whose": whose} for a in r["answers"]]
            others = [a for o in rows if o["kind"] == r["kind"] and o["question"] != r["question"] for a in o["answers"]]
            out += [mine | {"answer": rng.choice(others), "whose": "moved"}] if others else []
    return out


def lists(now: Path, before: Path, folder: Path) -> None:
    read = lambda path: json.loads(path.read_text(encoding="utf-8"))
    folder.mkdir(parents=True, exist_ok=True)
    if [(r["kind"], r["question"]) for r in read(now)] != [(r["kind"], r["question"]) for r in read(before)]:
        raise SystemExit("the two were not asked the same")
    key = lines(read(now), read(before))
    (folder / "key.json").write_text(json.dumps({"asked": [[NAMES[r["kind"]], r["question"]] for r in read(now)], "lines": key}, ensure_ascii=False, indent=0), encoding="utf-8")
    for name, whose in (("sense", (*SIDES, "moved")), ("original", SIDES)):
        asked = sorted({(x["kind"], x["question"], x["answer"]) for x in key if x["whose"] in whose})
        (folder / f"{name}.json").write_text(json.dumps(asked, ensure_ascii=False), encoding="utf-8")
        print(len(asked), "lines for", name)


def spread(rows: Sequence[float]) -> list[float]:
    """The mean over the questions and its interval of 95%, the questions drawn anew."""
    rng = random.Random(0)
    drawn = sorted(statistics.fmean(rng.choices(rows, k=len(rows))) for _ in range(DRAWS))
    return [round(x, 3) for x in (statistics.fmean(rows), drawn[int(0.025 * DRAWS)], drawn[int(0.975 * DRAWS) - 1])]


def compared(questions: Sequence[str], some: Sequence[Row], value: Callable[[Row], float], one: Sequence[str], other: Sequence[str], silent: float | None = None) -> dict | None:
    """What the answers of either have on the mean, and by how much those of the first have more, question by question."""
    def mean(q: str, whose: Sequence[str]) -> float | None:
        got = [value(x) for x in some if x["question"] == q and x["whose"] in whose]
        return statistics.fmean(got) if got else silent

    both = [(a, b) for q in questions if (a := mean(q, one)) is not None and (b := mean(q, other)) is not None]
    if not both:
        return None
    return {one[0]: round(statistics.fmean(a for a, _ in both), 3), other[0]: round(statistics.fmean(b for _, b in both), 3), "difference": spread([a - b for a, b in both]), "questions": len(both)}


def read(folder: Path) -> dict:
    held = json.loads((folder / "key.json").read_text(encoding="utf-8"))
    marks = {what: {p.name.split(".", 1)[1].removesuffix(".json"): {tuple(a): x for *a, x in json.loads(p.read_text(encoding="utf-8"))} for p in sorted(folder.glob(f"{what}.*.json"))}
             for what in ("sense", "original")}
    key, out = lambda x: (x["kind"], x["question"], x["answer"]), {}
    for kind in dict.fromkeys(k for k, _ in held["asked"]):
        questions, some = [q for k, q in held["asked"] if k == kind], [x for x in held["lines"] if x["kind"] == kind]
        yes = {}
        for rater, said in marks["sense"].items():
            all_ = [said[key(x)] for x in some]
            least = 0.0 if FEW <= statistics.fmean(x > 0 for x in all_) <= 1 - FEW else statistics.median(all_)
            yes[rater] = lambda x, said=said, least=least: float(said[key(x)] > least)
        apart = {rater: compared(questions, some, f, SIDES, ("moved",)) for rater, f in yes.items()}
        count = [rater for rater, x in apart.items() if x and x["difference"][1] > 0]
        out[kind] = {
            "questions": len(questions), "answered": {w: len({x["question"] for x in some if x["whose"] == w}) for w in SIDES},
            "raters that count": count, "answers to their own question more often than to another": {rater: x and x["difference"] for rater, x in apart.items()},
            "sense": compared(questions, some, lambda x: statistics.fmean(yes[rater](x) for rater in count), SIDES[:1], SIDES[1:], silent=0.0) if count else None,
            "sense by rater": {rater: compared(questions, some, f, SIDES[:1], SIDES[1:], silent=0.0) for rater, f in yes.items()},
            "original": {judge: compared(questions, some, lambda x, said=said: said[key(x)], SIDES[:1], SIDES[1:]) for judge, said in marks["original"].items()},
        }
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="what", required=True)
    s = sub.add_parser("write"); s.add_argument("model", type=Path); s.add_argument("out", type=Path); s.add_argument("seed", type=int)
    s = sub.add_parser("say"); s.add_argument("questions", type=Path); s.add_argument("out", type=Path); s.add_argument("--root", type=Path, default=ROOT)
    s = sub.add_parser("lists"); s.add_argument("now", type=Path); s.add_argument("before", type=Path); s.add_argument("folder", type=Path)
    s = sub.add_parser("read"); s.add_argument("folder", type=Path); s.add_argument("out", type=Path, nargs="?")
    args = parser.parse_args()
    if args.what == "write":
        write(args.model, args.out, args.seed)
    elif args.what == "say":
        say(args.questions, args.out, args.root.resolve())
    elif args.what == "lists":
        lists(args.now, args.before, args.folder)
    else:
        found = read(args.folder)
        if args.out:
            args.out.write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        for kind, x in found.items():
            print(f"{kind}: {x['questions']} questions, answered {x['answered']}, sense {x['sense']}, by {x['raters that count'] or 'nobody'}; original {x['original']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
