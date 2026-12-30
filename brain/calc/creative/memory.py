"""The memory creative thinking searches, read from the file `tools/build_creative.py` makes from public word sources.

Reading only. Everything that thinks takes a `Memory` and returns values; nothing here is changed by thinking.
"""

import array
import json
import math
import sqlite3
from collections.abc import Callable, Iterable
from functools import cached_property, lru_cache
from pathlib import Path

from brain.calc.creative.words import GRAMMAR, singulars

SCHEMA = """
create table word (id integer primary key, text text unique, noun real, cat integer, freq real, conc real, vec blob);
create table look (word integer primary key, vec blob);
create table edge (kind text, a integer, b integer, w real, primary key (kind, a, b)) without rowid;
create table use (word integer, text text, source text);
create table ko (text text, pos text, level integer, sense integer, en text, gloss_en text, gloss_ko text, english text);
create table name (word integer primary key, ko text);
create table thing (word integer primary key, size real, rare real, easy real, popular real);
create table job (word integer primary key, length real);
create table served (source text, thing integer, use integer, n integer, primary key (source, thing, use)) without rowid;
create table skill (action text primary key, vec blob, spread real);
create table deed (kind text, a text, b text, w real, primary key (kind, a, b)) without rowid;
create table tried (thing integer, use integer, odds real, primary key (thing, use)) without rowid;
create table about (key text primary key, value text);
"""
INDEX = """
create index edge_b on edge (kind, b);
create index use_word on use (word);
create index served_use on served (source, use, thing, n);
create index ko_text on ko (text);
create index ko_en on ko (en);
"""

LAYOUT = 14  # goes up when the tables or what stands in them change, so that an older file is told from a new one
Vector = list[float]
SOLID = 3.5  # from here on, on a scale of 5, people call a word something one can see or touch
MADE, ATTRIBUTE, PERSON = 6, 7, 18  # WordNet's fields of nouns for things people made, for colours, sizes and the like, and for people
FEW = 5.0  # added to the length of a row, so that two things with one use in common are not the same


def blob(v: Iterable[float]) -> bytes:
    return array.array("f", v).tobytes()


def numbers(b: bytes) -> Vector:
    return list(array.array("f", b))


def unit(v: Vector) -> Vector | None:
    size = math.sqrt(math.sumprod(v, v))
    return [x / size for x in v] if size > 0 else None


