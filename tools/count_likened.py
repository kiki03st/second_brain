"""Count in web text what is likened to what, for brain/data/creative/likened.tsv.

    python tools/count_likened.py

Streams C4 (allenai/c4, English, 1,024 files of 319 MB) through `likened.c`, which knows "the moon looked like a coin" and "a
coin-like moon". Nothing of the text is stored. What is found in each file stays in .cache/creative/likened/, so a stopped
run goes on where it was. Needs a C compiler, curl, the WordNet of `fetch_creative.py`, whose verbs it looks for, and the
memory of `build_creative.py`, whose nouns it looks for.

The table is committed, because it takes 327 GB to stream. After the notice one line per noun: the noun, a tab, and what it
is likened to, each with the number of texts that do so, the most first. What a likeness never names is left out, and so is
what only one or two texts say.
"""

import argparse
import collections
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from count_served import count, forms, plurals
from count_similes import table
from emit import CACHE

from brain.calc.creative.memory import Memory
from brain.calc.creative.words import GRAMMAR

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "brain/data/creative/likened.tsv"


def nouns(memory: Memory, wordnet: Path) -> str:
    """The nouns the memory knows, as lines for `likened.c`: their plurals, too, and which of these a verb shares ("drives")."""
    with zipfile.ZipFile(wordnet) as z:
        verbs = {line.split(" ", 1)[0] for line in z.read("wordnet/index.verb").decode().splitlines()}
    one = {w: i for w, i in memory.ids.items() if len(w) > 1 and w.isascii() and w.isalpha() and memory.noun[i] >= 0.3 and w not in GRAMMAR}
    many = [(p, w, i) for w, i in one.items() for p in plurals(w) if p not in one]
    lines = [("N", i, w) for w, i in one.items()] + [("M", i, p) for p, _, i in many] + [("V", i, p) for p, w, i in many if w in verbs]
    return "".join(f"{kind}\t{i}\t{form}\n" for kind, i, form in lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--files", type=int, default=1024)
    parser.add_argument("--least", type=int, default=3, help="texts that must say it")
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--memory", type=Path, default=CACHE.parent / "creative" / "memory.sqlite")
    parser.add_argument("--wordnet", type=Path, default=CACHE.parent / "creative" / "src" / "wordnet.zip")
    parser.add_argument("--out", type=Path, default=TABLE)
    args = parser.parse_args()
    memory = Memory(args.memory)
    work = CACHE.parent / "creative" / "likened"
    work.mkdir(parents=True, exist_ok=True)
    program, words = work / "likened", work / "words.tsv"
    subprocess.run(["cc", "-O2", "-o", program, ROOT / "tools/likened.c"], check=True)
    known = "".join(f"T\t{i}\t{form}\n" for form, i in forms(memory).items()) + nouns(memory, args.wordnet)
    if any(work.glob("*.pairs")) and words.read_text(encoding="utf-8") != known:
        raise SystemExit(f"{work}: made with other words than the memory has now, remove it to count again")
    words.write_text(known, encoding="utf-8")
    counts: collections.Counter = collections.Counter()
    with ThreadPoolExecutor(args.jobs) as pool:
        for n, path in enumerate(pool.map(lambda i: count(i, words, program, work), range(args.files)), 1):
            for line in path.read_text().splitlines():
                _, noun, thing, texts = map(int, line.split("\t"))
                counts[noun, thing] += texts
            print(f"likened   {n}/{args.files}", flush=True)
    args.out.write_text(found := table(counts, memory, args.least), encoding="utf-8")
    print(f"wrote {args.out}  {len(found) / 1e6:.1f} MB, {found.count(',') + found.count(chr(10)) - 1} pairs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
