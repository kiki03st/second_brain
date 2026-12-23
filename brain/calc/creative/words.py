"""Words as the memory keeps them: which ones carry no meaning of their own, and how a text is cut into words."""

import re

GRAMMAR = frozenset(
    "a an the of to in on at by for with and or but not is are was were be been am it its this that these those as from "
    "you your i my me we our us he his him she her they their them who whom whose which what can will would could should "
    "may might shall must do does did have has had if than then so there here when where how why s t d ll ve re m".split()
)
ENDS = (("ies", "y"), ("ves", "f"), ("ves", "fe"), ("sses", "ss"), ("xes", "x"), ("ches", "ch"), ("shes", "sh"), ("es", "e"), ("men", "man"), ("s", ""))


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z]+", text.lower().replace("'", "").replace("’", ""))


def singulars(word: str) -> list[str]:
    """What the word could be the plural of, likeliest first."""
    return [word[: -len(end)] + new for end, new in ENDS if word.endswith(end) and len(word) > len(end) + 1]
