"""What a situation holds that is told in a few sentences: "You want to dry your socks before the party, but the dryer is broken." wants to
dry the socks and has no dryer.

By rules (source: design). What is wanted stands after "want to", "how could you" or "ways to". What is missing stands after "without" or
"forgot", or before "is broken". Who else is in it is told of as "your roommate", "a neighbor" or by a name. A deed is a verb and what it is
done to, said of you or of somebody else, done or only wished for, and what is said not to be done is none. Who does it is who is named first in the clause.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from brain.calc.creative.forms import VERB
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.stage import ANIMAL, OWN, TIME, heads, named, noun, root
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID

WORD = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z]+)*")
CLAUSE = re.compile(r"[.!?;:]\s*|,\s*(?:but|and|so|because|when|while|yet|then)?\s*|\s+(?:but|because|while|although|so that|and then|when|until|after|before)\s+|\s+and\s+(?=(?:you|he|she|they|it|your|the|his|her|their)\b)")
WANTS = re.compile(r"\b(?:want|wants|wanted|need|needs|needed|have|has|had|like|love|wish|try|tries|tried|trying|plan|plans|planned|hope|hopes|supposed|about|promised|going|decide|decided|asked|able) to (?!be (?:a|an|the)\b)(?P<goal>[^.,;?!]+)", re.I)
ASKS = re.compile(r"\b(?:how (?:else )?(?:can|could|do|would|might|will|should) (?:you|i|we|one|people|somebody|someone|they)|(?:ways?|ideas?|suggestions?|proposals?|solutions?)(?: \w+){0,4}? (?:to|how to|for)|what (?:else )?(?:can|could|would|should) "
                  r"(?:you|i|we|one) (?:do|use|try)(?: \w+){0,3}? (?:to|so that you(?: can)?)|in order to) (?P<goal>[^.,;?!]+)", re.I)
ASKED = re.compile(r"^\s*(?:please )?(?:name|list|give|find|think of|come up with|suggest)\b[^.?!]*?\b(?:to|how|for|of)\b", re.I)  # the request itself
STOPS = re.compile(r"\b(?:but|because|so that|before|after|when|while|which|who|without|unless|even though|although|and (?:you|he|she|they|it|there|[a-z]+ed|forgot|lost|broke|left|fell|got|had|was|were|did))\b.*$", re.I)
AT_A_LOSS = re.compile(r"\b(?:not sure|unsure|(?:does|did|do)(?: not|n't) know|wonder(?:s|ed|ing)?|decided?|wants?|wanted|needs?|needed|should|has to|had to|would like|hop(?:es|ed|ing)|tr(?:ies|ied|ying) to)\b", re.I)
UNDER_WAY = re.compile(r"\bon (?:your|my|the|his|her|their) $", re.I)  # "on your way to work"
TOLD_TO = re.compile(r"\b(?:directed|asked|told|ordered|expected|hired|forced) (?P<who>[A-Za-z]+(?: [A-Za-z]+)?) to (?P<goal>[^.,;?!]+)", re.I)  # "asked Scott to improve the situation"
NOT_SO = re.compile(r"\b(?:does not|doesn't|do not|don't|did not|didn't|never|will not|won't|refuses?)\s*$", re.I)
WHEN_SO = re.compile(r"(?: (?:today|tonight|tomorrow|now|soon|again)| (?:this|next|every|on|by) (?:day|week|weekend|month|year|morning|evening|afternoon|night|summer|winter|spring|fall|monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow|tonight)"
                     r"| in the (?:morning|evening|afternoon))+$", re.I)  # "give a speech tomorrow"
OF_IT = r"(?:the |a |an |any |your |my |our |his |her |their |some |enough |own |right |proper |only |last |old |new |little |more )*"
MISSING = [re.compile(way, re.I) for way in (
    rf"\bwithout (?:using |having )?{OF_IT}(?P<what>[a-z]+(?: [a-z]+)?)", rf"\b(?:forgot|forget|forgotten|lost|misplaced|lack|lacks|miss|left) {OF_IT}(?P<what>[a-z]+(?: [a-z]+)?)",
    rf"\b(?:have|has|had|got|there (?:is|are|was|were)|is|are) no (?:more )?{OF_IT}(?P<what>[a-z]+(?: [a-z]+)?)", rf"\b(?:do not|don't|does not|doesn't|did not|didn't|cannot|can't|could not|couldn't) (?:have|find|get|own|afford|bring|see) {OF_IT}(?P<what>[a-z]+(?: [a-z]+)?)",
    rf"\b(?:run|ran|is|are|be) out of {OF_IT}(?P<what>[a-z]+(?: [a-z]+)?)",
    rf"\b{OF_IT}(?P<what>[a-z]+(?: [a-z]+)?) (?:is|are|was|were|has|have|got|gets|suddenly|just|has just|have just)(?: \w+)? ?(?:broken|broke|missing|gone|lost|stolen|empty|torn|dead|flat|out of order|disappeared|vanished|died|failed|closed|stopped working)\b",
    rf"\b{OF_IT}(?P<what>[a-z]+(?: [a-z]+)?) (?:broke|breaks|doesn't work|does not work|won't start|isn't working|is not working|stopped working|died|ran out|tore|went out)\b",
)]
NOT = frozenset("not no never without cannot nobody nothing hardly neither nor".split())
ALWAYS = frozenset("always never often keeps constantly every sometimes frequently usually".split())
PAUSES = tuple(f"{w} breaks" for w in "lunch coffee tea smoke spring summer winter school bathroom commercial".split())  # nothing is broken
STATE = frozenset("is are was were be been being am".split())
BEFORE_VERB = frozenset("i you he she they we to can could will would must should may might did does do".split())
IN = frozenset("in on at under behind near inside above below between".split())  # "in its place lies a coin" tells of no deed
YOU, THEY = frozenset(("you", "i", "we")), frozenset(("he", "she", "they"))
SAID = frozenset("want need have wish try plan hope be do go come let seem think know feel say start begin decide lie stand sit".split())  # what tells little of a deed
ONLY_WITH = frozenset("like love get keep tell ask stop make take give put leave".split())  # and what does so only with what it is done to
AFTER = frozenset(("the", "a", "an", *OWN.values()))  # what follows these is a thing: "the trumpet"
NAMES = frozenset(named("first_names"))  # that are words as well: Rose, Mark, Jack
EVERY = frozenset("every all each for this last next one two three four five six ten twenty thirty forty fifty hundred".split())  # what comes before how long or how often
NEAR = 5  # so many words at most stand between a verb and what it is done to
FOLK = frozenset("friend roommate neighbor boss colleague coworker teacher classmate brother sister mother father parent son daughter child kid baby cousin uncle aunt grandmother grandfather grandparent partner husband wife boyfriend girlfriend "
                 "guest customer stranger landlord tenant manager visitor passenger driver waiter cook student pupil patient doctor nurse".split())


DEATH, GRAVE = frozenset(named("death")), frozenset(named("grave"))
PASSED = re.compile(r"\bpass(?:ed|es|ing)? away\b", re.I)


@dataclass(frozen=True)
class Deed:
    verb: str
    what: int | None  # what it is done to
    said: str  # as it was told: "steal pizza"
    word: str  # the form of the verb that stands there
    you: bool  # done by you and not by somebody else
    often: bool  # again and again
    who: str = ""  # who else does it, as one calls them, where the clause tells


@dataclass(frozen=True)
class Scene:
    goals: tuple[str, ...]  # what is wanted, "reach the book", the last that is asked for first
    missing: tuple[int, ...]  # what is not there, or is broken
    people: tuple[tuple[str, int | None], ...]  # who else is in it, as one calls them: "your roommate"
    things: tuple[int, ...]  # what else is named
    deeds: tuple[Deed, ...]


def spoken(text: str) -> list[str]:
    """The words as they are said, "grandmother's" as one of them."""
    return [w.lower().replace("’", "'") for w in WORD.findall(text)]


def wanted(memory: Memory, text: str, names: frozenset[str] = frozenset(), own: str = "") -> tuple[str, ...]:
    """What is asked for or wished, in the words of who tells it. What others want is no goal of yours, but what they do not want may be one:
    "your son does not want to eat vegetables" is told by somebody who would like to get their son to eat vegetables."""
    found = [m["goal"] for m in ASKS.finditer(text) if not UNDER_WAY.search(text[: m.start()])][::-1]
    for m in WANTS.finditer(text):
        before = CLAUSE.split(text[: m.start()])[-1]
        if by_you(memory, spoken(before), names, True, own):
            found.append(m["goal"])
        elif (not_ := NOT_SO.search(before)) and m[0].split()[0].lower() in ("want", "like", "try", "plan", "need"):
            who = before[: not_.start()].strip()
            found.append(f"get {who if who.lower() in names else who[:1].lower() + who[1:]} to {m['goal']}")
    if own:  # what one has been told to do
        found = [m["goal"] for m in TOLD_TO.finditer(text) if own in m["who"].lower().split()] + found
    said = (WHEN_SO.sub("", " ".join(STOPS.sub("", g).split())) for g in found)
    if own:
        said = (re.sub(r"\b(?:his|her)\b", "your", re.sub(r"\b(?:himself|herself)\b", "yourself", g)) for g in said)
    return tuple(dict.fromkeys(g[0].lower() + g[1:] for g in said if g and g.split()[0].lower() not in ("be", "do", "have", "it", "this", "that", "solve", "go") or len(g.split()) > 2))


def absent(memory: Memory, text: str) -> tuple[int, ...]:
    """What there is none of, or what is of no use any more."""
    out = []
    for way in MISSING:
        for m in way.finditer(text):
            words = m["what"].lower().split()
            if words[-1] in ("it", "he", "she", "they", "you", "i", "we", "there") or m[0].lower().endswith(PAUSES):  # "in the morning it is gone"
                continue
            pair = memory.find(" ".join(words)) if len(words) > 1 else None
            i = pair if pair is not None and memory.noun[pair] > 0.5 else next((i for w in (words if len(words) == 1 or words[1] in GRAMMAR else words[::-1]) if w not in GRAMMAR and (i := noun(memory, w)) is not None and memory.noun[i] > 0.5), None)
            if i is not None and memory.conc[i] > 2.5 and memory.cat[i] not in (PERSON, TIME) and memory.texts[i] not in UNSAID:
                out.append(i)
    return tuple(dict.fromkeys(out))


def named_so(memory: Memory, name: str) -> bool:
    """Is it nothing but a name, or a word that people are called by? Lena is, and Jack, Mango and Monday are not."""
    low = name.lower()
    return low in NAMES or memory.find(low) is None and low not in GRAMMAR and root(memory, low) is None


def others(memory: Memory, text: str) -> tuple[tuple[str, int | None], ...]:
    """Who else is told of: "your roommate", "a neighbor" as "the neighbor", or by a name."""
    out: dict[str, int | None] = {}
    first = {name for name, then in re.findall(r"(?:^|[.!?]\s+|\")([A-Z][a-z]{2,}) ([a-z]+)\b", text) if then in ("is", "was", "has", "had", "and", "who") or then in VERB or then.endswith(("s", "ed"))}  # a sentence begins with them
    for name in dict.fromkeys(re.findall(r"\b[A-Z][a-z]{2,}\b", text)):
        start = re.search(rf"(?:^|[.!?]\s+|\"){name}\b", text)
        if (name in first if start else True) and named_so(memory, name) or re.search(rf"\b(?:named|called|friend|roommate|brother|sister|neighbor|colleague|coworker|boss|teacher) {name}\b", text):
            out[name] = None
    for m in re.finditer(r"\b(your|my|our|the|a|an) ((?:[a-z]+ )?[a-z]+['’]s?) ([a-z]+)\b", text.lower()):  # "the baker's daughter"
        if (i := noun(memory, m[3])) is not None and memory.texts[i] in FOLK:
            out[f"{'your' if m[1] in ('your', 'my', 'our') else 'the'} {m[2]} {m[3]}"] = i
    words = [w for w in spoken(text) if not w.endswith(("'s", "s'"))]
    for k, w in enumerate(words):
        if w not in ("your", "my", "our", "the", "a", "an", "some", "another"):
            continue
        for word in words[k + 1 : k + 4]:
            i = noun(memory, word) if word not in GRAMMAR else None
            if i is None or memory.texts[i] in UNSAID or memory.texts[i] not in FOLK and (memory.cat[i] != PERSON or memory.noun[i] < 0.7 or memory.texts[i] in PERSONS or memory.conc[i] < 3.5):
                continue
            if i not in out.values():
                out[f"{'your' if w in ('your', 'my', 'our') else 'the'} {word}"] = i
            break
    return tuple(out.items())


def then(memory: Memory, words: list[str]) -> list[str]:
    """A clause without what tells at its beginning when it is: "on Monday", "in the morning"."""
    k = next((k for k, w in enumerate(words[:4]) if (i := noun(memory, w)) is not None and memory.cat[i] == TIME), None)
    return words if words[0] not in IN else words[k + 1 :] if k is not None else []


def hero(text: str, names: Sequence[str]) -> str:
    """Whom a story is about in which there is no "you": who is told to do something, or the first who is named, where somebody wants something or does not
    know what to do."""
    if not AT_A_LOSS.search(text) or any(w in YOU or w in ("your", "my", "our", "me") for w in spoken(text)):
        return ""
    told = [n for m in TOLD_TO.finditer(text) for n in names if n in m["who"].split()]
    return next(iter(told + sorted((n for n in names if n), key=text.find)), "").lower()


def by_you(memory: Memory, words: Sequence[str], names: frozenset[str], before: bool, own: str = "") -> bool:
    """Is it you who does what is told after these words, or `own`, whom the story is about? Where they name nobody it is who did the last thing."""
    for w in words:
        if w in YOU or own and w == own:
            return True
        if own and w in ("he", "she"):
            return before
        if w in THEY or w in names or w not in GRAMMAR and (i := noun(memory, w)) is not None and memory.noun[i] > 0.55 and memory.cat[i] != TIME:
            return False
    return before


def called(memory: Memory, words: Sequence[str], people: Sequence[tuple[str, int | None]]) -> str:
    """The last of these words that is one of the people told of, as one calls them."""
    for w in reversed(words):
        i = noun(memory, w) if w not in GRAMMAR else None
        for name, of in people:
            if name.lower() == w or of is not None and of == i:
                return name
    return ""


def deeds(memory: Memory, text: str, names: frozenset[str] = frozenset(), people: Sequence[tuple[str, int | None]] = (), own: str = "") -> tuple[Deed, ...]:
    """Who does what to what. A verb is one that texts tell of as done by somebody or to something."""
    out: list[Deed] = []
    you, who, clause_before = True, "", ()
    for clause in CLAUSE.split(text):
        words = spoken(clause)
        if not words or not (words := then(memory, words)):
            continue
        often, said_before, clause_before = not ALWAYS.isdisjoint(words), clause_before, words
        for k, w in enumerate(words):
            verb = root(memory, w) if w not in GRAMMAR else None
            before = words[k - 1] if k else ""
            if before in STATE and not w.endswith("ing"):  # "they are dry", "it was stolen"
                continue
            if verb is None or (name := memory.texts[verb]) in SAID or before in ("a", "an", "the", "its", "of", *OWN.values()):
                continue
            is_verb = memory.noun[verb] < 0.6 or w in VERB or w != name and (w.endswith("ed") or w.endswith("ing")) or before in BEFORE_VERB
            if not is_verb or not (memory.deeds("feels", name) or memory.deeds("then", name) or memory.deeds("doer", name)) or any(b in NOT or b.endswith("n't") for b in words[:k]):
                continue
            if "who" in words[:k] and "you" not in words[(told := max(n for n in range(k) if words[n] == "who")) : k]:  # "your roommate, who has eaten it"
                you, who = False, called(memory, [*said_before, *words[:told]], people) or who
            else:
                you = by_you(memory, words[:k], names, you, own)
                who = "" if you else called(memory, words[:k], people) or who
            what, said = done_to(memory, words[k + 1 : k + 1 + NEAR], names)
            if what is None and name in ONLY_WITH:
                continue
            out.append(Deed(name, what, " ".join([name, *said]), w, you, often, who))
    return tuple(dict.fromkeys(out))


def done_to(memory: Memory, words: Sequence[str], names: frozenset[str] = frozenset()) -> tuple[int | None, list[str]]:
    """The first thing named after a verb, and the words up to it."""
    for k, w in enumerate(words):
        if w.endswith("'s") or w in names:
            continue
        if w in ("you", "me", "us") and not k:  # "call you every weekend", but "give you a book"
            if len(words) < 2 or words[1] not in AFTER and (noun(memory, words[1]) is None or words[1] in GRAMMAR):
                return None, ["you"]
            continue
        if w in ("it", "him", "them") and not k:  # "lose it in the park" is not done to the park
            break
        i = noun(memory, w) if w not in GRAMMAR else None
        if i is not None and memory.cat[i] == TIME and k and words[k - 1] in EVERY:  # "sing every night"
            break
        follows = noun(memory, words[k + 1]) if k + 1 < len(words) and words[k + 1] not in GRAMMAR else None
        if i is not None and (memory.noun[i] > 0.55 or k and words[k - 1] in AFTER and memory.noun[i] > 0.4) and (follows is None or memory.noun[follows] < 0.55):
            return i, list(words[: k + 1])
        if w in ("to", "that", "who", "which", "and", "or") and k:
            break
    return None, []


def read(memory: Memory, text: str) -> Scene:
    people = others(memory, text)
    who, names = {i for _, i in people}, frozenset(name.lower() for name, i in people if i is None)
    who |= {memory.find(name) for name in names}
    own = hero(text, [name for name, i in people if i is None])
    if own:  # it is not somebody else
        people = tuple((name, i) for name, i in people if name.lower() != own)
    missing, done = tuple(i for i in absent(memory, text) if i not in who), deeds(memory, text, names, people, own)
    verbs = {noun(memory, d.word) for d in done}  # "leaves dirty cups" is about no leaf
    things = tuple(i for i in heads(memory, ASKED.sub("", text)) if i not in who and i not in missing and i not in verbs and memory.cat[i] not in (PERSON, TIME) and memory.texts[i] not in UNSAID)
    return Scene(wanted(memory, text, names, own), missing, people, things, done)


def unknown(memory: Memory, text: str) -> bool:
    """Has the memory no word of it?"""
    return memory.phrase(w.lower() for w in WORD.findall(text)) is None


def mourning(memory: Memory, text: str) -> bool:
    """Is somebody dead in it, or an animal? A phone that died is none of them."""
    words = [w.lower() for w in WORD.findall(text)]
    somebody = lambda w: w in FOLK or w in ("he", "she", "they", "someone", "somebody", "everyone", "everybody", "you", "i") or (i := noun(memory, w)) is not None and memory.cat[i] in (PERSON, ANIMAL) and memory.noun[i] > 0.5
    return PASSED.search(text) is not None or not DEATH.isdisjoint(words) and any(somebody(w.removesuffix("'s")) for w in words)


def grave(text: str) -> bool:
    """Is it about an illness, an accident, violence or need, where a joke would hurt?"""
    words = [w.lower() for w in WORD.findall(text)]
    return not GRAVE.isdisjoint((*words, *map(" ".join, zip(words, words[1:]))))
