"""A title for a story that is told in a few sentences: "A fisherman pulls an old boot out of the sea" … "The Old Man and the Boot".

What the story is about, who is in it and what they do is read by `scene.py`. The frames are by hand (source: design), in the tables
`title` and `title_plays` of `stage.toml`: whose the thing is, how somebody did it, the last or the wrong one of them, a warning, a
farewell, and plays on titles everybody knows. An image comes from what texts liken it to (`liken.likened`), a contradiction such as
"The Cold Fire" from the opposites of what it is like.
"""

import random

from brain.calc.creative import liken
from brain.calc.creative.forms import an, did, does, doing
from brain.calc.creative.memory import Memory
from brain.calc.creative.feel import NOUN_OF, felt
from brain.calc.creative.phrases import Made
from brain.calc.creative.scene import Deed, read
from brain.calc.creative.slots import Fill, filled, frames
from brain.calc.creative.stage import NATURE, NO_PROPS, PLACE, SOLID, clean, countable, heads, more, plain
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID, tokens

FRAMES, PLAYS = frames("title"), frames("title_plays")
SMALL = frozenset("a an the of to in on at by for with and or but nor from into that who which as off over under".split())
FEW = 5  # so many images of a thing are thought of


def titled(text: str) -> str:
    """As titles are written: every word with a capital letter but the small ones between."""
    words = text.split()
    return " ".join(w if 0 < k < len(words) - 1 and w.lower() in SMALL - {"who"} and not words[k - 1].endswith((":", "!", "?")) else w[0].upper() + w[1:] for k, w in enumerate(words) if w)


def against(memory: Memory, thing: int) -> tuple[tuple[int, str], ...]:
    """What it never is: a fire is hot, so it is a cold fire."""
    out = {}
    for quality in memory.out("prop", thing):
        for other in memory.out("anti", quality):
            word = memory.texts[other]
            if memory.noun[other] < 0.5 and memory.freq[other] > 3.5 and " " not in word and word not in GRAMMAR | UNSAID and not word.startswith("un"):
                out[other] = word
    return tuple(sorted(out.items(), key=lambda x: x[1]))


def pictured(memory: Memory, thing: int) -> bool:
    """Something one can picture and that would do for a title: a boot or the sea, but no edge and no evening."""
    return memory.cat[thing] in (*SOLID, PLACE, NATURE) and memory.conc[thing] > 4.2 and memory.noun[thing] > 0.6 and memory.texts[thing] not in PERSONS | UNSAID | NO_PROPS


def folk(people: tuple[tuple[str, int | None], ...]) -> list[Fill]:
    """Who the story is about: "the fisherman", but Lena."""
    return [Fill(name if i is None else "the " + name.removeprefix("your ").removeprefix("the "), () if i is None else (i,)) for name, i in people]


def made(memory: Memory, text: str, rng: random.Random) -> list[Made]:
    scene, out = read(memory, text), []
    who = {i for _, i in scene.people}
    about = [i for i in dict.fromkeys((*scene.things, *scene.missing, *heads(memory, text))) if i not in who and pictured(memory, i)][:6]

    def put(way: str, said: str, parts, strong: float, **clues: float) -> None:
        out.append(Made(titled(clean(said)), way, tuple(parts), max(1e-6, strong), clues))

    first = {i: 1.0 / (k + 1) for k, i in enumerate(about)}
    things = [Fill(memory.texts[i], (i,), {"first": first[i]}) for i in about]
    counted = [i for i in about if countable(memory, i) != "mass"]
    deed = lambda d: " ".join(w for w in d.said.split())
    done: list[Deed] = [d for d in scene.deeds if d.what is not None and memory.deeds("taker", d.verb).get(memory.texts[d.what])]  # what texts tell of
    images = [Fill(memory.texts[j], (j, i), {"image": min(1.0, w), "first": first[i]}) for i in about for j, w in sorted(liken.likened(memory, i).items(), key=lambda x: (-x[1], x[0]))[:FEW] if plain(memory, j) and j not in about]
    never = [Fill(f"{word} {memory.texts[i]}", (j, i), {"first": first[i]}) for i in about for j, word in against(memory, i)]
    feelings = [Fill(NOUN_OF[name], (memory.ids[NOUN_OF[name]],), {"sure": w}) for name, w in sorted(felt(memory, text).items(), key=lambda x: (-x[1], x[0]))[:6] if NOUN_OF[name] in memory.ids]
    pools = {
        "who": folk(scene.people), "thing": things, "only": [f for f in things if countable(memory, f.parts[0]) == "one"], "things": [Fill(more(memory, i), (i,), {"first": first[i]}) for i in counted], "a_thing": [Fill(an(memory.texts[i]) if countable(memory, i) == "one" else memory.texts[i], (i,), {"first": first[i]}) for i in about],
        "other": things[1:] or [], "image": images, "never": never, "feeling": feelings,
        "do": [Fill(deed(d), (d.what,)) for d in done], "did": [Fill(did(deed(d)), (d.what,)) for d in done], "does": [Fill(does(deed(d)), (d.what,)) for d in done], "doing": [Fill(f"{doing(d.verb)} {d.said.partition(' ')[2]}", (d.what,)) for d in done],
    }
    filled(FRAMES, rng, pools, lambda way, said, parts, strong, **clues: put(way, said, parts, strong, **clues) if len(set(tokens(said)) - GRAMMAR) == len([w for w in tokens(said) if w not in GRAMMAR]) else None, 4)
    filled(PLAYS, rng, pools, lambda way, said, parts, strong, **clues: put(way, said, parts, strong, play=1.0, **clues), 3)
    return out

