"""Read what people need things for, what they do something for, what comes before and after it and how it feels, for brain/data/creative/needs.tsv.

    python tools/count_needs.py          needs pyarrow and the memory of `build_creative.py`

ATOMIC 2020 holds what people said about some forty thousand things somebody does, "PersonX washes the dishes": what hinders it
("PersonX is out of soap"), what is needed before ("to buy soap"), what it is done for ("to have a clean kitchen"), what comes
after it ("dries their hands"), and how they and others feel ("tired", "grateful"). Out of that come eight lists:

    needs    what one does with a thing and cannot do without it    soap              wash the dishes
    aims     what somebody does it for                              close window      keep warm
    then     what somebody does or wants to do after it             sneeze            wipe their nose
    led      what comes before it and makes somebody do it          run away          find a snake
    leisure  what is done for fun, to relax or to learn             (nothing)         go fishing
    feels    how somebody feels who does it                         lose key          annoyed
    felt     how somebody feels who has to do with a thing          exam              nervous
    moves    what somebody does that others feel so about           amused            tell a joke

What is done is said in its base form. "Their" and "they" is whoever does it, "somebody" anybody else. What names the thing itself is
left out, nobody needs to be told that without soap one cannot buy soap. So is what is never said (brain/data/creative/unsaid.txt and
peoples.txt) and what does harm.

Only the part its authors made for training is read. The table is committed, so that the memory can be built without pyarrow. After the
notice one line per word: the list, the word or the deed, and what belongs to it, each with the number of different phrases that say so,
the most first.
"""

import argparse
import collections
import functools
import re
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from count_turned import rows
from emit import CACHE

from brain.calc.creative import stage
from brain.calc.creative.forms import VERB, does
from brain.calc.creative.memory import Memory
from brain.calc.creative.words import GRAMMAR, PEOPLES, PERSONS, UNSAID

