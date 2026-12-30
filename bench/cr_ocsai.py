"""A published judge of originality that learned from people's marks, Ocsai 2 (Qwen 3.5 9B), on a computer without a graphics card.

    python bench/cr_ocsai.py BASE.gguf ADD_ON.gguf ANSWERS.json OUT.json      marks a list of [kind, question, answer]; a kind is one of bench/cr_kinds.py

It reads a kind of question, the question and an answer, and says a number from 1.0 to 5.0. The mark is the mean of the five
likeliest of these numbers, weighted by how likely they are, as its authors take it. Weights: massivetexts/ocsai2-qwen-9B-paper-lora
on Qwen/Qwen3.5-9B, both Apache-2.0; the base is read in a form of four bits, which its authors did not measure. So whoever uses it
checks first that its marks go with people's (bench/creative_kinds.py). Needs llama-cpp-python and numpy, and is never needed by the
engine.
"""

import argparse
import json
import os
import sys
import time
from collections.abc import Sequence
from itertools import accumulate, groupby
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent)]

from creative_model import Model, shared

SYSTEM = "You are a creativity judge, scoring tests of originality."
KINDS = {  # what the judge is told of the kinds of questions of cr_kinds; it was trained on five kinds, for the others it gets the whole question
    "uses": "TASK: uses\nPROMPT: {}",
    "things that are so": "TASK: instances\nPROMPT: {}",
    "how it goes on": "TASK: completion\nPROMPT: {}",
    "what if": "TASK: consequences\nPROMPT: {}",
    "first thoughts": "TASK: associations\nPROMPT: {}\nTASK QUESTION: What is a creative word association for the word {}?",
    "questions": "TASK: questions\nPROMPT: {}\nTASK QUESTION: What is a creative question to ask about a {}?",
    "designs": "TASK: design solutions\nTASK QUESTION: {}",
    "things made better": "TASK: design solutions\nTASK QUESTION: {}",  # none of people's answers it learned from are to this question
    "why": "TASK: hypotheses\nTASK QUESTION: {}",
    "what to find out": "TASK: research questions\nTASK QUESTION: {}",
    "how to test it": "TASK: experiments\nTASK QUESTION: {}",
    "what to do": "TASK: problem solving\nTASK QUESTION: {}",
    "stories": "TASK: stories\nPROMPT: {}\nTASK QUESTION: Write a creative story of about five sentences with these three words: {}",
    "poems": "TASK: poems\nPROMPT: {}\nTASK QUESTION: Write a creative poem about {}",
    "two things for a goal": "TASK: combining objects\nPROMPT: {}\nTASK QUESTION: Which two objects can be combined for this purpose: {}?\nLANGUAGE: ger",
    "nicknames": "TASK: nicknames\nPROMPT: {}\nTASK QUESTION: What is a creative nickname for this object: {}?\nLANGUAGE: ger",
    "titles of a plot": "TASK: titles\nPROMPT: {}\nTASK QUESTION: What is a creative title for this plot: {}?\nLANGUAGE: ger",
    "other titles": "TASK: titles\nPROMPT: {}\nTASK QUESTION: What is a creative alternative title for {}?\nLANGUAGE: ita",
    "words for a feeling": "TASK: composites\nPROMPT: {}\nTASK QUESTION: What is a creative compound word with {}?\nLANGUAGE: ger",
    "another view": "TASK: situation redescription\nPROMPT: {}\nTASK QUESTION: What is a creative way to see this in a positive light: {}\nLANGUAGE: ger",
    "feelings": "TASK: emotions in everyday situations\nPROMPT: {}\nTASK QUESTION: What is a creative sentence about the emotions this brings: {}\nLANGUAGE: ger",
    "moving people": "TASK: evoking emotional responses\nPROMPT: {}\nTASK QUESTION: What could a television show do to bring people to this: {}\nLANGUAGE: ger",
    "trials": "TASK: emotional trials\nPROMPT: {}\nTASK QUESTION: Which three feelings go with this in a creative way: {}\nLANGUAGE: ger",
}
ROOM = 1000  # tokens it reads at a time
Asked = tuple[str, str, str]  # the kind of question, the question, the answer


