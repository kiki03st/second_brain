"""Read what people would turn things into, for brain/data/creative/turned.tsv.

    python tools/count_turned.py          needs pyarrow and the memory of `build_creative.py`

ATOMIC 2020 holds what people said when they were asked what one could use a thing for, usual or not: "wear on head", "turn
into a flower pot". Kept is what says that the thing becomes another one or stands in for it. ATOMIC took some of its uses
from ConceptNet, which has another licence, so what ConceptNet says word for word is left out. So is what is never said
(brain/data/creative/unsaid.txt and peoples.txt).

Only the part its authors made for training is read. The things of the two others are kept to check the engine on.

The table is committed, so that the memory can be built without pyarrow. After the notice one line per object, a thing or
another name one can ask about: the object, a tab, and what people would turn it into, each with the number of different
phrases that say so, the most first.
"""

import argparse
import collections
import hashlib
import io
import re
import sys
import urllib.request
from collections.abc import Collection, Iterable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from count_served import others
from creative_answers import head, singular
from emit import CACHE

from brain.calc.creative.memory import Memory
from brain.calc.creative.words import UNSAID

TABLE = Path(__file__).resolve().parents[1] / "brain/data/creative/turned.tsv"
ATOMIC = "https://huggingface.co/datasets/Estwld/atomic2020-origin/resolve/82293ed322e798dbe2d1509775bce2a2c40c360b/data/"
PARTS = {  # part: file, sha256
    "train": ("train-00000-of-00001-1ca58cdaff3335a9.parquet", "46252a8337d111031195c219076d7fdbed17f19b38d2ce74f5c92df7a376bf10"),
    "validation": ("validation-00000-of-00001-fa2458a983399ec7.parquet", "4b4ca494d7477b85b853dca8f11f07115e9b0195900ea110376eee61d1b0e190"),
    "test": ("test-00000-of-00001-851283525dbe7d00.parquet", "98039c39bc8595025202fc47d1b52a8388f2133a6c95eb72a99245615cd45bdb"),
}
NOTICE = "# Derived from ATOMIC 2020 (https://github.com/allenai/comet-atomic-2020, Hwang et al. 2021), which is licensed under CC-BY: what its phrases turn things into, counted.\n"
KIND = r"(?:(?:a|an|some|their|his|her|my|your|the|another|one|(?:kind|type|sort) of|makeshift|homemade|fake|pretend|temporary|improvised|impromptu|mini|miniature|giant|small|large|big|cute|cool|emergency|unique) )*"
CHANGE = "make made turn cut fold sew roll rip shape fashion rig repurpose crumple build carve craft transform convert recycle upcycle knit weave mold melt tie braid construct form"
SAID = (  # ways to say what a thing becomes or stands in for
    re.compile(rf"\b(?:as|like) {KIND}(.+)"),
    re.compile(rf"\b(?:{CHANGE.replace(' ', '|')})(?:s|ed|n|ing)?\b.{{0,40}}? into {KIND}(.+)"),
    re.compile(rf"\b(?:make|making|create|creating|build|building|craft|crafting|fashion|construct) (?:a|an) {KIND}(.+)"),
)


def plain(phrase: str) -> str:
    return " ".join(re.sub(r"[^a-z' ]", " ", phrase.lower()).split())


def becomes(phrase: str, ids: Collection[str]) -> str | None:
    """The thing the phrase turns something into."""
    said = next((m for way in SAID if (m := way.search(plain(phrase)))), None)
    return head(said[1], ids) if said else None


def asked(name: str, things: Collection[str], others: Collection[str] = ()) -> str | None:
    """What was asked about, or what its name ends with: a tire for "old tires". A thing goes before another name for it."""
    words = plain(name).split()
    for k in range(len(words)) if len(words) <= 4 else ():
        rest = words[k:]
        forms = " ".join(rest), " ".join([*rest[:-1], singular(rest[-1])]), "".join(rest)
        if found := next((text for known in (things, others) for text in forms if text in known), None):
            return found
    return None


def rows(part: str) -> list[dict]:
    """A part of ATOMIC: what is spoken of, what is said of it and in what respect. Its file is fetched once and kept."""
    import pyarrow.parquet

    name, want = PARTS[part]
    kept = CACHE.parent / "creative" / "src" / "atomic" / name.rpartition("/")[2]
    if kept.exists():
        data = kept.read_bytes()
    else:
        with urllib.request.urlopen(urllib.request.Request(ATOMIC + name, headers={"User-Agent": "python"}), timeout=300) as r:
            data = r.read()
    if (got := hashlib.sha256(data).hexdigest()) != want:
        raise SystemExit(f"{name}: expected {want}, got {got}")
    if not kept.exists():
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_bytes(data)
    return pyarrow.parquet.read_table(io.BytesIO(data), columns=["event", "relation", "tail"]).to_pylist()


def uses(part: str) -> list[tuple[str, list[str]]]:
    """The things of a part of ATOMIC with the phrases of people."""
    return [(r["event"], r["tail"]) for r in rows(part) if r["relation"] == "ObjectUse"]


def count(rows: Iterable[tuple[str, list[str]]], memory: Memory) -> dict[str, collections.Counter]:
    """How many different phrases turn each object into a thing."""
    things = {memory.texts[i] for i in memory.things} - UNSAID
    names = {memory.texts[i] for i in others(memory)} - UNSAID
    told: dict[str, set[tuple[str, str]]] = collections.defaultdict(set)
    for name, phrases in rows:
        if thing := asked(name, things, names):
            theirs = set(memory.uses(memory.ids[thing]))
            for phrase in {plain(p) for p in phrases} - theirs:
                if (use := becomes(phrase, memory.ids)) in things and use != thing:
                    told[thing].add((use, phrase))
    return {thing: collections.Counter(use for use, _ in pairs) for thing, pairs in told.items()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--memory", type=Path, default=CACHE.parent / "creative" / "memory.sqlite")
    parser.add_argument("--out", type=Path, default=TABLE)
    args = parser.parse_args()
    told = count(uses("train"), Memory(args.memory))
    lines = (f"{thing}\t{', '.join(f'{use} {n}' for use, n in sorted(uses.items(), key=lambda x: (-x[1], x[0])))}\n" for thing, uses in sorted(told.items()))
    args.out.write_text(NOTICE + "".join(lines), encoding="utf-8")
    print(f"wrote {args.out}  {len(told)} objects, {sum(map(len, told.values()))} pairs, {sum(map(collections.Counter.total, told.values()))} phrases")
    return 0


if __name__ == "__main__":
    sys.exit(main())
