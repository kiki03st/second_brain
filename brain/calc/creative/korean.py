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
from brain.calc.creative.words import DONE, PERSONS, PERSONS_KO, UNSAID_KO, participles

HAND = Path(__file__).resolve().parents[2] / "data" / "creative" / "ko.toml"
HANGUL = re.compile("[가-힣]")
N, L, B, H = 4, 8, 17, 27  # the numbers Unicode gives ㄴ, ㄹ, ㅂ and ㅎ at the end of a syllable
OPEN = frozenset(  # what a dictionary may call a person or something else: "a word for ..", "one who or which .."
    "말 무리 존재 신 귀신 상대 상대편 역할 단체 집단 공동체 조직 부대 군대 모임 집안 가정 몸 자 이름 대상 지위 신분 짝 관계 사이 임금".split()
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
    """What the word is called in an answer. A name that belittles is none, and neither is one given by mistake."""
    text = memory.texts[word]
    name = hand()["names"].get(text) or memory.korean.get(word)
    return None if not name or name in UNSAID_KO or mistaken(name, text) else name


def deed(memory: Memory, act: str) -> str | None:
    """What a verb is called: the best known one of the dictionary whose first sense says this word first, or the one given by hand."""
    if (name := hand()["verbs"].get(act)) is not None:
        return name
    row = memory.db.execute("select text from ko where en = ? and pos = '동사' and sense = 0 and level < 3 and (english = ? or english like ?) order by level, rowid", (act, act, f"{act};%")).fetchone()
    return row[0] if row and row[0] not in UNSAID_KO else None


def mistaken(name: str, en: str) -> bool:
    """Slips of the dictionaries, one of which has grave, not gravy, for 육수."""
    return en in hand()["wrong"].get("".join(name.split()), ())


def senses(memory: Memory, name: str, known: Known, nouns: bool = True) -> list[Sense]:
    """The words a Korean name stands for, the likeliest first, if the question can be about one of them.

    What the table made by hand says of the name is final. Otherwise: what goes by this name, the best known first, by the
    first sense of an entry of the dictionary and then by its later ones, and after that what else the first senses say.
    Other words of the later senses come last and never alone: they are often figures of speech, as when 힘 stands for the
    heart one puts into something."""
    name = "".join(name.split())
    same = lambda text: "".join(text.split()) == name
    by_hand = hand()
    asked = next((words for ko, words in by_hand["asked"].items() if same(ko)), None)
    mine = {memory.ids[en] for en, ko in by_hand["names"].items() if same(ko) and en in memory.ids}
    usual = {i for i, ko in memory.korean.items() if same(ko) and memory.texts[i] not in by_hand["names"] and not mistaken(name, memory.texts[i])}
    rows = memory.db.execute("select en, gloss_ko, sense > 0 from ko where replace(text, ' ', '') = ? and (pos = '명사' or ?) order by pos is not '명사', rowid", (name, not nouns))
    said = [(memory.ids[en], gloss, later) for en, gloss, later in rows if en in memory.ids and not mistaken(name, en)]
    said += [(i, "", False) for i in sorted(mine | usual) if i not in {i for i, _, _ in said}]
    much = {i: x for i in {i for i, _, _ in said} if (x := known(i)) is not None}

    def place(i: int, gloss: str, later: int) -> int:
        if i in mine or i in usual and gloss:
            return 1 if later and i not in mine else 0
        return 3 if i in usual else 4 if later else 2

    ranked = [(place(*row), Sense(*row[:2])) for row in said if row[0] in much]
    ranked.sort(key=lambda r: (r[0], 0 if r[0] in (2, 4) else -much[r[1].word]))
    found = list(dict.fromkeys(sense for _, sense in ranked))
    if asked is None:
        return found if ranked and ranked[0][0] < 4 else []
    first = next((i for w in asked if (i := memory.ids.get(w)) and known(i) is not None), None)
    gloss = next((s.gloss for s in found if s.word == first), "")
    return [Sense(first, gloss), *(s for s in found if s.word != first)] if first else []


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
    """What the words before a noun say of it ("느린", "새", "텅 빈"), the likeliest first. What is an adjective is no verb, and a
    colour may be a noun ("녹색"). As with nouns the later senses never stand alone."""
    name = "".join(text.split())
    if by_hand := next((en for ko, en in hand()["before"].items() if "".join(ko.split()) == name), None):
        return [Sense(memory.ids[by_hand], "")] if by_hand in memory.ids else []
    entry = "select en, gloss_ko, sense > 0 from ko where replace(text, ' ', '') = ? and pos in (?, ?) order by sense > 0, rowid"
    for parts in (("형용사", "관형사"), ("명사",) if name.endswith(("색", "빛")) else ()):
        entries = [rows for form in (name, *bases(name)) if parts and (rows := memory.db.execute(entry, (form, parts[0], parts[-1])).fetchall())]
        for rows in entries:
            found: dict[int, tuple[str, int]] = {}
            for en, gloss, later in rows:
                if (i := memory.ids.get(en)) and known(i) is not None:
                    found.setdefault(i, (gloss, later))
            if not all(later for _, later in found.values()):
                return [Sense(i, gloss) for i, (gloss, _) in found.items()]
        if entries:
            return []
    return doing(memory, [row[:2] for form in bases(name) for row in memory.db.execute(entry, (form, "동사", "동사")) if not row[2]], name.endswith("는"), known)


def doing(memory: Memory, verbs: list[tuple[str, str]], going_on: bool, known: Known) -> list[Sense]:
    """What a verb says before a noun: 달리는, running, and 부러진, broken, the best known sense first. An English word stands as it
    is only where it is a participle itself or the dictionary has it for an adjective, too: 죽은, dead."""
    word = lambda en: i if (i := memory.ids.get(en)) and known(i) is not None else None
    found: dict[str, int] = {}
    for en, gloss in verbs:
        if gloss not in found and (i := next(filter(None, map(word, participles(en, going_on))), None)):
            found[gloss] = i
    if found:
        return [Sense(i, gloss) for gloss, i in sorted(found.items(), key=lambda f: -known(f[1]))]
    adjective = lambda en: memory.db.execute("select 1 from ko where en = ? and pos in ('형용사', '관형사')", (en,)).fetchone()
    return [Sense(i, gloss) for en, gloss in verbs if (i := word(en)) and (en.endswith("ed") or en in DONE.values() or adjective(en))]


def kinds(gloss: str) -> list[str]:
    """What the dictionary calls the word: the last word of every sentence ("a player who .." is a player), then what else it
    may be ("somebody or something that ..")."""
    sentences = [words for part in re.sub(r"\([^)]*\)", " ", gloss).split(".") if (words := re.findall("[가-힣]+", part))]
    others = [w.removesuffix("이나") for words in sentences for w, after in zip(words, words[1:]) if w.endswith("이나") or after in ("또는", "혹은")]
    return [w if w in PERSONS_KO else w.removesuffix("들") or w for w in (*(words[-1] for words in sentences), *others)]


def usual_kind(memory: Memory, name: str) -> str | None:
    """What the dictionary calls the name in its first sense, whether the memory has an English word for it or not."""
    row = memory.db.execute("select gloss_ko from ko where replace(text, ' ', '') = ? and pos = '명사' order by sense > 0, rowid", ("".join(name.split()),)).fetchone()
    return next(iter(kinds(row[0])), None) if row else None


def somebody(memory: Memory, sense: Sense, unsure: bool) -> bool:
    """Is it somebody, not something? What the dictionary calls the word in this sense decides, or in the first sense of its
    usual name when it was not asked in Korean. Where that is open or not known the list and WordNet decide, and `unsure` is
    the answer when they only allow it: a word that names a person first, but nobody turned anything into it, as people do
    with a pitcher."""
    text = memory.texts[sense.word]
    listed = text in PERSONS
    perhaps = listed or memory.cat[sense.word] == PERSON and sense.word not in memory.turned
    if not sense.gloss:
        name = "".join((korean(memory, sense.word) or "").split())
        usual = memory.db.execute("select gloss_ko from ko where en = ? and replace(text, ' ', '') = ? and gloss_ko not like '%비유적%' order by rowid", (text, name)).fetchone()
        if listed or not perhaps or not usual:
            return listed or perhaps and unsure
        return somebody(memory, Sense(sense.word, usual[0]), unsure)
    called = kinds(sense.gloss)
    if called[0] in PERSONS_KO:
        return True
    return listed or perhaps and unsure if called[0] in OPEN else perhaps and not PERSONS_KO.isdisjoint(called)


def with_particle(word: str, after_consonant: str, after_vowel: str) -> str:
    """The last sound decides, and what stands in brackets is not read out. How an English word ends when a Korean says it
    its letters do not tell, so both are written: boat이(가)."""
    last = word.partition("(")[0][-1]
    if not HANGUL.match(last):
        return f"{word}{after_consonant}({after_vowel})"
    return word + (after_consonant if final(last) else after_vowel)