TABLE = Path(__file__).resolve().parents[1] / "brain/data/creative/needs.tsv"
NOTICE = "# Derived from ATOMIC 2020 (https://github.com/allenai/comet-atomic-2020, Hwang et al. 2021), which is licensed under CC-BY: what people need things for, what they do something for, what comes before and after it and how it feels, counted.\n"
OF_IT = r"(?:the |a |an |any |our |your |their |his |her |its |my |some |enough |such |good |proper |sufficient |adequate |right |necessary |needed |working |own |more |anymore |another |new |extra |somebody's )*"
THING = r"(?P<thing>[a-z-]+(?: [a-z-]+)?)"
LACKING = [re.compile(way) for way in (  # ways to say that somebody has no soap
    rf"\b(?:doesn't|does not|don't|didn't|did not|do not) (?:currently |even |actually |really )?(?:have|own|possess|carry|bring|get) {OF_IT}{THING}",
    rf"\b(?:has|have|had|got|is|are|was|were|be) no (?:more )?{OF_IT}{THING}",
    rf"\b(?:hasn't|haven't) (?:got )?{OF_IT}{THING}",
    rf"\b(?:ran|run|running|runs|is|are|was) (?:all )?out of {OF_IT}{THING}",
    rf"\b(?:lost|loses|misplaced|forgot|forgets|lacks|lacked|lacking|lack of|missing|without|cannot find|can't find|couldn't find|can not find|cannot afford|can't afford|needs|needed|not enough|isn't enough|sold|broke) {OF_IT}{THING}",
    rf"^{OF_IT}{THING} (?:is|are|was|were|has been|got|gets) (?:all )?(?:broken|stolen|missing|lost|gone|out of order|empty|dead|out|not working|sold|torn)\b",
    rf"^{OF_IT}{THING} (?:broke|isn't working|doesn't work|does not work|stopped working|died|ran out|went out)\b",
)]
UNABLE = re.compile(r"\b(?:can't|cannot|can not|couldn't|could not|can no longer|(?:doesn't|does not|don't|didn't|did not) (?:even |really )?know how to|(?:has |have )?never learned (?:how )?to|(?:is|are|was|were) (?:unable|not able) to|(?:isn't|aren't|wasn't) able to|(?:forgot|has forgotten) how to) (?P<deed>[a-z-]+)(?: (?P<rest>.+))?$")
GETTING = re.compile(rf"^(?:to )?(?:have|get|buy|find|own|grab|obtain|bring|take|use|borrow|purchase|pick up|turn on|gather|collect|acquire|possess) {OF_IT}{THING}$")  # what somebody does first who needs soap
BESIDE = frozenset("also really just finally always even quickly suddenly often usually never ever again already actually still simply too very soon now currently immediately".split())
FIRST = frozenset("start begin decide want try love like need get have go keep be help learn hope plan continue".split())  # verbs that only say that somebody does what comes next
FUN = re.compile(r"^(?:have (?:some |more |a lot of )?fun|have a good time|relax|unwind|enjoy .+|be (?:entertained|creative|active|adventurous|happy|relaxed)|learn .+|pass the time|get (?:some )?exercise|exercise|spend time .+|try something new)$")  # what makes a deed one of leisure
MUCH = re.compile(r"^(?:(?:they|to|will|would|feels?|felt|feeling|gets?|getting|becomes?|is|are|be|being|very|really|so|too|a|an|little|bit|lot|extremely|incredibly|much|more|quite|sort of|kind of|like|sense of|also|about it|the) )+| (?:about it|now|too|also|again|because of it)$")  # what stands around the word for a feeling
NO_FEELING = frozenset("none nothing one two fine ok okay normal neutral same different like used wanted needed heard dead rich poor smart smarter intelligent knowledgeable informed educated fast clean dirty wet full broke pretty attractive healthy sick ill good bad better great nice terrible horrible awful social popular productive successful efficient competent capable skilled talented important useful responsible helpful prepared ready involved included connected enjoy enjoying wanting".split())  # how somebody is, and not how they feel
HURT = frozenset("bite hit slap punch kick push shove trip beat burn choke scratch poke pinch spit insult bully mock tease curse fire cheat rob betray humiliate land hurt smack grab pull chase".split())  # nobody should do so to amuse others
AT = frozenset(("at ease", "let down", "fed up", "out of control"))
LONG = 7  # words of a deed at most
MISSPELT = {"rid": "ride", "fee": "feed"}  # how ATOMIC writes "PersonX rides a bike" and "feeds the dog" when it puts them into the present
FINITE = frozenset("is are was were has does did runs hurts gets feels goes becomes turns starts stops itches waters burns aches".split())  # what comes before one of them does it
AFTER_VERB = frozenset("a an the their them somebody somebody's to in on at with for from off up down out away around back about over into through by some more many all no".split())
EMPTY = frozenset("be get have become seem feel know think want need see say go come keep do let".split())  # what one does with everything and nothing: "get a message"
NOBODY = frozenset("somebody somebody's anything something nothing everything one ones another other others it this that these those them my me i we our you your".split())
WHEN = re.compile(r"(?: (?:every|each|one|the next|last|this|that|all|the other|the same) (?:day|night|morning|evening|week|weekend|time|summer|winter|afternoon|year|month)| today| tonight| tomorrow| yesterday| for the first time| in the morning| at night| again| anymore| together| alone| outside| instead)+$")


def told(phrase: str) -> str:
    """The phrase with "they" for whoever does it and "somebody" for everybody else."""
    t = " ".join(re.sub(r"[^a-z' _-]", " ", phrase.lower().replace("’", "'")).split())
    for name, who in (("x", "they"), ("[yz]", "somebody")):
        whose = "their" if who == "they" else "somebody's"
        t = re.sub(rf"\bperson ?{name}'?s\b|\b{name}'s\b", whose, t)
        t = re.sub(rf"\bperson ?{name}\b|\b{name}\b", who, t)
    return t


