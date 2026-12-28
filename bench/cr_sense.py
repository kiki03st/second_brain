"""Whether an answer makes sense, asked of a small open language model: a rater for the kinds of questions of `cr_kinds`.

    python bench/cr_sense.py MODEL.gguf ANSWERS.json OUT.json      for a list of [kind, question, answer] the log odds of yes

The rater is told the task and the answer and nothing of who gave it. What it says holds for a kind only if it says yes to people's own answers
clearly more often than to the same answers given to another question (`bench/creative_kinds.py`). Needs llama-cpp-python and numpy.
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
from creative_model import YES, Model, odds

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
}
SENSE = ("People take a test of imagination. You see a task and what somebody answered. Say Yes if the answer makes sense as an answer to this task: one can tell what is "
         "meant, and it has to do with what was asked. It may be made up, funny, magical or impossible, and it need not be well written. Say No if one cannot tell what is meant "
         "or if it has nothing to do with the task. Answer with Yes or No only.\n\nTask: {}\nDoes this answer make sense? Answer: {}")
creative_model.ASKED["sense"] = SENSE, YES
LONG = 3000  # letters of an answer that are read
Asked = tuple[str, str, str]  # the kind of question, the question, the answer


def sense(model: Model, asked: list[Asked]) -> dict[Asked, float]:
    """Log odds of yes."""
    pairs = [(TASKS[kind].format(question), " ".join(answer.split())[:LONG]) for kind, question, answer in asked]
    return {a: round(odds(mark), 3) for a, mark in zip(asked, model.marks("sense", pairs))}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("model", "answers", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    asked = sorted({tuple(a) for a in json.loads(args.answers.read_text(encoding="utf-8"))}, key=lambda a: (random.Random(a[0] + a[1]).random(), a))  # question by question, by chance
    said = {tuple(a): x for *a, x in json.loads(args.out.read_text(encoding="utf-8"))} if args.out.exists() else {}
    todo, model, began = [a for a in asked if a not in said], Model(args.model), time.time()
    for n in range(0, len(todo), 480):
        said |= sense(model, todo[n : n + 480])
        held = args.out.with_suffix(".new")
        held.write_text(json.dumps([[*a, x] for a, x in sorted(said.items())], ensure_ascii=False), encoding="utf-8")
        os.replace(held, args.out)
        print(f"{min(n + 480, len(todo))} of {len(todo)}, {(time.time() - began) / min(n + 480, len(todo)):.3f} s each", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
