"""A poem of four lines about anything: what it is like, where that is and what that does, with ends that rhyme.

    is      Friendship is a candle that glows,        there   There is winter in the glass,       came   Winter came like a dog that howls,
            a kite in the sky,                                winter on the grass,                       sat down on the stair,
            a river that flows                                a bird that sings                          left a bear that growls
            and a tear in the eye.                            and a bell that rings.                     and a comb in the hair.

The images are what texts and people liken the theme to and what shares a quality with it (`liken`). What an image does and where it is
comes from web text, how words end when they are said from a pronouncing dictionary (`sounds.tsv`). The form is by hand (source: design).
"""

import random
from collections import defaultdict
from functools import lru_cache

from brain.calc.creative import liken
from brain.calc.creative.forms import does
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import ANIMAL, ARTIFACT, BODY, FOOD, NATURE, PLACE, PLANT, STUFF, TIME, WEATHER, countable, far, named, one, several
from brain.calc.creative.words import LISTS, PERSONS, UNSAID

HISS, DULL = ("S", "Z", "SH", "ZH", "CH", "JH"), ("P", "T", "K", "F", "TH")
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


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    theme = memory.find(text)
    if theme is None:
        return []
    moving, lying = defaultdict(list), defaultdict(list)  # rhyme -> (strength, syllables, last word, image, line, how true it is, how near its last word is to the theme, the place)
    seen = images(memory, theme)
    for i, w in seen.items():
        name = memory.texts[i]
        for act, s in memory.deeds("does", name).items():
            verb = memory.ids.get(act)
            if verb is not None and act in MOVES and countable(memory, i) != "many" and (e := ends(act, True)):
                moving[e[1]].append((w * min(1.0, s / 4), e[0], act, i, f"{one(memory, i)} that {does(act)}", min(1.0, s / 4), max(0.0, memory.near(theme, verb)), ""))
        for place, (small, s) in found(memory).get(name, {}).items():
            p = lies(memory, place, small)
            if p is not None and place not in name and (e := ends(place)):
                lying[e[1]].append((w * min(1.0, s / 5), e[0], place, i, f"{one(memory, i)} {small} the {place}", min(1.0, s / 5), max(0.0, memory.near(theme, p)), f"{small} the {place}"))
    out: list[Made] = []

    def pairs(lines: dict) -> list:
        """Two lines that rhyme, with different last words and different images."""
        got = []
        for rhyme, all_ in lines.items():
            best = {}
            for line in sorted(all_, key=lambda x: (-x[0], x[4])):
                if len(all_) <= FEW or rng.random() < 0.8:  # where there are many, another poem gets others of them
                    best.setdefault(line[2], line)
            r = list(best.values())[:6]
            got += [(a[0] * b[0], a, b) for k, a in enumerate(r) for b in r[k + 1:] if a[3] != b[3] and a[1] == b[1] and not a[2].endswith(b[2]) and not b[2].endswith(a[2])]
        return sorted(got, key=lambda g: (-g[0], g[1][4]))[:40]

    first, second = pairs(moving), pairs(lying)
    if not first or not second:
        return []
    many = countable(memory, theme) == "many"
    name = one(memory, theme) if memory.conc[theme] > SEEN else memory.texts[theme]  # "an umbrella", but "friendship"
    are, start = "are" if many else "is", name[0].upper() + name[1:]
    forms = {
        "is": lambda a, b, c, d: f"{start} {are} {a[4]},\n{b[4]},\n{c[4]}\nand {d[4]}.",
        "there": lambda a, b, c, d: f"There {are} {name} {b[7]},\n{name} {d[7]},\n{a[4]}\nand {c[4]}.",
        "came": lambda a, b, c, d: f"{start} came like {a[4]},\nsat down {b[7]},\nleft {c[4]}\nand {d[4]}.",
    }
    for form, said in forms.items():
        for _ in range(STANZAS):
            s, a, c = rng.choice(first)
            t, b, d = rng.choice(second)
            parts = (a[3], b[3], c[3], d[3])
            if len(set(parts)) < 4 or form == "came" and (b[7].startswith("in ") or memory.cat[c[3]] == PLACE):  # one sits down on something, and leaves no town
                continue
            clues = {"strong": (s * t) ** 0.25, "far": sum(far(memory, i, (theme,)) for i in parts) / 4, "apart": 1 - max(max(0.0, memory.near(x, y)) for x in parts for y in parts if x != y),
                     "first": min(1.0, seen[a[3]]), "least": min(1.0, *(seen[i] for i in parts)), "true": min(line[5] for line in (a, b, c, d)),
                     "moves": (a[6] + c[6]) / 2, "places": (b[6] + d[6]) / 2}
            out.append(Made(said(a, b, c, d), form, parts, max(1e-6, (s * t) ** 0.25), clues))
    return out
