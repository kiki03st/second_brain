"""Count what people liken anything to, for brain/data/creative/popular.tsv.

    python tools/count_popular.py          needs the memory of `build_creative.py`

SCOPE holds 87,843 sentences with "like a" that people wrote on Reddit, in two forums, one for stories and one for fun. Counted
is the thing that the last "like a" of a sentence names, whatever is likened to it: a dog 731 times, a bookend never. A sack of
flour is no sack, so what is followed by "of" does not count. What a likeness never names is left out. The other half of
SCOPE, what the likenesses would mean, comes from a machine and is not read.

The table is committed, so that the memory can be built without the download. After the notice one line per thing: the thing,
a tab, and the number of sentences, the most first.
"""

import argparse
import collections
import hashlib
import re
import sys
import urllib.request
from collections.abc import Collection, Iterable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from count_similes import NO_THINGS
from count_turned import plain
from creative_answers import STOP, head
from emit import CACHE

from brain.calc.creative.liken import nameable
from brain.calc.creative.memory import Memory

TABLE = Path(__file__).resolve().parents[1] / "brain/data/creative/popular.tsv"
SCOPE = "https://huggingface.co/datasets/CreativeLang/scope_simile_generation/resolve/c1908138ec05246a55dd97340ee3b8ed05ecca32/"
PARTS = {  # file: sha256
    "train.tsv": "7b231bd609132463c65d75630baaf78009762881059b5cd58c43f171dfaef6dd",
    "val.tsv": "49aafafeea41a28d78f5deae868ae0d1fda0cefd42eda45d401b4b9f36f92dcf",
}
NOTICE = "# Derived from SCOPE (https://huggingface.co/datasets/CreativeLang/scope_simile_generation, Chakrabarty, Muresan and Peng 2020), which is licensed under CC BY 2.0: what its sentences liken something to, counted.\n"
LIKE = re.compile(r".*\blike an? (.+)")


def sentences() -> list[str]:
    """What people wrote."""
    out = []
    for name, want in PARTS.items():
        with urllib.request.urlopen(urllib.request.Request(SCOPE + name, headers={"User-Agent": "python"}), timeout=300) as r:
            data = r.read()
        if (got := hashlib.sha256(data).hexdigest()) != want:
            raise SystemExit(f"{name}: expected {want}, got {got}")
        out += [line.partition("\t")[2] for line in data.decode("utf-8", "replace").split("\n")[1:]]
    return out


def vehicle(sentence: str, ids: Collection[str]) -> str | None:
    """The thing something is likened to."""
    said = LIKE.search(plain(sentence))
    if not said or next((w for w in said[1].split() if w in STOP), "") == "of":
        return None
    return head(said[1], ids)


def count(sentences: Iterable[str], memory: Memory) -> collections.Counter:
    can = {memory.texts[t] for t in nameable(memory)} - NO_THINGS
    return collections.Counter(thing for s in sentences if (thing := vehicle(s, memory.ids)) in can)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--memory", type=Path, default=CACHE.parent / "creative" / "memory.sqlite")
    parser.add_argument("--out", type=Path, default=TABLE)
    args = parser.parse_args()
    found = count(sentences(), Memory(args.memory))
    args.out.write_text(NOTICE + "".join(f"{thing}\t{n}\n" for thing, n in sorted(found.items(), key=lambda x: (-x[1], x[0]))), encoding="utf-8")
    print(f"wrote {args.out}  {len(found)} things, {found.total()} sentences")
    return 0


if __name__ == "__main__":
    sys.exit(main())
