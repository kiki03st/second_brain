"""How a tune goes on after its first bar.

A tune is made by the same process as a use or a sentence (`think`). What one knows is which note comes after which and how a bar is divided,
counted in folk songs and dances (`tools/build_tunes.py`). The ways are what can be done with a bar that is there: say it again and end it otherwise,
move it, turn it over, keep its rhythm, leap away from it, come home. Whether a second bar goes with the first is told from its clues, by weights
learned from telling the second bars of folk songs from spoilt ones; its worth is that and how little the notes were to be expected. The ways are
chosen by hand (design). Every tune here is in C major, two bars of four beats; a note is a pitch in semitones above middle C and a length in sixteenths.
"""

import math
import random
import re
import struct
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import cached_property, lru_cache

from brain.calc.creative.think import TASTE, Mind, Task, soft, think
from brain.calc.creative.words import LISTS

Note = tuple[int, int]
Tune = tuple[Note, ...]

BAR = 16
LOW, HIGH = -5, 21  # what fits on two octaves of keys, G below middle C to the A above the staff
MAJOR = (0, 2, 4, 5, 7, 9, 11)
SCALE = tuple(p for p in range(LOW, HIGH + 1) if p % 12 in MAJOR)
STABLE = (0, 4, 7)  # where a tune can rest
FEWEST = 5  # notes in two bars; what has fewer is hardly a tune
FAR = 12  # semitones; a wider leap counts as this one
WALKS = 240  # second bars tried by going from note to note, for each way that does so
LIKE = 0.6  # how much of its rhythm another bar shares at least to be a like one
NEWER = 1.0  # how fast worth grows with how little a bar was to be expected, on the scale of its bits a note


def lasts(t: Iterable[Note]) -> int:
    return sum(n for _, n in t)


def cut_at(t: Tune, at: int) -> tuple[Tune, Tune]:
    """What is before and what is after; a note across the line is on both sides."""
    before, after, now = [], [], 0
    for p, n in t:
        if now < at:
            before.append((p, min(n, at - now)))
        if now + n > at:
            after.append((p, now + n - max(at, now)))
        now += n
    return tuple(before), tuple(after)


def onsets(t: Tune) -> list[int]:
    out, now = [], 0
    for _, n in t:
        out.append(now)
        now += n
    return out


def moved(p: int, steps: int) -> int:
    """Up or down the scale; what is between two notes of the scale stays between two."""
    octave, inside = divmod(p, 12)
    at = max(k for k, m in enumerate(MAJOR) if m <= inside)
    up, new = divmod(at + steps, 7)
    return 12 * (octave + up) + MAJOR[new] + inside - MAJOR[at]


def fitting(t: Tune) -> bool:
    return lasts(t) == BAR and all(LOW <= p <= HIGH and n > 0 for p, n in t)


def leap(a: int, b: int) -> int:
    return max(-FAR, min(FAR, b - a))


def pieces(t: Tune) -> Iterator[tuple[str, str, str]]:
    """What is counted in a tune of two bars: every note after those before it, how each bar is divided, where it ends."""
    first, second = cut_at(t, BAR)
    before, place = None, 0
    for k, (p, n) in enumerate(t):
        if k:
            q = t[k - 1][0]
            yield "note", f"{q % 12}", str(leap(q, p))
            yield "note", f"{q % 12} {place % 4 == 0:d}", str(leap(q, p))
            if before is not None:
                yield "note", f"{q % 12} {place % 4 == 0:d} {before}", str(leap(q, p))
            before = leap(q, p)
        place += n
    for bar in (first, second):
        yield "bar", "", " ".join(str(n) for _, n in bar)
    yield "end", "", str(second[-1][0] % 12)


