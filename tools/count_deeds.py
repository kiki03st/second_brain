"""Count in web text who does what to what, for brain/data/creative/deeds.tsv.

    python tools/count_deeds.py          needs numpy, a C compiler, curl, the memory and the sources of `build_creative.py`

Streams `FILES` of the 1,024 files of C4 (allenai/c4, English) through `events.c`, which knows sentences such as "the dog chewed up
my shoe". Nothing of the text is stored. Out of the counts come eleven lists:

    done     what is done with a thing             does     what somebody or something does      in      what is in or on a thing
    taker    what a deed is done to                doer     who does a deed                      for     what a thing is for
    deed     what one of the living does to what   with     what is told of with one of them     served  what is used for a deed
    on       of what is in or on a thing, what is oftener on it
    how      who or what does a deed, and to what, both in one sentence: bees collect pollen

and two more: `job`, what persons one works as, and `several`, how often a thing is told of in the plural. How telling a pair is comes
from how much oftener it was seen than its two halves would meet by chance, in natural logarithm, less where it was seen seldom.

The table is committed, because it takes 108 GB to stream. It was counted when a few forms were still spelled wrong ("occured"), so that
these verbs were seen less often than they are written. After the notice one line per word: the list, the word, and what belongs to
it, each with ten times how telling it is, the most telling first.
"""

import argparse
import collections
import math
import re
import subprocess
import sys
import zipfile
from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from count_served import NOTICE, TEXT
from emit import CACHE

from brain.calc.creative import forms, stage
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID

ROOT = Path(__file__).resolve().parents[1]
FILES, WORKERS = 340, 3
SMALL = ("to up down out off into on in at from over under through around with for away of onto across behind like against back along by past about after without between inside above "
         "below near beneath beside as upon toward").split()  # as in events.c
FOR = 63  # the small word for what a thing is for
KEPT = "up on off down out under behind with over through from into in onto across around at away inside upon against along to".split()  # small words that belong to a deed
BARE = "be have do can will may must shall might let".split()  # verbs that are none here
SAME = "read put set cut hit let shut hurt cost burst split spread".split()  # did is as do
GENERAL = """have get take make use find need want go come keep give put set work help start try let mean become turn end provide include offer allow add consider appear expect be do say see
    look know like love show happen seem""".split()  # what one does with anything
N, V = 1 << 16, 1 << 14


def senses(z: zipfile.ZipFile) -> dict[str, collections.Counter]:
    """How often a word was meant as a noun (1), a verb (2) or something else in the texts of WordNet."""
    out: dict[str, collections.Counter] = {}
    for line in z.read("wordnet/index.sense").decode().splitlines():
        key, _, _, n = line.split(" ")
        word, rest = key.split("%")
        out.setdefault(word, collections.Counter())[rest[0]] += int(n) + 0.01
    return out


def vocabulary(memory: Memory, z: zipfile.ZipFile) -> tuple[list[str], list[str], str]:
    """The nouns, the verbs, and the file of all their forms for `events.c`. Both are numbered from 1."""
    meant = senses(z)
    noun = lambda i: i in memory.things or memory.noun[i] >= 0.35 and memory.cat[i]
    nouns = [t for t, i in memory.ids.items() if re.fullmatch("[a-z]{3,}", t) and memory.noun[i] is not None and t not in GRAMMAR and noun(i) and (memory.freq[i] or 0) > 0.6]
    index = [line.split(" ", 1)[0] for line in z.read("wordnet/index.verb").decode().splitlines() if not line.startswith(" ")]
    verb = lambda v: v in memory.ids and memory.freq[memory.ids[v]] > 0.8 and (meant.get(v, {}).get("2", 0) >= 1 or (memory.noun[memory.ids[v]] or 0) < 0.3)
    verbs = [v for v in index if re.fullmatch("[a-z]{2,}", v) and verb(v) and v not in BARE]
    odd: dict[str, list[str]] = {}
    for line in z.read("wordnet/verb.exc").decode().splitlines():
        form, base = line.split()[:2]
        odd.setdefault(base, []).append(form)
    rows = []
    for k, w in enumerate(nouns, 1):
        rows += [("N", k, w)] + [("P", k, p) for p in [forms.many(w)] if p != w]
    for k, v in enumerate(verbs, 1):
        doing = {forms.doing(v), *(f for f in odd.get(v, ()) if f.endswith("ing"))}
        did = {forms.did(v), *(f for f in odd.get(v, ()) if not f.endswith("ing")), *([v] if v in SAME else [])}
        rows += [("B", k, v), ("S", k, forms.does(v)), *(("I", k, f) for f in sorted(doing)), *(("D", k, f) for f in sorted(did))]
    return nouns, verbs, "".join(f"{kind}\t{k}\t{form}\n" for kind, k, form in rows)


