"""Korean names. The memory is made of English words; a question may come in Korean and the ideas go out in Korean.

A name comes from the small table made by hand (`data/creative/ko.toml`) or else from the dictionaries the memory was
built from. Nothing here thinks.
"""

import re
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from brain.calc.creative.memory import PERSON, Memory

HAND = Path(__file__).resolve().parents[2] / "data" / "creative" / "ko.toml"
HANGUL = re.compile("[가-힣]")
CONSONANT = re.compile(r"([lmn]e?|ng|ck|[aeiou][bcgkpt])$", re.IGNORECASE)  # English words that end in one when a Korean says them: 브릭, 보틀, but 박스, 벨트, 룰러
WHO = re.compile(r"(사람|선수|직업|부르는 말|이르는 말)\W*$")  # how the dictionary ends what it says of a person
Known = Callable[[int], float | None]  # how much there is to say about a word, None where the question cannot be about it


@dataclass(frozen=True)
class Sense:
    word: int  # the English word in the memory
    gloss: str  # what the Korean word means in this sense, in Korean, or nothing


@lru_cache(maxsize=1)
def hand() -> dict[str, dict]:
    return tomllib.loads(HAND.read_text(encoding="utf-8"))


def korean(memory: Memory, word: int) -> str | None:
    text = memory.texts[word]
    return hand()["names"].get(text) or memory.korean.get(word)


def senses(memory: Memory, name: str, known: Known, nouns: bool = True) -> list[Sense]:
    """The words a Korean name stands for, the likeliest first, if the question can be about one of them.

    What the table made by hand says of the name is final. Otherwise: what goes by this name, the best known first, then
    the first sense of each entry of the dictionary. Its later senses come last and never alone: they are often figures of
    speech, as when 힘 stands for the heart one puts into something."""
    name = "".join(name.split())
    same = lambda text: "".join(text.split()) == name
    fits = lambda i: i is not None and known(i) is not None
    by_hand = hand()
    asked = next((map(memory.ids.get, words) for ko, words in by_hand["asked"].items() if same(ko)), None)
    called = {memory.ids[en] for en, ko in by_hand["names"].items() if same(ko) and en in memory.ids}
    first: dict[int, str] = {}
    later: dict[int, str] = {}
    for en, gloss, pos, sense in memory.db.execute("select en, gloss_ko, pos, sense from ko where replace(text, ' ', '') = ? order by pos is not '명사', rowid", (name,)):
        if fits(i := memory.ids.get(en)) and (pos == "명사" or not nouns):
            (later if sense else first).setdefault(i, gloss)
    glosses = later | first
    best = [i for i, ko in memory.korean.items() if same(ko) and memory.texts[i] not in by_hand["names"]]
    called = sorted(called | glosses.keys() & set(best), key=lambda i: (-(known(i) or 0.0), i))
    others = [i for i in dict.fromkeys([*called, *first, *best]) if fits(i)]
    found = others if asked is None else [i for i in asked if fits(i)][:1]
    return [Sense(i, glosses.get(i, "")) for i in dict.fromkeys([*found, *others, *later])] if found else []


def somebody(memory: Memory, word: int, name: str | None) -> bool:
    """Is it a person who goes by this name or by the usual one? WordNet and the dictionary have to agree."""
    names = {"".join(n.split()) for n in (name, korean(memory, word)) if n}
    said = memory.db.execute("select text, gloss_ko from ko where en = ?", (memory.texts[word],))
    return memory.cat[word] == PERSON and any("".join(text.split()) in names and WHO.search(gloss) for text, gloss in said)


def closed(word: str) -> bool:
    """Does the word end in a consonant? That decides the particle after it. What stands in brackets is not read out."""
    said = word.partition("(")[0]
    return (ord(said[-1]) - 0xAC00) % 28 > 0 if HANGUL.match(said[-1]) else bool(CONSONANT.search(said))


def with_particle(word: str, after_consonant: str, after_vowel: str) -> str:
    return word + (after_consonant if closed(word) else after_vowel)
