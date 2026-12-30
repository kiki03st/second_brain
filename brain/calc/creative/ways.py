"""What if something were done in another way, or there were more of it: people ate only soup, everybody sneezed at once, shells took the place
of coins, children ruled the world, dreams could be recorded, giants turned up, bread cost twice as much.

What follows comes from what the memory knows. Who eats only soup eats no bread, and bakers have to look for other work. What takes the
place of coins is needed for what coins are needed for and lies where they lie. Who rules is not hunted, and does what they always did. What turns up
does what it is told to do, and who fights it has work. The frames around that are by hand (source: design), in the tables `if_only`, `if_together` and so on
of `stage.toml`.

`read` tells what a sentence supposes, or None: whatever it does not know stays with `were.py`, `whatif.py` and `suppose.py`.
"""

import random
import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from brain.calc.creative import needed, suppose, uses
from brain.calc.creative.forms import DID, VERB, did, doing, done, many
from brain.calc.creative.memory import PERSON, Memory
from brain.calc.creative.stage import (ANIMAL, ARTIFACT, BODY, FOOD, HARM, NAMES, TIME, acts, animals, big, cast, countable, counted, far, heads, known, livers, more, named, noun, one, plain, root, some,
                                       tied, with_it, workers)
from brain.calc.creative.think import IDEAL
from brain.calc.creative.words import GRAMMAR, PERSONS, UNSAID

NO = re.compile(r"\b(?:no|not|never|nobody|none|nothing|without|cannot|\w+n['’]t|no longer)\b")
CAN = r"(?:(?:could|can|would|will|had to|have to|has to|must|were allowed to|was allowed to|were able to|suddenly|all|just) )*"
ONLY = (re.compile(rf"^(?P<who>.+?) {CAN}(?:only|just) {CAN}(?P<verb>[a-z]+)(?P<small> (?:with|in|on|from|for|to|about))? (?P<what>.+)$"),
        re.compile(rf"^(?P<who>.+?) {CAN}(?P<verb>[a-z]+)(?P<small> (?:with|in|on|from|for|to|about))? only (?P<what>.+)$"))
BUT = re.compile(r"\bnothing (?:else )?(?:but|except|other than|than)\b")
SOME = re.compile(r"\b(?:only|just) (?:about |around )?(?:half|a (?:few|little|third|quarter|tenth|handful|single)|one|two|three|four|five|ten|once|twice)\b")  # so much, not that and nothing else
TOGETHER = re.compile(r"\b(?:(?:all )?at (?:exactly )?the (?:very )?same (?:time|moment|second|instant|hour)|all at once|at once|simultaneously|in unison|together)\b")
INSTEAD = (re.compile(r"^(?P<who>.+?) (?P<verb>[a-z]+)(?: (?:with|by|in|on|for))? (?P<new>.+?) (?:instead of|rather than|in place of) (?:with |by |in |on |for )?(?P<old>.+)$"),
           re.compile(r"^(?P<old>.+?) (?:was|were|is|are|got|had been|would be|could be) (?:all |suddenly )?(?:replaced|exchanged|swapped) (?:by|with|for) (?P<new>.+)$"),
           re.compile(r"^(?P<new>.+?) (?:replaced|took the place of|stood in for) (?P<old>.+)$"))
LIVED = re.compile(r"^(?:.+? )?(?:lived|live|lasted) (?:to be |for |only |until (?:they were )?)*(?P<long>twice as long|three times as long|ten times as long|(?:(?:a|two|three|five|ten) )?(?:hundred|thousand)(?: years)?(?: old)?|[1-9]\d\d+(?: years)?(?: old)?|half as long)$")
RULED = (re.compile(r"^(?P<what>.+?) (?:was|were|is|are|got|had been|would be|could be) (?:all |suddenly |only )*(?:ruled|run|led|governed|controlled|managed|headed|owned|guarded|taught) (?:only )?by (?P<who>.+)$"),
         re.compile(r"^(?P<who>.+?) (?:suddenly |all )*(?:ruled|ran|led|governed|controlled|managed|owned|(?:was|were|are|is) in charge of|took over|took charge of|became (?:the )?(?:rulers|masters|kings|leaders|owners) of) (?P<what>.+)$"))
POSSIBLE = re.compile(r"^(?P<what>.+?) (?:could|can) (?:now |suddenly |all |also )*be (?P<verb>[a-z]+)(?: (?:and|or|,) (?P<then>[a-z]+))?(?: (?:like|as|on|in|at|by|for|to|from|with|online|again|everywhere|forever).*)?$")
THERE = re.compile(r"^(?P<what>.+?) (?:suddenly |really |actually |all )*(?:(?:was|were|became|turned|turned out to be|came) real|existed|came to life|came alive|appeared|turned up|showed up|lived among us|lived (?:here|on earth|next door)|"
                   r"landed(?: on earth)?|came to earth|came to visit|came back|returned|moved in(?: next door)?|visited (?:us|earth|the earth))$")
AMOUNT = re.compile(r"^(?P<what>.+?) (?:suddenly |all |just )*(?P<how>doubled|tripled|quadrupled|rose|increased|soared|exploded|went up|halved|fell|dropped|decreased|sank|went down|(?:was|were|became|got|cost|lasted) (?:only )?(?:twice|half|three times|ten times|"
                    r"a hundred times) (?:as|the)?.*)$")
