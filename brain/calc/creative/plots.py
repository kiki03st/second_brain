"""How a little story goes.

    befalls   A butler kept honey in a teapot. One night the honey began to sing, so loud that even the ladder woke up. …
    gone      One morning all the ladders in the harbor were gone. … a detective found them with a giant, who was using them as combs. …
    tired     There was once a ladder that was tired of being a ladder. It wanted to be a pilot. …
    strange   Nobody in the jungle had ever seen a ladder. When a sailor brought one, some used it as a harp and others as a fence. …
    wish      A mermaid wanted nothing in the world but a ladder. A baker had one, but would only give it away for honey. …
    contest   Every year the village holds a contest for the best ladder. This year a clown came with one made of cheese. …
    question  A child in the harbor asked: "Does a ladder get lonely?" Nobody knew the answer, not even the honey. …
    without   One day there were no more ladders. The newspapers wrote that … Then a barber found the last one in a teapot. …
    stuck     A ladder and a clock were stuck in an elevator. "I can sway," said the ladder. "I can tick," said the clock. …

The plots are by hand (source: design). Who and what goes into them comes from the memory: who has to do with the words, what a thing
can be used as (`uses`), what one could ask about it (`ask`), and what would follow if it were gone (`whatif`). Each plot has its
places for a second and a third thing that was given and for something one does. What they leave is for `story` to put in.
"""

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from brain.calc.creative import phrases
from brain.calc.creative.forms import an, capital, doing
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.stage import countable, far, known, lookalikes, more, named, one, plain

MOVES = frozenset(named("moves"))


@dataclass(frozen=True)
class Stock:
    """What every story about the words can draw from."""
    memory: Memory
    given: Sequence[int]  # the words, whatever they are
    ties: Mapping[int, float]  # how much everybody has to do with them, 0 to 1
    tools: Sequence[int]  # things that are about where the words are, and can be used as something
    uses: Mapping[int, Sequence[tuple[int, float, float]]]  # what a thing could be used as, how sure that is and what it is worth
    asked: Mapping[int, Sequence[Made]]  # what a child could ask about it
    fears: Mapping[int, Sequence[Made]]  # what the thinker says would be if there were no more of it


@dataclass
class Scene:
    """Who and what one story has at hand, drawn anew for each."""
    stock: Stock
    rng: random.Random
    first: int  # the thing it is about
    how: str  # how that is: "huge", or nothing
    rest: list[int]  # the other things that were given
    deeds: list[str]  # what one does: "climb", "send letters"
    hero: int
    other: int
    place: str
    voice: str  # what can be heard of somebody: "snore"

    def an(self, i: int) -> str:
        return one(self.stock.memory, i)

    def its(self, name: str) -> str:
        """What the story is about, with how it is where it comes up first: "a huge umbrella", "huge umbrellas"."""
        return f"{self.how} {name}".strip()

    @property
    def a(self) -> str:
        name = self.its(self.name(self.first))
        return an(name) if self.is_(self.first, "one") else name

    def name(self, i: int) -> str:
        return self.stock.memory.texts[i]

    def is_(self, i: int, how: str) -> bool:
        return countable(self.stock.memory, i) == how

    def it(self, i: int) -> str:
        return "them" if self.is_(i, "many") else "it"

    def one_of(self, key: str) -> str:
        return self.rng.choice(named(key))

    def thing_of(self, key: str) -> int:
        return self.rng.choice(known(self.stock.memory, named(key)))

    def next(self) -> str | None:
        """The name of another thing that was given, as long as there is one."""
        return self.name(self.rest.pop()) if self.rest else None

    def deed(self) -> str | None:
        return self.deeds.pop() if self.deeds else None


@dataclass
class Told:
    before: list[str]
    after: list[str]
    parts: list[int] = field(default_factory=list)  # whom and what it is about but for the hero
    clues: dict[str, float] = field(default_factory=dict)

    def used(self, thing: int, use: tuple[int, float, float]) -> None:
        """Something is used as something else in it."""
        self.parts += [thing, use[0]]
        self.clues |= {"works": use[1], "new": use[2]}


