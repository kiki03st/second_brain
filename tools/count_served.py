"""Count in web text what served as what, for brain/data/creative/served.tsv.

    python tools/count_served.py

Streams C4 (allenai/c4, English, 1,024 files of 319 MB) through `served.c`, which knows seven ways to say it ("use an old
tire as a planter"). Nothing of the text is stored. The pairs found in each file stay in .cache/creative/served/, so a
stopped run goes on where it was. Needs a C compiler, curl and the memory of `build_creative.py`, whose things it looks
for.

The table is committed, because it takes 327 GB to stream. After the comment one line per thing: the thing, a tab, and what
it served as, each with the number of texts that say so, the most first.

The committed table was made when `served.c` knew an eighth way, "X turned Y". Blind raters found that only a fifth of
what it alone gave would work, against two thirds and more for the others, so its pairs were dropped afterwards.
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

from brain.calc.creative.memory import Memory

ROOT = Path(__file__).resolve().parents[1]
TEXT = "https://huggingface.co/datasets/allenai/c4/resolve/main/en/c4-train.{:05}-of-01024.json.gz"
NOTICE = "# Contains information from C4 (https://huggingface.co/datasets/allenai/c4) which is made available under the ODC Attribution License.\n"
TURNED = "8"  # the way that is no longer used


def plurals(word: str) -> list[str]:
    """By the simplest rules. Wrong ones ("clifves") are harmless, nobody writes them."""
    if word.endswith("y") and word[-2] not in "aeiou":
        return [word[:-1] + "ies"]
    if word.endswith("fe"):
        return [word[:-2] + "ves"]
    if word.endswith("f"):
        return [word + "s", word[:-1] + "ves"]
    return [word + ("es" if word.endswith(("s", "x", "z", "ch", "sh")) else "s")]


def forms(memory: Memory) -> dict[str, int]:
    """How each thing looks in text. A form that two things share belongs to the one whose plain name it is."""
    names = {memory.texts[t]: t for t in nameable(memory.db) if "-" not in memory.texts[t]}
    return names | {p: t for w, t in reversed(names.items()) for p in plurals(w) if p not in names}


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
                way, served, use = line.split("\t")
                if way != TURNED:
                    counts[memory.texts[int(served)], memory.texts[int(use)]] += 1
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