def stream(k: int, files: int, work: Path) -> Path:
    """Every `WORKERS`-th file, one after the other, through one program that counts."""
    out = work / f"out.{k}.bin"
    if not out.exists():
        urls = " ".join(f"'{TEXT.format(i)}'" for i in range(k, files, WORKERS))
        command = f"set -o pipefail; for u in {urls}; do curl -sSfL --retry 8 --retry-all-errors \"$u\" | zcat; done | '{work}/events' '{work}/words.tsv' '{out}.part'"
        subprocess.run(["bash", "-c", command], check=True)
        out.with_suffix(".bin.part").rename(out)
    return out


class Events:
    """All that was counted, by who, deed, small word and whom."""

    def __init__(self, paths: Iterable[Path], least: int = 3):
        rows = np.concatenate([np.fromfile(p, np.uint64).reshape(-1, 2) for p in paths])
        key, n = added(rows[:, 0], rows[:, 1].astype(np.int64))
        key, n = key[n >= least], n[n >= least]
        whom, who = part(key, 0, 16), part(key, 36, 16)
        many, several = part(key, 52, 1) == 1, part(key, 53, 1) == 1
        told = np.bincount(whom, n, N) + np.bincount(who, n, N)
        self.several = (np.bincount(whom[many], n[many], N) + np.bincount(who[several], n[several], N)) / np.maximum(told, 1)
        key, self.n = added(key & np.uint64((1 << 52) - 1), n)
        self.whom, self.small, self.verb, self.who = part(key, 0, 16), part(key, 16, 6), part(key, 22, 14), part(key, 36, 16)
        self.all = float(self.n.sum())

    def total(self, of: str) -> np.ndarray:
        return np.bincount(getattr(self, of), self.n, N)

    def together(self, parts: tuple[str, ...], where: np.ndarray, least: int) -> list[np.ndarray]:
        """How often the parts were seen together, whatever the others were: the parts and the count."""
        key = np.zeros(int(where.sum()), np.uint64)
        for p in parts:
            key = key << np.uint64(16) | getattr(self, p)[where].astype(np.uint64)
        key, n = added(key, self.n[where])
        key, n = key[n >= least], n[n >= least]
        return [part(key, 16 * k, 16) for k in reversed(range(len(parts)))] + [n]


def part(key: np.ndarray, at: int, bits: int) -> np.ndarray:
    return (key >> np.uint64(at) & np.uint64((1 << bits) - 1)).astype(np.int64)


