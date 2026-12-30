"""What brings about what: `brain/data/creative/causes.tsv` from CauseNet.

    python tools/count_causes.py causenet-precision.jsonl.bz2 .cache/creative/memory.sqlite brain/data/creative/causes.tsv

The file is https://zenodo.org/records/3876154: 197,806 pairs of a cause and an effect, each with the sentences of web pages and of
Wikipedia that tell of them. Counted is by how many sentences a thing is said to bring about another. How much an effect belongs to a
cause is the share of all sentences about the causes of it, so that "damage" and "death", which everything brings about, belong to
nothing. After the notice one line per cause: the word, and each effect with a hundred times how much it belongs to it. A cause such as
"lack of sleep" is no cause of its own but tells what follows where there is no sleep; its line begins with "no sleep".
"""

import argparse
import bz2
import json
import math
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from brain.calc.creative import stage
from brain.calc.creative.memory import Memory
from brain.calc.creative.words import GRAMMAR, PEOPLES, PERSONS, UNSAID

NOTICE = """# What a thing brings about: the word, then each effect with a hundred times how much it belongs to it. Made by tools/count_causes.py from CauseNet-Precision
# (Stefan Heindorf, Yan Scholten, Henning Wachsmuth, Axel-Cyrille Ngonga Ngomo, Martin Potthast, 2020, https://doi.org/10.5281/zenodo.3876154),
# licensed under CC BY 4.0, https://creativecommons.org/licenses/by/4.0/. Changed: only the counts are kept, for words the memory knows, and as shares.
"""
SEEN, FULL, DOUBT = 2, 12, 3  # fewer sentences tell nothing, so many are enough, and so many are thought of beside those counted
LEAST = 0.02
LACK = re.compile(r"^(?:(?:complete |total |severe |chronic |extreme |general )?(?:lack|absence|loss|shortage|scarcity|deficiency|want) of(?: \w+ly)?|no|insufficient|inadequate|not enough|too little|missing|poor access to) (?:enough |adequate |sufficient |proper |good |regular |clean |fresh |the |any )*(.+)$")


def word(memory: Memory, concept: str) -> int | None:
    """The word of a concept, more than one of it as one."""
    text = concept.replace("_", " ")
    known = memory.ids.get(text)
    return stage.noun(memory, text) if known is None or text.endswith("s") else known


def counted(memory: Memory, lines: Iterable[str]) -> dict[tuple[str, int], Counter]:
    """How many sentences say that a thing brings about another, or that it comes where there is none of the thing ("no ")."""
    out: dict[tuple[str, int], Counter] = defaultdict(Counter)
    for line in lines:
        row = json.loads(line)
        said, effect = row["causal_relation"]["cause"]["concept"], word(memory, row["causal_relation"]["effect"]["concept"])
        less = LACK.match(said.replace("_", " "))
        cause = word(memory, less[1].replace(" ", "_") if less else said)
        if cause is not None and effect is not None and cause != effect and PEOPLES.isdisjoint((said, memory.texts[cause])):  # no people brings about anything
            out["no " if less else "", cause][effect] += len(row["sources"])
    return out


def shares(memory: Memory, counts: dict[tuple[str, int], Counter]) -> dict[tuple[str, int], list[tuple[float, int]]]:
    """How much each effect belongs to each cause, 0 to 1, the most first. What a lack brings about is counted against other lacks only."""
    all_of: dict[str, Counter] = defaultdict(Counter)
    for (less, _), effects in counts.items():
        all_of[less].update(effects)
    out = {}
    for cause, effects in counts.items():
        told = [(n / (all_of[cause[0]][e] + DOUBT) * min(1.0, math.log1p(n) / math.log(FULL)), e) for e, n in effects.items()
                if n >= SEEN and memory.noun[e] > 0.5 and memory.texts[e] not in UNSAID | GRAMMAR | PERSONS]
        if told := sorted((x for x in told if x[0] >= LEAST), key=lambda x: (-x[0], memory.texts[x[1]])):
            out[cause] = told
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("causenet", type=Path)
    parser.add_argument("memory", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    memory = Memory(args.memory)
    with bz2.open(args.causenet, "rt", encoding="utf-8") as lines:
        told = shares(memory, counted(memory, lines))
    rows = ("\t".join([c[0] + memory.texts[c[1]], *(f"{memory.texts[e]}:{100 * w:.0f}" for w, e in told[c])]) for c in sorted(told, key=lambda c: (c[0], memory.texts[c[1]])))
    args.out.write_text(NOTICE + "".join(f"{row}\n" for row in rows), encoding="utf-8")
    print(len(told), "causes,", sum(map(len, told.values())), "effects,", sum(c[0] != "" for c in told), "of them where there is none of something")


if __name__ == "__main__":
    main()
