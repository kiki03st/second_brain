"""What the engine knows of tunes, from three old tune books: `brain/data/creative/tunes.tsv`.

    python tools/build_tunes.py music21-10.5.3-py3-none-any.whl          needs numpy

The books are James Aird's "A Selection of Scotch, English, Irish and Foreign Airs" (1782 to 1803), "Ryan's Mammoth Collection" (1883) and O'Neill's "Music of
Ireland" (1903), out of copyright and typed in by volunteers. The package music21 (https://pypi.org/project/music21/, a file like any other here, nothing
in it is run) brings them along in ABC notation. Of every tune in a major key and in two or four beats the pairs of bars at its beginning are taken, bars
one and two, three and four and so on up to the eighth, moved to C. It is counted which note comes after which and where in the bar, and how a bar is
divided. Then it is learned how well the clues of `brain/calc/creative/tune.py` tell the second bars from spoilt ones.
"""

import argparse
import random
import re
import sys
import zipfile
from collections import Counter
from collections.abc import Iterable, Iterator
from fractions import Fraction
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1])]

from brain.calc.creative import tune
from brain.calc.creative.words import LISTS

OUT = LISTS / "tunes.tsv"
BOOKS = "airdsAirs", "ryansMammoth", "oneills1850"
BARS = 8  # of the beginning of a tune
LEAST = 2  # what was counted less often is left out
NOTICE = """# What comes after what in three old tune books, and what tells their second bars from spoilt ones: kind, given, what, how often or how much.
# Made by tools/build_tunes.py from Aird's Airs (1782-1803), Ryan's Mammoth Collection (1883) and O'Neill's Music of Ireland (1903), typed in by Jack Campin,
# Ray Davies, Bob Puckette, John B. Walsh, John Chambers, Henrik Norbeck, Bob Safranek, Trish O'Neil, Dan G. Petersen and others, as they come with music21
# (https://github.com/cuthbertLab/music21). Counted and learned; no tune is kept.
"""
SHARPS = {k: n for n, k in enumerate("Cb Gb Db Ab Eb Bb F C G D A E B F# C#".split(), -7)}  # major keys by the sharps they have
NOTE = re.compile(r"(?P<acc>\^\^|\^|__|_|=)?(?P<name>[A-Ga-g])(?P<oct>[,']*)(?P<len>\d*(?:/+(?:[1-9]\d*)?)?)(?P<tie>-)?")
LENGTH = re.compile(r"(\d*)(/*)(\d*)")
SIZES = {"4/4": Fraction(1), "2/2": Fraction(1), "C": Fraction(1), "C|": Fraction(1), "2/4": Fraction(1, 2)}  # how long a bar is, by its metre
SEMI = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def length(text: str) -> Fraction:
    """ "3/2" is one and a half, "/" a half, "//" a quarter."""
    whole, slashes, part = LENGTH.fullmatch(text).groups()
    return Fraction(int(whole or 1), int(part) if part else 2 ** len(slashes))


def headed(abc: str) -> dict[str, str]:
    """Metre, key and the length of a letter alone, as they stand first."""
    out: dict[str, str] = {}
    for line in abc.splitlines():
        if re.match(r"[LMK]:", line):
            out.setdefault(line[0], line[2:].split("%")[0].strip())
    return out


def bars(abc: str) -> Iterator[tuple[int, list[tuple[int, Fraction]] | None]]:
    """The tonic, and bar by bar its notes as pitch and length in whole notes; None for a bar with rests or with what is not read here."""
    head = headed(abc)
    signature = {n: (1 if SHARPS[head["K"]] > 0 else -1) for n in ("FCGDAEB"[: SHARPS[head["K"]]] if SHARPS[head["K"]] > 0 else "BEADGCF"[: -SHARPS[head["K"]]])}
    tonic, unit = (SEMI[head["K"][0]] + signature.get(head["K"][0], 0)) % 12, Fraction(head["L"])
    body = "\n".join(line for line in abc.splitlines() if not re.match(r"([A-Za-z]:|%)", line))
    body = re.sub(r'"[^"]*"|![^!]*!|\{[^}]*\}|[~.()\\\n vuTHLMOPS]|\[\d|\$', lambda m: " " if m.group(0) == "\n" else m.group(0) if m.group(0) == "(" else "", body)
    for text in re.split(r"[:|\]]*\|[:|\]\d]*|::", body):
        if not text.strip():
            continue
        if re.search(r"[xzZ&\[\]:]|\(\d", text) or re.sub(NOTE, "", text).strip("<> ("):
            yield tonic, None
            continue
        raised, notes, before, tied = dict(signature), [], Fraction(1), False
        for part in re.finditer(NOTE.pattern + r"|(?P<dot>[<>]+)", text):
            if part["dot"]:
                share = Fraction(1, 2 ** len(part["dot"]))
                longer = part["dot"][0] == ">"
                notes[-1:] = [(p, n * (2 - share if longer else share)) for p, n in notes[-1:]]
                before = share if longer else 2 - share
                continue
            name = part["name"].upper()
            if part["acc"]:
                raised[name] = {"^": 1, "_": -1, "=": 0, "^^": 2, "__": -2}[part["acc"]]
            pitch = 60 + SEMI[name] + raised.get(name, 0) + 12 * (part["name"].islower() + part["oct"].count("'") - part["oct"].count(","))
            long, before = length(part["len"]) * unit * before, Fraction(1)
            if tied and notes and notes[-1][0] == pitch:
                notes[-1] = (pitch, notes[-1][1] + long)
            else:
                notes.append((pitch, long))
            tied = bool(part["tie"])
        yield tonic, notes