def befalls(s: Scene) -> Told:
    """Somebody comes by a thing, something odd befalls it, and they get out of it by using yet another as what it is not made for."""
    memory, first, hero, rng = s.stock.memory, s.first, s.name(s.hero), s.rng
    a, the, many = s.a, s.name(first), s.is_(first, "many")
    some = s.its(more(memory, first))
    has, writes = ("have", "write") if many else ("has", "writes")
    openings = {
        "kept": f"{capital(s.an(s.hero))} kept {a} in {s.an(s.thing_of('hideouts'))}.",
        "banned": f"In the {s.place} nobody was allowed to have {a}, but {s.an(s.hero)} had {'one' if s.is_(first, 'one') else 'some'}.",
        "swallowed": f"{capital(s.an(s.hero))} opened {s.an(s.thing_of('hosts'))} and found {a} in it.",
        "sold": f"{capital(s.an(s.hero))} sold {some} by the pound, but only at night.",
        "inherited": f"{capital(s.an(s.hero))} inherited {a} from an aunt nobody had ever met.",
        "bet": f"{capital(s.an(s.hero))} had lost a bet and had to look after {a} for a year.",
        "shown": f"The museum had only one thing to show, {a}, and {s.an(s.hero)} guarded it day and night.",
        "washed up": f"The sea washed up {a}, and {s.an(s.hero)} took {s.it(first)} home.",
    }
    ends = {
        "hero in disguise": f"Only years later it came out that the {hero} had been {s.an(s.other)} in disguise.",
        "postcards": f"The {the} {has} lived in the {s.one_of('places')} ever since and {writes} a postcard every week.",
        "thing in disguise": f"Nobody ever found out that the {the} had been {s.an(s.other)} in disguise.",
        "never seen": f"The {hero} and the {the} were never seen again.",
        "still heard": f"But whoever walks by at midnight can still hear the {the} {s.voice}.",
        "medal": f"The {hero} got a medal for it and never took it off again.",
        "mayor": f"Today the {the} {'are' if many else 'is'} mayor of the town.",
    }
    opening, end = rng.choice(list(openings)), rng.choice(list(ends))
    told = Told([openings[opening]], [ends[end]], clues={opening: 1.0, end: 1.0})
    if s.rest:
        second = s.rest.pop()
        its = s.name(second)
        events = {
            "wakes": f"One night the {the} began to {s.voice}, so loud that even the {its} woke up.",
            "in love": f"One night the {the} fell in love with the {its} and began to {s.voice}.",
            "ran away": f"One night the {the} ran away with the {its}.",
            "asked": f"One night the {the} woke up the {its} and asked for {s.one_of('wishes')}.",
        }
        if plain(memory, second) and (like := lookalikes(memory, second)[:8]):
            events["turned"] = f"One night the {its} turned into {s.an(rng.choice(like))}, and the {the} began to {s.voice}."
        how = rng.choice(list(events))
        told.before.append(events[how])
        told.parts.append(second)
        told.clues[how] = 1.0
    else:
        told.before.append(f"One night the {the} began to {s.voice}.")
    if s.stock.tools:
        tool = rng.choice(s.stock.tools)
        use = rng.choice(s.stock.uses[tool])
        told.after.insert(0, f"In the end the {hero} took {s.an(tool)}, used {s.it(tool)} as {s.an(use[0])}, and all was quiet.")
        told.used(tool, use)
    return told


def gone(s: Scene) -> Told:
    """All of it has disappeared, and somebody finds out who needs it as what."""
    memory, first, hero, other = s.stock.memory, s.first, s.name(s.hero), s.name(s.other)
    were, them = ("was", "it") if s.is_(first, "mass") else ("were", "them")
    told = Told([f"One morning all the {s.its(more(memory, first))} in the {s.place} {were} gone."], [], [s.other], {"stranger": s.stock.ties[s.other]})
    if (second := s.next()) is not None:
        told.before.append(f"{capital(s.an(s.hero))} questioned the {second} first, but the {second} had been {doing(s.voice)} all night.")
    else:
        told.before.append(f"{capital(s.an(s.hero))} looked for {them} everywhere.")
    if (third := s.next()) is not None:
        told.before.append(f"The {third} had seen everything, but wanted {s.one_of('wishes')} for telling.")
    if (deed := s.deed()) is not None:
        told.after.append(f"In the end the {hero} found {them} with {s.an(s.other)}, who could not {deed} without {them}.")
        told.clues["deed"] = 1.0
    elif (uses := s.stock.uses.get(first)):
        use = s.rng.choice(uses)
        as_what = s.an(use[0]) if were == "was" else more(memory, use[0])
        told.after.append(f"In the end the {hero} found {them} with {s.an(s.other)}, who was using {them} as {as_what}.")
        told.used(first, use)
    else:
        told.after.append(f"In the end the {hero} found {them} with {s.an(s.other)}, who was teaching {them} to {s.voice}.")
    told.after.append(s.rng.choice((f"Nobody had the heart to take {them} back.", f"The {hero} promised not to tell anybody, and never did.", f"Since then the {other} has been the richest one in the {s.place}.")))
    return told


