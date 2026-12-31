"""One process for every kind of creative thinking: search, judge, value, switch, over and over.

    search   some things come to mind along one way, the stronger their link the likelier
    judge    each is weighed; what does not work is dropped for good
    value    the best of the rest is said
    switch   a turn that brought no more than the turns so far did on average was the last one along its way

The rule for switching is how people leave a patch of their memory (marginal value theorem; Hills, Jones and Todd 2012).
A patch runs dry: what one has said or thrown out keeps coming to mind and takes its turn for nothing (`Task.dry`). Who
cannot leave it soon says little, and nothing that is hard to think of. Where it is known how often people take each way,
chance picks the next one, be it the same again (`Task.often`). In people's lists two uses in a row came by one way in 39 of
100 cases, where 24 would be chance; with the ways in turn it is 29 and 25 (docs/bench/creativity.md).
With every switch search spreads out from the strongest links, as the brain looks farther afield when a task pays less
(Aston-Jones and Cohen 2005). That is why people's first ideas are much alike and later ones are more original, in those
who shift well (Wang et al. 2017). Before anything was found nothing pays less, so there search keeps to the strongest
links, as people do who look for the one word that goes with three others (docs/bench/creativity.md).

Two things carry over from one turn to the next. What is like something already said counts less, and what just
came to mind pulls what goes with it: in people's lists a word brings the very next one five times as often as
chance and has no hold on the one after (4,286 people naming ten words).

The four numbers of `Mind` are what differs between two people or two moods, and people have memories of their own: what one
thinks of at once comes late to the next. Where to look and what an idea is worth comes from the task (`uses`, `like`, `link`,
`apart`, `free`). Where worth is a matter of taste nobody judges quite like the next: chance moves everyone's opinion of a
thing, once and for good. Time is counted in turns, and a turn takes everybody equally long: a mind with more reach gets more
to choose from in the same time.
"""

import math
import random
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace

Field = Mapping[int, float]  # things and how strongly they come to mind
PULL = 38.0  # how much more easily something comes to mind when everyone says it after the thing before, one word after another
WIDER = 0.22  # how fast search spreads out from the strongest links, switch by switch once something was found
ROOT = 0.75  # how fast strength grows with the counts, 1 being as fast as they do
TASTE = 1.0  # how far people are apart in what they think of a thing, on the scale of `soft` (docs/bench/creativity.md)
BARS = tuple(n / 20 for n in range(19, 0, -1))  # how sure who is choosy wants to be, first of all


@dataclass(frozen=True)
class Mind:
    gain: float = 1.0  # how closely search follows the strongest links at first; 0 is aimless
    reach: int = 5  # how many things come to mind in one turn
    strict: float = 0.5  # how well an idea has to work to be said, 0 to 1
    hold: float = 0.5  # how much less something counts when it is just like what was said
    own: Field | None = None  # how much more easily each thing comes to this mind than to others, along every way
    choice: float = 0.0  # how much an idea has to be worth to be said, 0 to 1, where that is not how well it works


IDEAL = {  # the thinker: all the time in the world and everything weighed; how sure one must be differs with what is judged
    "uses": Mind(reach=10**9, strict=0.54, hold=0.5),  # for uses and for all that is said in sentences this is the least; `choosy` asks for more
    "instead": Mind(reach=10**9, strict=0.3, hold=0.5),  # for some things there is little that would do in their place
    "link": Mind(reach=10**9, strict=0.0, hold=0.0),
    "apart": Mind(reach=10**9, strict=0.0, hold=0.5),
    "like": Mind(reach=10**9, strict=0.65, hold=0.5),
    "so": Mind(reach=10**9, strict=0.5, hold=0.5),
    "next": Mind(reach=10**9, strict=0.5, hold=0.5),
    "whatif": Mind(reach=10**9, strict=0.5, hold=0.5),
    "ask": Mind(reach=10**9, strict=0.5, hold=0.5),
    "why": Mind(reach=10**9, strict=0.5, hold=0.5),
    "improve": Mind(reach=10**9, strict=0.5, hold=0.5),
    "poem": Mind(reach=10**9, strict=0.5, hold=0.5),
    "story": Mind(reach=10**9, strict=0.5, hold=0.5),
    "solve": Mind(reach=10**9, strict=0.5, hold=0.5),
    "combine": Mind(reach=10**9, strict=0.5, hold=0.5),
    "title": Mind(reach=10**9, strict=0.5, hold=0.5),
    "research": Mind(reach=10**9, strict=0.5, hold=0.5),
    "experiment": Mind(reach=10**9, strict=0.5, hold=0.5),
    "bright": Mind(reach=10**9, strict=0.5, hold=0.5),
    "feeling": Mind(reach=10**9, strict=0.5, hold=0.5),
    "feelings": Mind(reach=10**9, strict=0.5, hold=0.5),
    "feels": Mind(reach=10**9, strict=0.5, hold=0.5),
    "evoke": Mind(reach=10**9, strict=0.5, hold=0.5),
    "nick": Mind(reach=10**9, strict=0.5, hold=0.5),
    "draw": Mind(reach=10**9, strict=0.5, hold=0.5),
    "tune": Mind(reach=10**9, strict=0.7, hold=0.5),
}


