"""A little poem about anything: what it is like, where that is and what that does.

    is     Friendship is a candle that glows,      there    There is winter in the glass,     came     Winter came like a dog that howls,
           a kite in the sky,                               winter on the grass,                       sat down on the stair,
           a river that flows                               a bird that sings                          left a bear that growls
           and a tear in the eye.                           and a bell that rings.                     and a comb in the hair.

    you    Love, you river that flows,             ask      What is anger? Ask the wolf that howls,   without  No joy, no bird that sings,
           you ring on the hand,                            ask the storm in the sky,                          no honey on the bread,
           you rose that grows,                             ask the bear that growls                           no bell that rings
           you foot in the sand.                            and the tear in the eye.                           and no hat on the head.

    haiku  Winter is a wolf, / a bird that sings in the snow, / frost on the window.

All but the last rhyme. That has five, seven and five syllables. The images are what texts and people liken the theme to and what
shares a quality with it (`liken`). What an image does and where it is comes from web text, how long words are and how they end when
they are said from a pronouncing dictionary (`sounds.tsv`). The forms are by hand (source: design).
"""

import math
import random
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache

from brain.calc.creative import liken
from brain.calc.creative.forms import capital, does
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import ANIMAL, ARTIFACT, BODY, FOOD, NATURE, PLACE, PLANT, STUFF, TIME, WEATHER, countable, far, named, one, several
from brain.calc.creative.words import GRAMMAR, LISTS, PERSONS, UNSAID, tokens

HISS, DULL = ("S", "Z", "SH", "ZH", "CH", "JH"), ("P", "T", "K", "F", "TH")
ARTICLES = ("a", "an", "the")
IMAGES = 60  # so many images are thought of
FEW = 6  # so few lines that rhyme are all kept
SEEN = 4.0  # how concrete a theme is that one can see: it takes an article
STANZAS = 150  # so many of every form are made up, and the best are said
WHERE = frozenset((ARTIFACT, BODY, PLACE, NATURE, WEATHER, PLANT, STUFF, TIME))
LOW, MOVES = frozenset(named("low")), frozenset(named("moves"))


@lru_cache(maxsize=1)
def sounds() -> dict[str, tuple[int, str]]:
    """Word -> how many syllables, and how it ends when it is said."""
    rows = (line.split("\t") for line in (LISTS / "sounds.tsv").read_text(encoding="utf-8").splitlines() if line and not line.startswith("#"))
    return {word: (int(n), rhyme) for word, n, rhyme in rows}


def ends(word: str, more: bool = False) -> tuple[int, str] | None:
    """Of the word, or of the verb as one says it of somebody: "glow" becomes "glows"."""
    if (sound := sounds().get(word)) is None or not more:
        return sound
    n, rhyme = sound
    last = rhyme.split(" ")[-1]
    return (n + 1, f"{rhyme} IH Z") if last in HISS else (n, f"{rhyme} {'S' if last in DULL else 'Z'}")


@lru_cache(maxsize=4)
def found(memory: Memory) -> dict[str, dict[str, tuple[str, float]]]:
    """Thing -> the places texts find it in or on, and which of the two it is."""
    out: dict[str, dict[str, tuple[str, float]]] = defaultdict(dict)
    for small in ("in", "on"):  # what is oftener on it stands in both lists
        for place, thing, w in memory.db.execute("select a, b, w from deed where kind = ?", (small,)):
            out[thing][place] = small, w
    return out


def lies(memory: Memory, place: str, small: str) -> int | None:
    """The word of a place one can picture something in or on: "in the butter" is said of no thing in a poem, "on the cake" is."""
    p = memory.ids.get(place)
    fit = p is not None and memory.conc[p] > 4 and memory.freq[p] > 2 and memory.noun[p] > 0.7 and memory.cat[p] in (WHERE if small == "in" else WHERE | {FOOD})
    return p if fit and place not in PERSONS | UNSAID | LOW else None