def tired(s: Scene) -> Told | None:
    """It wants to be something else, is laughed at, and becomes it."""
    if s.is_(s.first, "many"):
        return None
    the, deed = s.name(s.first), s.deed()
    trade, _, what = s.one_of("dreams").partition(" ")
    if (dream := s.stock.memory.ids.get(trade)) is None:
        return None
    second, third, what = s.next(), s.next(), doing(deed) if deed else what
    told = Told([f"There was once {s.a} that was tired of being {s.an(s.first)}.", f"It wanted to be {s.an(dream)}.",
                 f"Every night it practiced {what}, and {f'the {second}' if second else 'everybody'} laughed at it."], [], [dream], {"dream": far(s.stock.memory, dream, (s.first,)), "deed": float(deed is not None)})
    if third is not None:
        told.before.append(f"Only the {third} believed in it.")
    told.after = [s.rng.choice((f"Then the only {trade} in the {s.place} caught the flu, and the {the} took over.", f"Then the only {trade} in the {s.place} ran away with a circus, and the {the} took over.")),
                  f"Today it is the best {trade} for miles around, and {f'the {second} has asked' if second else 'people ask'} it for an autograph."]
    return told


def strange(s: Scene) -> Told | None:
    """Nobody knows what it is for."""
    uses = s.stock.uses.get(s.first, ())
    if len(uses) < 2 or not s.is_(s.first, "one"):
        return None
    one_, two = s.rng.sample(uses, 2)
    told = Told([f"Nobody in the {s.place} had ever seen {s.a}.", f"When {s.an(s.hero)} brought one, some used it as {s.an(one_[0])} and others as {s.an(two[0])}."], [], [s.other])
    if (deed := s.deed()) is not None:
        told.before.append(f"{capital(s.an(s.rng.choice(list(s.stock.ties))))} even tried to {deed} with it.")
        told.clues["deed"] = 1.0
    if (second := s.next()) is not None:
        told.before.append(f"The {second} knew what it was really for, but nobody asked the {second}.")
    if (third := s.next()) is not None:
        told.before.append(f"The {third} got jealous and moved away.")
    told.after = [f"One day {s.an(s.other)} came by and explained it, but by then nobody wanted to know."]
    told.used(s.first, one_)
    told.parts.append(two[0])
    told.clues["works too"] = two[1]
    return told


def wish(s: Scene) -> Told:
    """Somebody wants it, somebody has it, and that has its price."""
    the, hero = s.name(s.first), s.name(s.hero)
    told = Told([f"{capital(s.an(s.hero))} wanted nothing in the world but {s.a}."], [], [s.other], {"stranger": s.stock.ties[s.other]})
    price = s.an(s.rest.pop()) if s.rest else s.one_of("wishes")
    told.before.append(f"{capital(s.an(s.other))} had {'one' if s.is_(s.first, 'one') else 'some'}, but would only give {s.it(s.first)} away for {price}.")
    if (third := s.next()) is not None:
        told.before.append(f"So the {hero} had to sell the {third}.")
    if (deed := s.deed()) is not None:
        told.before.append(f"And first the {hero} had to learn to {deed}.")
        told.clues["deed"] = 1.0
    if (uses := s.stock.uses.get(s.first)):
        use = s.rng.choice(uses)
        told.after.append(f"At last the {hero} got the {the}, used {s.it(s.first)} as {s.an(use[0])} and lived happily ever after.")
        told.used(s.first, use)
    else:
        told.after.append(f"At last the {hero} got the {the}, but by the next morning {'they were' if s.is_(s.first, 'many') else 'it was'} gone.")
    return told