SIZE = re.compile(r"\bas (?!many|much|expensive|cheap|common|frequent|rare)\w+")
LESS = re.compile(r"\b(?:halved|fell|dropped|decreased|sank|went down|half|short|small|low|cheap|little|few)\b")
DAILY = re.compile(r"\bevery (?:single )?(?:day|night|morning|week|evening|month)$")
WITHOUT_END = re.compile(r"(?<!swapped)(?<!switched)(?<!exchanged)(?<!reversed)(?:^| )(?:every (?:single )?(?:day|night|hour|minute|morning|week)|all the time|non[- ]?stop|constantly|day and night|without (?:end|a break|stopping|a pause)|forever|around the clock|all (?:day|year|night)(?: long| round)?)$")
NEVER_STOPS = re.compile(r"^(?P<who>.+?) (?:would )?(?:never|did not|did ?n['’]?t) (?:stop|stopped|end|ended|cease|ceased) (?P<verb>[a-z]+ing)(?P<rest> .+)?$")
NEVER_ENDS = re.compile(r"^(?:the |this |a )?(?P<what>[a-z]+) (?:would )?(?:never|did not|did ?n['’]?t) (?:stop|stopped|end|ended|cease|ceased|let up)$")
FALLS = {form: name for name, forms in (("rain", "rained raining poured pouring drizzled"), ("snow", "snowed snowing"), ("hail", "hailed hailing"), ("storm", "stormed storming"), ("thunder", "thundered thundering")) for form in forms.split()}
SHARED = re.compile(rf"^(?P<who>.+?) {CAN}(?P<verb>[a-z]+) (?:exactly |all |only )*(?:one and )?the (?:very )?same (?P<what>[a-z ]+)$")
SECOND = re.compile(r"^there (?:was|were|is|are) (?:suddenly |really |actually )*(?:two|three|four|five|six|seven|ten|a hundred|a second|another|several|many) (?P<what>[a-z ]+?)(?: in the sky| above us| at night)?$")
EVERYBODY = r"(?:everybody|all people|people|we|you|one|humans|all of us|the whole world)"
MUST = re.compile(rf"^(?:it (?:was|were|is|became) (?:compulsory|mandatory|obligatory|the law|a law|required|a duty|everybody['’]?s duty) (?:to|for (?:everybody|people|us|all) to|that {EVERYBODY} (?:has to |have to |had to |must )?)"
                  rf"|{EVERYBODY} (?:all |suddenly )*(?:had to|have to|must|has to|(?:was|were|are|is) (?:forced|obliged|required) to)) ?(?P<act>[a-z].*)$")
ONE_ONLY = re.compile(r"^there (?:was|were|is|are) (?:only|just) (?:one|a single)(?: single)?(?: kind of| type of| sort of)? (?P<what>[a-z ]+?)(?: left| in the (?:whole )?world| on (?:the )?earth| for everybody| for all)*$")
EVERY = re.compile(r"^every (?:single )?(?P<what>[a-z]+) (?!day\b|night\b|time\b)[a-z]+")
DONE = (4, 10, 11)  # WordNet's fields of what is done, said and what happens
ONE_EACH = re.compile(r"^(?P<who>.+?) (?:had|have|has|got) (?:only|just) (?:one|a single)(?: single)? (?P<what>[a-z ]+)$")  # "trees had only one leaf"
A_DAY = re.compile(r"^(?P<who>.+?) (?P<verb>[a-z]+) (?:only|just) (?:one|a single)(?: single)? (?P<what>[a-z ]+?) (?:a|an|per|each|every) (?P<per>day|week|month|year|hour)$")
UNKNOWN = re.compile(rf"^(?:nobody|no one|{EVERYBODY} (?:did not|did ?n['’]?t|no longer|never)) (?:ever |really |suddenly )*(?:knew|know|remembered|remember|could tell|found out) (?P<what>(?:who|what|when|where|why|how|which)\b.+)$")
ONLY_WAY = (re.compile(r"^(?P<what>.+?) (?:was|were|is|are|became) (?:suddenly )?the only (?:way|means|method|chance) (?:to|of|for) (?P<act>.+)$"),
            re.compile(r"^(?:the ability to |being able to |it was only possible to )?(?P<act>.+?) (?:was|were|is|became) only possible (?:through|by|with|via|in|by means of) (?P<what>.+)$"))
EARLIER = re.compile(r"^(?P<what>.+?) (?:had been|was|were|had already been) (?:already )?(?:invented|discovered|developed|known|built|made) (?:(?:(?:many |hundreds of |thousands of |a hundred |a thousand |two hundred )?(?:years|centuries|decades|ages)|much|long|far) (?:earlier|ago|before)"
                     r"|(?:already )?(?:in|during|by) (?:the )?(?:middle ages|stone age|ancient [a-z]+|romans|egyptians|vikings|greeks|cave ?men))$")
OTHER_PURPOSE = re.compile(r"^(?P<what>.+?) (?:had been|was|were) (?:originally |first )?(?:built|made|invented|designed|created|meant|intended|used) for (?:(?:a|an|some|another|completely|totally|very|different|other) ?)+(?:purpose|reason|use|job|thing)?$|"
                           r"^(?P<which>.+?) (?:had been|was|were) (?:originally )?(?:built|made|invented|designed|created|meant|intended) for something else$")
CONSTANT = re.compile(r"^(?:the |our )?(?P<what>[a-z]+) (?:(?:would )?never (?:changed?|varied|vary)|(?:did not|did ?n['’]?t) (?:ever )?change|(?:always |forever )?(?:stayed|remained|was|were) (?:always |exactly )*the same(?: forever| for ?ever| all year(?: round| long)?| every day)?)$")
NIGHT_IS_DAY = re.compile(r"\b(?:day and night|night and day|days and nights|nights and days)\b.* (?:switched|swapped|exchanged|traded|reversed|places)\b|\b(?:swapped|switched|reversed|exchanged) (?:the )?(?:day and night|night and day|days and nights)\b|\bnight (?:was|were|became|turned into) (?:the )?day\b")
TIME_STOPS = re.compile(r"^(?:the )?time (?:suddenly )?(?:stopped|stops|stood still|stands still|froze|freezes|was frozen|came to a stop)\b")
WHENEVER = re.compile(r"^(?P<then>.+?),? (?:every time|each time|whenever|any time|as soon as|when) (?P<when>[^,]+)$|^(?:every time|each time|whenever|any time|as soon as) (?P<first>[^,]+), ?.+$")
AGELESS = re.compile(r"^(?P<who>nobody|no one|.+?) (?:(?:would )?(?:never|(?<=nobody )(?:ever )?|(?<=no one )(?:ever )?)(?: |(?<= ))(?:grew|grow|got|get|became|become|turned) (?:up|old|older|adults?|grown[- ]ups?)|(?:stayed|remained) (?:young|children|kids|a child)(?: forever| all their lives| all our lives)?"
                     r"|(?:stopped|did not|did ?n['’]?t) (?:age|aging|ageing|growing (?:up|old|older)|get older|getting older|grow (?:up|old|older)))$")
