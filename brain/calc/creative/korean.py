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
from brain.calc.creative.words import PERSONS

HAND = Path(__file__).resolve().parents[2] / "data" / "creative" / "ko.toml"
HANGUL = re.compile("[가-힣]")
N, L, B, H = 4, 8, 17, 27  # the numbers Unicode gives ㄴ, ㄹ, ㅂ and ㅎ at the end of a syllable
CONSONANT = re.compile(r"([lmn]e?|ng|ck|[aeiou][bcgkpt])$", re.IGNORECASE)  # English words that end in one when a Korean says them: 브릭, 보틀, but 박스, 벨트, 룰러
WHO = re.compile(r"(사람|선수|직업|부르는 말|이르는 말)\W*$")  # how the dictionary ends what it says of a person
MANY = re.compile(r"(사람들?|부르는 말|국민|민족|종교)\W*$")  # and of persons, a people or a faith
OTHER = re.compile(  # and of an animal, a thing or a place
    r"(동물|짐승|생물|파충류|새|벌레|벌|기구|도구|기계|장치|부품|차|수레|책|옷|직물|물건|그릇|상자|잔|못|바늘|막대기|폭탄|석상|음식|국수|기름|약|풀|소리|기관|부분|구멍|행성|집|방|곳|것)\W*$"
)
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


def final(syllable: str) -> int:
    """The number of the consonant the syllable ends in, 0 for none."""
    return (ord(syllable) - 0xAC00) % 28


def bases(word: str) -> list[str]:
    """The dictionary forms a word before a noun can come from: 높은 → 높다, 추운 → 춥다, 느린 → 느리다, 긴 → 길다, 빨간 → 빨갛다,
    낭만적인 → 낭만적."""
    head, last = word[:-1], word[-1]
    ending = lambda syllable, consonant: chr(ord(syllable) - final(syllable) + consonant)
    out = [head + "다"] if head and last in "은는" else []
    if last == "운" and head and not final(head[-1]):
        out.append(head[:-1] + ending(head[-1], B) + "다")
    if final(last) == N:
        out += [head + ending(last, consonant) + "다" for consonant in (0, L, H)]
    return out + [head] if word.endswith("적인") else out


def described(memory: Memory, text: str, known: Known) -> list[Sense]:
    """What the words before a noun say of it ("느린", "새", "텅 빈"), the likeliest first. An adjective goes before a verb."""
    name = "".join(text.split())
    if by_hand := next((en for ko, en in hand()["before"].items() if "".join(ko.split()) == name), None):
        return [Sense(memory.ids[by_hand], "")] if by_hand in memory.ids else []
    for kinds in (("형용사", "관형사"), ("동사",)):
        for form in (name, *bases(name)):
            rows = memory.db.execute("select en, gloss_ko from ko where replace(text, ' ', '') = ? and pos in (?, ?) order by sense > 0, rowid", (form, kinds[0], kinds[-1]))
            found: dict[int, str] = {}
            for en, gloss in rows:
                if (i := memory.ids.get(en)) and known(i) is not None:
                    found.setdefault(i, gloss)
            if found:
                return [Sense(i, gloss) for i, gloss in found.items()]
    return []


def explained(memory: Memory, word: int, name: str | None) -> list[tuple[str, int]]:
    """What the dictionary says of the word under this name or the usual one, and in which sense of the entry. A tiger may
    be somebody fierce, too, but only as a figure of speech, and that is left out."""
    names = {"".join(n.split()) for n in (name, korean(memory, word)) if n}
    rows = memory.db.execute("select text, gloss_ko, sense from ko where en = ?", (memory.texts[word],))
    return [(gloss, sense) for text, gloss, sense in rows if "".join(text.split()) in names and "비유적" not in gloss]


def somebody(memory: Memory, word: int, name: str | None) -> bool:
    """Is it a person, so that nobody can ask what else it is good for? The list says so, or WordNet and the dictionary."""
    return memory.texts[word] in PERSONS or memory.cat[word] == PERSON and any(WHO.search(gloss) for gloss, _ in explained(memory, word, name))


def people(memory: Memory, word: int, name: str | None) -> bool:
    """Can it be a person, a people or a faith? Here one of them is enough, unless the dictionary knows an animal or a thing
    and no person by this name, or people turned something into it."""
    said = explained(memory, word, name)
    other = any(OTHER.search(gloss) and "사람" not in gloss for gloss, _ in said) and not any(WHO.search(gloss) for gloss, _ in said)
    many = any(not sense and MANY.search(gloss) for gloss, sense in said)
    return memory.texts[word] in PERSONS or many or memory.cat[word] == PERSON and not other and word not in memory.turned


def closed(word: str) -> bool:
    """Does the word end in a consonant? That decides the particle after it. What stands in brackets is not read out."""
    said = word.partition("(")[0]
    return final(said[-1]) > 0 if HANGUL.match(said[-1]) else bool(CONSONANT.search(said))


def with_particle(word: str, after_consonant: str, after_vowel: str) -> str:
    return word + (after_consonant if closed(word) else after_vowel)
