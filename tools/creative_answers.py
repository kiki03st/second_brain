"""What people answer in the alternative uses test: the ratings, and the thing an answer turns the object into.

"use it as a door stop" gives "doorstop", "hold down a tarp" gives nothing.
"""

import json
import re
import zipfile
from collections.abc import Sequence
from functools import lru_cache

from emit import CACHE

SRC = CACHE.parent / "creative" / "src"
UNSEEN = ("paperclip", "bottle", "pants", "spoon", "shovel")  # kept from the judge for the final check; the memory of what people turned things into has them since the repair
KEPT = frozenset("book bottle box brick bucket button can fork key knife paperclip pencil rope shoe sock tire towel".split())  # neither judge learns from marks for ideas about these: with them the two are checked
KEPT_QUALITIES = frozenset("bright clean dark fresh heavy hot shiny soft strong young".split())  # nor from marks for what is so
LIGHT = frozenset(  # nouns that name no thing one could turn an object into
    "use take piece place way hole object device material stuff part someone thing item model people person man woman body "
    "type kind form set case line area level balance color colour cut turn hold melt work home top bottom side end food "
    "idea trick study project hair face foot hand leg eye finger ear nose mouth equipment size shape world group".split()
)
STOP = frozenset(
    "to for with on in at of from that which who so if when while and or but by because under over around between out off up "
    "down near inside through against instead without during where then onto behind it them its their they you i we he she is "
    "are was can could would will your my our his her".split()
)
LEAD = re.compile(
    r"^(?:(?:you|i|we|people|someone)\s+(?:can|could|would|may|might)\s+)?(?:(?:a|my|one) surprising (?:way to use|use for) .{1,20}? is\s+)?"
    r"(?:to\s+)?(?:be\s+)?(?:(?:use|used|using)\s+(?:it|them|this|one|the \w+|a \w+)?\s*)?(?:to\s+be\s+)?"
)
AS = re.compile(r"\b(?:as|like|into|become|becomes|be)\s+(?:(?:a|an|the|some|my|your|one|another|kind of|type of|sort of|makeshift|homemade|fake|substitute)\s+)*(.+)")
MAKE = re.compile(r"\b(?:make|makes|making|made|build|building|create|creating|construct)\s+(?:it\s+|them\s+|this\s+)?(?:into\s+)?(?:(?:a|an|the|some|my|your|one|out)\s+)*(.+)")
ARTICLE = re.compile(r"^(?:(?:a|an|the|some|my|your|one|another|makeshift|homemade|fake|substitute|very|really)\s+)+")


@lru_cache(maxsize=1)
def lexicon():
    z = zipfile.ZipFile(SRC / "wordnet.zip")
    count = {}
    for line in z.read("wordnet/index.sense").decode().splitlines():
        key, _, _, n = line.split(" ")
        word, pos = key.split("%")[0].replace("_", " "), key.split("%")[1][0]
        count[word, pos] = count.get((word, pos), 0) + int(n) + 0.1
    odd = {}
    for line in z.read("wordnet/noun.exc").decode().splitlines():
        a, *b = line.split()
        odd[a] = b[0]
    return count, odd


def singular(word: str) -> str:
    count, odd = lexicon()
    if word in odd:
        return odd[word]
    if (word, "1") in count and not (word.endswith("s") and (word[:-1], "1") in count and count[word, "1"] < 5):
        return word
    for end, new in (("ies", "y"), ("ves", "f"), ("ses", "s"), ("xes", "x"), ("zes", "z"), ("ches", "ch"), ("shes", "sh"), ("men", "man"), ("s", "")):
        if word.endswith(end) and (word[: -len(end)] + new, "1") in count:
            return word[: -len(end)] + new
    return word


def is_noun(word: str) -> bool:
    count, _ = lexicon()
    return count.get((word, "1"), 0) > 0


def acts(word: str) -> bool:
    """More a verb than a noun."""
    count, _ = lexicon()
    return count.get((word, "2"), 0) > count.get((word, "1"), 0)


def head(phrase: str, ids) -> str | None:
    """The thing a noun phrase names: its last two words when they are one entry, else its last word."""
    words = []
    for w in phrase.split():
        if w in STOP:
            break
        words.append(w)
    if not 1 <= len(words) <= 4:
        return None
    last = singular(words[-1])
    if len(words) > 1:
        for pair in (f"{words[-2]} {last}", f"{words[-2]}{last}"):
            if pair in ids and is_noun(pair):
                return pair
    return last if last in ids and is_noun(last) and last not in LIGHT else None


def thing(answer: str, ids) -> str | None:
    """`ids` holds the words the memory knows."""
    text = re.sub(r"[^a-z' /,;.-]", " ", answer.lower().replace("’", "'")).replace("-", " ")
    text = re.split(r"[/,;.]", text.strip(" .,;/"))[0]
    text = " ".join(text.split())
    for pattern in (AS, MAKE):
        if m := pattern.search(text):
            if got := head(m[1], ids):
                return got
    text = ARTICLE.sub("", LEAD.sub("", text, count=1))
    words = text.split()
    if not words or (len(words) > 1 and acts(words[0]) and " ".join(words[:2]) not in ids):
        return None
    if len(words) == 1 and acts(singular(words[0])):
        return None
    return head(text, ids)


def ratings(unseen: bool = False, parts: Sequence[str] = ("train", "val", "test")) -> list[tuple[str, str, float]]:
    """(object, answer, originality 1 to 5) of ocsai1, the five unseen objects only when asked for. The parts are those of its authors."""
    z = zipfile.ZipFile(SRC / "ratings.zip")
    out = []
    for part in parts:
        name = next(n for n in z.namelist() if n.endswith(f"data/ocsai1/finetune-gt_main2_prepared_{part}.jsonl"))
        for line in z.read(name).decode().splitlines():
            if not line.strip():
                continue
            d = json.loads(line)
            question, _, answer = d["prompt"].partition("\nResponse:")
            thing_asked = question.split("Prompt:")[1].strip()
            if (thing_asked in UNSEEN) == unseen:
                out.append((thing_asked, answer.rsplit("\nScore:", 1)[0].strip(), float(d["completion"]) / 10))
    return out
