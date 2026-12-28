"""A picture that takes up lines that were given: an arc and a stroke … a pear, a feather, a parrot.

People who are given a few lines and asked to make a picture of them see something in them. Here that is remembering. The lines are laid onto
doodles of some three hundred things, each of them wherever a part of it runs as they do. How many of the doodles of a thing run through
the lines tells how easily it comes to mind, and so how many others draw it. The doodle is pulled onto the lines, and what goes with it
is drawn where there is room.

Points are complex numbers, to the right and down. The doodles were drawn by people for "Quick, Draw!" (`doodles.tsv`).
"""

import math
import random
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import accumulate, pairwise
from operator import mul

from brain.calc.creative.forms import an
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.stage import ANIMAL, FOOD, PLANT, TWINS
from brain.calc.creative.think import TASTE, Mind, Task, soft, think
from brain.calc.creative.words import LISTS

SHEET = 384.0  # one side of it
STEPS, POINTS = 88, 12  # a stroke is cut into so many steps, and a piece of it is compared by so many points
PIECES = (8, 6, 4, 3, 2, 1)  # how many steps two points of a piece are apart: from the whole stroke down to an eighth of it
SHORT = 20.0  # what is shorter says nothing
DETAIL = 0.25  # nor does a line shorter than this share of the longest
OFF = 0.04  # so much of its form may differ
TILT = math.tan(math.radians(20))  # so far a thing may lean over
AIM = math.cos(math.radians(42))  # and so far the end of a piece may lie elsewhere from its start than that of a given line, its form differing a little
SMALL, LARGE, RIM = 110.0, 340.0, 14.0  # how large a thing is drawn, and how near to the edge
MISS, VAGUE = 6.0, 0.4  # how far from the given lines it may run, and how far measured by how far they would be from it anywhere
LOOSER, FEWEST = (1.0, 1.6, 2.2), 8  # both that much more as long as so few things are seen
LIKE = 0.25  # so much of its size a thing may be wider or higher than the given lines that are taken for all of it
REACH, SOFT, NEAR = 30.0, 26.0, 6.0  # how far the given lines pull a doodle, how far that is felt along it, and what is nearer to them is left out
CALLED = {  # doodles whose name the memory does not know
    "bottlecap": "cap", "ceiling fan": "fan", "floor lamp": "lamp", "hockey puck": "puck", "hot air balloon": "balloon", "paint can": "paint", "power outlet": "socket", "smiley face": "smile",
    "stop sign": "sign", "string bean": "bean", "teddy-bear": "teddy", "tennis racquet": "racket", "The Eiffel Tower": "tower", "waterslide": "slide",
}
UNCOUNTED = frozenset("asparagus,bread,broccoli,drums,eyeglasses,flip flops,grapes,ice cream,lightning,lipstick,matches,peas,rollerskates,toothpaste".split(","))  # said without "a"
ABOVE = frozenset("airplane,angel,bat,bee,bird,butterfly,cloud,dragon,feather,helicopter,hot air balloon,lightning,mosquito,moon,owl,parachute,parrot,rainbow,star,sun,snowflake,flying saucer".split(","))
FIELDS = {ANIMAL: "animal", PERSON: "somebody", FOOD: "food", PLANT: "plant"}  # where to look; everything else is a thing
# How surely a thing is recognised: the start, and what the looseness of the fit, the doodle's own clearness and the share of the picture that was given add. Learned from 833
# drawings on beginnings of our own: whether a model of pictures and words took them for the thing sooner than for all but four of 305 (docs/bench/creativity.md).
SURE = 1.95, -3.9, 0.38, -3.3
COMMON = 0.5  # how fast it takes from the worth of a thing that many of its doodles run through the lines
CELL = 8  # the width of the squares by which it is seen at once whether a doodle runs near a point
BESIDE, EDGE, TRIES = (70.0, 150.0), 9.0, 140  # how large what goes with it is drawn, how much room it wants around it, how often a place for it is tried
Line = Sequence[complex]


@dataclass(frozen=True)
class Doodle:
    thing: str
    lines: tuple[tuple[complex, ...], ...]
    sure: float = 0.5  # how surely it is taken for what it is


@dataclass(frozen=True)
class Seen:
    """A thing in the lines: the doodle turned, sized and laid where it runs through them."""

    doodle: Doodle
    turn: complex
    shift: complex
    flipped: bool
    miss: float  # how far the given lines are from it on the mean
    vague: float  # the same, measured by how far they would be from it anywhere: a scribble runs through everything


