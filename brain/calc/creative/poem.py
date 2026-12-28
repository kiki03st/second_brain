"""A poem of four lines about anything: what it is like, where that is and what that does, with ends that rhyme.

    a candle that glows,
    a kite in the sky,
    a river that flows
    and a tear in the eye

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
from brain.calc.creative.stage import ANIMAL, ARTIFACT, BODY, FOOD, NATURE, PLACE, PLANT, STUFF, countable, far, named, one, several
from brain.calc.creative.words import LISTS, PERSONS, UNSAID

HISS, DULL = ("S", "Z", "SH", "ZH", "CH", "JH"), ("P", "T", "K", "F", "TH")
IMAGES = 60  # so many images are thought of
FEW = 6  # so few lines that rhyme are all kept
LOW = frozenset(named("low"))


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
def found(memory: Memory) -> dict[str, dict[str, float]]:
    """Thing -> the places texts find it in."""
    out: dict[str, dict[str, float]] = defaultdict(dict)
    for place, thing, w in memory.db.execute("select a, b, w from deed where kind = 'in'"):
        out[thing][place] = w
    return out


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
    moving, lying = defaultdict(list), defaultdict(list)  # rhyme -> (strength, syllables, last word, image, line)
    alone, on = memory.deeds("alone", ""), set(named("on"))
    for i, w in images(memory, theme).items():
        name = memory.texts[i]
        for act, s in memory.deeds("does", name).items():
            verb = memory.ids.get(act)
            if verb is not None and act in alone and act not in LOW and memory.freq[verb] > 1.5 and countable(memory, i) != "many" and (e := ends(act, True)):
                moving[e[1]].append((w * min(1.0, s / 4), e[0], act, i, f"{one(memory, i)} that {does(act)}"))
        for place, s in found(memory).get(name, {}).items():
            p = memory.ids.get(place)
            if p is not None and memory.conc[p] > 4 and memory.freq[p] > 2 and memory.noun[p] > 0.7 and place not in name and place not in PERSONS | UNSAID | LOW and (e := ends(place)):
                lying[e[1]].append((w * min(1.0, s / 5), e[0], place, i, f"{one(memory, i)} {'on' if place in on else 'in'} the {place}"))
    out = []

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
    name = memory.texts[theme]
    for _ in range(400):
        if not first or not second:
            break
        s, a, c = rng.choice(first)
        t, b, d = rng.choice(second)
        parts = (a[3], b[3], c[3], d[3])
        if len(set(parts)) < 4:
            continue
        said = f"{name.capitalize()} is {a[4]},\n{b[4]},\n{c[4]}\nand {d[4]}."
        farness = sum(far(memory, i, (theme,)) for i in parts) / 4
        out.append(Made(said, "stanza", parts, max(1e-6, (s * t) ** 0.25), {"strong": (s * t) ** 0.25, "far": farness, "apart": 1 - max(max(0.0, memory.near(x, y)) for x in parts for y in parts if x != y)}))
    return out
