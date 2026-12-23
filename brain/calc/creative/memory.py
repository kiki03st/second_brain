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
create table edge (kind text, a integer, b integer, w real, primary key (kind, a, b)) without rowid;
create table use (word integer, text text, source text);
create table ko (text text, pos text, level integer, sense integer, en text, gloss_en text, gloss_ko text, english text);
create table thing (word integer primary key, size real);
create table turned (thing integer, object text, n integer, rating real);
create table skill (action text primary key, vec blob, spread real);
create table about (key text primary key, value text);
"""
INDEX = """
create index edge_b on edge (kind, b);
create index use_word on use (word);
create index ko_text on ko (text);
create index ko_en on ko (en);
"""

Vector = list[float]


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
        self.db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
        self.ids: dict[str, int] = {}
        self.texts: dict[int, str] = {}
        self.noun: dict[int, float] = {}
        self.cat: dict[int, int] = {}
        self.freq: dict[int, float] = {}
        self.conc: dict[int, float] = {}
        for i, text, *known in self.db.execute("select id, text, noun, cat, freq, conc from word"):
            self.ids[text], self.texts[i] = i, text
            self.noun[i], self.cat[i], self.freq[i], self.conc[i] = known
        self.things: dict[int, float] = dict(self.db.execute("select word, size from thing"))
        self.turned: dict[int, dict[str, tuple[int, float]]] = {}
        for thing, object, n, rating in self.db.execute("select thing, object, n, rating from turned"):
            self.turned.setdefault(thing, {})[object] = n, rating
        self.objects = sorted({o for seen in self.turned.values() for o in seen})
        self.skills: dict[str, Vector] = {}
        self.spread: dict[str, float] = {}
        for action, v, spread in self.db.execute("select action, vec, spread from skill order by action"):
            self.skills[action], self.spread[action] = numbers(v), spread
        self.about = {k: json.loads(v) for k, v in self.db.execute("select key, value from about")}
        self.out = lru_cache(maxsize=65536)(self._out)
        self.into = lru_cache(maxsize=65536)(self._into)
        self.vector = lru_cache(maxsize=65536)(self._vector)
        self.uses = lru_cache(maxsize=8192)(self._uses)
        self.doing = lru_cache(maxsize=256)(self._doing)
        self.body = lru_cache(maxsize=65536)(self._body)

    def find(self, text: str) -> int | None:
        """The word's id. "paper clip" and "paperclip" find each other, "forks" finds "fork"."""
        text = " ".join(text.lower().split())
        for t in (text, text.replace(" ", ""), *singulars(text)):
            if t in self.ids:
                return self.ids[t]
        return None

    def _out(self, kind: str, a: int) -> dict[int, float]:
        return dict(self.db.execute("select b, w from edge where kind = ? and a = ?", (kind, a)))

    def _into(self, kind: str, b: int) -> dict[int, float]:
        return dict(self.db.execute("select a, w from edge where kind = ? and b = ?", (kind, b)))

    def _vector(self, i: int) -> Vector | None:
        """The word's meaning as a unit vector, or None when it has none."""
        got = self.db.execute("select vec from word where id = ?", (i,)).fetchone()[0]
        return None if got is None else numbers(got)

    def _uses(self, i: int) -> tuple[str, ...]:
        return tuple(t for t, in self.db.execute("select distinct text from use where word = ?", (i,)))

    def near(self, a: int, b: int) -> float:
        """Cosine of two meanings, 0 when one is missing."""
        x, y = self.vector(a), self.vector(b)
        return 0.0 if x is None or y is None else math.sumprod(x, y)

    def phrase(self, words: Iterable[str], skip: Iterable[str] = ()) -> Vector | None:
        """The meaning of several words as one unit vector. Frequent words count less."""
        skip = set(skip)
        parts = []
        for w in words:
            if w in GRAMMAR or w in skip or (i := self.find(w)) is None or (v := self.vector(i)) is None:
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

    def _body(self, i: int) -> Vector:
        """How large, worn, metal and glass the thing is, 0 for the average thing."""
        v = self.vector(i)
        return [math.sumprod(axis, v) - middle if v else 0.0 for axis, middle in self.about["body"].values()]

    @cached_property
    def reminders(self) -> dict[int, float]:
        """How strongly other words make people think of each word, summed up. In the lists of people it tells better
        than its frequency how easily a word comes to mind on its own."""
        return dict(self.db.execute("select b, sum(w) from edge where kind = 'assoc' group by b"))

    def alike(self, i: int, v: Vector) -> float:
        """How much a thing of meaning `v` allows the same actions as word `i`, -1 to 1."""
        p = self.profile(v)
        return self.doing(i)(v, math.sqrt(math.sumprod(p, p)))