@lru_cache(maxsize=2)
def doodles(path=LISTS / "doodles.tsv") -> dict[str, tuple[Doodle, ...]]:
    """By thing the doodles of it. Every point is four hexadecimal digits, two for how far right and two for how far down."""
    out: dict[str, list[Doodle]] = {}
    for row in path.read_text(encoding="utf-8").splitlines():
        if row and not row.startswith("#"):
            thing, sure, strokes = row.split("\t")
            raw = [bytes.fromhex(s) for s in strokes.split(" ")]
            out.setdefault(thing, []).append(Doodle(thing, tuple(tuple(map(complex, r[::2], r[1::2])) for r in raw), float(sure)))
    return {thing: tuple(d) for thing, d in out.items()}


def read(text: str) -> list[Line]:
    """Lines from a file: one for every row, its points as x,y from 0 to 383, to the right and down."""
    out = []
    for n, row in enumerate(text.splitlines(), 1):
        if row.strip() and not row.startswith("#"):
            try:
                line = [complex(*map(float, point.split(","))) for point in row.split()]
            except (ValueError, TypeError) as e:
                raise ValueError(f"line {n}: points are written as x,y with a space between them") from e
            if len(line) < 2 or not all(0 <= p.real < SHEET and 0 <= p.imag < SHEET for p in line):
                raise ValueError(f"line {n}: a line has two points or more, from 0 to {SHEET - 1:.0f}")
            out.append(line)
    if not out or max(map(length, out)) < SHORT:
        raise ValueError(f"there has to be a line of {SHORT:.0f} or longer")
    return out


@lru_cache(maxsize=1)
def beginnings() -> dict[str, list[Line]]:
    """Lines to begin with, by name (source: design)."""
    def round_(middle: complex, wide: float, high: float, start: float, end: float) -> Line:
        return [middle + complex(wide * math.cos(math.radians(a)), high * math.sin(math.radians(a))) for a in (start + (end - start) * k / 36 for k in range(37))]

    return {
        "arc": [round_(192 + 215j, 72, 72, 190, 350)],
        "angle": [[140 + 130j, 195 + 235j, 250 + 130j]],
        "bars": [[165 + 125j, 165 + 255j], [220 + 125j, 220 + 255j]],
        "circle": [round_(192 + 192j, 58, 58, 0, 360)],
        "hook": [[215 + 110j, 215 + 215j, *round_(185 + 215j, 30, 34, 0, 170)]],
        "roof": [[125 + 205j, 192 + 130j, 259 + 205j], [150 + 205j, 150 + 262j]],
        "wave": [[complex(110 + 5 * k, 192 - 30 * math.sin(k / 33 * 2 * math.pi)) for k in range(34)]],
    }


def length(line: Line) -> float:
    return sum(abs(b - a) for a, b in pairwise(line))


def even(line: Line, n: int) -> list[complex]:
    """So many points, evenly spaced along the line."""
    at = [0.0, *accumulate(abs(b - a) for a, b in pairwise(line))]
    out, k, last = [], 0, len(line) - 2
    for i in range(n):
        far = at[-1] * i / (n - 1)
        while k < last and at[k + 1] < far:
            k += 1
        gap = at[k + 1] - at[k]
        out.append(line[k] + (line[k + 1] - line[k]) * ((far - at[k]) / gap if gap else 0.0))
    return out


def dense(lines: Iterable[Line], gap: float) -> list[complex]:
    """Points all along the lines, about so far apart."""
    return [p for line in lines for p in even(line, max(2, int(length(line) / gap) + 1))]


@dataclass(frozen=True)
class Form:
    """A given line as something to compare with: there or back, as it is or mirrored."""

    points: tuple[complex, ...]  # with its middle at 0
    middle: complex
    need: float  # how far a match has to reach
    aim: complex | None  # which way its end lies from its start, where they are not near each other
    flipped: bool


def forms(given: Sequence[Line]) -> list[Form]:
    out = []
    for line in sorted(given, key=length, reverse=True)[:3]:
        points = even(line, POINTS)
        middle = sum(points) / POINTS
        centred = [p - middle for p in points]
        size = sum(abs(p) ** 2 for p in centred)
        for way in (centred, centred[::-1]):
            for flipped in (False, True):
                form = tuple(-p.conjugate() if flipped else p for p in way)
                chord = form[-1] - form[0]
                aim = chord.conjugate() / abs(chord) if abs(chord) > 0.6 * math.sqrt(size) else None
                out.append(Form(form, middle, (1 - OFF) * size, aim, flipped))
    return out


