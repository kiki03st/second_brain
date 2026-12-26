"""Count in web text what served as what, for brain/data/creative/served.tsv.

    python tools/count_served.py

Streams C4 (allenai/c4, English, 1,024 files of 319 MB) through `served.c`, which knows seven ways to say it ("use an old
tire as a planter"). Nothing of the text is stored. The pairs found in each file stay in .cache/creative/served/, so a
stopped run goes on where it was. Needs a C compiler, curl and the memory of `build_creative.py`, whose things it looks
for, and whose other names of objects one can ask about.

The table is committed, because it takes 327 GB to stream. After the comment one line per thing: the thing, a tab, and what
it served as, each with the number of texts that say so, the most first.

Two more ways were in earlier tables. "X turned Y": blind raters found that only a fifth of what it alone gave would work,
against two thirds and more for the others. "X makes a great Y": every fourth of these said "gift", whatever X was, so that
simulated people named a gift twenty times as often as people do.
"""

import argparse
import collections
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from build_creative import nameable
from emit import CACHE

from brain.calc.creative.memory import MADE, Memory
from brain.calc.creative.words import GRAMMAR
from brain.create import subject

ROOT = Path(__file__).resolve().parents[1]
TEXT = "https://huggingface.co/datasets/allenai/c4/resolve/main/en/c4-train.{:05}-of-01024.json.gz"
NOTICE = "# Contains information from C4 (https://huggingface.co/datasets/allenai/c4) which is made available under the ODC Attribution License.\n"
JOINS = GRAMMAR | frozenset(  # words that are no half of a name
    "about after against all also although any around because before between both down during each even every get got instead into just many more "
    "most much no off one only onto other out over own rather same since some still such though three through too two under unless until up very "
    "whether while within without".split()
)


def plurals(word: str) -> list[str]:
    """By the simplest rules. Wrong ones ("clifves") are harmless, nobody writes them."""
    if word.endswith("y") and word[-2] not in "aeiou":
        return [word[:-1] + "ies"]
    if word.endswith("fe"):
        return [word[:-2] + "ves"]
    if word.endswith("f"):
        return [word + "s", word[:-1] + "ves"]
    return [word + ("es" if word.endswith(("s", "x", "z", "ch", "sh")) else "s")]


def others(memory: Memory) -> list[int]:
    """What one can ask about besides the things and has a name of two words or was made by people: a "bubble wrap" and a
    "rubber band" are no things only because nobody told what part of speech or how concrete they are."""
    known = subject(memory, "uses")
    return [i for i in memory.texts if (" " in memory.texts[i] or memory.cat[i] == MADE) and known(i) is not None]


def halves(memory: Memory, known: dict[str, int]) -> dict[str, int]:
    """The names of one word that people write as two, too: "flower pot" for "flowerpot"."""
    out: dict[str, int] = {}
    for name, thing in ((memory.texts[t], t) for t in dict.fromkeys(known.values())):
        for k in range(3, len(name) - 2) if " " not in name else ():
            first, last = name[:k], name[k:]
            if {first, last} <= memory.ids.keys() and not {first, last} & JOINS:
                for form in (f"{first} {x}" for x in (last, *plurals(last))):
                    if form not in known:
                        out.setdefault(form, thing)
    return out


def forms(memory: Memory) -> dict[str, int]:
    """How everything looks in text that is counted. A form that two share belongs to a thing before any other name, and to
    the one whose plain name it is."""
    out: dict[str, int] = {}
    for some in (nameable(memory.db), others(memory)):
        names = {memory.texts[t]: t for t in some if "-" not in memory.texts[t]}
        names |= {p: t for w, t in reversed(names.items()) for p in plurals(w) if p not in names}
        out = names | halves(memory, names) | out
    return out


def count(number: int, things: Path, program: Path, out: Path) -> Path:
    """The pairs of one file. Streamed: the file itself is never stored."""
    path = out / f"{number:05}.pairs"
    part = path.with_suffix(".part")
    command = f"set -o pipefail; curl -sSfL --retry 5 '{TEXT.format(number)}' | zcat | '{program}' '{things}' > '{part}'"
    waits = iter((10, 60, 300))  # seconds, after a transfer that broke
    while not path.exists():
        if subprocess.run(["bash", "-c", command]).returncode == 0:
            part.rename(path)
        elif wait := next(waits, 0):
            time.sleep(wait)
        else:
            raise OSError(f"file {number} of the text could not be read")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--files", type=int, default=1024)
    parser.add_argument("--least", type=int, default=1, help="texts that must say it")
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--memory", type=Path, default=CACHE.parent / "creative" / "memory.sqlite")
    parser.add_argument("--out", type=Path, default=ROOT / "brain/data/creative/served.tsv")
    args = parser.parse_args()
    memory = Memory(args.memory)
    work = CACHE.parent / "creative" / "served"
    work.mkdir(parents=True, exist_ok=True)
    program, things = work / "served", work / "things.tsv"
    subprocess.run(["cc", "-O2", "-o", program, ROOT / "tools/served.c"], check=True)
    names = "".join(f"{t}\t{form}\n" for form, t in forms(memory).items())
    if any(work.glob("*.pairs")) and things.read_text(encoding="utf-8") != names:
        raise SystemExit(f"{work}: made with other things than the memory has now, remove it to count again")
    things.write_text(names, encoding="utf-8")
    counts: collections.Counter = collections.Counter()
    with ThreadPoolExecutor(args.jobs) as pool:
        for n, path in enumerate(pool.map(lambda i: count(i, things, program, work), range(args.files)), 1):
            for line in path.read_text().splitlines():
                _, served, use = map(int, line.split("\t"))
                counts[memory.texts[served], memory.texts[use]] += 1
            print(f"served    {n}/{args.files}", flush=True)
    rows: dict[str, list[str]] = collections.defaultdict(list)
    for (served, use), n in sorted(counts.items(), key=lambda x: (x[0][0], -x[1], x[0][1])):
        if n >= args.least:
            rows[served].append(f"{use} {n}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(NOTICE + "".join(f"{served}\t{', '.join(uses)}\n" for served, uses in rows.items()), encoding="utf-8")
    print(f"wrote {args.out}  {args.out.stat().st_size / 1e6:.1f} MB, {sum(map(len, rows.values()))} pairs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