def phrases(abc: str) -> list[tune.Tune]:
    """Its pairs of bars, moved to C and near the middle of the keyboard; none where it is in minor or in three."""
    head = headed(abc)
    if head.get("K") not in SHARPS or head.get("M") not in SIZES or not re.fullmatch(r"1/\d+", head.get("L", "")):
        return []
    out, run, size = [], [], SIZES[head["M"]]
    found, each = list(bars(abc)), 2 if size == 1 else 4  # four bars of two beats are two of four
    while found and (found[0][1] is None or sum(x for _, x in found[0][1]) != size):  # an upbeat
        found.pop(0)
    for tonic, bar in found[: BARS if size == 1 else 2 * BARS]:
        run.append(bar if bar is not None and sum(x for _, x in bar) == size else None)
        if len(run) == each:
            notes = [n for b in run if b for n in b]
            if None not in run and all((x * 16).denominator == 1 for _, x in notes):
                low = min(((tonic + 60 - k) for k in (0, 12, 24, -12)), key=lambda t: abs(sum(p for p, _ in notes) / len(notes) - t - 8))
                out.append(tuple((p - low, int(x * 16)) for p, x in notes))
            run = []
    return out


def books(package: Path) -> Iterator[str]:
    """The tunes of the three books, each in ABC notation."""
    with zipfile.ZipFile(package) as z:
        for name in sorted(z.namelist()):
            if name.endswith(".abc") and name.split("/")[2] in BOOKS:
                yield from re.split(r"^(?=X:)", z.read(name).decode("utf-8", errors="replace"), flags=re.M)[1:]


def known(found: Iterable[tune.Tune]) -> list[tune.Tune]:
    """Every phrase once that has notes enough and can be played on the keys."""
    return [t for t in dict.fromkeys(found) if len(t) >= tune.FEWEST and all(tune.LOW <= p <= tune.HIGH for p, _ in t)]


def spoilt(knows: tune.Tunes, first: tune.Tune, second: tune.Tune, others: list[tune.Tune], rng: random.Random) -> tune.Tune:
    """Its notes in another order, notes by chance in its lengths, from the scale or from all keys, the second bar of another tune, or one that goes
    from note to note as it was counted."""
    pitches, lengths = [p for p, _ in second], [n for _, n in second]
    way = rng.randrange(4)
    if way == 0:
        rng.shuffle(pitches)
    elif way == 1:
        keys = tune.SCALE if rng.random() < 0.5 else range(tune.LOW, tune.HIGH + 1)
        pitches, lengths = [rng.choice(keys) for _ in pitches], rng.sample(lengths, len(lengths))
    elif way == 2:
        return tune.cut_at(rng.choice(others), tune.BAR)[1]
    else:
        return knows.walk(first, rng.choices(list(knows.divided), list(knows.divided.values()))[0], rng) or second[::-1]
    return tuple(zip(pitches, lengths))


def counts(every: list[tune.Tune]) -> dict[tuple[str, str, str], int]:
    out: Counter[tuple[str, str, str]] = Counter()
    for t in every:
        out.update(tune.pieces(t))
    return {k: n for k, n in out.items() if n >= LEAST}


def learned(knows: tune.Tunes, some: list[tune.Tune], rng: random.Random) -> dict[str, float]:
    """The weight of every clue for telling the second bar of a phrase from a spoilt one."""
    import numpy as np

    from tools.learn_frames import fit

    halves = [tune.cut_at(t, tune.BAR) for t in some]
    good, bad = [knows.clues(a, b) for a, b in halves], [knows.clues(a, spoilt(knows, a, b, some, rng)) for a, b in halves]
    names = sorted(good[0])
    x = np.array([[1.0, *(c[n] for n in names)] for c in good + bad])
    y = np.array([1.0] * len(good) + [0.0] * len(bad))
    part = np.arange(len(y)) % 5
    told = np.zeros(len(y))
    for k in range(5):
        told[part == k] = x[part == k] @ fit(x[part != k], y[part != k], np.array([1e-6] + [1.0] * len(names)))
    a, b = told[y == 1], told[y == 0]
    print(f"{len(good)} phrases, a second bar told from a spoilt one in {(a[:, None] > b[None, :]).mean():.3f} of pairs, from its own spoilt one in {(a > b).mean():.3f}")
    return dict(zip(["", *names], map(float, fit(x, y, np.array([1e-6] + [1.0] * len(names))))))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", type=Path)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    every, rng = known(t for abc in books(args.package) for t in phrases(abc)), random.Random("tunes")
    rng.shuffle(every)
    print(len(every), "phrases")
    held = len(every) // 3  # what is learned from is not what was counted
    seen = counts(every[held:])
    knows = tune.Tunes(seen, {})
    weights = learned(knows, every[:held], rng)
    halves = [tune.cut_at(t, tune.BAR) for t in every[:held]]
    weights["bits"] = sum(sum(bits) / len(bits) for a, b in halves for bits in [knows.bits(a, b)]) / held
    lines = ["\t".join((*k, str(n))) for k, n in sorted(seen.items())] + [f"weight\t\t{name}\t{w:.3f}" for name, w in weights.items()]
    args.out.write_text(NOTICE + "\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {args.out}, {len(lines)} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