def images(memory: Memory, theme: int) -> dict[int, float]:
    """What the theme can be likened to, 0 to 1: concrete, and not too near in meaning."""
    out: dict[int, float] = {}
    qualities = {q: w for q, w in memory.into("pair", theme).items() if memory.noun[q] < 0.5 and memory.out("as", q)}
    top = sorted(qualities, key=lambda q: (-qualities[q], q))[:12]
    told = liken.likened(memory, theme)
    most = max(told.values(), default=1.0)
    for i, w in told.items():
        out[i] = 0.6 + 0.4 * w / most
    for q in top:
        for i, w in liken.told(memory, q)["texts"].items():
            out[i] = max(out.get(i, 0.0), min(1.0, w / 6) * 0.8)
    for i, w in memory.into("assoc", theme).items() | memory.out("assoc", theme).items():
        out[i] = max(out.get(i, 0.0), min(1.0, w / 0.06) * 0.7)
    seen = {}
    for i, w in out.items():
        text, near = memory.texts[i], memory.near(theme, i)
        if (i != theme and memory.conc[i] > 4.3 and memory.freq[i] > 1.8 and memory.noun[i] > 0.6 and memory.cat[i] in (ANIMAL, ARTIFACT, BODY, FOOD, NATURE, PLACE, PLANT, STUFF)
                and near < 0.6 and text not in UNSAID | PERSONS | LOW and memory.cat[i] != PERSON and not several(memory, i)):
            seen[i] = w * (0.5 + max(0.0, near))
    return dict(sorted(seen.items(), key=lambda x: (-x[1], x[0]))[:IMAGES])


@dataclass(frozen=True)
class Line:
    """An image with what it does or with where it is."""
    image: int
    what: str  # "wolf that howls"
    said: str  # "a wolf that howls"
    last: str  # the word that ends it, as the memory has it, with how many syllables that has
    beats: int
    whole: int | None  # how many syllables all of it has, if every word is known
    where: str  # "in the eye", or nothing
    strong: float  # how near the image is to the theme, and how true what is said of it, 0 to 1
    true: float
    near: float  # the last word to the theme


def beats(text: str, more: int = 0) -> int | None:
    """How many syllables it has and `more`, where every word is known. The little words have one."""
    found = [1 if word in GRAMMAR or word in ARTICLES else sounds().get(word, (None,))[0] for word in tokens(text)]
    return None if None in found else sum(found) + more


def lines(memory: Memory, theme: int, seen: dict[int, float]) -> tuple[dict[str, list[Line]], dict[str, list[Line]]]:
    """How it ends -> what the images do, and where they are."""
    moving, lying = defaultdict(list), defaultdict(list)
    for i, w in seen.items():
        name = memory.texts[i]
        for act, s in memory.deeds("does", name).items():
            verb = memory.ids.get(act)
            if verb is not None and act in MOVES and countable(memory, i) != "many" and (e := ends(act, True)):
                true = min(1.0, s / 4)
                that = f"{one(memory, i)} that"
                moving[e[1]].append(Line(i, f"{name} that {does(act)}", f"{that} {does(act)}", act, e[0], beats(that, e[0]), "", w * true, true, max(0.0, memory.near(theme, verb))))
        for place, (small, s) in found(memory).get(name, {}).items():
            p = lies(memory, place, small)
            if p is not None and place not in name and (e := ends(place)):
                true, where = min(1.0, s / 5), f"{small} the {place}"
                said = f"{one(memory, i)} {where}"
                lying[e[1]].append(Line(i, f"{name} {where}", said, place, e[0], beats(said), where, w * true, true, max(0.0, memory.near(theme, p))))
    return moving, lying


def pairs(by_end: dict[str, list[Line]], rng: random.Random) -> list[tuple[Line, Line]]:
    """Two lines that rhyme, with different last words and different images."""
    got = []
    for same in by_end.values():
        best: dict[str, Line] = {}
        for line in sorted(same, key=lambda x: (-x.strong, x.said)):
            if len(same) <= FEW or rng.random() < 0.8:  # where there are many, another poem gets others of them
                best.setdefault(line.last, line)
        r = list(best.values())[:6]
        got += [(a, b) for k, a in enumerate(r) for b in r[k + 1:] if a.image != b.image and a.beats == b.beats and not a.last.endswith(b.last) and not b.last.endswith(a.last)]
    return sorted(got, key=lambda g: (-g[0].strong * g[1].strong, g[0].said))[:40]