@dataclass(frozen=True)
class Task:
    ways: Mapping[str, Field]  # where to look
    worth: Callable[[int], float]  # what a thing is worth, 0 to 1
    like: Callable[[int, int], float]  # how much two things are one idea, 0 to 1
    leads: Callable[[int], Field] = lambda thing: {}  # what a thing makes people think of, shares of people
    works: Callable[[int], float] | None = None  # how well a thing works, 0 to 1, where that is not all it is worth
    taste: float = 0.0  # how far people are apart in both; 0 where one thing is right for everybody
    pull: float | None = None  # how strongly what just came to mind pulls what goes with it, where that is not PULL
    often: Mapping[str, float] | None = None  # how often people take each way; where nobody counted, the ways take turns
    dry: bool = False  # what was said or thrown out keeps coming to mind, so that a way runs dry
    worn: Callable[[int, int], float] | None = None  # how much one is used up by the other, each time anew, where that lessens its worth and not how well it works
    adds: bool = False  # what is a little like many things said is as stale as what is very like one; else only the likest counts


@dataclass(frozen=True)
class Find:
    time: int  # the turn, from 1
    way: str
    word: int
    worth: float
    said: bool


def strength(counts: Sequence[float], alike: float, pull: float, weights: Sequence[float] = ()) -> float:
    """How strongly something comes to mind. Every cue multiplies what the others say (Hills, Jones and Todd 2012). The counts
    do so by their geometric mean, or each by the power given for it, less and less the larger they are. How alike it is to
    what one thinks about, in meaning or in looks, does so by its pull, the most half way between unrelated and the same."""
    counted = math.prod(n**w for n, w in zip(counts, weights, strict=True)) if weights else math.prod(counts) ** (ROOT / len(counts))
    return counted * math.exp(pull * alike * (1.0 - alike))


def draw(field: Field, n: int, gain: float, rng: random.Random | None) -> list[int]:
    """Up to `n` different things of the field, each by its strength to the power of gain. Without `rng` the strongest."""
    if rng is None:
        return sorted(field, key=lambda w: (-field[w], w))[:n]
    # the n largest of u ** (1 / weight) are a weighted draw without return (Efraimidis and Spirakis 2006), here twice in logarithm
    keys = {w: gain * math.log(s) - math.log(-math.log(rng.random() or 1e-300)) for w, s in field.items()}
    return sorted(keys, key=lambda w: (-keys[w], w))[:n]