def pieces(line: Line, wanted: Sequence[Form]):
    """Every piece of a stroke with the forms that lie as it does: its own form, mirrored at the axis and as large as 1, where its middle is,
    how large it is, and those forms."""
    long = length(line)
    if long < SHORT:
        return
    grid = even(line, STEPS + 1)
    for step in PIECES:
        wide = step * (POINTS - 1)
        if long * wide / STEPS < SHORT:
            break
        for start in range(0, STEPS - wide + 1, PIECES[0]):
            chord = grid[start + wide] - grid[start]
            least = AIM * abs(chord)
            if alike := [f for f in wanted if f.aim is None or (chord * f.aim).real >= least]:
                points = grid[start : start + wide + 1 : step]
                middle = sum(points) / POINTS
                size = math.sqrt(sum((p.real - middle.real) ** 2 + (p.imag - middle.imag) ** 2 for p in points)) or 1.0
                yield [(p - middle).conjugate() / size for p in points], middle, size, alike


def corners(points: Sequence[complex]) -> tuple[float, float, float, float]:
    """Left, top, right, bottom."""
    x, y = [p.real for p in points], [p.imag for p in points]
    return min(x), min(y), max(x), max(y)


def nearest(points: Sequence[complex], to: complex) -> float:
    return min(map(abs, map(to.__sub__, points)))