RIDDEN = frozenset(("ride", "board", "ride in", "ride on"))  # done with what takes one somewhere
DEAR = re.compile(r"^(?P<what>.+?) (?:suddenly )?(?:costs? (?:as much as|more than|a fortune|a (?:million|thousand|hundred)|millions|thousands|an arm)|(?:was|were|became) (?:as|more) (?:expensive|dear|valuable|precious) (?:as|than))\b.*$")
FREE = re.compile(r"^(?P<what>.+?) (?:suddenly )?(?:costs? (?:nothing|next to nothing|almost nothing|a (?:penny|cent))|(?:was|were|became) (?:all )?(?:for free|free of charge|given away(?: for free)?|free))(?: for (?:all|everybody))?$")
ONLY_DO = re.compile(r"^(?P<who>.+?) (?:could|can|would|will|(?:were|was) (?:able|allowed) to|had to) (?:only|just) (?P<verb>[a-z]+)$")
MANNERS = {way.replace("_", " "): name for name, of in NAMES["manner"].items() for way in of["of"].split()}
IN_A_WAY = re.compile(rf"\b(?:only|just|always|had to|have to|must)\b.* (?P<how>{'|'.join(sorted(MANNERS, key=len, reverse=True))})$")
THEIRS = {"my": "their", "our": "their", "your": "their", "myself": "themselves", "ourselves": "themselves", "yourself": "themselves", "yourselves": "themselves", "me": "them", "us": "them", "we": "they", "i": "they", "you": "them"}
END = re.compile(r"[,.?!;:]| and (?:then|what|how)\b| for (?:a|one) (?:day|week|month|year)$")
CRUEL = frozenset((*named("ill"), *named("cruel"), *named("hurting")))
SMALL = 0.3
TOOK = 8  # so many others come to mind


@dataclass(frozen=True)
class Way:
    """What is supposed: how ("only", "together", "instead", "ruled", "possible", "there", "up", "down", "endless", "shared", "second", "must", "whenever",
    "ageless", "time_stops", "night_is_day", "one_only", "one_each", "a_day", "unknown", "only_way", "earlier", "other_purpose", "constant", "free", "only_do", "manner"), of whom (nobody in particular: people), what is done, to what, and what it stands instead of or who rules."""

    how: str
    who: int | None = None
    verb: str = ""
    what: int | None = None
    other: int | None = None
    act: str = ""
    then: str = ""


