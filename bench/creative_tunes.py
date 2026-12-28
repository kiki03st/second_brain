"""Do the engine's second bars go with the first as often as people's, and are they as little to be expected?

    python bench/creative_tunes.py take SHARD.gz …      keep the tunes of a shard of the Bach Doodle data
    python bench/creative_tunes.py learn SONGS.jsonl    the two judges
    python bench/creative_tunes.py read built|once      what comes out: runs/creative/tunes_*.json

In March 2019 whoever opened a search page could write two bars of a tune, and Google gave the tunes to everybody (The Bach Doodle Dataset, Huang and
others 2019, CC BY 4.0, https://magenta.tensorflow.org/datasets/bach-doodle): 192 shards at
https://storage.googleapis.com/magentadata/datasets/bach-doodle/. Nothing of them is in this repository. Many people began with the same bar and went on in
their own ways: such a bar is the question, and what came after it are people's answers. Two judges say whether a second bar belongs to the first and how
little it was to be expected. One learned from the tunes of other people that opened the page, the other from songs and dances (`cr_songs`). Neither has seen
the engine, and the engine knows neither. A judge is no better than what it tells apart, people's own second bars and those of other tunes. No open data say
how creative people find a tune, and what the makers thought of theirs has nothing to do with how it goes on, so this is a weaker yardstick than
those for words and drawings.
"""

import argparse
import gzip
import json
import random
import re
import sys
import zlib
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]

import cr_data
import cr_songs
from run_creative import OUT, spread

from brain.calc.creative import tune
from brain.calc.creative.think import IDEAL, Mind
from brain.calc.creative.tune import BAR, Tune, cut_at
from tools import build_tunes

FOLDER = cr_data.SRC / "tunes"
TAUGHT = ("00001", "00002", "00003", "00004")  # what the first judge learns from
PARTS = {"built": ("00005", "00006", "00007", "00008"), "once": ("00101", "00102", "00103", "00104")}
JUDGES = ("public", "songs")
WORKED = 9000  # milliseconds; who was faster was hardly writing a tune
KEYS = 4  # different notes in two bars, for the same reason
ASKED = 40  # first bars asked about
MANY = 20  # people that went on from a first bar
OWN = 20  # answers of the thinker, and the most of people
MARGIN = 0.10  # as often as people is less often by no more than this
SIZE = 1 << 18


def told(lines: Iterable[str]) -> Iterator[tuple[str, Tune]]:
    """Whose it was and the tune, from the lines of a shard: in C, one note after the other, two bars full, a pause counting to the note before it."""
    end = 2 * BAR
    for line in lines:
        d = json.loads(line)
        each = lambda name, k: ((d.get(name) or [])[k : k + 1] or [""])[0]
        for k, tried in enumerate(d["input_sequence"]):
            notes = sorted((int(n.get("quantizedStartStep", 0)), int(n["quantizedEndStep"]), n["pitch"]) for n in tried.get("notes", []))
            if each("key_sig", k) not in ("", "0") or not notes or notes[0][0] != 0 or notes[-1][1] < end - 4 or any(b[0] < a[1] for a, b in zip(notes, notes[1:])):
                continue
            if (each("composition_time", k) or 0) >= WORKED and len({p for *_, p in notes}) >= KEYS:
                yield d["session_id"], tuple((p - 60, after - start) for (start, _, p), after in zip(notes, [n[0] for n in notes[1:]] + [end]))


def take(source: Path) -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    out = FOLDER / f"{re.search(r"\d{5}", source.name)[0]}.jsonl"
    with gzip.open(source, "rt", encoding="utf-8") as lines, out.open("w", encoding="utf-8") as kept:
        kept.writelines(json.dumps(found) + "\n" for found in told(lines))
    print(f"wrote {out}")


def tunes(shards: Iterable[str]) -> Iterator[tuple[str, Tune]]:
    for shard in shards:
        for line in (FOLDER / f"{shard}.jsonl").open(encoding="utf-8"):
            who, notes = json.loads(line)
            yield who, tuple(map(tuple, notes))


def last(found: Iterable[tuple[str, Tune]]) -> list[Tune]:
    """The last tune of everybody, each tune once."""
    return sorted(set(dict(found).values()))


# the judges ----------------------------------------------------------------------------------------------------------------------------------------