class Memory:
    def __init__(self, path: Path | str):
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(path)
        self.db = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, check_same_thread=False)
        self.ids: dict[str, int] = {}
        self.texts: dict[int, str] = {}
        self.noun: dict[int, float] = {}
        self.cat: dict[int, int] = {}
        self.freq: dict[int, float] = {}
        self.conc: dict[int, float] = {}
        for i, text, *known in self.db.execute("select id, text, noun, cat, freq, conc from word"):
            self.ids[text], self.texts[i] = i, text
            self.noun[i], self.cat[i], self.freq[i], self.conc[i] = known
        self.things: dict[int, float] = {}  # what an object could stand in for, with the size of what one can do with it
        self.rare: dict[int, float] = {}  # the fewer things served as it the more it tells
        self.easy: dict[int, float] = {}  # how easily anything does as it: 0 is the average thing, 1 a standard deviation above it
        self.popular: dict[int, float] = {}  # in how many sentences of people anything at all is likened to it
        for i, *known in self.db.execute("select word, size, rare, easy, popular from thing"):
            self.things[i], self.rare[i], self.easy[i], self.popular[i] = known
        self.length = dict(self.db.execute("select word, length from job"))  # of the row of what each object served as
        self.skills: dict[str, Vector] = {}
        self.spread: dict[str, float] = {}
        for action, v, spread in self.db.execute("select action, vec, spread from skill order by action"):
            self.skills[action], self.spread[action] = numbers(v), spread
        self.about = {k: json.loads(v) for k, v in self.db.execute("select key, value from about")}
        seen = self.db.execute("select vec from look limit 1").fetchone()
        self.nothing = [0.0] * len(self.about.get("middle", ())), [0.0] * len(numbers(seen[0]) if seen else ())  # no meaning, no looks
        self.out = lru_cache(maxsize=65536)(self._out)
        self.into = lru_cache(maxsize=65536)(self._into)
        self.vector = lru_cache(maxsize=65536)(self._vector)
        self.look = lru_cache(maxsize=65536)(self._look)
        self.whole = lru_cache(maxsize=65536)(self._whole)
        self.uses = lru_cache(maxsize=8192)(self._uses)
        self.served = lru_cache(maxsize=65536)(self._served)
        self.jobs = lru_cache(maxsize=256)(self._jobs)
        self.doing = lru_cache(maxsize=256)(self._doing)
        self.deeds = lru_cache(maxsize=16384)(self._deeds)
        self.tried = lru_cache(maxsize=4096)(self._tried)

    def find(self, text: str) -> int | None:
        """The word's id. What the memory does not have as it is written is looked up without its spaces, then as a plural."""
        text = " ".join(text.lower().split())
        for t in (text, text.replace(" ", ""), *singulars(text)):
            if t in self.ids:
                return self.ids[t]
        return None

    def _out(self, kind: str, a: int) -> dict[int, float]:
        return dict(self.db.execute("select b, w from edge where kind = ? and a = ?", (kind, a)))

    def _into(self, kind: str, b: int) -> dict[int, float]:
        # named, since the planner would rather read every edge of the kind, some 200 times as slow
        return dict(self.db.execute("select a, w from edge indexed by edge_b where kind = ? and b = ?", (kind, b)))

    def _vector(self, i: int) -> Vector | None:
        """The word's meaning as a unit vector, or None when it has none."""
        got = self.db.execute("select vec from word where id = ?", (i,)).fetchone()[0]
        return None if got is None else numbers(got)

    def _look(self, i: int) -> Vector | None:
        """What its pictures look like as a unit vector, or None when that is not known."""
        got = self.db.execute("select vec from look where word = ?", (i,)).fetchone()
        return numbers(got[0]) if got else None

    def _whole(self, i: int) -> Vector:
        return self.joined(self.vector(i), self.look(i))

    def joined(self, meaning: Vector | None, look: Vector | None) -> Vector:
        """What something means and, behind it, what it looks like. What is not known counts for nothing."""
        return (meaning or self.nothing[0]) + (look or self.nothing[1])

    def _uses(self, i: int) -> tuple[str, ...]:
        return tuple(t for t, in self.db.execute("select distinct text from use where word = ?", (i,)))

    def near(self, a: int, b: int) -> float:
        """Cosine of two meanings, 0 when one is missing."""
        x, y = self.vector(a), self.vector(b)
        return 0.0 if x is None or y is None else math.sumprod(x, y)

    def looks(self, a: int, b: int) -> float | None:
        """Cosine of two looks, None when one is not known."""
        x, y = self.look(a), self.look(b)
        return None if x is None or y is None else math.sumprod(x, y)

    def phrase(self, words: Iterable[str], skip: Iterable[str] = (), known: Callable[[int], Vector | None] | None = None) -> Vector | None:
        """The meaning of several words as one unit vector, or something else that is known of each. Frequent words count less."""
        skip, known = set(skip), known or self.vector
        parts = []
        for w in words:
            if w in GRAMMAR or w in skip or (i := self.find(w)) is None or (v := known(i)) is None:
                continue
            share = 1 / (1 + 10 ** (self.freq[i] - 4))
            parts.append([share * x for x in v])
        return unit([math.fsum(x) for x in zip(*parts)]) if parts else None

    def profile(self, v: Vector) -> Vector:
        """What one can do with a thing of this meaning, one number per action, 0 is average."""
        shifted = [a - b for a, b in zip(v, self.about["middle"])]
        return [math.sumprod(w, shifted) for w in self.skills.values()]

    def _doing(self, i: int) -> Callable[[Vector, float], float]:
        """A function (meaning, size of its profile) that says how much it allows the same actions, -1 to 1."""
        v = self.vector(i)
        if v is None or not self.skills:
            return lambda other, size: 0.0
        mine = self.profile(v)
        length = math.sqrt(math.sumprod(mine, mine)) or 1.0
        pull = [math.sumprod(mine, column) / length for column in zip(*self.skills.values())]
        rest = math.sumprod(pull, self.about["middle"])
        return lambda other, size: (math.sumprod(pull, other) - rest) / size if size else 0.0

    @cached_property
    def korean(self) -> dict[int, str]:
        return dict(self.db.execute("select word, ko from name"))

    @cached_property
    def served_by(self) -> dict[str, tuple[int, ...]]:
        """The objects each source knows a use of: "people" would turn them into something, "text" says what they served as."""
        out: dict[str, tuple[int, ...]] = {}
        for source in ("people", "text"):
            rows = self.db.execute("select distinct thing from served where source = ? order by thing", (source,))
            out[source] = tuple(i for i, in rows if self.vector(i))
        return out

    @cached_property
    def topics(self) -> tuple[int, ...]:
        """Everything texts liken to something."""
        return tuple(i for i, in self.db.execute("select distinct a from edge where kind = 'sim' order by a") if self.vector(i))

    @cached_property
    def needful(self) -> tuple[int, ...]:
        """What people say they need for something."""
        return tuple(i for a, in self.db.execute("select distinct a from deed where kind = 'needs' order by a") if (i := self.ids.get(a)) is not None)

    def _served(self, source: str, thing: int) -> dict[int, int]:
        """What the object served as, with the number of texts or of people's answers that say so."""
        return dict(self.db.execute("select use, n from served where source = ? and thing = ?", (source, thing)))

    def _deeds(self, kind: str, of: str) -> dict[str, float]:
        """What texts tell of who does what to what, the most telling first (`tools/count_deeds.py` names the kinds): how much more
        often than chance, as a natural logarithm that counts less where few texts say so."""
        return dict(self.db.execute("select b, w from deed where kind = ? and a = ? order by w desc, b", (kind, of)))

    def _tried(self, thing: int) -> dict[int, float]:
        """Of a common object it is known by heart what it does as and what it does not do as, in odds on the scale of the judge."""
        return dict(self.db.execute("select use, odds from tried where thing = ?", (thing,)))

    def _jobs(self, thing: int) -> dict[int, float]:
        """How far others did the same jobs, 0 to 1: brick and book both held doors open. What nearly everything
        served as tells little, and what few texts speak of is alike to nothing."""
        out: dict[int, float] = {}
        for use, n in self.served("text", thing).items():
            weight = math.log1p(n) * self.rare[use] ** 2
            for other, k in self.db.execute("select thing, n from served where source = 'text' and use = ?", (use,)):
                out[other] = out.get(other, 0.0) + weight * math.log1p(k)
        mine = FEW + self.length.get(thing, 0.0)
        return {other: s / mine / (FEW + self.length[other]) for other, s in out.items()}

    @cached_property
    def reminders(self) -> dict[int, float]:
        """How strongly other words make people think of each word, summed up. In the lists of people it tells better
        than its frequency how easily a word comes to mind on its own."""
        return dict(self.db.execute("select b, sum(w) from edge where kind = 'assoc' group by b"))

    @cached_property
    def turned(self) -> dict[int, int]:
        """Answers of people that turn anything at all into the thing."""
        return dict(self.db.execute("select use, sum(n) from served where source = 'people' group by use"))

    @cached_property
    def compared(self) -> float:
        """How many times texts say of anything that it is so and so."""
        return self.db.execute("select total(w) from edge where kind = 'as'").fetchone()[0]

    def reach(self, v: Vector) -> float:
        """The size of what one can do with a thing of this meaning."""
        p = self.profile(v)
        return math.sqrt(math.sumprod(p, p))

    def alike(self, i: int, v: Vector) -> float:
        """How much a thing of meaning `v` allows the same actions as word `i`, -1 to 1."""
        return self.doing(i)(v, self.reach(v))

    def fits(self, i: int, thing: int) -> float:
        """How much the thing allows the same actions as word `i`, -1 to 1, 0 when its meaning is not known."""
        v = self.vector(thing)
        return self.doing(i)(v, self.things.get(thing) or self.reach(v)) if v else 0.0