def read(memory: Memory, text: str) -> Way | None:
    """What a sentence supposes, or None."""
    whole = text
    text = BUT.sub("only", " ".join(END.split(suppose.said(text).replace("everyone", "everybody"))[0].split()))

    def thing(words: str) -> int | None:
        got = [i for i in heads(memory, words) if memory.texts[i] not in suppose.FOLK and memory.texts[i] not in UNSAID and memory.texts[i] not in PERSONS]
        last = next((i for w in reversed(suppose.parts(words)) if w not in GRAMMAR and w not in suppose.FOLK and (i := noun(memory, w)) is not None), None)  # dreams, which nobody can picture
        return got[-1] if got else last if last is not None and memory.noun[last] > 0.45 and memory.texts[last] not in UNSAID and memory.texts[last] not in PERSONS else None

    def being(words: str) -> int | None:
        return next((i for w in reversed(suppose.parts(words)) if (i := noun(memory, w)) is not None and (i in cast(memory) or i in animals(memory) or i in workers(memory) or memory.texts[i] in named("everybody"))), None)

    def verb(word: str) -> str | None:
        i = root(memory, word) if word not in GRAMMAR else None
        return memory.texts[i] if i is not None and memory.noun[i] < (0.95 if word in VERB or word.endswith("ed") else 0.85) and memory.texts[i] not in HARM and memory.texts[i] not in UNSAID else None

    def somebody(words: str) -> int | None:
        """Who does it, or what; nobody in particular is None."""
        who = being(words) if suppose.FOLK.isdisjoint(suppose.parts(words)) else None
        return None if who is not None and memory.texts[who] in suppose.FOLK else who if who is not None or not suppose.FOLK.isdisjoint(suppose.parts(words)) else thing(words)

    def acted(words: list[str]) -> tuple[int, str, str] | None:
        """The first deed of a clause, after whose it is: where it stands, the verb, and the deed as said of others."""
        for k, w in enumerate(words[1:], 1):
            does = verb(w)
            if w in ("were", "was", "are", "is", "am") and words[k + 1:] and (q := memory.find(words[k + 1])) is not None and memory.noun[q] < 0.6:  # hungry
                return k, "be", " ".join(["be", *words[k + 1:]])
            if does and does not in ("be", "have") and (w in VERB or w != does and w.endswith("ed") or DID.get(w) == w or suppose.CAN.search(" ".join(words[:k])) is not None) and words[k - 1] not in suppose.A_NOUN:
                return k, does, " ".join([does, *(THEIRS.get(v, v) for v in words[k + 1:] if v not in suppose.JUST)])
        return None

    if m := WHENEVER.match(" ".join(suppose.said(whole).replace("everyone", "everybody").strip(" ?.!").split())):
        when = (m["when"] or m["first"]).split()
        if len(when) > 2 and when[0] in ("they", "it") and when[1] in ("were", "was", "are", "is") and m["then"] and (does := verb(when[2])) and (x := thing(" ".join(m["then"].split()[:3]))) is not None:
            return Way("whenever", verb=does, what=x, act=f"{does} {more(memory, x)}")  # "plants screamed when they were cut"
        if act := acted(when):
            return Way("whenever", verb=act[1], act=act[2])
    if TIME_STOPS.match(text):
        return Way("time_stops")
    if NIGHT_IS_DAY.search(text):
        return Way("night_is_day")
    if (m := EVERY.match(text)) and (x := noun(memory, m["what"])) is not None and memory.cat[x] in DONE and (does := verb(memory.texts[x])):  # "every lie made a sound"
        return Way("whenever", verb=does, act=does)
    if (m := ONE_ONLY.match(text)) and (x := noun(memory, m["what"].split()[-1])) is not None and memory.noun[x] > 0.45 and memory.texts[x] not in UNSAID | PERSONS:
        return Way("one_only", what=x)
    if (m := A_DAY.match(text)) and (x := thing(m["what"])) is not None and (does := verb(m["verb"])):
        return Way("a_day", who=somebody(m["who"]), verb=does, what=x, act=m["per"])
    if (m := ONE_EACH.match(text)) and (x := noun(memory, m["what"].split()[-1])) is not None and memory.cat[x] not in (TIME, BODY) and memory.texts[x] not in UNSAID | PERSONS and len(m["what"].split()) < 3 and "there" not in m["who"].split():
        return Way("one_each", who=somebody(m["who"]), what=x)
    if m := UNKNOWN.match(text):
        return Way("unknown", act=now(memory, m["what"]))
    for pattern in ONLY_WAY:
        if (m := pattern.match(text)) and (x := thing(m["what"]) or noun(memory, m["what"].split()[-1])) is not None:
            words = m["act"].split()
            if words[0].endswith("ing") and verb(words[0]):
                words[0] = verb(words[0])
            if (act := acted(["they", "could", *words])) and act[0] == 2:
                return Way("only_way", what=x, verb=act[1], act=act[2], then="" if m["what"].split()[0] in ("a", "an", "the") else m["what"].split()[-1])
    if (m := EARLIER.match(text)) and (x := thing(m["what"]) or noun(memory, m["what"].split()[-1])) is not None and x not in animals(memory) and x not in cast(memory):
        return Way("earlier", what=x, act=itself(memory, m["what"], x))
    if (m := OTHER_PURPOSE.match(text)) and (x := thing(m["what"] or m["which"])) is not None:
        return Way("other_purpose", what=x)
    if (m := CONSTANT.match(text)) and (x := noun(memory, m["what"])) is not None and m["what"] not in GRAMMAR and memory.noun[x] > 0.45 and x not in cast(memory) and x not in animals(memory) and memory.texts[x] not in UNSAID | PERSONS:
        return Way("constant", what=x, act=m["what"], then="the" if text.startswith(("the ", "our ")) else "")
    if (m := AGELESS.match(text)) and ((who := somebody(m["who"])) is None or memory.cat[who] in (PERSON, ANIMAL)):
        return Way("ageless", who=who if who is not None and memory.cat[who] == ANIMAL else None)
    if (m := SECOND.match(text)) and (x := noun(memory, m["what"].split()[-1])) is not None and memory.texts[x] in named("lone"):
        return Way("second", what=x)
    if (m := SHARED.match(text)) and (x := noun(memory, m["what"].split()[-1])) is not None and memory.noun[x] > 0.45 and (memory.cat[x] != TIME or memory.texts[x] == "birthday") and memory.texts[x] not in UNSAID | PERSONS:
        return Way("shared", verb=verb(m["verb"]) or "", what=x, act="many" if m["what"].split()[-1] not in (memory.texts[x], memory.texts[x].split(" ")[-1]) else "")
    if m := IN_A_WAY.search(text):
        if act := acted(text[: m.start("how")].split()):
            return Way("manner", who=somebody(" ".join(text.split()[: act[0]])), verb=act[1], act=f"{act[1]} {m['how']}", then=MANNERS[m["how"]])
    if (m := ONLY_DO.match(text)) and (does := verb(m["verb"])):
        return Way("only_do", who=somebody(m["who"]), verb=does, act=does)
    if (m := MUST.match(text)) and (act := acted(["they", "must", *m["act"].split()])) and act[0] == 2:
        return Way("must", verb=act[1], act=act[2])
    if (m := NEVER_ENDS.match(text)) and (x := noun(memory, m["what"])) is not None and memory.noun[x] > 0.5 and m["what"] not in GRAMMAR and memory.texts[x] not in UNSAID | PERSONS and x not in cast(memory) and (memory.cat[x] != TIME):
        return Way("endless", what=x, then="nonstop")  # the rain, the music
    if m := NEVER_STOPS.match(text) or WITHOUT_END.search(text):
        words = f"{m['who']} {m['verb']}{m['rest'] or ''}".split() if m.re is NEVER_STOPS else text[: m.start()].split()
        if words[:1] == ["it"] and len(words) > 1 and words[1] in FALLS and (x := memory.ids.get(FALLS[words[1]])) is not None:
            return Way("endless", what=x)
        act = (1, verb(m["verb"]), f"{verb(m['verb'])}{m['rest'] or ''}") if m.re is NEVER_STOPS and verb(m["verb"]) else acted(words) if m.re is WITHOUT_END else None
        if act and act[1] != "be":
            return Way("endless", who=somebody(m["who"] if m.re is NEVER_STOPS else " ".join(words[: act[0]])), verb=act[1], act=act[2], then="daily" if DAILY.search(text) else "nonstop")
    if (m := DEAR.match(text)) and (x := thing(m["what"])) is not None:
        return Way("up", what=x, act="price")
    if (m := FREE.match(text)) and (x := thing(m["what"])) is not None and x not in cast(memory) and x not in animals(memory) and x not in workers(memory):
        return Way("free", what=x)
    if m := AMOUNT.match(text):
        x = thing(m["what"].partition(" of ")[2] or m["what"]) if PRICES & set(suppose.parts(m["what"])) else thing(m["what"])
        measure = next((w for w in suppose.parts(m["what"]) if any(w in of or w.removesuffix("s") in of for of in MEASURES.values())), "")
        kind = next((k for k, of in MEASURES.items() if measure in of or measure.removesuffix("s") in of), "") if measure else "price" if re.search(r"\b(?:cost|expensive|cheap|dear)\b", m["how"]) else ""
        if kind or x is not None and not SIZE.search(m["how"]):  # how big or how long it is, `were.py` knows
            return Way("down" if LESS.search(m["how"]) else "up", what=x, act=kind)
    if (m := LIVED.match(text)) and (LIFE.search(text) or not heads(memory, text)):
        return Way("down" if LESS.search(m["long"]) else "up", act="life")
    for pattern in INSTEAD:
        if (m := pattern.match(text)) and (new := thing(m["new"])) is not None and (old := thing(m["old"])) is not None and new != old:
            return Way("instead", what=new, other=old, verb=(verb(m.groupdict().get("verb") or "") or "") if "verb" in m.groupdict() else "")
    if NO.search(text):
        return None
    for pattern in RULED:
        if (m := pattern.match(text)) and " led to " not in text and (what := thing(m["what"])) is not None and (who := being(m["who"]) or thing(m["who"])) is not None and countable(memory, who) != "mass":
            return Way("ruled", who=who, what=what)
    if (m := TOGETHER.search(text)) and (act := suppose.CAN.split(text[: m.start()])[-1].split()):
        k = next((k for k, w in enumerate(act) if (k or w not in suppose.FOLK) and w not in ("everybody", "all", "people", "the", "world") and verb(w)), None)
        if k is not None:
            return Way("together", who=being(" ".join(w for w in act[:k] if w not in suppose.FOLK)), verb=verb(act[k]), act=" ".join([verb(act[k]), *act[k + 1:]]))
    if (m := POSSIBLE.match(text)) and (x := thing(m["what"])) is not None and x not in cast(memory) and x not in animals(memory) and (does := verb(m["verb"])):
        return Way("possible", verb=does, what=x, then=verb(m["then"]) or "" if m["then"] else "")
    if (m := THERE.match(text)) and (x := being(m["what"])) is not None and memory.texts[x] not in named("everybody"):
        return Way("there", what=x)
    for pattern in ONLY if not SOME.search(text) else ():
        if (m := pattern.match(text)) and not suppose.WHEN.search(m["what"]) and (does := verb(m["verb"])) and (x := thing(m["what"])) is not None and memory.texts[x] not in ("thing", "object", "event", "something", "stuff"):
            small = (m["small"] or "").strip()
            return Way("only", who=being(m["who"]) if suppose.FOLK.isdisjoint(suppose.parts(m["who"])) else None, verb=f"{does} {small}".strip(), what=x)
    return None