def fits(doodle: Doodle, wanted: Sequence[Form], along: Sequence[complex], loose: float = 1.0) -> Seen | None:
    """The doodle laid so that it runs through the given lines as well as it can, if it does. `along` are points of the lines."""
    left, top, right, bottom = corners([p for line in doodle.lines for p in line])
    wide = max(right - left, bottom - top)
    found = whole(doodle, along)
    for line in doodle.lines:
        for form, middle, size, alike in pieces(line, wanted):
            for f in alike:
                x = sum(map(mul, form, f.points))
                if x.real > 0 and x.real * x.real + x.imag * x.imag > f.need and abs(x.imag) < TILT * x.real:
                    turn = x / size
                    if not SMALL < abs(turn) * wide < LARGE:
                        continue
                    shift = (-f.middle.conjugate() if f.flipped else f.middle) - turn * middle
                    box = [turn * complex(a, b) + shift for a in (left, right) for b in (top, bottom)]
                    low, high = (-(SHEET - RIM), -RIM) if f.flipped else (RIM, SHEET - RIM)
                    if all(low < p.real < high and RIM < p.imag < SHEET - RIM for p in box):
                        found.append((turn, shift, f.flipped))
    if not found:
        return None
    ink = dense(doodle.lines, 4)
    near = {(int(p.real) // CELL + dx, int(p.imag) // CELL + dy) for p in ink for dx in (-1, 0, 1) for dy in (-1, 0, 1)}

    def back(turn: complex, shift: complex, flipped: bool) -> list[complex]:
        return [((-p.conjugate() if flipped else p) - shift) / turn for p in along]

    ranked = sorted(((sum((int(q.real // CELL), int(q.imag // CELL)) in near for q in back(*f)), -k) for k, f in enumerate(found)), reverse=True)[:3]
    best = None
    for hits, k in ranked:
        if hits < 0.7 / loose * len(along):
            break
        turn, shift, flipped = found[-k]
        miss = sum(min(40.0, abs(turn) * nearest(ink, q)) for q in back(turn, shift, flipped)) / len(along)
        if miss < MISS * loose and (best is None or miss < best[0]):
            best = miss, turn, shift, flipped
    if best is None:
        return None
    miss, turn, shift, flipped = best
    room, thin = [complex(left + (right - left) * a / 7, top + (bottom - top) * b / 7) for a in range(8) for b in range(8)], ink[::2]
    vague = miss / (1 + abs(turn) * sum(nearest(thin, q) for q in room) / len(room))
    return Seen(doodle, turn, shift, flipped, miss, vague) if vague < VAGUE * loose else None


def whole(doodle: Doodle, along: Sequence[complex]) -> list[tuple[complex, complex, bool]]:
    """The doodle as large as the given lines and where they are, if it is about as wide and high: they may be all of the thing already."""
    left, top, right, bottom = corners([p for line in doodle.lines for p in line])
    west, north, east, south = corners(along)
    by = max(east - west, south - north) / max(right - left, bottom - top)
    if max(abs((right - left) * by - (east - west)), abs((bottom - top) * by - (south - north))) > LIKE * max(east - west, south - north):
        return []
    middle, to = complex(left + right, top + bottom) / 2, complex(west + east, north + south) / 2
    return [(complex(by), (-to.conjugate() if flipped else to) - by * middle, flipped) for flipped in (False, True)]


def seen(given: Sequence[Line], table: Mapping[str, Sequence[Doodle]]) -> dict[str, tuple[float, list[Seen]]]:
    """What there is to see in the lines: for every thing the share of its doodles that run through them, and those, the best first.
    Lines much shorter than the longest are details. They stay on the sheet, and nothing has to run through them. Where next to nothing
    is seen one looks less closely."""
    most = max(map(length, given))
    lines = [line for line in given if length(line) >= DETAIL * most]
    wanted, along, out = forms(lines), dense(lines, 7), {}
    for loose in LOOSER:
        for thing, some in table.items():
            found = [s for d in some if (s := fits(d, wanted, along, loose))]
            if found:
                out[thing] = len(found) / len(some), sorted(found, key=lambda s: s.miss / 2 + 30 * s.vague)
        if len(out) >= FEWEST:
            break
    return out


def pulled(what: Seen, given: Sequence[Line]) -> list[list[complex]]:
    """The doodle where it belongs, pulled onto the given lines, without what would lie on them."""
    def there(p: complex) -> complex:
        q = what.turn * p + what.shift
        return -q.conjugate() if what.flipped else q

    goal, strokes = dense(given, 4), [dense([[there(p) for p in line]], 4) for line in what.doodle.lines]
    ink, pulls, out = [p for s in strokes for p in s], [], []
    for g in goal:
        off = list(map(abs, map(g.__sub__, ink)))
        if (least := min(off)) < REACH:
            at = ink[off.index(least)]
            pulls.append((at, g - at))
    for stroke in strokes:
        run: list[complex] = []
        for p in stroke:
            felt = [math.exp(-abs(p - at) ** 2 / (2 * SOFT**2)) for at, _ in pulls]
            p += sum(w * move for w, (_, move) in zip(felt, pulls)) / (sum(felt) + 0.35)
            if nearest(goal, p) >= NEAR:
                run.append(p)
                continue
            if len(run) > 2:
                out.append(run)
            run = []
        if len(run) > 2:
            out.append(run)
    return out


def called(thing: str) -> str:
    """With the article it takes."""
    if thing in UNCOUNTED or thing.split(" ")[-1] in TWINS:
        return thing
    return "the " + thing[4:] if thing.startswith("The ") else an(thing.replace("-", " "))


def word(memory: Memory, thing: str) -> int | None:
    return memory.find(CALLED.get(thing, thing.lower()))


def goes(memory: Memory, thing: str, table: Iterable[str]) -> dict[str, float]:
    """What of all one could draw goes with the thing, and how much."""
    x, names = word(memory, thing), {i: name for name in table if name != thing and (i := word(memory, name)) is not None}
    if x is None:
        return {}
    out: dict[str, float] = {}
    for kind, much in (("assoc", 3.0), ("rel", 0.1), ("part", 0.5), ("pair", 0.12), ("comp", 0.2)):
        for field in (memory.out(kind, x), memory.into(kind, x)):
            for i, w in field.items():
                if i in names and i != x:
                    out[names[i]] = out.get(names[i], 0.0) + much * w
    for i, name in names.items():
        if i != x and (near := memory.near(x, i)) > 0.35:
            out[name] = out.get(name, 0.0) + 0.6 * (near - 0.35)
    return out


def placed(ink: Sequence[complex], doodle: Doodle, rng: random.Random, above: bool) -> list[list[complex]] | None:
    """The doodle as large as it can be where nothing is yet, in the upper half or in the lower."""
    left, top, right, bottom = corners([p for line in doodle.lines for p in line])
    wide, best = max(right - left, bottom - top), None
    for _ in range(TRIES):
        size = rng.uniform(*BESIDE)
        by = size / wide
        x = rng.uniform(EDGE, SHEET - EDGE - (right - left) * by)
        low, high = EDGE, SHEET - EDGE - (bottom - top) * by
        low, high = (low, min(high, 0.4 * SHEET)) if above else (max(low, 0.5 * SHEET), high)
        if high <= low or best is not None and size <= best[0]:
            continue
        y = rng.uniform(low, high)
        a, b, c, d = x - EDGE, y - EDGE, x + (right - left) * by + EDGE, y + (bottom - top) * by + EDGE
        if not any(a < p.real < c and b < p.imag < d for p in ink):
            best = size, by, complex(x, y) - complex(left, top) * by
    if best is None:
        return None
    _, by, shift = best
    return [[p * by + shift for p in line] for line in doodle.lines]


@dataclass(frozen=True)
class Drawing:
    thing: str
    beside: tuple[str, ...]
    lines: tuple[tuple[complex, ...], ...]  # what was drawn, without the lines that were given
    sure: float = 0.0  # the chance that the thing is recognised

    @property
    def title(self) -> str:
        *first, last = map(called, self.beside or ("",))
        return called(self.thing) + (" with " + " and ".join([", ".join(first), last] if first else [last]) if self.beside else "")


def scene(memory: Memory, given: Sequence[Line], what: Seen, table: Mapping[str, Sequence[Doodle]], rng: random.Random, beside: int = 2) -> Drawing:
    """The thing seen in the lines, and as many others as asked for that go with it."""
    lines, names, thing = pulled(what, given), [], what.doodle.thing
    ink = dense([*given, *lines], 8)
    others = goes(memory, thing, table)
    for _ in range(4 * beside):
        if len(names) == beside or not others:
            break
        other = rng.choices(list(others), [w**0.7 for w in others.values()])[0]
        doodle = rng.choice(table[other])
        if (new := placed(ink, doodle, rng, other in ABOVE)) is not None:
            lines += new
            ink += dense(new, 8)
            names.append(other)
            del others[other]
    return Drawing(thing, tuple(names), tuple(map(tuple, lines)), sure(what, given))


def sure(what: Seen, given: Iterable[Line]) -> float:
    """The chance that the thing is recognised in the picture, 0 to 1. Who draws little more than what was given shows little of it."""
    start, loose, plain, bare = SURE
    clear = min(0.999, max(0.001, what.doodle.sure))
    share = sum(map(length, given)) / (abs(what.turn) * sum(map(length, what.doodle.lines)))
    return soft(start + loose * what.vague + plain * math.log(clear / (1 - clear)) + bare * share)


def imagine(memory: Memory, given: Sequence[Line], mind: Mind, time: float = math.inf, rng: random.Random | None = None, enough: int | None = None,
            cut: Collection[str] = (), beside: int = 3, table: Mapping[str, Sequence[Doodle]] | None = None) -> list[Drawing]:
    """Pictures in the order they come to mind. A way is a field of things here, and the fewer doodles of a thing run through the lines the
    more original it is to see it in them."""
    table = doodles() if table is None else table
    found = seen(given, table)
    every = dict(enumerate(sorted(found), 1))
    words = {n: word(memory, thing) for n, thing in every.items()}
    best = {n: max(found[thing][1], key=lambda s: sure(s, given)) for n, thing in every.items()}
    ways: dict[str, dict[int, float]] = {}
    for n, thing in every.items():
        ways.setdefault(FIELDS.get(memory.cat.get(words[n]), "thing"), {})[n] = found[thing][0]
    most = max((share for share, _ in found.values()), default=1.0)
    if mind.own is not None:
        mind = replace(mind, own={n: mind.own.get(i, 1.0) for n, i in words.items()})
    task = Task(ways, lambda n: 1 - (found[every[n]][0] / most) ** COMMON, lambda a, b: max(0.0, memory.near(words[a], words[b])) if words[a] and words[b] else 0.0,
                works=lambda n: sure(best[n], given), taste=TASTE)
    luck = rng or random.Random(0)
    return [scene(memory, given, best[f.word], table, luck, beside) for f in think(task, mind, time, rng, enough, cut) if f.said]


def sheet(given: Sequence[Line], drawings: Sequence[Drawing], across: int = 3) -> str:
    """The pictures side by side as a file for any browser: the given lines thick, what was drawn thin, and below what it is."""
    def ink(lines: Iterable[Line], width: int) -> str:
        d = " ".join("M" + " L".join(f"{p.real:.1f} {p.imag:.1f}" for p in line) for line in lines)
        return f'<path d="{d}" fill="none" stroke="black" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>'

    side, high, across = int(SHEET), int(SHEET) + 30, min(across, max(1, len(drawings)))
    cells = "".join(f'<g transform="translate({n % across * side} {n // across * high})"><rect width="{side}" height="{high}" fill="white" stroke="#ccc"/>{ink(d.lines, 2)}{ink(given, 5)}'
                    f'<text x="{side // 2}" y="{high - 12}" font-family="sans-serif" font-size="{min(16, 740 // len(d.title))}" text-anchor="middle">{d.title}</text></g>' for n, d in enumerate(drawings))
    wide, tall = across * side, -(-len(drawings) // across) * high
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {wide} {tall}" width="{wide}" height="{tall}">{cells}</svg>\n'