@dataclass(frozen=True, eq=False)
class Tunes:
    """What one knows of tunes: what was counted, and the weights of the clues."""

    seen: Mapping[tuple[str, str, str], int]
    weights: Mapping[str, float]

    @cached_property
    def after(self) -> dict[str, dict[int, int]]:
        out: dict[str, dict[int, int]] = {}
        for (kind, given, what), n in self.seen.items():
            if kind == "note":
                out.setdefault(given, {})[int(what)] = n
        return out

    @cached_property
    def divided(self) -> dict[tuple[int, ...], int]:
        return {tuple(map(int, what.split())): n for (kind, _, what), n in self.seen.items() if kind == "bar"}

    @cached_property
    def ends(self) -> dict[int, int]:
        return {int(what): n for (kind, _, what), n in self.seen.items() if kind == "end"}

    @lru_cache(maxsize=65536)
    def chances(self, q: int, strong: bool, before: int | None) -> dict[int, float]:
        """How often each step comes after a note: what was counted after more of what was before weighs more the oftener it was seen (Witten and Bell)."""
        out = dict.fromkeys(range(-FAR, FAR + 1), 1.0 / (2 * FAR + 1))
        for given in (f"{q}", f"{q} {strong:d}", f"{q} {strong:d} {before}"):
            counts = self.after.get(given)
            if counts:
                total, kinds = sum(counts.values()), len(counts)
                out = {k: (counts.get(k, 0) + kinds * p) / (total + kinds) for k, p in out.items()}
        return out

    def bits(self, first: Tune, second: Tune) -> list[float]:
        """How little each note of the second bar was to be expected."""
        before = leap(first[-2][0], first[-1][0]) if len(first) > 1 else None
        q, place, out = first[-1][0], 0, []
        for p, n in second:
            out.append(-math.log2(self.chances(q % 12, place % 4 == 0, before)[leap(q, p)]))
            before, q, place = leap(q, p), p, place + n
        return out

    def clues(self, first: Tune, second: Tune) -> dict[str, float]:
        """What tells whether a second bar goes with the first, each 0 to 1."""
        bits = self.bits(first, second)
        pitches, most = [p for p, _ in second], max(self.divided.values(), default=1)
        steps = [abs(b - a) for a, b in zip([first[-1][0], *pitches], pitches)]
        same = max(shape(first, second), 0.0)
        rhythm = together(first, second)
        wide = min(1.0, (max(pitches) - min(pitches)) / 12)
        return {
            "expected": 2.0 ** -(sum(bits) / len(bits)),
            "worst": 2.0 ** (-max(bits) / 4),
            "common rhythm": math.log1p(self.divided.get(tuple(n for _, n in second), 0)) / math.log1p(most),
            "same rhythm": rhythm,
            "other rhythm": 4 * rhythm * (1 - rhythm),
            "same shape": same,
            "end": self.ends.get(pitches[-1] % 12, 0) / max(self.ends.values(), default=1),
            "long end": min(1.0, second[-1][1] / 8),
            "wide": wide,
            "neither narrow nor wide": 4 * wide * (1 - wide),
            "still": sum(s == 0 for s in steps) / len(steps),
            "leaps": sum(s > 4 for s in steps) / len(steps),
            "joint": min(1.0, steps[0] / 12),
            "same height": 1.0 - min(1.0, abs(middle(first) - middle(second)) / 12),
            "said again": agree(first, second),
            "off the scale": sum(p % 12 not in MAJOR for p in pitches) / len(pitches),
            "many notes": min(1.0, len(second) / 8),
        }

    def goes(self, first: Tune, second: Tune) -> float:
        """The chance that the second bar belongs to the first."""
        clues = self.clues(first, second)
        return soft(self.weights.get("", 0.0) + sum(self.weights.get(c, 0.0) * x for c, x in clues.items()))

    def new(self, first: Tune, second: Tune) -> float:
        """How little it was to be expected, one half where it is as folk songs are."""
        bits = self.bits(first, second)
        return soft(NEWER * (sum(bits) / len(bits) - self.weights.get("bits", 3.0)))

    def walk(self, first: Tune, lengths: Sequence[int], rng: random.Random, home: bool = False) -> Tune | None:
        """From note to note as it was counted; with `home` the last one is a note where a tune can rest. None where it leaves the keys."""
        before = leap(first[-2][0], first[-1][0]) if len(first) > 1 else None
        q, place, out = first[-1][0], 0, []
        for k, n in enumerate(lengths):
            chances = {s: c for s, c in self.chances(q % 12, place % 4 == 0, before).items() if LOW <= q + s <= HIGH}
            if home and k == len(lengths) - 1:
                chances = {s: c for s, c in chances.items() if (q + s) % 12 in STABLE}
            if not chances:
                return None
            s = rng.choices(list(chances), list(chances.values()))[0]
            out.append((q + s, n))
            before, q, place = s, q + s, place + n
        return tuple(out)


