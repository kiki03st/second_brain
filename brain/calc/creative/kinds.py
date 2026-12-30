"""The questions that are answered with more than one word, each with what makes its candidates.

    so        what is so: "huge"
    next      how a sentence goes on: "When I opened my closet"
    whatif    what follows if there is no more of something: "sleep", or a whole question
    ask       questions about a thing: "pencil"
    why       why something odd is so: "The river has turned red"
    improve   a thing made better, or inventions for a purpose: "umbrella", "reduce the litter in parks"
    poem      four lines that rhyme: "friendship"
    story     a little story with the words given: "ladder honey sleep"
"""

import math
import random
import re
from collections.abc import Callable, Collection

from brain.calc.creative import ask, bright, combine, feel, improve, nick, onward, phrases, poem, so, solve, spin, story, study, title, whatif, why
from brain.calc.creative.memory import Memory
from brain.calc.creative.think import Mind

MAKERS: dict[str, Callable[[Memory, str, random.Random], list[phrases.Made]]] = {
    "so": so.made, "next": onward.made, "whatif": whatif.made, "ask": ask.made, "why": why.made, "improve": improve.made, "poem": poem.made, "solve": solve.made, "combine": combine.made, "title": title.made, "research": study.researched, "experiment": study.tested, "bright": bright.made, "feeling": feel.word, "feelings": feel.trio, "feels": feel.sentence, "evoke": feel.evoke, "nick": nick.made,
    "story": lambda memory, words, rng: story.made(memory, re.findall(r"[^\s,;-]+", words), rng),
}
MAKERS |= {kind: spin.spinning(kind, MAKERS[kind]) for kind in spin.TAILS if kind in MAKERS}


def imagine(memory: Memory, kind: str, cue: str, mind: Mind, time: float = math.inf, rng: random.Random | None = None, enough: int | None = None,
            cut: Collection[str] = ()) -> list[phrases.Answer]:
    """Answers in the order they are said. Without `rng` the same is made up whenever the same is asked."""
    return phrases.imagine(memory, kind, MAKERS[kind](memory, cue, rng or random.Random(f"{kind} {cue}")), mind, time, rng, enough, cut, cue)