class Plain:
    """Says what people wrote about somebody in plain words that the memory knows."""

    def __init__(self, memory: Memory):
        self.memory, self.harm = memory, frozenset(stage.named("harm"))
        self.verb, self.noun = functools.lru_cache(None)(self._verb), functools.lru_cache(None)(self._noun)

    def _verb(self, word: str) -> str | None:
        """The base form of a verb."""
        for base, forms in (("be", "is are was were be being been am"), ("have", "has have had having"), ("do", "does did do doing done"), ("go", "goes went gone going go")):
            if word in forms.split():
                return base
        i = None if word in GRAMMAR else stage.root(self.memory, word)
        text = self.memory.texts[i] if i is not None else None
        if text and word != text and word == does(text) and word.endswith("s") and self.memory.noun[i] < 0.6:  # "puts", "cleans"
            return text
        return text if text and (text in VERB.values() or any(text in self.memory.deeds(kind, "") or self.memory.deeds(kind, text) for kind in ("alone", "doer", "taker"))) else None

    def _noun(self, word: str) -> int | None:
        if word in GRAMMAR or word in UNSAID or word in PERSONS or len(word) < 3:
            return None
        i = stage.noun(self.memory, word)
        return i if i is not None and self.memory.noun[i] > 0.4 else None

    def thing(self, said: str) -> int | None:
        """The thing that is named, one of two words or the last noun of them."""
        if " " in said and said in self.memory.ids:
            return self.memory.ids[said]
        words = said.split()
        if len(words) == 2 and words[1] in GRAMMAR:
            words = words[:1]
        return next((i for w in reversed(words) if (i := self.noun(w)) is not None), None)

    def fits(self, words: Iterable[str]) -> bool:
        """Is every word known, and none that is never said?"""
        words = list(words)
        return all(w in self.memory.ids or w in GRAMMAR or w in ("somebody", "somebody's", "their", "they", "them", "a", "an", "the") or stage.root(self.memory, w) is not None for w in words) \
            and not any(w in UNSAID or w in PEOPLES or w in PERSONS and w != "miss" or w in self.harm or self.verb(w) in self.harm for w in words)

    def deed(self, event: str) -> str | None:
        """What somebody does: "wash the dishes" of "PersonX finally washes the dishes". None where it cannot be said plainly."""
        t = told(event)
        if "_" in t or not t.startswith("they "):
            return None
        return self.act(t.split()[1:])

    def act(self, words: list[str]) -> str | None:
        words = [w for k, w in enumerate(words) if w not in BESIDE and not (k == 0 and w.endswith("ly") and self.verb(w) is None)]
        while len(words) > 1 and self.verb(words[0]) in FIRST:
            if words[1] == "to" and len(words) > 2:
                words = words[2:]
            elif words[1].endswith("ing") and len(words[1]) > 4 and self.verb(words[1]):
                words = words[1:]
            else:
                break
        if not words or (verb := self.verb(words[0])) is None:
            return None
        if "of" not in words:
            verb = MISSPELT.get(words[0].removesuffix("s"), verb)
        words = [verb, *("their" if w in ("his", "her") and k + 1 < len(words) - 1 else "them" if w == "him" else w for k, w in enumerate(words[1:]))]
        if {"they", "that", "it"} & set(words) or not 1 <= len(words) <= LONG or not self.fits(words) or words[-1] in ("a", "an", "the", "their", "to", "somebody's"):
            return None
        if any(w in ("would", "will", "could", "can", "should", "may", "might", "must") for w in words[1:]):
            return None
        if any(w in ("and", "or", "but") and not (k + 1 < len(words) and (j := self.noun(words[k + 1])) is not None and self.memory.noun[j] > 0.7) for k, w in enumerate(words)):  # "hear and known"
            return None
        i = self.memory.ids.get(verb)
        if len(words) > 1 and (words[1] in FINITE or i is not None and self.memory.noun[i] > 0.75 and words[1] not in AFTER_VERB):  # "face is wet", "nose runs"
            return None
        return " ".join(words)

    def purpose(self, act: str) -> str | None:
        """The deed as something people in general want to do, without when somebody did it: None for what is done to somebody or says nothing."""
        act = WHEN.sub("", act)
        words = act.split()
        return None if words[0] in EMPTY or NOBODY & set(words) or len(words) > 5 else act

    def about(self, act: str) -> str:
        """What a deed is looked up by: the verb and what it is done to, "close window"."""
        words = act.split()
        what = next((self.memory.texts[i] for k, w in enumerate(words[1:], 1) if (i := self.noun(w)) is not None and not (k + 1 < len(words) and self.noun(words[k + 1]) is not None)), None)
        return f"{words[0]} {what}" if what else words[0]


    def feeling(self, tail: str) -> str | None:
        """How somebody feels: "nervous" of "They feel very nervous." None where it is no one word for that."""
        said = MUCH.sub("", told(tail)).strip()
        i = self.memory.ids.get(said)
        if i is None or said in UNSAID or said in PEOPLES or said in PERSONS or said in NO_FEELING or said in stage.HARM and said != "hurt" or " " in said and said not in AT:
            return None
        return said if self.memory.noun[i] < 0.6 or self.memory.cat[i] == stage.FEELING else None


