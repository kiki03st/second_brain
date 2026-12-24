"""Count in web text what is said to be as something as what, for brain/data/creative/similes.tsv.

    python tools/count_similes.py

Streams C4 (allenai/c4, English, 1,024 files of 319 MB) through `similes.c`, which knows "as slow as a snail", "as slow as
snails" and "slow like a snail". Nothing of the text is stored. What is found in each file stays in
.cache/creative/similes/, so a stopped run goes on where it was. Needs a C compiler, curl, the WordNet of `fetch_creative.py`,
whose adjectives it looks for, and the memory of `build_creative.py`, whose things it looks for.

The table is committed, because it takes 327 GB to stream. After the notice one line per quality: the quality, a tab, and
what is said to have it, each with the number of texts that say so, the most first. What a likeness never names is left out.
"""

import argparse
import collections
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from count_served import NOTICE, count, forms
from emit import CACHE

from brain.calc.creative.liken import nameable
from brain.calc.creative.memory import Memory
from brain.calc.creative.words import GRAMMAR

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "brain/data/creative/similes.tsv"
NO_THINGS = frozenset(("mine", "lot"))  # "as big as mine", "as good as a lot of them"


def qualities(memory: Memory, wordnet: Path) -> dict[str, int]:
    """The adjectives of WordNet that the memory knows."""
    with zipfile.ZipFile(wordnet) as z:
        lines = z.read("wordnet/index.adj").decode().splitlines()
    adjectives = {line.split(" ", 1)[0] for line in lines if not line.startswith(" ")}
    return {a: memory.ids[a] for a in sorted(adjectives - GRAMMAR) if a in memory.ids and a.isascii() and a.isalpha()}


def table(counts: collections.Counter, memory: Memory, least: int) -> str:
    said, rows = {t for t in nameable(memory) if memory.texts[t] not in NO_THINGS}, collections.defaultdict(list)
    for (quality, thing), n in sorted(counts.items(), key=lambda x: (memory.texts[x[0][0]], -x[1], memory.texts[x[0][1]])):
        if n >= least and thing in said and quality != thing:
            rows[memory.texts[quality]].append(f"{memory.texts[thing]} {n}")
    return NOTICE + "".join(f"{quality}\t{', '.join(things)}\n" for quality, things in rows.items())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--files", type=int, default=1024)
    parser.add_argument("--least", type=int, default=2, help="texts that must say it")
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--memory", type=Path, default=CACHE.parent / "creative" / "memory.sqlite")
    parser.add_argument("--wordnet", type=Path, default=CACHE.parent / "creative" / "src" / "wordnet.zip")
    parser.add_argument("--out", type=Path, default=TABLE)
    args = parser.parse_args()
    memory = Memory(args.memory)
    work = CACHE.parent / "creative" / "similes"
    work.mkdir(parents=True, exist_ok=True)
    program, words = work / "similes", work / "words.tsv"
    subprocess.run(["cc", "-O2", "-o", program, ROOT / "tools/similes.c"], check=True)
    known = "".join(f"{kind}\t{i}\t{form}\n" for kind, of in (("T", forms(memory)), ("Q", qualities(memory, args.wordnet))) for form, i in of.items())
    if any(work.glob("*.pairs")) and words.read_text(encoding="utf-8") != known:
        raise SystemExit(f"{work}: made with other words than the memory has now, remove it to count again")
    words.write_text(known, encoding="utf-8")
    counts: collections.Counter = collections.Counter()
    with ThreadPoolExecutor(args.jobs) as pool:
        for n, path in enumerate(pool.map(lambda i: count(i, words, program, work), range(args.files)), 1):
            for line in path.read_text().splitlines():
                quality, thing, texts = map(int, line.split("\t"))
                counts[quality, thing] += texts
            print(f"similes   {n}/{args.files}", flush=True)
    args.out.write_text(found := table(counts, memory, args.least), encoding="utf-8")
    print(f"wrote {args.out}  {len(found) / 1e6:.1f} MB, {found.count(',') + found.count(chr(10)) - 1} pairs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
