"""A little story with words that were given: "ladder honey sleep" … "A butler kept honey in a teapot. …".

A story is a chain of what the other questions bring up. Somebody does what nobody expects of them, something odd befalls it as in
"how it goes on", they get out of it by using a thing as something it is not made for, and at the end somebody or something is not
what it was taken for. How it goes is by hand (source: design), who and what fills it comes from the same memory.
"""

import random

from brain.calc.creative import uses
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import around, big, countable, far, known, lookalikes, more, named, one, plain, root, tales, tied
from brain.calc.creative.think import IDEAL

STORIES = 90  # so many are made up, and the best are told
TOOLS, IDEAS = 10, 5  # things at hand, and what each of them could be used as
CAST = 20  # who has most to do with the words


def role(memory: Memory, word: str) -> tuple[str, int] | None:
    """How a given word is used: as a "thing", as what one can "do", or as how things may be ("so")."""
    i = memory.find(word)
    if i is None:
        return None
    verb = root(memory, word)
    if memory.noun[i] < 0.55 and verb is not None:
        name = memory.texts[verb]
        if name in memory.deeds("alone", "") or memory.deeds("taker", name) or memory.deeds("doer", name):
            return "do", verb
    return ("thing" if memory.noun[i] >= 0.45 else "so"), i


def made(memory: Memory, words: list[str], rng: random.Random) -> list[Made]:
    given = [r for w in words if (r := role(memory, w)) is not None]
    if not given:
        return []
    things, deeds, so = ([i for what, i in given if what == kind] for kind in ("thing", "do", "so"))
    everybody, name = tales(memory), memory.texts
    ties = {w: max(tied(memory, w, i) for _, i in given) for w in everybody}
    heroes = sorted(everybody, key=lambda w: (-ties[w], w))[:CAST]
    near: dict[int, float] = {}
    for _, i in given:
        for t, w in around(memory, i).items():
            if t in memory.things and plain(memory, t) and not big(memory, t) and name[t] not in words:
                near[t] = max(near.get(t, 0.0), w)
    tools = sorted(near, key=lambda t: (-near[t], t))[:TOOLS] or [i for i in things if i in memory.things]
    hideouts, places, hosts, voices = (known(memory, named(key)) for key in ("hideouts", "places", "hosts", "heard"))
    if not all((heroes, hideouts, places, hosts, voices)):
        return []
    ideas = {t: found for t in tools if (found := uses.imagine(memory, t, IDEAL["uses"], enough=IDEAS))}
    out = []

    def an(i: int) -> str:
        return one(memory, i)

    def it(i: int) -> str:
        return "them" if countable(memory, i) == "many" else "it"

    for _ in range(STORIES):
        hero, other, last = rng.choice(heroes), rng.choice(everybody), rng.choice(everybody)
        if len({hero, other, last}) < 3:
            continue
        order = rng.sample(things, len(things))
        first = order.pop() if order else rng.choice(tools or heroes)
        many = countable(memory, first) == "many"
        was, has, writes = ("were", "have", "write") if many else ("was", "has", "writes")
        some = name[first] if countable(memory, first) != "one" else more(memory, first)
        openings = {
            "kept": f"{an(hero).capitalize()} kept {an(first)} in {an(rng.choice(hideouts))}.",
            "banned": f"In the {name[rng.choice(places)]} nobody was allowed to have {an(first)}, but {an(hero)} had one." if countable(memory, first) == "one"
            else f"In the {name[rng.choice(places)]} nobody was allowed to have {name[first]}, but {an(hero)} had some.",
            "swallowed": f"{an(hero).capitalize()} opened {an(rng.choice(hosts))} and found {an(first)} in it.",
            "sold": f"{an(hero).capitalize()} sold {some} by the pound, but only at night.",
        }
        how, text = rng.choice(list(openings.items()))
        told, parts, clues = [text], [hero], {"tie": ties[hero], "far": far(memory, hero, [i for _, i in given]), how: 1.0}
        voice = name[rng.choice(voices)]
        if order:
            second = order.pop()
            events = {
                "wakes": f"One night the {name[first]} began to {voice}, so loud that even the {name[second]} woke up.",
                "in love": f"One night the {name[first]} fell in love with the {name[second]} and began to {voice}.",
            }
            if plain(memory, second) and (like := lookalikes(memory, second)[:8]):
                turned = rng.choice(like)
                events["turned"] = f"One night the {name[second]} turned into {an(turned)}, and the {name[first]} began to {voice}."
            how, text = rng.choice(list(events.items()))
            parts.append(second)
            clues[how] = 1.0
        else:
            text = f"One night the {name[first]} began to {voice}."
        told.append(text)
        told += [f"The neighbors blamed the {name[i]}." for i in order]
        for deed in deeds:
            troubles = {
                "nobody dares": f"After that nobody dared to {name[deed]} any more.",
                "everybody must": f"Whoever heard it had to {name[deed]} until the morning.",
                "offers": f"{an(other).capitalize()} came by and offered to {name[deed]} for a cookie.",
            }
            how, text = rng.choice(list(troubles.items()))
            told.append(text)
            clues[how] = 1.0
        told += [f"Everything around it became {name[i]}." for i in so]
        if ideas:
            tool = rng.choice(list(ideas))
            idea = rng.choice(ideas[tool])
            use = memory.ids[idea.thing]
            told.append(f"In the end the {name[hero]} took {an(tool)}, used {it(tool)} as {an(use)}, and all was quiet.")
            parts += [tool, use]
            clues |= {"works": uses.sure(memory, tool, use), "new": idea.worth}
        ends = {
            "hero in disguise": f"Only years later it came out that the {name[hero]} had been {an(last)} in disguise.",
            "postcards": f"The {name[first]} {has} lived in the {name[rng.choice(places)]} ever since and {writes} a postcard every week.",
            "thing in disguise": f"Nobody ever found out that the {name[first]} had been {an(last)} in disguise.",
            "never seen": f"The {name[hero]} {'and the ' + name[first]} {'were'} never seen again.",
        }
        how, text = rng.choice(list(ends.items()))
        told.append(text)
        clues[how] = 1.0
        out.append(Made(" ".join(told), "plot", tuple(parts), 0.3 + 0.7 * ties[hero], clues))
    return out