MEASURES = {"price": frozenset("price cost rent tax fee fare toll bill".split()), "pay": frozenset("wage salary income pay pension allowance".split()),
            "life": frozenset("life lives lifespan lifetime childhood youth".split()), "free": frozenset("vacation holiday weekend break".split()), "people": frozenset("population humanity mankind".split())}
LIFE = re.compile(r"\b(?:life|lives|lifespan|lifetime|people|everybody|humans?|we|persons?|you)\b")
PRICES = MEASURES["price"] | {"prices", "costs", "rents", "taxes", "fees", "fares", "tolls", "bills"}


def now(memory: Memory, words: str) -> str:
    """A question as it is asked today: "how old they were" is "how old they are"."""
    said, out = {"was": "is", "were": "are", "had": "have", "could": "can", "would": "will", "did": "do"}, []
    for w in words.split():
        i = root(memory, w) if w not in GRAMMAR else None
        out.append(said.get(w, memory.texts[i] if i is not None and memory.texts[i] != w and (w.endswith("ed") or DID.get(memory.texts[i]) == w) else THEIRS.get(w, w)))
    return " ".join(out)


def itself(memory: Memory, words: str, x: int) -> str:
    """The thing as one speaks of what was invented: "time travel", "the computer"."""
    last = [w for w in words.split() if w not in ("the", "a", "an", "first", "very")]
    if words.split()[0] in ("the", "a", "an"):
        return f"the {' '.join(last)}"
    return f"the {memory.texts[x]}" if last[-1] != memory.texts[x].split(" ")[-1] else " ".join(last)


