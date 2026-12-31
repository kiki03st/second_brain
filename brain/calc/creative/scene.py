"""What a situation holds that is told in a few sentences: "You want to dry your socks before the party, but the dryer is broken." wants to
dry the socks and has no dryer.

By rules (source: design). What is wanted stands after "want to", "how could you" or "ways to". What is missing stands after "without" or
"forgot", or before "is broken". Who else is in it is told of as "your roommate", "a neighbor" or by a name. A deed is a verb and what it is
done to, said of you or of somebody else, done or only wished for, and what is said not to be done is none. Who does it is who is named first in the clause.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace

from brain.calc.creative.care import bereft
from brain.calc.creative.forms import VERB, doing
from brain.calc.creative.forms import many as many_of
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.stage import ANIMAL, ARTIFACT, OWN, TIME, heads, named, noun, root
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID

WORD = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z]+)*")
CLAUSE = re.compile(r"[.!?;:]\s*|,\s*(?:but|and|so|because|when|while|yet|then)?\s*|\s+(?:but|because|while|although|so that|and then|when|until|after|before)\s+|\s+and\s+(?=(?:you|he|she|they|it|your|the|his|her|their)\b)")
WANTS = re.compile(r"\b(?:want|wants|wanted|need|needs|needed|have|has|had|like|love|wish|try|tries|tried|trying|plan|plans|planned|hope|hopes|supposed|about|promised|going|decide|decided|asked|able) to (?!be (?:a|an|the)\b)(?P<goal>[^.,;?!]+)", re.I)
ASKS = re.compile(r"\b(?:how (?:else )?(?:can|could|do|would|might|will|should) (?:you|i|we|one|people|somebody|someone|they)|(?:ways?|ideas?|suggestions?|proposals?|solutions?)(?: \w+){0,4}? (?:to|how to|for)|what (?:else )?(?:can|could|would|should) "
                  r"(?:you|i|we|one) (?:do|use|try)(?: \w+){0,3}? (?:to|so that you(?: can)?)|"
                  r"what (?:else )?(?:can|could|might|should|would) (?:be done|(?:the|your|our|a) \w+(?: \w+)? do)(?: \w+){0,3}? to|in order to) (?P<goal>[^.,;?!]+)", re.I)
OF_ALL = re.compile(r"\b(?:can|could|might|should|would) (?:be done|(?:the|your|our|a) (?:city|town|village|school|company|government|state|mayor|police|library|hospital|museum|store|shop|office|park|boss|manager|principal|teachers?|parents?|owners?) do)\b", re.I)
WHAT_ABOUT = re.compile(r"\b(?:be done|do) (?:about|against) (?P<what>(?:the |all |all the |so much |too much )?(?!it\b|this\b|that\b|them\b)[a-z][a-z ]*)", re.I)  # "what can be done about the noise"
HOW_MANY = re.compile(r"^(?:(?:so |too |very )?(?:many|most|some|all|several|few)(?: of (?:the|your|our))?|more and more|a lot of|lots of|the|our|your|other) ", re.I)
OFTEN = frozenset("often always usually still just simply also regularly sometimes frequently constantly keep".split())
ASKED = re.compile(r"^\s*(?:please )?(?:name|list|give|find|think of|come up with|suggest)\b[^.?!]*?\b(?:to|how|for|of)\b", re.I)  # the request itself
STOPS = re.compile(r"\b(?:but|because|so that|before|after|when|while|which|who|without|unless|even though|although|and (?:is|are|was|were|am|you|he|she|they|it|there|[a-z]+ed|forgot|lost|broke|left|fell|got|had|was|were|did|don't|doesn't|can't|cannot|do not|does not|i|i'm|[a-z]+ (?:is|are|was|were)))\b.*$", re.I)
STORY = 60  # so many words make a story: what was wanted at its beginning is mostly done by its end, and not all that anybody does in it is the matter
FIRM = r"\b{0} (?:Company|Corporation|Corp|Inc|Ltd|School|College|University|Hospital|Hotel|Bank|Museum|Institute)\b|\b(?:management|staff|people|employees|workers|work(?:s|ed|ing)?|job|position) (?:\w+ ){{0,2}}at {0}\b"  # nobody of that name
AT_A_LOSS = re.compile(r"\b(?:not sure|unsure|(?:does|did|do)(?: not|n't) know|wonder(?:s|ed|ing)?|decided?|wants?|wanted|needs?|needed|should|has to|had to|would like|hop(?:es|ed|ing)|tr(?:ies|ied|ying) to)\b", re.I)
UNDER_WAY = re.compile(r"\bon (?:your|my|the|his|her|their) $", re.I)  # "on your way to work"
TOLD_TO = re.compile(r"\b(?:directed|asked|told|ordered|expected|hired|forced) (?P<who>[A-Za-z]+(?: [A-Za-z]+)?) to (?P<goal>[^.,;?!]+)", re.I)  # "asked Scott to improve the situation"
LOST = re.compile(r"\b(?P<who>[a-z]+) (?:is|are|was|were|does|do|did)(?: not|n't) (?:sure|know|certain)\b[^.;?!]*\bwhat to do\b", re.I)  # "the director is not sure what to do"
NOT_SO = re.compile(r"\b(?:does not|doesn't|do not|don't|did not|didn't|never|will not|won't|refuses?)\s*$", re.I)
WHEN_SO = re.compile(r"(?: (?:today|tonight|tomorrow|now|soon|again)| (?:this|next|every|on|by) (?:day|week|weekend|month|year|morning|evening|afternoon|night|summer|winter|spring|fall|monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow|tonight)"
                     r"| in the (?:morning|evening|afternoon))+$", re.I)  # "give a speech tomorrow"
OF_IT = r"(?:the |a |an |any |your |my |our |his |her |their |some |enough |own |right |proper |only |last |old |new |little |more )*"
OF_THAT = rf"(?:(?P<first>[a-z]+(?: [a-z]+)?) (?:in|on|of|at|from|under|behind|near|outside|inside) {OF_IT})?"  # "the elevator in your building is broken": it is the elevator
MISSING = [re.compile(way, re.I) for way in (
    rf"\bwithout (?:using |having )?{OF_IT}(?P<what>[a-z]+(?: [a-z]+)?)", rf"\b(?:forgot|forget|forgotten|lost|misplaced|lack|lacks|miss|left) {OF_IT}(?P<what>[a-z]+(?: [a-z]+)?)",
    rf"\b(?:have|has|had|got|there (?:is|are|was|were)|is|are) no (?:more )?{OF_IT}(?P<what>[a-z]+(?: [a-z]+)?)", rf"\b(?:do not|don't|does not|doesn't|did not|didn't|cannot|can't|could not|couldn't) (?:have|find|get|own|afford|bring|see) {OF_IT}(?P<what>[a-z]+(?: [a-z]+)?)",
    rf"\b(?:run|ran|is|are|be) out of {OF_IT}(?P<what>[a-z]+(?: [a-z]+)?)",
    rf"\b{OF_IT}{OF_THAT}(?P<what>[a-z]+(?: [a-z]+)?) (?:is|are|was|were|has|have|got|gets|suddenly|just|has just|have just)(?: \w+)? ?(?:broken|broke|missing|gone|lost|stolen|empty|torn|dead|flat|out of order|disappeared|vanished|died|failed|closed|stopped working)\b",
    rf"\b{OF_IT}{OF_THAT}(?P<what>[a-z]+(?: [a-z]+)?) (?:broke|breaks|doesn't work|does not work|won't start|isn't working|is not working|stopped working|died|ran out|tore|went out)\b",
    r"\b(?:need|needs|needed|craves?|would like) (?!to\b)(?:some |a |an |my |his |her |their |your |the |more |a new |hot |cold |fresh |clean )*(?P<what>[a-z]+(?: [a-z]+)?)",
)]
IDLE = re.compile(rf"\b{OF_IT}{OF_THAT}(?P<what>[a-z]+(?: [a-z]+)?) (?:won't|doesn't|does not|will not|isn't|is not|aren't|are not|can't|cannot|refuses to)(?: \w+ly)? (?:start|turn on|work|open|print|charge|heat|boil|cool|run|[a-z]+ing)\b", re.I)  # a machine that does not do what it is for
NOT = frozenset("not no never without cannot nobody nothing hardly neither nor".split())
ALWAYS = frozenset("always never often keeps constantly every sometimes frequently usually".split())
PAUSES = tuple(f"{w} breaks" for w in "lunch coffee tea smoke spring summer winter school bathroom commercial".split())  # nothing is broken
STATE = frozenset("is are was were be been being am".split())
ONES = frozenset("same only own first last next other wrong right".split())  # of such ones: "the same name", "the wrong turn"
BEFORE_VERB = frozenset("i you he she they we to can could will would must should may might did does do".split())
IN = frozenset("in on at under behind near inside above below between".split())  # "in its place lies a coin" tells of no deed
YOU, THEY = frozenset(("you", "i", "we")), frozenset(("he", "she", "they"))
SAID = frozenset("want need have wish try plan hope be do go come let seem think know feel say start begin decide lie stand sit appear happen tend continue remain depend belong consist matter realize imagine".split())  # what tells little of a deed
ONLY_WITH = frozenset(  # and what does so only with what it is done to
    "like love get keep tell ask stop make take give put leave turn find suggest place treat allow direct assign provide entice hire improve reduce maintain cause offer include contain require expect enable base concern receive notice consider set".split())
COMES = re.compile(r"(?:home )?(?:too )?(?:late|early)|over|(?:home )?(?:into|over|to|in|on|without|through|with) .+")  # what is told of who comes: too late, into your bed
UNDONE = re.compile(r"\b(?:never|refuses to|(?:does|do|will)(?: not|n't)|won't|always forgets to) (?P<do>(?!want|like|know|have|need|feel|think|believe|care|be|come|go|work|get|let|mean|seem|notice|understand)[a-z]+)(?P<what>[^.,;?!]*)", re.I)  # "never washes the dishes"
LATE = re.compile(r"\b(?:is|are) (?:always |often |usually |constantly )?(?:too )?late\b", re.I)
SUCH = frozenset("other better best many several these those such few various different more most new".split())  # what follows these is a thing, or several: "in other places"
TITLE = re.compile(r"\b(Dr|Mr|Mrs|Ms|Prof)\. ?(?=[A-Z])")
IS_ONE = frozenset("is are was were be been become becomes became as".split())  # "you are a student", "they work as a nurse": that is nobody else
AFTER = frozenset(("the", "a", "an", *OWN.values()))  # what follows these is a thing: "the trumpet"
NAMES = frozenset(named("first_names"))  # that are words as well: Rose, Mark, Jack
EVERY = frozenset("every all each for this last next one two three four five six ten twenty thirty forty fifty hundred".split())  # what comes before how long or how often
ADVERBS = frozenset("home today tonight tomorrow yesterday".split())  # "the last train home"
NEAR = 5  # so many words at most stand between a verb and what it is done to
SO_FAR = frozenset("almost nearly completely totally entirely very so quite already still always now too just really finally half all".split())  # may stand between "is" and what something is
FOLK = frozenset("friend roommate neighbor boss colleague coworker teacher classmate brother sister mother father parent son daughter child kid baby cousin uncle aunt grandmother grandfather grandparent partner husband wife boyfriend girlfriend "
                 "guest customer stranger landlord tenant manager visitor passenger driver waiter cook student pupil patient doctor nurse".split())


YOURS = {"i": "you", "my": "your", "me": "you", "mine": "yours", "myself": "yourself", "we": "you", "our": "your", "us": "you", "ours": "yours", "ourselves": "yourselves", "i'm": "you're", "am": "are"}  # who asks is answered
WHOSE = r"(?:the|my|our|your|his|her|their|all the|some|these|those) [a-z]+(?: [a-z]+)?"
KEEPS = re.compile(rf"(?:^|[.!?,;]\s+|\b(?:but|because|and|while|when|that)\s+)(?P<who>{WHOSE}) (?:keeps?|kept|is|are|was|were|has been|have been)(?: (?:always|constantly|slowly|already|just|still))* (?P<does>[a-z]{{2,}}ing)(?P<rest>(?: (?!and\b|or\b)[a-z'’]+)*)", re.I)
TOO_MANY = re.compile(r"\btoo (?:many|much) (?P<what>[a-z]+)", re.I)
TOO = re.compile(rf"\b(?P<who>{WHOSE}) (?:is|are|was|were|gets?|got|becomes?|became|seems?|feels?)(?: (?:just|way|far|always|still))* too (?P<how>[a-z]+)", re.I)
FORGETS = re.compile(r"\b(?:keeps?|kept|always|often|constantly) forget(?:ting|s)? (?:to )?(?P<what>[^.,;?!]+)", re.I)
UNABLE = re.compile(r"\b(?:i|you|we|he|she) (?:cannot|can[’']t|can not|could not|couldn[’']t) (?P<what>(?!find|afford|have|get|see|bring|own|seem|believe|help|do|be|decide|choose|agree)[^.,;?!]+)", re.I)
BESET = re.compile(r"\b(?P<how>distracted|overwhelmed|annoyed|bothered) (?:by|with) (?P<what>[^.,;?!]+)", re.I)
BESETS = {"distracted": "ignore", "overwhelmed": "deal with", "annoyed": "get used to", "bothered": "get used to"}
FEELS = re.compile(r"\b(?:i|you|we|he|she)(?:[’'](?:m|re|s)| am| are| is| was| were| feel| feels| felt)(?: (?:too|so|very|always|really|still|constantly|often))* (?P<state>[a-z]+(?: late)?)", re.I)
DULL = frozenset("interesting boring exciting confusing annoying tiring worrying frustrating depressing missing amazing surprising".split())  # what a thing is like, and not what it does
STATES, OPPOSITES = (dict(pair.split(":") for pair in named(k)) for k in ("states", "opposites"))  # what one wants who is tired, and how a bag should be that is too heavy
DEATH, GRAVE, DISASTER = (frozenset(named(k)) for k in ("death", "grave", "disaster"))
GONE = re.compile(  # and somebody whom nobody can find
    r"\b(?:child|children|kids?|son|daughter|baby|boy|girl|brother|sister|mother|mom|father|dad|wife|husband|family|girlfriend|boyfriend|friend|grand(?:mother|father|ma|pa|son|daughter|child))\b(?: (?:has|have|had|was|is|suddenly|just|still))*"
    r" (?:disappeared|vanished|(?:went|gone|goes) missing|missing(?! \w)|kidnapped|abducted)\b", re.I)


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
    crowd: tuple[str, str, bool] | None = None  # whom many of something is told of, "people", what they do, "throw litter on the street", and whether they do it
    for_all: bool = False  # it is not you alone who could do something about it
    story: bool = False  # it is told at length


def spoken(text: str) -> list[str]:
    """The words as they are said, "grandmother's" as one of them."""
    return [w.lower().replace("’", "'") for w in WORD.findall(text)]


def ending(text: str) -> str:
    """The second half of a story, in which stands what is still the matter."""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(sentences[len(sentences) // 2 :])


def wanted(memory: Memory, text: str, names: frozenset[str] = frozenset(), own: str = "") -> tuple[str, ...]:
    """What is asked for or wished, in the words of who tells it. What others want is no goal of yours, but what they do not want may be one:
    "your son does not want to eat vegetables" is told by somebody who would like to get their son to eat vegetables."""
    found = [m["goal"] for m in ASKS.finditer(text) if not UNDER_WAY.search(text[: m.start()])][::-1]
    for m in WANTS.finditer(text):
        before = CLAUSE.split(text[: m.start()])[-1]
        if by_you(memory, spoken(before), names, True, own):
            found += [] if NOT_SO.search(before) and m[0].split()[0].lower() in ("want", "like", "need", "plan", "try", "have", "hope") else [m["goal"]]
        elif (not_ := NOT_SO.search(before)) and m[0].split()[0].lower() in ("want", "wants", "like", "try", "plan", "need"):
            who = before[: not_.start()].strip()
            found.append(f"get {who if who.lower() in names else who[:1].lower() + who[1:]} to {m['goal']}")
    if own:  # what one has been told to do
        found = [m["goal"] for m in TOLD_TO.finditer(text) if own in m["who"].lower().split()] + found
    said = (WHEN_SO.sub("", " ".join(STOPS.sub("", g).split())) for g in found)
    if own:
        said = (re.sub(r"\b(?:his|her)\b", "your", re.sub(r"\b(?:himself|herself)\b", "yourself", g)) for g in said)
    return tuple(dict.fromkeys(g[0].lower() + g[1:] for g in said if g and g.split()[0].lower() not in ("be", "do", "have", "it", "this", "that", "solve", "go") or len(g.split()) > 2))


def left_undone(memory: Memory, text: str, people: Sequence[tuple[str, int | None]]) -> tuple[str, ...]:
    """What somebody else never does is what one would like to get them to do."""
    out = []
    for m in UNDONE.finditer(text):
        who = CLAUSE.split(text[: m.start()])[-1].strip().lower()
        if (name := next((name for name, _ in people if name.lower() == who), None)) and (verb := root(memory, m["do"].lower())) is not None and any(memory.deeds(kind, memory.texts[verb]) for kind in ("feels", "then", "doer")):
            what = re.sub(r"\bany ?more\b", "again", WHEN_SO.sub("", STOPS.sub("", m["what"])).strip())
            out.append(f"get {name} to {memory.texts[verb]} {what}".strip())
    return tuple(out)


def troubles(memory: Memory, text: str) -> tuple[str, ...]:
    """What could be done about what stands in the way: "the birds keep eating my fruit" asks to stop them from it, a bag that is too heavy to
    be made lighter, and who is tired wants to stay awake."""
    out = []
    a_thing = lambda who: (i := noun(memory, who.lower().split()[-1])) is not None and memory.noun[i] > 0.5 and memory.cat[i] not in (PERSON, TIME) and memory.texts[i] not in FOLK and memory.texts[i] not in UNSAID
    lower = lambda who: who[:1].lower() + who[1:]
    for m in KEEPS.finditer(text):
        rest = " ".join(STOPS.sub("", m["rest"]).split()[:5])
        if a_thing(m["who"]) and m["does"].lower() not in ("being", "having", "going", "missing", "feeling", "looking", "running", *DULL):
            out.append(f"stop {lower(m['who'])} from {m['does'].lower()} {rest}".strip())
    out += [f"get rid of the {m['what'].lower()}" for m in TOO_MANY.finditer(text) if a_thing(m["what"])]
    out += [f"make {lower(m['who'])} {OPPOSITES[m['how'].lower()].replace('_', ' ')}" for m in TOO.finditer(text) if m["how"].lower() in OPPOSITES and a_thing(m["who"])]
    out += [f"remember {'to ' if (i := root(memory, m['what'].split()[0].lower())) is not None and memory.noun[i] < 0.8 else ''}{STOPS.sub('', m['what']).strip()}" for m in FORGETS.finditer(text)]
    out += [WHEN_SO.sub("", STOPS.sub("", m["what"]).strip()) for m in UNABLE.finditer(text) if root(memory, m["what"].split()[0].lower()) is not None and not re.search(r"\bif\b[^.!?]*$", text[: m.start()], re.I)]
    out += [f"{BESETS[m['how'].lower()]} {STOPS.sub('', m['what']).strip()}" for m in BESET.finditer(text)]
    out += [STATES[state] for m in FEELS.finditer(text) if (state := m["state"].lower().replace(" ", "_")) in STATES or (state := state.split("_")[0]) in STATES]
    return tuple(dict.fromkeys(g for g in out if len(g.split()) > 1))


def absent(memory: Memory, text: str) -> tuple[int, ...]:
    """What there is none of, or what is of no use any more."""
    out = []
    for way in (*MISSING, IDLE):
        for m in way.finditer(text):
            if m["what"].lower().split()[-1] in ("it", "he", "she", "they", "you", "i", "we", "there") or m[0].lower().endswith(PAUSES):  # "in the morning it is gone"
                continue
            for what in filter(None, (m.groupdict().get("first"), m["what"])):
                words = what.lower().split()
                pair = memory.find(" ".join(words)) if len(words) > 1 else None
                i = pair if pair is not None and memory.noun[pair] > 0.5 else next((i for w in (words if len(words) == 1 or words[1] in GRAMMAR else words[::-1]) if w not in GRAMMAR and (i := noun(memory, w)) is not None and memory.noun[i] > 0.5), None)
                if i is not None and memory.conc[i] > 2.5 and memory.cat[i] not in (PERSON, TIME) and memory.texts[i] not in UNSAID and (way is not IDLE or memory.cat[i] == ARTIFACT):
                    out.append(i)
                    break
    return tuple(dict.fromkeys(out))


def named_so(memory: Memory, name: str) -> bool:
    """Is it nothing but a name, or a word that people are called by? Lena is, and Jack, Mango and Monday are not."""
    low = name.lower()
    return low in NAMES or memory.find(low) is None and low not in GRAMMAR and root(memory, low) is None


def others(memory: Memory, text: str) -> tuple[tuple[str, int | None], ...]:
    """Who else is told of: "your roommate", "a neighbor" as "the neighbor", or by a name."""
    out: dict[str, int | None] = {}
    first = {name for name, then in re.findall(r"(?:^|[.!?]\s+|\")([A-Z][a-z]{2,}) ([a-z]+)\b", text) if then in ("is", "was", "has", "had", "and", "who") or then in VERB or then.endswith(("s", "ed"))}  # a sentence begins with them
    for name in dict.fromkeys(re.findall(r"\b(?!Mrs\b|Prof\b)[A-Z][a-z]{2,}\b", text)):
        if re.search(FIRM.format(name), text):
            continue
        start = re.search(rf"(?:^|[.!?]\s+|\"){name}\b", text)
        if (name in first if start else True) and named_so(memory, name) or re.search(rf"\b(?:Dr|Mr|Mrs|Ms|Prof) {name}\b", text) or re.search(rf"\b(?:named|called|friend|roommate|brother|sister|neighbor|colleague|coworker|boss|teacher) {name}\b", text):
            out[name] = None
    for m in re.finditer(r"\b(your|my|our|the|a|an) ((?:[a-z]+ )?[a-z]+['’]s?) ([a-z]+)\b", text.lower()):  # "the baker's daughter"
        if (i := noun(memory, m[3])) is not None and memory.texts[i] in FOLK:
            out[f"{'your' if m[1] in ('your', 'my', 'our') else 'the'} {m[2]} {m[3]}"] = i
    words = [w for w in spoken(text) if not w.endswith(("'s", "s'"))]
    for k, w in enumerate(words):
        if w not in ("your", "my", "our", "the", "a", "an", "some", "another") or w in ("a", "an") and k and words[k - 1] in IS_ONE and "there" not in words[max(0, k - 3) : k]:
            continue
        for n, word in enumerate(words[k + 1 : k + 4], k + 1):
            if word == "member" and n > k + 1 and (i := memory.ids.get("member")) is not None:  # "a family member"
                out[f"{'your' if w in ('your', 'my', 'our') else 'the'} {words[n - 1]} member"] = i
                break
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


def hero(text: str, people: Sequence[tuple[str, int | None]]) -> str:
    """Whom a story is about in which there is no "you", in one word: who is told to do something, who does not know what to do, or the first who is named,
    where somebody wants something or does not know."""
    if not AT_A_LOSS.search(text) or any(w in YOU or w in ("your", "my", "our", "me") for w in spoken(text)):
        return ""
    names, called = [name for name, i in people if i is None], {name.split()[-1].lower() for name, _ in people}
    told = [n for m in TOLD_TO.finditer(text) for n in names if n in m["who"].split()]
    lost = [m["who"] for m in LOST.finditer(text) if m["who"].lower() not in GRAMMAR]
    if not told and lost and lost[-1].lower() not in called:  # it is about somebody of whom there is no more to tell, "the board of the club"
        return ""
    return next(iter(told + lost[-1:] + sorted((n for n in names if n), key=text.find)), "").lower()


def by_you(memory: Memory, words: Sequence[str], names: frozenset[str], before: bool, own: str = "") -> bool:
    """Is it you who does what is told after these words, or `own`, whom the story is about? Where they name nobody it is who did the last thing."""
    for w in words:
        if w in YOU or own and w == own:
            return True
        if own and w in ("he", "she"):
            return before
        if w in THEY or w in names or w not in GRAMMAR and (i := noun(memory, w)) is not None and (memory.noun[i] > 0.55 or memory.texts[i] in FOLK) and memory.cat[i] != TIME:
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
        often, said_before, clause_before, so_far = not ALWAYS.isdisjoint(words), clause_before, words, len(out)
        for k, w in enumerate(words):
            verb = root(memory, w) if w not in GRAMMAR else None
            before = words[k - 1] if k else ""
            if w in ("comes", "come") and often and not by_you(memory, words[:k], names, you, own) and (of := called(memory, words[:k], people) or who) and COMES.fullmatch(how_ := re.split(r" (?:and|or|every|each|all|at|during|for)\b", " " + " ".join(words[k + 1 :]))[0].strip()):
                out.append(Deed("come", None, f"come {how_}", w, False, often, of))  # it tells little of a deed but how or where to
                continue
            if next((b for b in words[:k][::-1] if b not in SO_FAR), "") in STATE and not w.endswith("ing"):  # "they are dry", "it was stolen", "it is almost empty"
                continue
            if verb is None or (name := memory.texts[verb]) in SAID or before in ("a", "an", "the", "its", "of", *OWN.values()) or before in EVERY and before not in ("all", "each", "for"):  # "the last train home"
                continue
            if before in SUCH and noun(memory, w) is not None or words[k + 1 : k + 2] == ["that"] and (k + 2 == len(words) or words[k + 2] in GRAMMAR or words[k + 2] in names):  # "in other places"; "finds that she is bored"
                continue
            if w in ("except", "last") or w == "back" and before in ("come", "came", "comes", "coming", "go", "goes", "went", "gone", "going", "be", "is", "was", "are", "were") or k > 1 and words[k - 2] in ("a", "an") and w == name and w not in VERB and noun(memory, before) is not None:  # a traffic jam; a dog barks
                continue
            if k > 1 and words[k - 2] in ("a", "an", "the", *OWN.values()) and (before in ONES or (how := memory.find(before)) is not None and memory.noun[how] < 0.1 and memory.out("as", how) and not memory.deeds("doer", before)):  # "the same name"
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
        if len(out) == so_far and YOU.isdisjoint(words) and STATE.isdisjoint(words) and (named_ := called(memory, words, people)):  # "Your roommate, Robert, also works there"
            you, who = False, named_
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
        if w in ("it", "him", "them") and not k or w in ADVERBS and (not k or words[k - 1] not in AFTER):  # "lose it in the park" is not done to the park
            break
        i = noun(memory, w) if w not in GRAMMAR else None
        if i is not None and memory.cat[i] == TIME and k and words[k - 1] in EVERY:  # "sing every night"
            break
        follows = noun(memory, words[k + 1]) if k + 1 < len(words) and words[k + 1] not in GRAMMAR and words[k + 1] not in ADVERBS else None
        if i is not None and (memory.noun[i] > 0.55 or k and words[k - 1] in AFTER and memory.noun[i] > 0.4) and (follows is None or memory.noun[follows] < 0.55):
            return i, list(words[: k + 1])
        if w in ("to", "that", "who", "which", "and", "or") and k:
            break
    return None, []


def crowd(memory: Memory, text: str) -> tuple[str, str, bool] | None:
    """What many do, or do not: "Many people throw litter on the street"."""
    for sentence in re.split(r"[.!?]\s*", text):
        words = WORD.findall(HOW_MANY.sub("", STOPS.sub("", sentence.split(",")[0])))
        k = next((k for k, w in enumerate(words[:3]) if (i := noun(memory, w.lower())) is not None and (memory.texts[i] in FOLK or memory.cat[i] in (PERSON, ANIMAL)) and w.lower() != memory.texts[i] or w.lower() == "people"), None)
        if k is None:
            continue
        after = [w for w in words[k + 1:] if w.lower() not in OFTEN]
        does = not after[:1] or after[0].lower() != "never" and not after[0].lower().endswith("n't") and [w.lower() for w in after[:2]] != ["do", "not"]
        after = after if does else after[1 if after[0].lower() != "do" else 2:]
        verb = root(memory, after[0].lower()) if after and after[0].lower() not in GRAMMAR else None
        if verb is not None and memory.texts[verb] == after[0].lower() and (memory.noun[verb] < 0.7 or len(after) > 1):
            return " ".join(w.lower() for w in words[: k + 1]), " ".join(after), does
    return None


def read(memory: Memory, text: str) -> Scene:
    text = text.replace("’", "'")
    titles = {m[2]: f"{m[1]}. {m[2]}" for m in re.finditer(TITLE.pattern + r"([A-Z][a-z]+)", text)}
    text = LATE.sub("always comes too late", TITLE.sub(r"\1 ", text))  # no sentence ends at a title
    people = others(memory, text)
    who, names = {i for _, i in people}, frozenset(name.lower() for name, i in people if i is None)
    who |= {memory.find(name) for name in names}
    story, own = len(spoken(text)) > STORY, hero(text, people)
    if own:  # it is not somebody else
        people = tuple((name, i) for name, i in people if name.split()[-1].lower() != own)
    if story:  # who is told of most comes first
        people = tuple(sorted(people, key=lambda p: (-len(re.findall(rf"\b{re.escape(p[0].split()[-1])}\b", text, re.I)), p[1] is not None)))
    missing, done = tuple(i for i in absent(memory, text) if i not in who), deeds(memory, text, names, people, own)
    verbs = {noun(memory, d.word) for d in done}  # "leaves dirty cups" is about no leaf
    things = tuple(i for i in heads(memory, ASKED.sub("", text)) if i not in who and i not in missing and i not in verbs and memory.cat[i] not in (PERSON, TIME) and memory.texts[i] not in UNSAID)
    late = ending(text) if story else text
    goals, many = wanted(memory, late, names, own), crowd(memory, text)
    if against := WHAT_ABOUT.search(text):
        goals = (f"reduce {against['what'].strip().lower()}", *goals)
    elif many and not goals:  # "What could be done about it?"
        goals = (f"stop {many[0]} from {doing(many[1].split()[0])} {many[1].partition(' ')[2]}".strip() if many[2] else f"get {many[0]} to {many[1]}",)
    goals += left_undone(memory, late, people)
    if many:
        goals = tuple(re.sub(r"\bthem\b", many[0], g, count=1) for g in goals)
    goals = tuple(dict.fromkeys((*goals, *(() if OF_ALL.search(text) else troubles(memory, late)))))
    if any("them" in g.split() for g in goals) and (them := next((w for w in reversed(spoken(text.split(" them", 1)[0])) if (i := noun(memory, w)) is not None and many_of(memory.texts[i]) == w != memory.texts[i] and i not in who), None)):
        goals = tuple(re.sub(r"\bthem\b", f"the {them}", g, count=1) for g in goals)  # the plants, spoken of before
    if re.search(r"\b(?:I|[Mm]y|[Ww]e|[Oo]ur)\b", text):
        goals = tuple(" ".join(YOURS.get(w.lower(), w) for w in g.split()) for g in goals)
    people, done = tuple((titles.get(name, name), i) for name, i in people), tuple(replace(d, who=titles.get(d.who, d.who)) for d in done)
    return Scene(goals, missing, people, things, done, many, OF_ALL.search(text) is not None, story)


def unknown(memory: Memory, text: str) -> bool:
    """Has the memory no word of it?"""
    return memory.phrase(w.lower() for w in WORD.findall(text)) is None


def mourning(memory: Memory, text: str) -> bool:
    """Is somebody dead in it, or an animal? A phone that died is none of them."""
    words = [w.lower() for w in WORD.findall(text)]
    somebody = lambda w: w in FOLK or w in ("he", "she", "they", "someone", "somebody", "everyone", "everybody", "you", "i") or (i := noun(memory, w)) is not None and memory.cat[i] in (PERSON, ANIMAL) and memory.noun[i] > 0.5
    return bereft(text) or not DEATH.isdisjoint(words) and any(somebody(w.removesuffix("'s")) for w in words)


def grave(text: str, of: frozenset[str] = GRAVE | DISASTER) -> bool:
    """Is it about an illness, an accident, violence, need or a disaster, where a joke would hurt?"""
    words = [w.lower() for w in WORD.findall(text)]
    return GONE.search(text) is not None or not of.isdisjoint((*words, *map(" ".join, zip(words, words[1:]))))