def added(key: np.ndarray, n: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The keys once each, with the sum of what was counted for them."""
    if not len(key):
        return key, n
    order = np.argsort(key, kind="stable")
    key, n = key[order], n[order]
    first = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    return key[first], np.add.reduceat(n, first)


def summed(key: np.ndarray, n: np.ndarray) -> np.ndarray:
    """For every one how often its key was seen in all."""
    _, of = np.unique(key, return_inverse=True)
    return np.bincount(of, n)[of]


def groups(key: np.ndarray) -> Iterator[tuple[int, np.ndarray]]:
    order = np.argsort(key, kind="stable")
    key = key[order]
    first = np.flatnonzero(np.r_[True, key[1:] != key[:-1]][: len(key)])
    for a, b in zip(first, np.r_[first[1:], len(key)]):
        yield int(key[a]), order[a:b]


def deeds(memory: Memory, nouns: list[str], verbs: list[str], e: Events, meant: dict[str, collections.Counter]) -> dict[tuple[str, str], list[str]]:
    out: dict[tuple[str, str], list[str]] = {}

    def put(kind: str, key: str, items: Iterable[tuple[float, str]], most: int, least: int = 8) -> None:
        found = sorted(((round(10 * x), t) for x, t in items if 10 * x >= least), key=lambda r: (-r[0], r[1]))[:most]
        if found:
            out[kind, key] = [f"{t}:{x}" for x, t in found]

    def flags(some: Iterable[int], size: int = N) -> np.ndarray:
        is_ = np.zeros(size, bool)
        is_[list(some)] = True
        return is_

    def share(v: str) -> float:  # of its uses in the texts of WordNet as a verb, nothing for what is more often no noun and no verb
        n = meant.get(v, collections.Counter())
        return n["2"] / n.total() if n and (n["3"] + n["4"] + n["5"]) / n.total() < 0.45 else 0.0

    noun, verb = dict(enumerate(nouns, 1)), dict(enumerate(verbs, 1))
    number, deed = {w: i for i, w in noun.items()}, {v: i for i, v in verb.items()}
    small = {0: ""} | dict(enumerate(SMALL, 1))
    place = {w: i for i, w in small.items()}
    ids = memory.ids
    said = {i for i, w in noun.items() if (memory.noun[ids[w]] or 0) >= 0.2 and (memory.freq[ids[w]] or 0) >= 0.7 and w not in UNSAID and w not in GRAMMAR}
    solid = {i for i in said if (memory.conc[ids[noun[i]]] or 0) >= 3.4}
    beings = set(stage.named("beings"))
    live = {i for i in said if memory.cat[ids[noun[i]]] in (stage.ANIMAL, PERSON) and (memory.conc[ids[noun[i]]] or 0) > 3.6 and (memory.noun[ids[noun[i]]] or 0) > 0.5 or noun[i] in beings}
    is_noun, is_solid, is_live = flags(said), flags(solid), flags(live)
    any_verb = flags((i for i, v in verb.items() if share(v) >= 0.06 or v in ("google", "text")), V)
    is_verb = any_verb & ~flags((deed[v] for v in GENERAL if v in deed), V)
    kept = flags([0, *(place[w] for w in KEPT)], 64)
    phrase = lambda v, s: f"{verb[v]} {small[s]}".strip()
    by_who, by_verb, by_whom = e.total("who"), e.total("verb"), e.total("whom")
    telling = lambda n, a, b: np.log(n * e.all / (a * b)) * np.minimum(1.0, np.log1p(n) / 4)
    for whose, of, theirs, least, few in (("done", "whom", "taker", 8, 60), ("does", "who", "doer", 6, 40)):
        a, v, s, n = e.together((of, "verb", "small"), is_noun[getattr(e, of)] & is_verb[e.verb] & kept[e.small], least)
        strong = telling(n, (by_whom if of == "whom" else by_who)[a], by_verb[v])
        for k, i in groups(a):
            put(whose, noun[k], ((strong[j], phrase(v[j], s[j])) for j in i), 30)
        for k, i in groups(v * 64 + s):
            if n[i].sum() >= few:
                put(theirs, phrase(k // 64, k % 64), ((strong[j], noun[a[j]]) for j in i if a[j] in solid), 60)
    lies = is_solid[e.whom] & is_solid[e.who] & (e.verb == 0) & (e.whom != e.who)
    a, b, n = e.together(("whom", "who"), lies & flags((place[w] for w in ("in", "inside", "on")), 64)[e.small], 6)
    on = {(k, j): m for k, j, m in zip(*(x.tolist() for x in e.together(("whom", "who"), lies & (e.small == place["on"]), 4)))}
    strong = telling(n, by_whom[a], by_who[b])
    for k, i in groups(a):
        put("in", noun[k], ((strong[j], noun[b[j]]) for j in i), 50)
        put("on", noun[k], ((strong[j], noun[b[j]]) for j in i if 2 * on.get((k, int(b[j])), 0) > n[j]), 50)
    a, v, n = e.together(("who", "verb"), is_noun[e.who] & any_verb[e.verb] & (e.small == FOR), 5)
    strong = telling(n, by_who[a], by_verb[v])
    for k, i in groups(a):
        put("for", noun[k], ((strong[j], verb[v[j]]) for j in i), 8)
    for k, i in groups(v):
        put("served", verb[k], ((strong[j], noun[a[j]]) for j in i if a[j] in solid), 40)
    where = is_live[e.who] & is_noun[e.whom] & is_verb[e.verb] & kept[e.small]
    a, v, s, b, n = (*e.together(("who", "verb", "small", "whom"), where, 4),)
    strong = np.log(n * e.all / (by_who[a] * by_verb[v])) * np.log1p(n) / 4
    for k, i in groups(a):
        put("deed", noun[k], ((strong[j], f"{phrase(v[j], s[j])} {noun[b[j]]}") for j in i), 40)
    pictured = flags(i for i in said if (memory.conc[ids[noun[i]]] or 0) >= 4 and (memory.noun[ids[noun[i]]] or 0) >= 0.5 and noun[i] not in PERSONS)
    telling_verb = ~flags((0, *(deed[v] for v in GENERAL if v in deed)), V)  # "clean" too, which is more often no verb
    a, v, s, b, n = e.together(("who", "verb", "small", "whom"), pictured[e.who] & is_noun[e.whom] & telling_verb[e.verb] & kept[e.small] & (e.who != e.whom), 8)
    act, told = v * 64 + s, float(n.sum())
    all_, own, usual = np.bincount(act, n), summed(a * (V * 64) + act, n), summed(act * N + b, n)
    typical = np.minimum(np.log(own * told / (np.bincount(a, n, N)[a] * all_[act])), np.log(n * all_[act] / (own * usual)))  # of who does it, and to what
    strong = np.where(typical > 1, np.minimum(typical, 3) * np.log1p(n) / 4, 0)
    for k, i in groups(act):
        name, first = phrase(k // 64, k % 64), {}
        for j in sorted(i, key=lambda j: (-strong[j], b[j])):  # what each of them does it to first of all; a popsicle stick is no popsicle that sticks
            if ids.get(name) not in memory.out("comp", ids[noun[a[j]]]):
                first.setdefault(int(a[j]), j)
        put("how", name, ((strong[j], f"{noun[a[j]]} {noun[b[j]]}") for j in first.values()), 14, 6)
    a, b, n = e.together(("who", "whom"), is_live[e.who] & is_solid[e.whom] & (e.verb > 0), 5)
    strong = telling(n, by_who[a], by_whom[b])
    for k, i in groups(a):
        put("with", noun[k], ((strong[j], noun[b[j]]) for j in i), 80, 5)
    as_ = e.small == place["as"]
    work = as_ & np.isin(e.who, [number[w] for w in ("job", "career", "position", "living", "work") if w in number]) | (e.verb == deed["work"]) & as_
    jobs = np.bincount(e.whom[work], e.n[work], N)
    put("job", "", ((math.log(jobs[i] * 1000 / max(1, by_whom[i])), noun[i]) for i in said if jobs[i] >= 12 and memory.cat[ids[noun[i]]] == PERSON), 700, 7)
    put("several", "", ((e.several[i], noun[i]) for i in said), 20000, 1)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--files", type=int, default=FILES)
    parser.add_argument("--memory", type=Path, default=CACHE.parent / "creative" / "memory.sqlite")
    parser.add_argument("--wordnet", type=Path, default=CACHE.parent / "creative" / "src" / "wordnet.zip")
    parser.add_argument("--work", type=Path, default=CACHE.parent / "creative" / "events")
    parser.add_argument("--out", type=Path, default=ROOT / "brain/data/creative/deeds.tsv")
    args = parser.parse_args()
    memory, z, work = Memory(args.memory), zipfile.ZipFile(args.wordnet), args.work
    nouns, verbs, words = vocabulary(memory, z)
    work.mkdir(parents=True, exist_ok=True)
    if any(work.glob("out.*.bin")) and (work / "words.tsv").read_text(encoding="utf-8") != words:
        raise SystemExit(f"{work}: made with other words than the memory has now, remove it to count again")
    (work / "words.tsv").write_text(words, encoding="utf-8")
    subprocess.run(["cc", "-O2", "-o", work / "events", ROOT / "tools/events.c"], check=True)
    with ThreadPoolExecutor(WORKERS) as pool:
        paths = list(pool.map(lambda k: stream(k, args.files, work), range(WORKERS)))
    out = deeds(memory, nouns, verbs, Events(paths), senses(z))
    args.out.write_text(NOTICE + "".join("\t".join((kind, key, *items)) + "\n" for (kind, key), items in out.items()), encoding="utf-8")
    print(f"wrote {args.out}  {args.out.stat().st_size / 1e6:.1f} MB, {dict(collections.Counter(kind for kind, _ in out))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
