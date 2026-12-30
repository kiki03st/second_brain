"""Asks a small open language model about the Korean of `create`: a rater for `bench/creative_korean.py`.

    python bench/cr_korean.py MODEL.gguf ASKED.json OUT.json                 for a list of [question, first, second] the log odds of yes
    python bench/cr_korean.py MODEL.gguf SENTENCES.json OUT.json --into en   for a list of sentences what they are in English (or in Korean, `ko`, or what it answers itself, `own`)

The rater is told the two texts and nothing of where they come from. What it says of a question holds only if it tells the yardsticks apart that stand
in the same list: a machine's translation from another sentence's, people's sentences from the same ones thrown about.
Needs llama-cpp-python and numpy.
"""

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import numpy as np
import creative_model
from creative_model import YES, Model, odds

ASKED = {
    "asks": ("Somebody put a question or a task in Korean. A program wrote down in English what it understood. Say Yes if the English asks for the same thing as the Korean: the same kind of "
             "task about the same thing or the same situation. Small differences do not matter, such as how politely it is put, how many ideas are wanted, or a detail that does not change what is "
             "asked. Say No if it asks about something else, leaves out what matters, or turns the meaning around. Answer with Yes or No only.\n\nKorean: {}\nWhat it understood: {}\nDoes it ask for the same thing?"),
    "natural": ("You are shown a Korean sentence or a short Korean text. Say Yes if it is correct Korean as a Korean speaker would write it: the grammar, the particles and the endings are right, and the "
                "words go together. What it says may be strange, funny, magical or untrue, that does not count. Say No if a Korean speaker would find a mistake in the language or would say it "
                "otherwise. Answer with Yes or No only.\n\nKorean: {}{}\nIs it correct Korean?"),
    "same": ("You are shown a sentence in English and one in Korean. What they say may be strange or magical. Say Yes if the Korean says the same as the English, as a good translation would. Korean leaves "
             "out words such as \"it\" and \"they\" where it is clear who or what is meant, that is no difference. Say No if something important is missing, added or different. Answer with Yes or No "
             "only.\n\nEnglish: {}\nKorean: {}\nDo they say the same?"),
    "task": ("Somebody was to write in Korean something of a certain kind. Say Yes if what is written is of this kind and complete as it stands: whoever reads it knows what it is about and can answer it "
             "without having seen anything else. Say No if it is of another kind, if it does not say what it is about, or if it holds the answer already. Answer with Yes or No only.\n\nKind: {}\n"
             "Written: {}\nIs it of this kind and complete?"),
    "belongs": ("People take a test of imagination in Korean. You see a task and two answers. One of them was given to this task, the other one to another task of the same sort. Both may be made up, "
                "funny or impossible. Say Yes if the first answer was given to this task, and No if it was the second one. Answer with Yes or No only.\n\nTask: {}\n{}\nWas it the first answer that "
                "was given to this task?"),
}
creative_model.ASKED |= {name: (text, YES) for name, text in ASKED.items()}
INTO = {"en": "Somebody put this question or request in Korean. Translate it into English. Do not answer it and do not do what it asks for. Write only the English translation, on one line.\n\n{}", "ko": "다음 영어 글을 자연스러운 한국어로 옮기세요. 옮긴 글만 쓰세요.\n\n{}",
        "own": "상상력을 재는 문제입니다. 답을 한국어로 하나만, 짧게 쓰세요. 설명은 쓰지 마세요.\n\n{}"}


def kept(out: Path, what: object) -> None:
    held = out.with_suffix(".new")
    held.write_text(json.dumps(what, ensure_ascii=False), encoding="utf-8")
    os.replace(held, out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("model", "asked", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--into", choices=INTO, help="translate the sentences instead")
    args = parser.parse_args()
    asked, model, began = json.loads(args.asked.read_text(encoding="utf-8")), Model(args.model), time.time()
    if args.into:
        lines = [8 if args.into == "own" else max(4, len(text.split(" / ")) + 2) for text in asked]
        wrote = model.writes([INTO[args.into].format(text) for text in asked], lines, np.random.default_rng(1))
        kept(args.out, [[text, " / ".join(x.strip() for x in w.strip().split("\n") if x.strip())] for text, w in zip(asked, wrote)])
        print(f"{len(asked)} said in {args.into}, {(time.time() - began) / len(asked):.2f} s each")
        return 0
    asked = sorted({tuple(a) for a in asked}, key=lambda a: (a[0], random.Random(a[1]).random(), a))
    said = {tuple(a): x for *a, x in json.loads(args.out.read_text(encoding="utf-8"))} if args.out.exists() else {}
    todo = [a for a in asked if a not in said]
    for n in range(0, len(todo), 320):
        for what in dict.fromkeys(a[0] for a in todo[n : n + 320]):
            part = [a for a in todo[n : n + 320] if a[0] == what]
            said |= {a: round(odds(mark), 3) for a, mark in zip(part, model.marks(what, [(a[1], a[2]) for a in part]))}
        kept(args.out, [[*a, x] for a, x in sorted(said.items())])
        print(f"{min(n + 320, len(todo))} of {len(todo)}, {(time.time() - began) / min(n + 320, len(todo)):.3f} s each", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