def lacking(tail: str, plain: Plain) -> str | None:
    """What somebody has not got, a thing or, where they cannot do something at all, the verb for it: "they can't swim"."""
    said = told(tail)
    if (m := UNABLE.search(said)) and (m["rest"] is None or m["rest"].split()[0] in ("well", "very", "at", "properly", "good")) and m["deed"] not in EMPTY and (verb := plain.verb(m["deed"])):
        return verb
    m = next((m for way in LACKING if (m := way.search(said))), None)
    i = plain.thing(m["thing"]) if m else None
    return plain.memory.texts[i] if i is not None else None


def count(said: Iterable[tuple[str, str, str]], plain: Plain) -> dict[tuple[str, str], collections.Counter]:
    """How many different phrases say what is needed for what, what is done for what, and what follows what."""
    seen: dict[tuple[str, str], dict[str, set[str]]] = collections.defaultdict(lambda: collections.defaultdict(set))
    for event, relation, tail in said:
        if relation not in ("HinderedBy", "xNeed", "xIntent", "xEffect", "xWant", "xReact", "oReact") or (act := plain.deed(event)) is None:
            continue
        if relation in ("xReact", "oReact"):
            if (feeling := plain.feeling(tail)) is None:
                continue
            if relation == "oReact":
                if act.split()[0] not in EMPTY and {"my", "me", "i", *HURT}.isdisjoint(act.split()):
                    seen["moves", feeling][WHEN.sub("", act)].add(event)
                continue
            for of in dict.fromkeys((plain.about(act), act.split()[0])):
                seen["feels", of][feeling].add(event)
            for thing in {plain.memory.texts[i] for w in act.split()[1:] if (i := plain.noun(w)) is not None and plain.memory.noun[i] > 0.6 and plain.memory.conc[i] > 2}:
                seen["felt", thing][feeling].add(event)
            continue
        if relation in ("HinderedBy", "xNeed"):
            if relation == "HinderedBy":
                thing = lacking(tail, plain)
            else:
                i = plain.thing(m["thing"]) if (m := GETTING.match(told(tail))) else None
                thing = plain.memory.texts[i] if i is not None else None
            what = plain.purpose(act)
            if what and thing is not None and thing not in what and plain.harm.isdisjoint(thing.split()) and plain.memory.ids[thing] not in {plain.noun(w) for w in what.split()} and what.split()[0] != thing:
                seen["needs", thing][what].add(event)
        if relation == "xEffect" and plain.purpose(act) and (does := plain.act(told(tail).removeprefix("they ").removeprefix("to ").split())) and len(does.split()) <= 2 and does.split()[0] not in EMPTY and does.split()[0] != act.split()[0]:
            seen["led", does][plain.purpose(act)].add(event)
        if relation == "xIntent" and (free := plain.purpose(act)) and (aim := plain.act(told(tail).removeprefix("to ").split())) and FUN.match(aim):
            seen["leisure", ""][re.sub(r"^learn (?:how )?to ", "", free)].add(tail)
        for of in dict.fromkeys((plain.about(act), act.split()[0])):  # to "close window" as well as to "close"
            if relation in ("xIntent", "xEffect", "xWant") and (next_ := plain.act(told(tail).removeprefix("they ").removeprefix("to ").split())) and (next_ := plain.purpose(next_)) and next_.split()[0] != of.split()[0]:
                seen["aims" if relation == "xIntent" else "then", of][next_].add(event)
    return {key: collections.Counter({what: len(by) for what, by in told_.items()}) for key, told_ in seen.items()}


def said(part: str) -> Iterator[tuple[str, str, str]]:
    return ((r["event"], r["relation"], tail) for r in rows(part) for tail in r["tail"] if tail and tail.strip().lower() != "none")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--memory", type=Path, default=CACHE.parent / "creative" / "memory.sqlite")
    parser.add_argument("--out", type=Path, default=TABLE)
    args = parser.parse_args()
    found = count(said("train"), Plain(Memory(args.memory)))
    lines = ("\t".join([kind, key, *(f"{what}:{n}" for what, n in sorted(by.items(), key=lambda x: (-x[1], x[0])))]) + "\n" for (kind, key), by in sorted(found.items()))
    args.out.write_text(NOTICE + "".join(lines), encoding="utf-8")
    for kind in ("needs", "aims", "then", "led", "leisure", "feels", "felt", "moves"):
        some = [by for (k, _), by in found.items() if k == kind]
        print(f"{kind:6} {len(some)} words, {sum(map(len, some))} pairs, {sum(map(collections.Counter.total, some))} phrases")
    return 0


if __name__ == "__main__":
    sys.exit(main())
