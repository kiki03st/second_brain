"""Whether an answer makes sense, or how original it is, asked of a small open language model: a rater for the kinds of questions of `cr_kinds`.

    python bench/cr_sense.py MODEL.gguf ANSWERS.json OUT.json               for a list of [kind, question, answer] the log odds of yes
    python bench/cr_sense.py MODEL.gguf ANSWERS.json OUT.json --original    how original each is, 1 to 5

The rater is told the task and the answer and nothing of who gave it. What it says holds for a kind only if it says yes to people's own answers
clearly more often than to the same answers given to another question, and what it finds original only if its marks go with people's
(`bench/creative_kinds.py`). Needs llama-cpp-python and numpy.
"""

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import creative_model
from creative_model import FIVE, YES, Model, expected, odds

TASKS = {  # the task in plain words, without asking for anything new: how new an answer is, is another question
    "things that are so": "Name something that is {}.",
    "how it goes on": "Finish this sentence: \"{}\"",
    "what if": "{} Name something that would happen.",
    "questions": "Ask a question about this thing: {}",
    "why": "{} Say what the reason may be.",
    "designs": "{} Give an idea.",
    "things made better": "Say how this thing could be changed so that it becomes better or more fun: {}",
    "poems": "Write a short poem about this: {}",
    "stories": "Write a very short story that contains these three words: {}",
    "what to do": "{} What could be done?",
    "two things for a goal": "Name two things that could be put or used together to do this: {}",
    "titles of a plot": "Give this story a title: {}",
    "what to find out": "{} Name a question about it that one could look into.",
    "how to test it": "{} Say how one could find out whether that is so.",
    "another view": "{} Say what may be good about it.",
    "words for a feeling": "Make up a word out of two that says what this feeling is like: {}",
    "trials": "Name three feelings that go with this: {}",
    "feelings": "{} Say in one sentence how that feels.",
    "moving people": "You make a television show. Say what you would show so that this is what people feel: {}",
    "nicknames": "Give this thing a nickname: {}",
}
SENSE = ("People take a test of imagination. You see a task and what somebody answered. Say Yes if the answer makes sense as an answer to this task: one can tell what is "
         "meant, and it has to do with what was asked. It may be made up, funny, magical or impossible, and it need not be well written. Say No if one cannot tell what is meant "
         "or if it has nothing to do with the task. Answer with Yes or No only.\n\nTask: {}\nDoes this answer make sense? Answer: {}")
ORIGINAL = ("Many people take a test of imagination, and all of them get the same task. You see the task and what one of them answered. Say how original the answer is: 1 = very common, "
            "many people answer this, 2 = common, 3 = somewhat unusual, 4 = original, 5 = highly original, hardly anybody else would think of it. Whether it is well written or "
            "true does not count. Answer with the number only.\n\nTask: {}\nAnswer: {}\nHow original, 1 to 5?")
creative_model.ASKED |= {"sense": (SENSE, YES), "original": (ORIGINAL, FIVE)}
LONG = 3000  # letters of an answer that are read
Asked = tuple[str, str, str]  # the kind of question, the question, the answer


def sense(model: Model, asked: list[Asked], original: bool = False) -> dict[Asked, float]:
    """Log odds of yes, or the mark for originality it gives on the mean."""
    pairs = [(TASKS[kind].format(question), " ".join(answer.split())[:LONG]) for kind, question, answer in asked]
    what, value = ("original", expected) if original else ("sense", odds)
    return {a: round(value(mark), 3) for a, mark in zip(asked, model.marks(what, pairs))}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("model", "answers", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--original", action="store_true", help="ask how original the answers are")
    args = parser.parse_args()
    asked = sorted({tuple(a) for a in json.loads(args.answers.read_text(encoding="utf-8"))}, key=lambda a: (random.Random(a[0] + a[1]).random(), a))  # question by question, by chance
    said = {tuple(a): x for *a, x in json.loads(args.out.read_text(encoding="utf-8"))} if args.out.exists() else {}
    todo, model, began = [a for a in asked if a not in said], Model(args.model), time.time()
    for n in range(0, len(todo), 480):
        said |= sense(model, todo[n : n + 480], args.original)
        held = args.out.with_suffix(".new")
        held.write_text(json.dumps([[*a, x] for a, x in sorted(said.items())], ensure_ascii=False), encoding="utf-8")
        os.replace(held, args.out)
        print(f"{min(n + 480, len(todo))} of {len(todo)}, {(time.time() - began) / min(n + 480, len(todo)):.3f} s each", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