def think(
    task: Task,
    mind: Mind,
    time: float = math.inf,
    rng: random.Random | None = None,
    enough: int | None = None,
    cut: Collection[str] = (),
    held: Collection[int] = (),
    rest: float = math.inf,
) -> list[Find]:
    """Everything that was judged, in order, in at most `time` turns.

    `cut` names what is missing: "judge" (all works, all is worth the same), "value" (the first that works is said, not the best), "switch"
    (the next turn goes on the same way and nothing said is held down) or a way. `held` are things somebody put in
    one's head: until a break after `rest` turns they and what goes with them keep coming to mind, also when they are
    no good.
    """
    left = {name: {w: s for w, s in field.items() if s > 0} for name, field in task.ways.items() if name not in cut}
    if mind.own is not None:
        left = {name: {w: s * mind.own[w] for w, s in field.items()} for name, field in left.items()}
    names = list(left)
    hold = 0.0 if "switch" in cut else mind.hold
    works = task.works or task.worth
    said: list[int] = []
    close: dict[int, float] = {}  # how like something said a thing is, kept up to date for the things judged so far
    weighed: dict[int, tuple[float, float]] = {}  # how well it works, what it is worth
    out: list[Find] = []
    done: set[int] = set()  # what comes to mind again for nothing
    last: int | None = None
    name = None  # the way it goes along
    now, turn, wide = 0, 0, 0
    paid = 0.0  # what all turns brought together
    while names and now < time and (enough is None or len(said) < enough):
        if name is None:
            by_chance = rng is not None and task.often
            name = rng.choices(names, [task.often[n] for n in names])[0] if by_chance else names[turn % len(names)]
        field = left[name]
        if not field or done.issuperset(field):
            names.remove(name)
            name = None
            continue
        stuck = held if now < rest else ()
        if rng is not None:
            pull = dict.fromkeys(stuck, 1.0)
            for thing in ((last,) if last else ()) + tuple(stuck):
                for w, share in task.leads(thing).items():
                    pull[w] = pull.get(w, 0.0) + share
            field = field | {w: field[w] * (1.0 + (PULL if task.pull is None else task.pull) * p) for w, p in pull.items() if w in field}
        now += 1
        batch = [w for w in draw(field, mind.reach, mind.gain * (1 + wide) ** -WIDER, rng) if w not in done]
        for w in batch:
            if w not in weighed:
                own = rng.gauss(0.0, task.taste) if rng is not None and task.taste else 0.0
                weighed[w] = (1.0, 1.0) if "judge" in cut else (moved(works(w), own), moved(task.worth(w), own))
                close[w] = 1.0 - math.prod(1.0 - task.like(w, s) for s in said) if task.adds else max((task.like(w, s) for s in said), default=0.0)
        fresh = {w: 1.0 - hold * close[w] for w in batch}
        value = {w: weighed[w][1] * (math.prod(1.0 - hold * task.worn(w, s) for s in said) if task.worn else fresh[w]) for w in batch}
        good = [w for w in batch if weighed[w][0] * fresh[w] >= mind.strict and weighed[w][1] * fresh[w] >= mind.choice]
        if batch:
            last = good[0] if good and "value" in cut else max(good or batch, key=value.__getitem__)  # of equals the first
        for w in batch:
            keep = w == last and last in good
            if keep or (w not in good and w not in stuck):
                out.append(Find(now, name, w, value[w], keep))
                if task.dry and rng is not None:
                    done.add(w)
                else:
                    for other in left.values():
                        other.pop(w, None)
        if last in good:
            said.append(last)
            for w in close:
                near = task.like(w, last)
                close[w] = 1.0 - (1.0 - close[w]) * (1.0 - near) if task.adds else max(close[w], near)
        got = value[last] if last in good else 0.0
        paid += got
        if "switch" not in cut and got <= paid / now:
            name = None
            turn += 1
            wide += paid > 0
    return out


def choosy(task: Task, mind: Mind, enough: int, time: float = math.inf, cut: Collection[str] = (), bars: Sequence[float] = BARS) -> list[Find]:
    """The most that ideas can be worth and still be as many as are wanted, and none that works less than this mind asks for. Who wants few can
    wait for the good ones (source: design)."""
    worth = sorted(map(task.worth, {w for field in task.ways.values() for w in field}), reverse=True)
    most = 1.0 if "judge" in cut else (worth[enough - 1 : enough] or [0.0])[0]  # any more, and there are too few
    for bar in bars:
        if bar <= most and (task.works or mind.strict < bar):  # where it is worth what it works, what does not work is not worth it either
            found = think(task, replace(mind, choice=bar), time, None, enough, cut)
            if sum(f.said for f in found) >= enough:
                return found
    return think(task, mind, time, None, enough, cut)


def filled(time: int, blank: float, rng: random.Random | None) -> int:
    """How many of `time` turns bring anything when the share `blank` of them, by chance or evenly, brings nothing. An empty
    turn takes time and tells nothing, so a weak search is the whole one with less time."""
    return sum(rng.random() >= blank for _ in range(time)) if rng else time - int(time * blank + 0.5)


def soft(x: float) -> float:
    """Any number squeezed between 0 and 1."""
    return 1.0 / (1.0 + math.exp(-max(-60.0, min(60.0, x))))


def moved(part: float, by: float) -> float:
    """A number between 0 and 1, moved on the scale of `soft`."""
    return soft(math.log(max(part, 1e-9) / max(1.0 - part, 1e-9)) + by) if by else part