def follows(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    {"only": only, "together": together, "instead": instead, "ruled": ruled, "possible": possible, "there": there, "up": amount, "down": amount, "endless": endless, "shared": shared, "second": second,
     "must": must, "whenever": whenever, "ageless": whenever, "time_stops": whenever, "night_is_day": whenever, "one_only": one_only, "free": free, "only_do": only_do, "manner": manner,
     "one_each": one_each, "a_day": one_each, "unknown": unknown, "only_way": unknown, "earlier": unknown, "constant": unknown, "other_purpose": other_purpose}[new.how](memory, new, put, rng)


@lru_cache(maxsize=1024)
def ways_of(memory: Memory, who: int) -> tuple[tuple[float, str, int], ...]:
    """What they do, as far as it takes nobody and nothing else: cows moo, ghosts vanish."""
    alone, got = memory.deeds("alone", ""), []
    for act, w in memory.deeds("does", memory.texts[who]).items():
        i = memory.ids.get(act)
        if i is not None and act in alone and memory.noun[i] < 0.6 and memory.conc[i] < 4.5 and w > 1.0 and {act}.isdisjoint(HARM | UNSAID | CRUEL):
            got.append((min(1.0, w / 4), act, i))
    return tuple(sorted(got, key=lambda g: (-g[0], g[1])))


def said(key: str) -> tuple[tuple[str, str], ...]:
    """A table of what follows: the name of each frame, what is said."""
    return tuple(tuple(f.split(": ", 1)) for f in named(key) if f)


def tell(key: str, put: Callable[..., None], fields: dict[str, str], parts, strong: float, **clues: float) -> None:
    """Every frame of the table that asks for nothing that is not there."""
    for way, words in said(key):
        slots = set(re.findall(r"\{(\w+)\}", words))
        if slots <= fields.keys():
            put(way, words.format(**fields), parts, strong, **clues)


def names(memory: Memory, thing: int) -> dict[str, str]:
    """How it is spoken of, as many and as one, and whether there are or is."""
    mass = countable(memory, thing) == "mass"
    return {"them": more(memory, thing), "one": memory.texts[thing] if mass else one(memory, thing), "are": "is" if mass else "are", "it": "it" if mass else "them"}


@lru_cache(maxsize=1024)
def taken(memory: Memory, verb: str, but: int) -> tuple[tuple[float, int], ...]:
    """What else that is done to, the everyday things first."""
    small = verb.split(" ")[0]
    got = ((min(1.0, w / 4) * min(1.0, memory.freq[i] / 4), i) for name, w in memory.deeds("taker", small).items() if (i := memory.ids.get(name)) is not None and i != but
           and plain(memory, i) and memory.conc[i] > 4.4 and (memory.cat[i] == memory.cat[but]))
    return tuple(sorted(got, key=lambda x: (-x[0], x[1])))[:TOOK]


def only(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    x, verb, who = new.what, new.verb, "people" if new.who is None else more(memory, new.who)
    mine = {f"new_{k}": v for k, v in names(memory, x).items()} | {"act": verb, "who": who, "doing": f"{doing(verb.split(' ')[0])} {verb.partition(' ')[2]}".strip()}
    tell("if_only", put, mine, (x,), 0.4)
    if memory.cat[x] == FOOD:
        tell("if_only_food", put, mine, (x,), 0.45)
    for share, i in taken(memory, verb, x):
        clues = {"fit": share, "near": max(0.0, memory.near(x, i))}
        tell("if_no_other", put, mine | names(memory, i), (i,), 0.3 + 0.6 * share, **clues)
        for sure, w in livers(memory, i)[:2]:
            put("other work", f"{more(memory, w)} would have to look for other work", (w, i), 0.4 + 0.5 * share * sure, sure=sure, **clues)
    for sure, w in livers(memory, x)[:4]:
        put("rich", f"{more(memory, w)} would be the richest people in town", (w,), 0.4 + 0.4 * sure, sure=sure)
    brought(memory, x, put)


def brought(memory: Memory, x: int, put: Callable[..., None], way: str = "everybody has") -> None:
    """What comes of it, there is more of that now: cavities of sugar."""
    sources = [(1.0, x), *((0.8, i) for i in memory.out("made", x) if memory.cat[i] == FOOD)]
    for share, i in sources:
        for name, w in memory.deeds("brings", memory.texts[i]).items():
            y = memory.ids.get(name)
            if y is not None and name not in named("weak") and y != x and memory.near(i, y) > SMALL:
                flood = noun(memory, name.split(" ")[-1])  # flash floods
                put(way, f"there would be more {more(memory, y) if counted(memory, y) else many(name) if ' ' in name and flood is not None and counted(memory, flood) else name}", (y,), 0.3 + 0.6 * share * min(1.0, w / 0.15), sure=share * min(1.0, w / 0.15), near=max(0.0, memory.near(x, y)))


def together(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    who, act, verb = "people" if new.who is None else more(memory, new.who), new.act, new.verb
    rest = act.partition(" ")[2]
    fields = {"who": who, "act": act, "doing": f"{doing(verb)} {rest}".strip(), "did": f"{did(verb)} {rest}".strip()}
    x = memory.ids.get(verb)
    about = (x,) if x is not None else ()
    tell("if_together", put, fields, about, 0.4)
    for kind in ("loud", "shaking", "still"):
        if verb in named(f"done_{kind}"):
            tell(f"if_{kind}", put, fields, about, 0.5)
    for share, i in needed.takes(memory, verb):
        tell("if_runs_out", put, fields | names(memory, i), (i,), 0.3 + 0.6 * share, sure=share, near=max(0.0, memory.near(i, x)) if x is not None else 0.0)
    for then, n in memory.deeds("then", act).items() or memory.deeds("then", verb).items():
        put("then all", f"then everybody would {then} at the same time, too" if new.who is None else f"then the {who} would {then}", known(memory, [w for w in then.split() if w not in GRAMMAR]), 0.3 + 0.5 * min(1.0, n / 3), told=min(1.0, n / 3))
    if verb in named("done_still") or new.who is None:  # nobody does what others need
        for w, does, y, share in some(rng, duties(memory), 16):
            put("nobody left", f"nobody would be left to {does} the {more(memory, y)}", (w, y), 0.3 + 0.4 * share, sure=share)


@lru_cache(maxsize=8)
def duties(memory: Memory) -> tuple[tuple[int, str, int, float], ...]:
    """What somebody does for others by trade: a pilot flies the plane."""
    out = []
    for w in workers(memory):
        got = []
        for deed, n in memory.deeds("deed", memory.texts[w]).items():
            does, _, what = deed.partition(" ")
            verb, y = memory.ids.get(does), memory.ids.get(what)
            if verb is not None and y is not None and memory.noun[verb] < 0.5 and memory.freq[verb] > 2 and does not in HARM and memory.conc[y] > 4 and what not in UNSAID and what not in PERSONS and memory.near(w, y) > 0.35 and n > 1:
                got.append((n * memory.near(w, y), does, y, min(1.0, n / 6)))
        out += [(w, does, y, share) for _, does, y, share in sorted(got, key=lambda g: (-g[0], g[1]))[:1]]
    return tuple(out)


def instead(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    x, old = new.what, new.other
    fields = names(memory, x) | {f"old_{k}": v for k, v in names(memory, old).items()} | {"name": memory.texts[x], "old_name": memory.texts[old]}
    tell("if_instead", put, fields, (x,), 0.4, far=far(memory, x, (old,)))
    for p in needed.purposes(memory, old):
        put("needed for", f"people would need {fields['them']} to {p.act}", (x, *known(memory, [w for w in p.act.split() if w not in GRAMMAR])), 0.3 + 0.7 * p.said, told=p.said, near=p.near)
    for i in memory.things:
        if (w := memory.deeds("in", memory.texts[i]).get(memory.texts[old])) and plain(memory, i) and i not in (x, old) and memory.near(i, old) > SMALL:
            put("lies there", f"there would be {fields['them']} in every {memory.texts[i]}", (x, i), 0.3 + 0.6 * min(1.0, w / 5), sure=min(1.0, w / 5), near=max(0.0, memory.near(i, old)), far=far(memory, i, (x,)))
    for sure, w in livers(memory, old)[:6]:
        put("new to them", f"{more(memory, w)} would have to learn everything about {fields['them']}", (w, x), 0.3 + 0.5 * sure, sure=sure, far=far(memory, w, (x,)))
    for fit, act in acts(memory, old)[:10]:
        verb = act.split(" ")[0]
        put("done with", f"people would {with_it(act, fields['them'])}", (x, *known(memory, [verb])), 0.3 + 0.5 * fit, fit=fit, near=max((max(0.0, memory.near(x, i)) for i in known(memory, [verb])), default=0.0))
    for i in where(memory, x)[:6]:
        put("found there", f"the {more(memory, i)} would be full of people looking for {fields['them']}", (i, x), 0.6, near=max(0.0, memory.near(i, x)))


def spoken(memory: Memory, new: Way) -> tuple[dict[str, str], tuple[int, ...]]:
    """Who does it, what they do and the noun for it, and what of it the memory knows."""
    rest = new.act.partition(" ")[2]
    fields = {"who": "people" if new.who is None else more(memory, new.who), **({"act": new.act, "doing": f"{doing(new.verb)} {rest}".strip()} if new.act else {})}
    return fields, tuple(known(memory, [w for w in new.act.split() if w not in GRAMMAR]))


def endless(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    if (x := new.what) is not None and memory.texts[x] not in FALLS.values():
        for key in ("if_endless", "if_endless_nonstop"):
            tell(key, put, {"doing": more(memory, x) if countable(memory, x) == "one" else memory.texts[x]}, (x,), 0.4)
        brought(memory, x, put, "comes of it")
        return
    if x is not None:  # it rains
        tell("if_endless_weather", put, {"it": memory.texts[x]}, (x,), 0.45)
        brought(memory, x, put, "comes of it")
        for share, i in against(memory, x)[:6]:
            tell("if_endless_goods", put, names(memory, i), (i, x), 0.3 + 0.5 * share, sure=share, near=max(0.0, memory.near(i, x)))
        for b in sorted((b for b in animals(memory) if tied(memory, b, x) >= 0.1), key=lambda b: (-tied(memory, b, x), b))[:5]:
            put("only they", f"only the {more(memory, b)} would be happy", (b, x), 0.3 + 0.5 * tied(memory, b, x), tie=tied(memory, b, x))
        return
    fields, about = spoken(memory, new)
    tell("if_endless", put, fields, about, 0.4)
    tell(f"if_endless_{new.then}", put, fields, about, 0.4)
    if new.verb in named("done_loud"):
        tell("if_loud", put, fields, about, 0.5)
    for b in needed.beside(memory, "then", *new.act.partition(" ")[::2])[:8] if new.who is None else ():
        put("comes of it", f"people would {b.act} {'every day' if new.then == 'daily' else 'all the time'}, too", known(memory, [w for w in b.act.split() if w not in GRAMMAR]), 0.3 + 0.4 * b.sure, **b.clues)


@lru_cache(maxsize=256)
def against(memory: Memory, x: int) -> tuple[tuple[float, int], ...]:
    """What people say they have for it, the surest first: an umbrella for the rain."""
    word = re.compile(rf"\b{re.escape(memory.texts[x])}(?:y|ing|s|storms?|falls?)?\b")
    said = {i: sum(word.search(phrase) is not None for phrase in memory.uses(i)) for i in memory.things if memory.cat[i] == ARTIFACT and plain(memory, i) and not big(memory, i)}
    return tuple(sorted(((min(1.0, n / 3), i) for i, n in said.items() if n and memory.near(i, x) > SMALL), key=lambda g: (-g[0], g[1])))


def shared(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    x, them = new.what, more(memory, new.what)
    single = countable(memory, x) == "one" and new.act != "many"
    it = memory.texts[x] if single else them
    tell(f"if_shared_{memory.texts[x]}" if f"if_shared_{memory.texts[x]}" in NAMES else "if_shared", put,
         {"it": it, "them": them, "other": f"a different {it}" if single else f"other {them}", "own": f"a {it} of their own" if single else f"{them} of their own"}, (x,), 0.45)


def second(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    it = memory.texts[new.what]
    for key in ("if_second", f"if_second_{it}"):
        if key in NAMES:
            tell(key, put, {"it": it}, (new.what,), 0.45)


def must(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    fields, about = spoken(memory, new)
    tell("if_must", put, fields, about, 0.45)
    for share, i in needed.takes(memory, *new.act.partition(" ")[::2]):
        put("sold out", f"shops would run out of {more(memory, i)}", (i,), 0.3 + 0.5 * share, sure=share)
    does = [(min(1.0, w / 5), i) for name, w in memory.deeds("doer", new.verb).items() if (i := memory.ids.get(name)) is not None and i in workers(memory)]
    for share, w in sorted(does, key=lambda t: (-t[0], t[1]))[:6]:
        put("no work left", f"{more(memory, w)} would have to look for other work", (w,), 0.3 + 0.5 * share, sure=share)


def whenever(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    fields, about = spoken(memory, new)
    tell("if_ageless_animals" if new.how == "ageless" and new.who is not None else f"if_{new.how}", put, fields, about, 0.45)


def one_only(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    x = new.what
    tell("if_one_only", put, {}, (x,), 0.45)
    for sure, w in livers(memory, x)[:4]:
        put("other work", f"{more(memory, w)} would have to look for other work", (w,), 0.4 + 0.4 * sure, sure=sure)


def one_each(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    """Of what there were many each has one, or one is made a day."""
    x, who = new.what, new.who
    fields = {"it": memory.texts[x], "its": more(memory, x), "an_it": one(memory, x), "them": "people" if who is None else more(memory, who), "one": "somebody" if who is None else one(memory, who), "per": new.act, "do": new.verb}
    tell(f"if_{new.how}", put, fields, tuple(i for i in (x, who) if i is not None), 0.45)


def unknown(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    """What nobody knows, what alone leads there, what was there long before, and what never changes."""
    x = new.what
    first, _, rest = new.act.partition(" ")
    fields = {"what": new.act, "do": new.act, "doing": f"{doing(first)} {rest}".strip(), "it": new.act, "them": new.then or (more(memory, x) if x is not None else "")}
    if new.how == "constant":
        fields |= {"them": f"{new.then} {new.act}".strip()}
    tell(f"if_{new.how}", put, fields, tuple(i for i in (x, memory.ids.get(new.verb)) if i is not None), 0.45)


def other_purpose(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    """What it would be used for instead is what the thinker finds it good for; what it is for now somebody would find out by accident."""
    x = new.what
    it = f"the {memory.texts[x]}" if countable(memory, x) == "one" else memory.texts[x]
    tell("if_other_purpose", put, {"it": it}, (x,), 0.45)
    for idea in uses.imagine(memory, x, IDEAL["uses"], enough=6) if x in memory.things else ():
        i = memory.ids[idea.thing]
        put("as that", f"people would use {it} as {one(memory, i)} and nothing else", (x, i), 0.3 + 0.5 * idea.worth, works=uses.sure(memory, x, i))
    for p in needed.purposes(memory, x)[:4]:
        tell("if_other_purpose_do", put, {"it": it, "do": p.act}, (x,), 0.3 + 0.4 * p.said, told=p.said)


def free(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    x = new.what
    fields = names(memory, x)
    tell("if_free_ride" if RIDDEN & memory.deeds("done", memory.texts[x]).keys() and big(memory, x) else "if_free", put, fields | owned(memory, x, fields["them"]), (x,), 0.45)
    for sure, w in livers(memory, x)[:3]:
        put("other work", f"{more(memory, w)} would have to look for other work", (w,), 0.4 + 0.4 * sure, sure=sure)


def only_do(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    """What they can no longer do is what is near to it in meaning and done as it is, alone or not."""
    fields, about = spoken(memory, new)
    v = memory.ids[new.verb]
    alike = sorted(((memory.near(v, i), act, i) for act in memory.deeds("alone", "") if (i := memory.ids.get(act)) is not None and i != v and memory.noun[i] < 0.7 and act not in HARM | UNSAID | CRUEL and memory.freq[i] > 2), key=lambda a: (-a[0], a[1]))
    for near, act, i in [a for a in alike if a[0] > SMALL][:4]:
        tell("if_only_do", put, fields | {"other": act, "other_doing": doing(act)}, (i, v), 0.3 + 0.6 * near, near=near)


def manner(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    fields, about = spoken(memory, new)
    for frame in NAMES["manner"][new.then]["said"].split(";"):
        way, said_ = frame.strip().split(": ", 1)
        put(way, said_.format(**fields), about, 0.45)


@lru_cache(maxsize=1024)
def where(memory: Memory, thing: int) -> tuple[int, ...]:
    """The places outside where it lies."""
    name = memory.texts[thing]
    got = [(memory.deeds(kind, memory.texts[i]).get(name, 0.0) * max(0.0, memory.near(i, thing)), i) for kind in ("in", "on") for i in known(memory, named("places") + named("outside"))]
    return tuple(dict.fromkeys(i for w, i in sorted(got, key=lambda x: (-x[0], x[1])) if w > 0.4))


def ruled(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    y, x = new.who, new.what
    place = f"the {memory.texts[x]}" if x is not None and memory.texts[x] in named("lone") else more(memory, x) if x is not None else "everything"
    fields = {"rulers": more(memory, y), "ruler": one(memory, y), "place": place, "name": memory.texts[y]}
    tell("if_ruled", put, fields, (y,), 0.4, far=far(memory, y, (x,)) if x is not None else 0.0)
    for sure, w in livers(memory, x)[:4] if x is not None else ():
        put("takes orders", f"{more(memory, w)} would have to take orders from {fields['rulers']}", (w, y), 0.4 + 0.4 * sure, sure=sure, far=far(memory, w, (y,)))
    never = UNSAID | HARM | CRUEL if y not in animals(memory) else UNSAID | {"rape", "molest", "grope", "fondle"}
    for act, w in memory.deeds("done", memory.texts[y]).items():
        i = memory.ids.get(act.split(" ")[0])
        if i is not None and w > 1.5 and memory.noun[i] < 0.6 and act.split(" ")[0] not in named("honours") and never.isdisjoint(act.split(" ")):
            put("no longer allowed", f"it would be forbidden to {with_it(act, fields['rulers'])}", (y, i), 0.3 + 0.6 * min(1.0, w / 5), fit=min(1.0, w / 5))
    for share, act, i in ways_of(memory, y):
        tell("if_ruler_does", put, fields | {"act": act, "doing": doing(act)}, (y, i), 0.3 + 0.6 * share, fit=share)
    for i in fond(memory, y)[:6] if y in cast(memory) or y in animals(memory) or y in workers(memory) else ():  # a computer eats nothing
        tell("if_ruler_likes", put, fields | names(memory, i), (y, i), 0.3 + 0.6 * tied(memory, y, i), tie=tied(memory, y, i))


@lru_cache(maxsize=1024)
def fond(memory: Memory, who: int) -> tuple[int, ...]:
    """What they like to eat, as far as one is thought of with the other. Meat is nothing for a cow."""
    name = memory.texts[who]
    eats = who not in animals(memory) or name in named("foes") + named("eat_meat")
    got = [(tied(memory, who, i), i) for i in memory.things if memory.cat[i] == FOOD and plain(memory, i) and (eats or not set(memory.texts[i].split(" ")) & set(named("meats")))
           and (who not in animals(memory) or not {name, "food"} & set(memory.texts[i].split(" "))) and (who in animals(memory) or "food" not in memory.texts[i].split(" "))]
    return tuple(i for w, i in sorted(got, key=lambda x: (-x[0], x[1])) if w > (SMALL if who in animals(memory) else 0.5))[:TOOK]


def possible(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    x = new.what
    for verb in filter(None, dict.fromkeys((new.verb, new.then))):
        i = memory.ids.get(verb)
        fields = names(memory, x) | {"act": verb, "doing": doing(verb), "done": done(verb), "name": memory.texts[x]}
        tell("if_possible", put, fields, (x,), 0.45)
        for kind in ("kept", "traded"):
            if verb in named(f"done_{kind}"):
                tell(f"if_{kind}", put, fields, (x,), 0.55)
        does = [(min(1.0, w / 4), j) for name, w in memory.deeds("doer", verb).items() if (j := memory.ids.get(name)) is not None and j in workers(memory)]
        for w, j in sorted(does, key=lambda t: (-t[0], t[1]))[:6]:
            put("does it for a living", f"{more(memory, j)} would {verb} {fields['them']} for a living", (j, x), 0.3 + 0.6 * w, sure=w, near=max(0.0, memory.near(j, i)) if i is not None else 0.0)


def there(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    x = new.what
    fields = names(memory, x) | {"name": memory.texts[x]}
    tell("if_there", put, fields, (x,), 0.45)
    for share, act, i in ways_of(memory, x):
        tell("if_there_does", put, fields | {"act": act, "doing": doing(act)}, (x, i), 0.3 + 0.6 * share, fit=share)
    for sure, w in livers(memory, x)[:5]:
        put("work for them", f"{more(memory, w)} would have more work than ever", (w,), 0.4 + 0.4 * sure, sure=sure)
    for i in fond(memory, x)[:4]:
        put("shops sell", f"shops would sell {more(memory, i)} for {fields['them']}", (i, x), 0.3 + 0.5 * tied(memory, x, i), tie=tied(memory, x, i))


def owned(memory: Memory, x: int, them: str) -> dict[str, str]:
    """What one can have heaps of at home, and what one can lend as well."""
    small = not big(memory, x)
    return ({"small": them} if small else {}) | ({"kept": them} if small and memory.cat[x] != FOOD else {})


def amount(memory: Memory, new: Way, put: Callable[..., None], rng: random.Random) -> None:
    x, kind = new.what, new.act or "thing"
    key = f"if_{new.how}_{kind}"
    fields = names(memory, x) | {"name": memory.texts[x]} if x is not None else {}
    if kind == "price" and x is not None:
        fields |= owned(memory, x, fields["them"])
        fields["use"] = needed.handled(memory, x, fields["them"])
        fields |= {"single": memory.texts[x]} if countable(memory, x) == "one" else {}
    tell(key, put, fields, (x,) if x is not None else (), 0.45)
    if kind in ("life", "free", "pay") and new.how == "up":
        for act, n in some(rng, list(memory.deeds("leisure", "").items()), needed.MANY):
            tell(f"{key}_other", put, fields | {"other": act, "doing": f"{doing(act.partition(' ')[0])} {act.partition(' ')[2]}".strip()}, known(memory, [w for w in act.split() if w not in GRAMMAR]), 0.3 + 0.3 * min(1.0, n / 3), told=min(1.0, n / 3))
    if kind == "price" and x is not None:
        for works, i in needed.stand_ins(memory, x)[:8] if new.how == "up" else ():
            put("cheaper", f"people would use {more(memory, i)} instead of {fields['them']}", (i,), 0.3 + 0.6 * works, works=works)
        for sure, w in livers(memory, x)[:3]:
            put("rich" if new.how == "up" else "other work", f"{more(memory, w)} would {'be the richest people in town' if new.how == 'up' else 'have to look for other work'}", (w,), 0.4 + 0.4 * sure, sure=sure)