def contest(s: Scene) -> Told | None:
    """Who has the best one."""
    memory, the = s.stock.memory, s.name(s.first)
    stuff = s.one_of("made_of")
    i = memory.ids.get(stuff)
    if not s.is_(s.first, "one") or i is None or i in memory.out("made", s.first):
        return None
    deed = s.deed()
    told = Told([f"Every year the {s.place} holds a contest for the best {s.its(the)}.", f"This year {s.an(s.hero)} came with one made of {stuff}{f' that could even {deed}' if deed else ''}."], [], [i],
                {"stuff": far(memory, i, (s.first,)), "deed": float(deed is not None)})
    if (second := s.next()) is not None:
        told.before.append(f"The {second} was so moved that it began to {s.voice}.")
    if (third := s.next()) is not None:
        told.before.append(f"The {third} called it cheating.")
    told.after = [f"It won first prize, but by then the {s.name(s.hero)} had eaten half of it." if stuff in named("eaten") else "It won first prize, and since then everybody wants one like it."]
    return told


def question(s: Scene) -> Told | None:
    """What a child wants to know."""
    if not (asked := s.stock.asked.get(s.first)):
        return None
    ask, hero = s.rng.choice(asked), s.name(s.hero)
    if (deed := s.deed()) is not None:
        ask = Made(f"can {s.a} {deed}?", "deed", (), 0.3)
    told = Told([f'A child in the {s.place} asked: "{capital(ask.text)}"', f"Nobody knew the answer, not even {f'the {second}' if (second := s.next()) else s.an(s.other)}.",
                 f"So {s.an(s.hero)} sat down next to {s.a} and watched {s.it(s.first)} all night."], [], list(ask.parts), {ask.way: 1.0})
    if (third := s.next()) is not None:
        told.before.append(f"Toward morning the {third} came by and whispered something in the {hero}'s ear.")
    told.after = [s.rng.choice((f"When the sun came up, the {s.name(s.first)} asked the {hero} the same question.", f"The {hero} has known the answer ever since, but tells nobody."))]
    return told


def without(s: Scene) -> Told | None:
    """One day there is no more of it."""
    memory, first = s.stock.memory, s.first
    fears = s.stock.fears.get(first, ())
    if len({f.way for f in fears}) < 2:
        return None
    one_ = s.rng.choice(fears)
    two = s.rng.choice([f for f in fears if f.way != one_.way])
    told = Told([f"One day there {'was' if s.is_(first, 'mass') else 'were'} no more {s.its(more(memory, first))}.", f"The newspapers wrote that {one_.text}.",
                 f"{f'The {second}' if (second := s.next()) else 'The mayor'} was afraid that {two.text}."], [], [*one_.parts, *two.parts], {"feared": min(phrases.weighed(memory, "whatif", "sense", f, phrases.forms(memory.texts[first])) for f in (one_, two))})
    if (deed := s.deed()) is not None:
        told.before.append(f"And who would ever {deed} again?")
        told.clues["deed"] = 1.0
    told.after = [f"Then {s.an(s.hero)} found the last {'one' if s.is_(first, 'one') else 'of it' if s.is_(first, 'mass') else 'pair'} in {s.an(s.thing_of('hideouts'))}."]
    third = s.next()
    told.after.append(f"Now it has a room of its own in the museum, and {f'the {third}' if third else s.an(s.other)} guards it day and night.")
    return told


def stuck(s: Scene) -> Told | None:
    """Two things meet that have nothing to say to each other."""
    if not s.rest:
        return None
    memory, first, second = s.stock.memory, s.first, s.rest.pop()

    def can(i: int) -> tuple[str, float]:
        able = [(w, act) for act, w in memory.deeds("does", s.name(i)).items() if act in MOVES]
        w, act = max(able, default=(0.0, s.one_of("heard")))
        return act, min(1.0, w / 5)

    (mine, sure), (its, sure_too) = can(first), can(second)
    if mine == its:
        return None
    told = Told([f"{capital(s.a)} and {s.an(second)} were stuck in {s.one_of('trapped')}.", f'"I can {mine}," said the {s.name(first)}. "I can {its}," said the {s.name(second)}.'], [], [second],
                {"able": min(sure, sure_too)})
    if (third := s.next()) is not None:
        told.before.append(f"The {third}, who had pushed all the buttons, looked at the floor.")
    if (deed := s.deed()) is not None:
        told.before.append(f"There was nothing to do but {deed}.")
        told.clues["deed"] = 1.0
    told.after = [f"By midnight they had {s.one_of('founded')}.", f"When {s.an(s.hero)} finally got the door open, nobody wanted to leave."]
    return told


PLOTS = (befalls, gone, tired, strange, wish, contest, question, without, stuck)