def signs(a: Tune, b: Tune) -> list[int]:
    """What a judge sees of a second bar after a first: steps by one, two and three, the rhythm, and what sounds in the same place."""
    pa, pb = [p for p, _ in a], [p for p, _ in b]
    ta, tb = [tune.at(a, k) for k in range(BAR)], [tune.at(b, k) for k in range(BAR)]
    la, lb = tuple(n for _, n in a), tuple(n for _, n in b)
    oa, ob = set(tune.onsets(a)), set(tune.onsets(b))
    before = [pa[-1], *pb]
    steps, first = [y - x for x, y in zip(before, pb)], [y - x for x, y in zip(pa, pa[1:])]
    apart = [y - x for x, y in zip(ta, tb)]
    wide, wider = max(pa) - min(pa), max(pb) - min(pb)
    out: list[tuple] = [("one", s) for s in steps] + [("two", *s) for s in zip(steps, steps[1:])] + [("three", *s) for s in zip(steps, steps[1:], steps[2:])]
    out += [("note", p % 12, s) for p, s in zip(before, steps)] + [("shape", *s) for s in zip(first[:7], steps[1:8])]
    out += [("rhythms", la, lb), ("rhythm", lb), ("end", pb[-1] % 12, min(lb[-1], 8)), ("many", len(b)), ("as many", len(a), len(b))]
    out += [("place", k, k in oa, k in ob) for k in range(BAR)] + [("apart", k, tune.leap(ta[k], tb[k])) for k in range(0, BAR, 2)]
    out += [("same", sum(d == 0 for d in apart)), ("higher", len(set(apart))), ("along", sum(x == y for x, y in zip(apart, apart[1:])))]
    out += [("wide", wider), ("as wide", wide, wider), ("height", round(sum(apart) / BAR))]
    out += [("black", sum(p % 12 not in tune.MAJOR for p in pb), any(p % 12 not in tune.MAJOR for p in pa))]
    return [zlib.crc32(repr(sign).encode()) % SIZE for sign in out]


def table(pairs: Sequence[tuple[Tune, Tune]]) -> np.ndarray:
    rows = [signs(a, b) for a, b in pairs]
    out = np.full((len(rows), max(map(len, rows))), SIZE)
    for row, found in zip(out, rows):
        row[: len(found)] = found
    return out


def spoilt(b: Tune, others: Sequence[Tune], rng: random.Random) -> Tune:
    """The second bar of somebody else, or the same notes in another order, or notes by chance."""
    way = rng.choice(("moved", "moved", "shuffled", "by chance"))
    if way == "moved":
        return cut_at(rng.choice(others), BAR)[1]
    pitches, lengths = [p for p, _ in b], [n for _, n in b]
    return tuple(zip(rng.sample(pitches, len(pitches)) if way == "shuffled" else [rng.choice(tune.SCALE) for _ in pitches], lengths))