def haikus(memory: Memory, start: str, seen: dict[int, float], moving: list[Line], lying: list[Line], rng: random.Random) -> list[tuple[str, tuple[Line, ...], int]]:
    """Five syllables, seven and five: what the theme is, what is where and does what, and one more image."""
    firsts = [i for i in seen if beats(f"{start} {one(memory, i)}") == 5]
    seconds = [(a, b) for a in moving for b in lying if a.image == b.image and a.whole and beats(b.where, a.whole) == 7]
    thirds = [b for b in lying if b.whole == 5]
    out = []
    for _ in range(STANZAS if firsts and seconds and thirds else 0):
        i, (a, b), c = rng.choice(firsts), rng.choice(seconds), rng.choice(thirds)
        if len({i, a.image, c.image}) == 3 and b.last != c.last:
            out.append((f"{start} {one(memory, i)},\n{a.said} {b.where},\n{c.said}.", (a, b, c), i))
    return out


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    theme = memory.find(text)
    if theme is None:
        return []
    seen = images(memory, theme)
    moving, lying = lines(memory, theme, seen)
    first, second = pairs(moving, rng), pairs(lying, rng)
    many = countable(memory, theme) == "many"
    name = one(memory, theme) if memory.conc[theme] > SEEN else memory.texts[theme]  # "an umbrella", but "friendship"
    are, start, bare = "are" if many else "is", capital(name), memory.texts[theme]
    forms = {
        "is": lambda a, b, c, d: f"{start} {are} {a.said},\n{b.said},\n{c.said}\nand {d.said}.",
        "there": lambda a, b, c, d: f"There {are} {name} {b.where},\n{name} {d.where},\n{a.said}\nand {c.said}.",
        "came": lambda a, b, c, d: f"{start} came like {a.said},\nsat down {b.where},\nleft {c.said}\nand {d.said}.",
        "you": lambda a, b, c, d: f"{capital(bare)}, you {a.what},\nyou {b.what},\nyou {c.what},\nyou {d.what}.",
        "ask": lambda a, b, c, d: f"What {are} {name}? Ask the {a.what},\nask the {b.what},\nask the {c.what}\nand the {d.what}.",
        "without": lambda a, b, c, d: f"No {bare}, no {a.what},\nno {b.what},\nno {c.what}\nand no {d.what}.",
    }
    out: list[Made] = []

    def put(form: str, said: str, lines: tuple[Line, ...], first: int) -> None:
        parts = tuple(dict.fromkeys((first, *(line.image for line in lines))))
        moves, places = ([line.near for line in lines if bool(line.where) == there] for there in (False, True))
        strong = math.prod(line.strong for line in lines) ** (1 / len(lines))
        clues = {"strong": strong, "far": sum(far(memory, i, (theme,)) for i in parts) / len(parts), "apart": 1 - max(max(0.0, memory.near(x, y)) for x in parts for y in parts if x != y),
                 "first": min(1.0, seen[first]), "least": min(1.0, *(seen[i] for i in parts)), "true": min(line.true for line in lines), "moves": sum(moves) / len(moves), "places": sum(places) / len(places)}
        out.append(Made(said, form, parts, max(1e-6, strong), clues))

    for form, said in forms.items():
        for _ in range(STANZAS if first and second else 0):
            (a, c), (b, d) = rng.choice(first), rng.choice(second)
            if len({a.image, b.image, c.image, d.image}) < 4 or form == "came" and (b.where.startswith("in ") or memory.cat[c.image] == PLACE):  # one sits down on something, and leaves no town
                continue
            put(form, said(a, b, c, d), (a, b, c, d), a.image)
    for said, its, i in haikus(memory, f"{start} {are}", seen, sum(moving.values(), []), sum(lying.values(), []), rng):
        put("haiku", said, its, i)
    return out