class Judge(Model):
    """The base model with the add-on. Its memory cannot go back a step, so what differs is read anew."""

    def __init__(self, path: Path, add_on: Path, width: int = 12) -> None:
        super().__init__(path, 2 * width)
        self.many = width
        self.add_on = self.c.llama_adapter_lora_init(self.whole._model.model, str(add_on).encode())
        scale = (self.c.c_float if hasattr(self.c, "c_float") else __import__("ctypes").c_float)(1.0)
        ctypes = __import__("ctypes")
        if self.c.llama_set_adapters_lora(self.context, (self.c.llama_adapter_lora_p_ctypes * 1)(self.add_on), 1, ctypes.byref(scale)):
            raise RuntimeError("the add-on does not fit the model")
        self.digits = [self.whole.tokenize(str(d).encode(), add_bos=False)[0] for d in range(10)]
        self.dot = self.whole.tokenize(b".", add_bos=False)[0]

    def begin(self, start: Sequence[int]) -> None:
        if self.held != list(start):
            self.c.llama_memory_seq_rm(self.memory, 0, -1, -1)
            self.read([(t, n, 0, False) for n, t in enumerate(start)])
            self.held = list(start)

    def text(self, asked: Asked) -> list[int]:
        kind, question, answer = asked
        said = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": f"{KINDS[kind].replace("{}", question)}\nRESPONSE: `{answer}`"}]
        return self.whole.tokenize(self.form(messages=said, enable_thinking=False).prompt.encode(), add_bos=False, special=True)

    def chance(self, item: int) -> np.ndarray:
        z = self.after(item)
        p = np.exp(z - z.max())
        return p[self.digits] / p.sum()

    def originality(self, asked: Sequence[Asked]) -> dict[Asked, float]:
        out: dict[Asked, float] = {}
        for _, group in groupby(sorted(set(asked)), key=lambda a: a[:2]):
            texts = sorted(((self.text(a), a) for a in group), key=lambda x: len(x[0]))
            start = shared([t for t, _ in texts])
            while texts:
                self.begin(texts[0][0][:start])
                many = max(1, sum(so_far <= ROOM for so_far in accumulate(len(t) - start for t, _ in texts[: self.many])))
                part, texts, items, last = texts[:many], texts[many:], [], []
                for whose, (tokens, _) in enumerate(part, 1):
                    self.c.llama_memory_seq_cp(self.memory, 0, whose, -1, -1)
                    items += [(t, place, whose, place == len(tokens) - 1) for place, t in enumerate(tokens[start:], start)]
                    last.append(len(items) - 1)
                self.read(items)
                first = [self.chance(i) for i in last]
                items, wanted = [], []
                for whose, ((tokens, _), p) in enumerate(zip(part, first), 1):
                    two = sorted(range(1, 6), key=lambda d: -p[d])[:2]
                    self.c.llama_memory_seq_cp(self.memory, whose, whose + self.many, -1, -1)
                    for d, seq in zip(two, (whose, whose + self.many)):
                        items += [(self.digits[d], len(tokens), seq, False), (self.dot, len(tokens) + 1, seq, True)]
                        wanted.append((whose - 1, d, len(items) - 1))
                self.read(items)
                chances: list[dict[float, float]] = [{} for _ in part]
                for i, d, item in wanted:
                    for e, q in enumerate(self.chance(item)):
                        if d < 5 or e == 0:
                            chances[i][d + e / 10] = float(first[i][d] * q)
                for whose, ((_, a), c) in enumerate(zip(part, chances), 1):
                    best = sorted(c, key=c.get)[-5:]
                    out[a] = round(sum(b * c[b] for b in best) / sum(c[b] for b in best), 3)
                    self.forget(whose)
                    self.forget(whose + self.many)
        return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("base", "add_on", "answers", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    asked = [tuple(a) for a in json.loads(args.answers.read_text(encoding="utf-8"))]
    said = {tuple(a): x for *a, x in json.loads(args.out.read_text(encoding="utf-8"))} if args.out.exists() else {}
    todo, judge, began, done = sorted(set(asked) - set(said)), Judge(args.base, args.add_on), time.time(), 0
    for n in range(0, len(todo), 240):
        said |= judge.originality(todo[n : n + 240])
        done += len(todo[n : n + 240])
        held = args.out.with_suffix(".new")
        held.write_text(json.dumps([[*a, x] for a, x in sorted(said.items())], ensure_ascii=False), encoding="utf-8")
        os.replace(held, args.out)
        print(f"{done} of {len(todo)}, {(time.time() - began) / done:.2f} s each", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