def fitted(good: np.ndarray, bad: np.ndarray, rounds: int = 6, step: float = 0.3, small: float = 1e-6) -> np.ndarray:
    """The weight of every sign, by going down the slope (Adagrad)."""
    wide = max(good.shape[1], bad.shape[1])
    x = np.vstack([np.pad(part, ((0, 0), (0, wide - part.shape[1])), constant_values=SIZE) for part in (good, bad)])
    y = np.r_[np.ones(len(good)), np.zeros(len(bad))]
    weights, went, rng = np.zeros(SIZE + 1), np.full(SIZE + 1, 1e-8), np.random.default_rng(0)
    for _ in range(rounds):
        order = rng.permutation(len(y))
        for some in np.array_split(order, max(1, len(order) // 512)):
            seen = x[some]
            off = (1 / (1 + np.exp(-weights[seen].sum(1))) - y[some]) / len(some)
            slope = np.bincount(seen.ravel(), np.repeat(off, wide), SIZE + 1) + small * weights
            slope[SIZE] = 0.0  # what fills up a row says nothing
            went += slope * slope
            weights -= step * slope / np.sqrt(went)
    return weights


def learn(name: str, every: list[Tune]) -> None:
    rng = random.Random(0)
    pairs = [cut_at(t, BAR) for t in every]
    weights = fitted(table(pairs), table([(a, spoilt(b, every, rng)) for a, b in pairs]))
    np.savez_compressed(FOLDER / f"{name}.npz", weights=weights)
    (FOLDER / f"{name}.json").write_text(json.dumps([[*piece, n] for piece, n in sorted(build_tunes.counts(every).items())]), encoding="utf-8")
    print(f"the judge {name} learned from {len(every)} tunes")


class Judge:
    def __init__(self, name: str) -> None:
        self.weights = np.load(FOLDER / f"{name}.npz")["weights"]
        self.knows = tune.Tunes({(kind, given, what): n for kind, given, what, n in json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8"))}, {})

    def belongs(self, a: Tune, some: Sequence[Tune]) -> list[float]:
        """How much each second bar belongs to the first, above 0 where it says yes."""
        return self.weights[table([(a, b) for b in some])].sum(1).tolist() if some else []

    def bits(self, a: Tune, b: Tune) -> float:
        """How little it is what would come there, in bits a note."""
        bits = self.knows.bits(a, b)
        return sum(bits) / len(bits)


# the reading ---------------------------------------------------------------------------------------------------------------------------------------


def questions(part: str) -> dict[Tune, list[Tune]]:
    """First bars from which many went on, none in the same way more often than half of them, and how a number of them did."""
    after: dict[Tune, dict[str, Tune]] = defaultdict(dict)
    for who, t in tunes(PARTS[part]):
        a, b = cut_at(t, BAR)
        if b != a:
            after[a][who] = b
    rng, out = random.Random(part), {}
    for a, answers in sorted(after.items(), key=lambda x: (-len(x[1]), x[0])):
        said = sorted(answers.values())
        if len(said) >= MANY and len({p for p, _ in a}) >= 3 and Counter(said).most_common(1)[0][1] <= len(said) / 2 and len(out) < ASKED:
            out[a] = rng.sample(said, min(len(said), 2 * OWN))
    return out


def shares(found: list[dict], a: str, b: str, what: str) -> dict:
    """How often in each list, by question, and by how much more often in the first. Who has no answer to a question has no good one."""
    mean = lambda some, name: sum(sum(said) / len(said) if (said := x[what][name]) else 0.0 for x in some) / len(some)
    apart = lambda some: mean(some, a) - mean(some, b)
    return {a: round(mean(found, a), 3), b: round(mean(found, b), 3), "difference": [round(apart(found), 3), *spread(found, apart)]}


def criteria(got: dict[str, dict]) -> dict[str, bool]:
    """What the sixteenth round of docs/bench/creativity_criteria.md asks of tunes; both judges have to say so."""
    both = lambda what, least: all(got[name][what]["difference"][1] > least for name in JUDGES)
    return {
        "goes with the first bar as often as people's": both("belongs", -MARGIN),
        "goes with it and is less expected than people's mean, as often as people's": both("good", -MARGIN),
        "more often than what comes to mind first": both("good, beside the first to mind", 0.0),
    }


def answers(part: str, mind: Mind) -> list[dict]:
    """For every first bar the second bars of people, of the thinker, of the thinker without judge and value, and of people after other bars."""
    knows, asked, rng = tune.folk(), questions(part), random.Random(part)
    out = []
    for a, people in asked.items():
        said = tune.imagine(knows, a, mind, enough=OWN)
        out.append({"first bar": a, "ways": [g.way for g in said], "lists": {
            "people": people, "thinker": [g.second for g in said],
            "first": [g.second for g in tune.imagine(knows, a, mind, enough=OWN, cut=("judge", "value"))],
            "moved": rng.sample([b for other, some in asked.items() if other != a for b in some], OWN),
        }})
    return out


def judged(judge: Judge, some: list[dict]) -> dict:
    """What one judge says of them."""
    found = []
    for x in some:
        bits = {name: [judge.bits(x["first bar"], b) for b in bars] for name, bars in x["lists"].items()}
        usual = sum(bits["people"]) / len(bits["people"])
        belongs = {name: [y > 0 for y in judge.belongs(x["first bar"], bars)] for name, bars in x["lists"].items()}
        found.append({"belongs": belongs, "bits": bits, "good": {name: [yes and b > usual for yes, b in zip(belongs[name], bits[name])] for name in belongs}})
    return {
        "belongs": shares(found, "thinker", "people", "belongs"),
        "good": shares(found, "thinker", "people", "good"),
        "good, beside the first to mind": shares(found, "thinker", "first", "good"),
        "people's own beside moved ones": shares(found, "people", "moved", "belongs"),
        "bits a note": {name: averaged([sum(bits) / len(bits) for x in found if (bits := x["bits"][name])], 2) for name in ("people", "thinker", "first", "moved")},
        "by way": by_way(some, found),
    }


def by_way(some: list[dict], found: list[dict]) -> dict[str, list[float]]:
    """How many answers were found each way, and the share that belongs."""
    each: dict[str, list[bool]] = defaultdict(list)
    for x, y in zip(some, found):
        for way, yes in zip(x["ways"], y["belongs"]["thinker"]):
            each[way].append(yes)
    return {way: [len(yes), round(sum(yes) / len(yes), 2)] for way, yes in sorted(each.items(), key=lambda w: -len(w[1]))}


def read(part: str, mind: Mind = IDEAL["tune"]) -> dict:
    some = answers(part, mind)
    got = {name: judged(Judge(name), some) for name in JUDGES}
    return {
        "first bars": len(some), "people's answers": sum(len(x["lists"]["people"]) for x in some), "answers": round(sum(len(x["lists"]["thinker"]) for x in some) / len(some), 1),
        "two answers alike": {name: averaged([like(x["lists"][name]) for x in some if len(x["lists"][name]) > 1], 3) for name in ("people", "thinker", "first")},
        **got, "criteria": criteria(got),
    }


def like(some: Sequence[Tune]) -> float:
    pairs = [tune.alike(a, b) for k, a in enumerate(some) for b in some[:k]]
    return sum(pairs) / len(pairs)


def averaged(some: Sequence[float], places: int) -> float | None:
    return round(sum(some) / len(some), places) if some else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("take", "learn", "read"))
    parser.add_argument("of", nargs="+", help="shards for take, the file of songs for learn, built or once for read")
    args = parser.parse_args()
    if args.what == "take":
        for source in args.of:
            take(Path(source))
    elif args.what == "learn":
        learn("public", last(tunes(TAUGHT)))
        learn("songs", cr_songs.read(Path(args.of[0])))
    else:
        if args.of not in (["built"], ["once"]):
            parser.error("read takes built or once")
        got = read(args.of[0])
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"tunes_{args.of[0]}.json").write_text(json.dumps(got, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(got, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
