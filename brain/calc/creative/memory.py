"""The memory creative thinking searches: words with links of several kinds, read from the file `tools/build_creative.py` makes.

Reading only. Everything that thinks takes a `Memory` and returns values; nothing here is changed by thinking.
"""

import array
import math
import sqlite3
from functools import lru_cache
from pathlib import Path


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
        self.out = lru_cache(maxsize=65536)(self._out)
        self.into = lru_cache(maxsize=65536)(self._into)
        self.vector = lru_cache(maxsize=65536)(self._vector)
        self.uses = lru_cache(maxsize=8192)(self._uses)

    def find(self, text: str) -> int | None:
        """The word's id. "paper clip" and "paperclip" find each other."""
        text = " ".join(text.lower().split())
        return self.ids.get(text) or self.ids.get(text.replace(" ", ""))

    def _out(self, kind: str, a: int) -> dict[int, float]:
        return dict(self.db.execute("select b, w from edge where kind = ? and a = ?", (kind, a)))

    def _into(self, kind: str, b: int) -> dict[int, float]:
        return dict(self.db.execute("select a, w from edge where kind = ? and b = ?", (kind, b)))

    def _vector(self, i: int) -> list[float] | None:
        """The word's meaning as a unit vector, or None when it has none."""
        blob = self.db.execute("select vec from word where id = ?", (i,)).fetchone()[0]
        return None if blob is None else list(array.array("f", blob))

    def _uses(self, i: int) -> tuple[str, ...]:
        return tuple(t for t, in self.db.execute("select distinct text from use where word = ?", (i,)))

    def near(self, a: int, b: int) -> float:
        """Cosine of two meanings, 0 when one is missing."""
        x, y = self.vector(a), self.vector(b)
        return 0.0 if x is None or y is None else math.sumprod(x, y)