def middle(t: Tune) -> float:
    return sum(p * n for p, n in t) / lasts(t)


def at(t: Tune, place: int) -> int:
    """The pitch that sounds there."""
    for p, n in t:
        place -= n
        if place < 0:
            return p
    return t[-1][0]


def agree(a: Tune, b: Tune) -> float:
    """The share of time in which both are on the same note."""
    return sum(at(a, k) == at(b, k) for k in range(BAR)) / BAR


def together(a: Tune, b: Tune) -> float:
    """How alike their rhythms are: the share of beginnings of notes that both have, of all."""
    x, y = set(onsets(a)), set(onsets(b))
    return len(x & y) / len(x | y)


def shape(a: Tune, b: Tune) -> float:
    """How alike they go up and down, 1 for the same tune higher or lower; from -1."""
    x, y = [at(a, k) for k in range(BAR)], [at(b, k) for k in range(BAR)]
    mx, my = sum(x) / BAR, sum(y) / BAR
    up = sum((p - mx) * (q - my) for p, q in zip(x, y))
    size = math.sqrt(sum((p - mx) ** 2 for p in x) * sum((q - my) ** 2 for q in y))
    return up / size if size else float(x == y or (len(set(x)) == len(set(y)) == 1))


def alike(a: Tune, b: Tune) -> float:
    """How much two second bars are one idea, 0 to 1."""
    return max(agree(a, b), max(0.0, shape(a, b)) * together(a, b))


# what can be done with a bar -----------------------------------------------------------------------------------------------------------------------


def lifted(t: Tune, near: int, least: int = -7, most: int = 7) -> Iterator[Tune]:
    """The same on other steps of the scale, those first that begin close to a note."""
    ways = [tuple((moved(p, k), n) for p, n in t) for k in range(least, most + 1)]
    yield from sorted((w for w in ways if fitting(w)), key=lambda w: (abs(w[0][0] - near), w))


