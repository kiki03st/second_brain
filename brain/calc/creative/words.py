"""Words as the memory keeps them: which ones carry no meaning of their own, which are never said, which are persons, and how
a text is cut into words."""

import re
from pathlib import Path

GRAMMAR = frozenset(
    "a an the of to in on at by for with and or but not is are was were be been am it its this that these those as from "
    "you your i my me we our us he his him she her they their them who whom whose which what can will would could should "
    "may might shall must do does did have has had if than then so there here when where how why s t d ll ve re m".split()
)
ENDS = (("ies", "y"), ("ves", "f"), ("ves", "fe"), ("sses", "ss"), ("xes", "x"), ("ches", "ch"), ("shes", "sh"), ("es", "e"), ("men", "man"), ("s", ""))
LISTS = Path(__file__).resolve().parents[2] / "data" / "creative"


def listed(name: str) -> frozenset[str]:
    """The words of a list made by hand, one per line."""
    return frozenset(line for line in (LISTS / name).read_text(encoding="utf-8").splitlines() if line and not line.startswith("#"))


UNSAID, PERSONS = listed("unsaid.txt"), listed("persons.txt")


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z]+", text.lower().replace("'", "").replace("’", ""))


def singulars(word: str) -> list[str]:
    """What the word could be the plural of, likeliest first."""
    return [word[: -len(end)] + new for end, new in ENDS if word.endswith(end) and len(word) > len(end) + 1]
