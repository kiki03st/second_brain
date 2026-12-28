"""Which kind of question somebody asks, from how they put it: "우산으로 뭘 할 수 있을까?" asks for uses of an umbrella, "What if cats could
talk?" for what would follow. The ways of putting it stand in `asked.toml`.
"""

import re
import tomllib

from brain.calc.creative.words import LISTS

WAYS = [(kind, re.compile(way, re.I)) for kind, way in tomllib.loads((LISTS / "asked.toml").read_text(encoding="utf-8"))["ways"]]
LITTLE = ("a", "an", "the", "and")  # what stands between the words of a list. In a tune A is a note
PARTICLES = ("이랑", "으로", "에게", "이", "가", "은", "는", "을", "를", "의", "와", "과", "랑", "로", "에", "도")  # the longer ones first
AROUND = " \t\n\"'“”‘’`"


def read(text: str) -> tuple[str, list[str]] | None:
    """The kind and what it is asked about, one word, several, or the whole sentence. None where it cannot be told."""
    text = " ".join(text.split()).strip(AROUND)
    plain = text.rstrip("?!. " + AROUND) if not re.search(r"(?:\.\.\.|…)$", text) else text
    for kind, way in WAYS:
        if m := way.search(plain):
            got = m.groupdict()
            if got.get("list"):
                return kind, [w for w in re.split(r"[,\s|]+", got["list"]) if w and (kind == "tune" or w.lower() not in LITTLE)]
            return kind, [got["x"].strip(AROUND)] if got.get("x") else [text]
    return None


def names(word: str) -> list[str]:
    """What a word may be the name of: itself, in Korean what is left without its particle, "우산" of "우산으로", and in English what is
    left without what comes before, "tire" of "an old tire"."""
    if re.search("[가-힣]", word):
        return [word, *(word.removesuffix(p) for p in PARTICLES if word.endswith(p) and len(word) > len(p))]
    parts = word.split()
    return [" ".join(parts[n:]) for n in range(len(parts))]
