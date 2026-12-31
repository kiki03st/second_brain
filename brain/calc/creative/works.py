"""Stories that many people know by name, "Cinderella" or "흥부와 놀부", and what happens in them, told in a few plain sentences. Another title for
one of them is thought of as for any other story (`title.py`). The list and the telling are mine (source: design), in `works.tsv`."""

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from brain.calc.creative.hangul import L, N, ends
from brain.calc.creative.words import GRAMMAR, singulars, tokens

TABLE = Path(__file__).resolve().parents[2] / "data" / "creative" / "works.tsv"
QUOTES = "\"'“”‘’《》〈〉『』「」<>"
SORT = re.compile(r"^(?:the |an? )?(?:(?:famous|well-known|old|classic) )?(?:film|movie|book|novel|play|story|fairy tale|tale|musical|poem|epic|legend)(?: (?:of|called|named))? |^(?:영화|소설|동화|책|드라마|연극|희곡|뮤지컬|만화|이야기|전래 ?동화|옛날 ?이야기|애니메이션|명작|고전)(?:인|의)? ", re.I)


@dataclass(frozen=True)
class Work:
    name: str
    korean: tuple[str, ...]  # what it is called in Korean, the usual name first
    told: str

    def named(self, title: str) -> bool:
        """Is this its own title, or one that has half of its words from there?"""
        words = lambda text: {singulars(w)[-1] if singulars(w) else w for w in tokens(text) if w not in GRAMMAR}
        own, said = words(self.name), words(title)
        return key(title) == key(self.name) or bool(own) and 2 * len(own & said) >= max(2, len(own))


def key(name: str) -> str:
    """The name however it is written: without blanks and marks, and without the article before it."""
    return re.sub(r"[\W_]+", "", re.sub(r"^(?:the|an?) ", "", name.strip().lower()))


@lru_cache(maxsize=1)
def works() -> dict[str, Work]:
    out = {}
    for line in TABLE.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            name, korean, told = line.split("\t")
            work = Work(name, tuple(korean.split(";")), told)
            for said in (name, *work.korean):
                out[key(said)] = work
    return out


def work(text: str) -> Work | None:
    """The story somebody names: "Titanic", "the film Titanic", "영화 타이타닉"."""
    text = text.strip(" .!?" + QUOTES)
    return works().get(key(text)) or works().get(key(SORT.sub("", text, count=1).strip(" " + QUOTES)))


KIND_OF = "영화|소설|동화|책|드라마|연극|희곡|뮤지컬|만화|애니메이션|이야기|작품"
OTHER = re.compile(r"^(?:다른|새|새로운|색다른|바꿀|대신할|새롭게|다시)$")
FEW = frozenset("새 더 좀 또 딱 아주 정말 새롭게 다시".split())
ENGLISH = [re.compile(way, re.I) for way in (
    r"^(?:please )?(?:(?:give|suggest|find|think of|invent|make up)(?: me| us)? )?(?:an? |some |the |ten |five |\d+ )?(?:\S+ ){0,3}?titles? (?:for|of|to) (?P<x>.+)$",
    r"^what (?:else )?(?:could|would|might|should|can) (?P<x>.+?) (?:also |instead )?(?:be|have been) (?:called|named|titled)(?: instead)?$",
)]


@lru_cache(maxsize=1)
def spoken() -> re.Pattern:
    """How a Korean sentence begins with the name of one of these stories, whatever blanks are left out."""
    names = sorted({said.replace(" ", "") for w in works().values() for said in w.korean}, key=lambda n: (-len(n), n))
    name = "|".join(" ?".join(map(re.escape, n)) for n in names)
    return re.compile(rf"^(?P<sort>(?:{KIND_OF}) )?(?P<quote>[{QUOTES}])?(?P<x>{name})[{QUOTES}]?(?P<called> ?이?라는 (?:{KIND_OF}))?(?:의|에|에게|에다|에다가|을 위한|를 위한|은|는)? (?P<rest>.*?)제목")


def asked(text: str) -> Work | None:
    """The story for which another title is asked: "another title for Romeo and Juliet", "영화 타이타닉에 새 제목을 붙인다면?". A name may be a
    common word, too: "괴물 이야기의 새 제목" asks for a title of a story about some monster and not for one of "The Host"."""
    plain = text.strip().rstrip("?!. ")
    if m := spoken().search(plain):
        between = m["rest"].split()
        if (m["sort"] or m["quote"] or m["called"] or any(OTHER.match(w) for w in between)) and all(w in FEW or ends(w[-1]) in (N, L) for w in between):
            return work(m["x"])
    return next((known for way in ENGLISH if (m := way.search(plain)) and (known := work(m["x"]))), None)