def ended(knows: Tunes, t: Tune, keep: int, rng: random.Random) -> Iterator[Tune]:
    """Its beginning, and another end that can rest."""
    kept, _ = cut_at(t, keep)
    left = BAR - keep
    for lengths in {4: ((4,), (2, 2)), 8: ((8,), (4, 4), (2, 2, 4), (4, 2, 2), (6, 2))}[left]:
        for _ in range(WALKS // 10):
            end = knows.walk(kept, lengths, rng, home=True)
            if end:
                yield kept + end


def over(t: Tune) -> Tune:
    """Upside down: what went up goes down as far, in steps of the scale."""
    where = {p: k for k, p in enumerate(p for p in range(-36, 60) if p % 12 in MAJOR)}
    if any(p not in where for p, _ in t):
        return tuple((2 * t[0][0] - p, n) for p, n in t)
    steps = list(where)
    return tuple((steps[2 * where[t[0][0]] - where[p]], n) for p, n in t)


def decorated(t: Tune, above: bool) -> Tune:
    """Every long note becomes the note, its neighbour and the note again or half of each."""
    out: list[Note] = []
    for p, n in t:
        if n >= 4 and n % 4 == 0:
            q = moved(p, 1 if above else -1)
            out += [(p, n // 2), (q, n // 4), (p, n // 4)]
        elif n == 2:
            out += [(p, 1), (moved(p, 1 if above else -1), 1)]
        else:
            out.append((p, n))
    return tuple(out)


def seconds(knows: Tunes, first: Tune, rng: random.Random) -> dict[str, list[Tune]]:
    """Second bars, by the way they were found."""
    last, lengths = first[-1][0], tuple(n for _, n in first)
    common = sorted(knows.divided, key=lambda d: (-knows.divided[d], d))[:40]
    alike_ones = [d for d in common if d != lengths and len(d) >= len(first) - 1 and together(first, tuple((0, n) for n in d)) >= LIKE]
    half, _ = cut_at(first, BAR // 2)
    out: dict[str, list[Tune]] = {
        "ended otherwise": [e for keep in (12, 8) for e in ended(knows, first, keep, rng)],
        "moved": [t for t in lifted(first, last) if t != first],
        "moved and ended otherwise": [e for t in lifted(first, last, -5, 5) if t != first for e in ended(knows, t, 12, rng)],
        "upside down": list(lifted(over(first), last)) if len(set(p for p, _ in first)) > 1 else [],
        "backwards": list(lifted(first[::-1], last)),
        "the same rhythm": [w for _ in range(WALKS) if (w := knows.walk(first, lengths, rng, home=True))],
        "a like rhythm": [w for d in alike_ones for _ in range(-(-WALKS // len(alike_ones))) if (w := knows.walk(first, d, rng, home=True))],
        "coming home": [t for d in common if d[-1] >= 4 for t in homeward(last, d)],
        "a leap": [t for d in common if len(d) >= 4 for t in leaping(last, d)],
        "half as fast": list(lifted(tuple((p, 2 * n) for p, n in half), last)),
        "twice as fast": [a + b for a, b in twice(first)],
        "decorated": [t for above in (True, False) for t in lifted(decorated(first, above), last)],
        "in another rhythm": [tuple(zip([p for p, _ in first], d)) for d in common if len(d) == len(first) and d != lengths],
    }
    return {way: list(dict.fromkeys(t for t in found if fitting(t) and t != first)) for way, found in out.items()}


def homeward(last: int, lengths: Sequence[int]) -> Iterator[Tune]:
    """Step by step to the tonic, from wherever that many steps lead there."""
    for tonic in (0, 12):
        for way in (1, -1):
            run = tuple((moved(tonic, way * k), n) for k, n in zip(range(len(lengths) - 1, -1, -1), lengths))
            if abs(run[0][0] - last) <= 7:
                yield run


def leaping(last: int, lengths: Sequence[int]) -> Iterator[Tune]:
    """A leap away from the last note, and back in steps."""
    for wide in (4, 5, 7, -4, -5):
        yield tuple((moved(last, wide - (k if wide > 0 else -k)), n) for k, n in enumerate(lengths))


def twice(t: Tune) -> Iterator[tuple[Tune, Tune]]:
    """In half the time, and once more somewhere else."""
    if all(n % 2 == 0 for _, n in t):
        fast = tuple((p, n // 2) for p, n in t)
        for k in (0, -1, 1, -2, 2):
            yield fast, tuple((moved(p, k), n) for p, n in fast)


@dataclass(frozen=True)
class Going:
    time: int  # the turn, from 1
    way: str
    second: Tune
    sure: float  # the chance that it goes with the first bar
    worth: float


def imagine(knows: Tunes, first: Tune, mind: Mind, time: float = math.inf, rng: random.Random | None = None, enough: int | None = None,
            cut: Collection[str] = ()) -> list[Going]:
    """Second bars in the order they are said. Memories of things that one person has and another has not do not matter to a tune."""
    found = seconds(knows, first, random.Random(written(first)))
    every: dict[int, tuple[str, Tune]] = {}
    ways: dict[str, dict[int, float]] = {}
    taken: set[Tune] = set()
    for way, some in found.items():
        for t in some:
            if t not in taken:
                taken.add(t)
                every[len(every) + 1] = way, t
                ways.setdefault(way, {})[len(every)] = knows.clues(first, t)["expected"]
    sure = lru_cache(maxsize=None)(lambda n: knows.goes(first, every[n][1]))
    same = lambda a, b: alike(every[a][1], every[b][1])
    task = Task(ways, lambda n: sure(n) * knows.new(first, every[n][1]), same, works=sure, taste=TASTE, worn=same)
    return [Going(f.time, *every[f.word], sure(f.word), f.worth) for f in think(task, replace(mind, own=None), time, rng, enough, cut) if f.said]


@lru_cache(maxsize=2)
def folk(path=LISTS / "tunes.tsv") -> Tunes:
    seen, weights = {}, {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            kind, given, what, n = line.split("\t")
            if kind == "weight":
                weights[what] = float(n)
            else:
                seen[kind, given, what] = int(n)
    return Tunes(seen, weights)


# written down and heard ----------------------------------------------------------------------------------------------------------------------------

NAMES = ("C", "^C", "D", "^D", "E", "F", "^F", "G", "^G", "A", "^A", "B")
SUNG = ("도", "도#", "레", "레#", "미", "파", "파#", "솔", "솔#", "라", "라#", "시")
SIGN = re.compile(r"(\^|_|=)?([A-Ga-g]|[도레미파솔라시])(#?)([,']*)(\d+)?(/)?")


def written(t: Tune) -> str:
    """In ABC notation, where a letter alone is an eighth: "C C G G A A G2"."""
    out = []
    for p, n in t:
        octave, inside = divmod(p, 12)
        name = NAMES[inside]
        name = name.lower() + "'" * (octave - 1) if octave > 0 else name + "," * -octave
        out.append(name + (f"{n // 2}" if n % 2 == 0 and n != 2 else "" if n == 2 else "/" if n == 1 else f"{n}/"))
    return " ".join(out)


def sung(t: Tune) -> str:
    """By the names of the notes, a line for every eighth that a note goes on: "도 도 솔 솔 라 라 솔-"."""
    return " ".join(SUNG[p % 12] + ("'" * (p // 12) if p >= 0 else "," * -(p // 12)) + "-" * (n // 2 - 1) for p, n in t)


def read(text: str) -> Tune:
    """Notes in ABC notation or by their Korean names, an eighth for a name alone, in C and without rests: "C C G G A A G2", "도 도 솔 솔 라 라 솔2"."""
    out: list[Note] = []
    for sign in text.replace("|", " ").split():
        m = SIGN.fullmatch(sign)
        if not m:
            raise ValueError(sign)
        up, name, sharp, marks, n, half = m.groups()
        step = "도레미파솔라시".index(name) if name in "도레미파솔라시" else "CDEFGAB".index(name.upper())
        p = MAJOR[step] + 12 * (name.islower() + marks.count("'") - marks.count(",")) + {"^": 1, "_": -1}.get(up, 0) + len(sharp)
        out.append((p, int(n or 1) * (1 if half else 2)))
    return tuple(out)


RATE = 16000  # sounds in a second
BEAT = 0.5  # seconds for a quarter


def sounds(tunes: Iterable[Tune]) -> bytes:
    """The tunes one after the other with a pause between them, as they go into a sound file: 16 bits, one channel, RATE."""
    out: list[int] = []
    for t in tunes:
        for p, n in t:
            size, step = int(RATE * BEAT * n / 4), 2 * math.pi * 261.6256 * 2 ** (p / 12) / RATE
            for k in range(size):
                fade = min(1.0, k / 80) * math.exp(-3.0 * k / RATE) * min(1.0, (size - k) / 200)
                out.append(int(9000 * fade * (math.sin(step * k) + 0.4 * math.sin(2 * step * k) + 0.2 * math.sin(3 * step * k))))
        out += [0] * int(RATE * BEAT)
    return struct.pack(f"<{len(out)}h", *out)
