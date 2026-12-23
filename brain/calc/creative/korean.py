"""Korean names. The memory is made of English words; a question may come in Korean and the ideas go out in Korean.

A name comes from the small table made by hand (`data/creative/ko.toml`) or else from the dictionaries the memory was
built from. Nothing here thinks.
"""

import re
import tomllib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from brain.calc.creative.memory import Memory

HAND = Path(__file__).resolve().parents[2] / "data" / "creative" / "ko.toml"
HANGUL = re.compile("[가-힣]")


@dataclass(frozen=True)
class Sense:
    word: int  # the English word in the memory
    gloss: str  # what the Korean word means in this sense, in Korean, or nothing


@lru_cache(maxsize=1)
def hand() -> dict[str, dict[str, str]]:
    return tomllib.loads(HAND.read_text(encoding="utf-8"))


def korean(memory: Memory, word: int) -> str | None:
    text = memory.texts[word]
    return hand()["names"].get(text) or memory.korean.get(word)


def senses(memory: Memory, name: str) -> list[Sense]:
    """The things a Korean name stands for, the likeliest first: the one the table made by hand asks for, those that go by
    this name, the best known first, then the other senses of the dictionary."""
    name = "".join(name.split())
    same = lambda text: "".join(text.split()) == name
    asked = [memory.ids[en] for ko, en in hand()["asked"].items() if same(ko) and en in memory.ids]
    called = {memory.ids[en] for en, ko in hand()["names"].items() if same(ko) and en in memory.ids}
    glosses: dict[int, str] = {}
    for en, gloss in memory.db.execute("select en, gloss_ko from ko where text = ? and pos = '명사' order by rowid", (name,)):
        if (i := memory.ids.get(en)) in memory.things:
            glosses.setdefault(i, gloss)
    best = [i for i, ko in memory.korean.items() if same(ko) and i in memory.things and memory.texts[i] not in hand()["names"]]
    called = sorted(called | glosses.keys() & set(best), key=lambda i: (-memory.length.get(i, 0.0), i))
    return [Sense(i, glosses.get(i, "")) for i in dict.fromkeys([*asked, *called, *glosses, *best])]


def closed(word: str) -> bool:
    """Does the word end in a consonant? That decides the particle after it. What stands in brackets is not read out, and
    an English word goes by its last letter."""
    last = word.partition("(")[0][-1]
    return (ord(last) - 0xAC00) % 28 > 0 if HANGUL.match(last) else last.lower() not in "aeiouwy"


def with_particle(word: str, after_consonant: str, after_vowel: str) -> str:
    return word + (after_consonant if closed(word) else after_vowel)
