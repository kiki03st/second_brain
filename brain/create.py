"""The command `create`: the role "창의 사고" on the structure, then the calculation with the stages the role still has.

    python -m brain create all 우산                  everything below that can be asked about a thing, one after the other
    python -m brain create question "우산으로 뭘 할 수 있을까?"   any of the questions below, put in one's own words

    python -m brain create uses 벽돌                 new uses for an object
    python -m brain create as 우산 화분               whether a thing would do as something else, and what would do better
    python -m brain create instead 의자              what could be used in place of a thing
    python -m brain create like 느린 기차            what a thing with a quality is like
    python -m brain create link cottage swiss cake   one word that goes with all of them
    python -m brain create apart                     ten words as different from each other as possible
    python -m brain create free 의자                 the first words that come to mind

These are answered with sentences. They are thought in English, which is what the memory was made of, and told in Korean, too:

    python -m brain create so 큰                     what is so, said unusually
    python -m brain create next "옷장을 열었더니"         how it goes on
    python -m brain create whatif "고양이가 말을 할 수 있다면?"  what would follow; of one word what if there were no more of it: whatif 잠
    python -m brain create ask 연필                  questions about a thing
    python -m brain create why "강이 빨갛게 변했다"       why that may be
    python -m brain create improve "길을 잃은 개를 찾는 방법"    inventions for a purpose; or a thing made better: improve 우산
    python -m brain create poem 우정                 four lines that rhyme
    python -m brain create story 사다리 꿀 잠        a little story with these words
    python -m brain create draw arc                  pictures made of given lines, as an SVG file

These are asked and answered in English only, but for nick, which knows the Korean names of things:

    python -m brain create solve "Your neighbour plays the drums every night."     what one could do about it
    python -m brain create combine "warm the soup"   two things that do it together
    python -m brain create title "A fisherman pulls an old boot out of the sea."   titles for a story
    python -m brain create research "You find a cave where nobody has ever been."  what one could look into there
    python -m brain create experiment "You think that dogs understand music."      how to find out whether that is so
    python -m brain create bright "You missed your train."      what is good about it
    python -m brain create feels "You missed your train."       how that feels, in a sentence
    python -m brain create feelings "You missed your train."    three feelings that go with it
    python -m brain create feeling joy               a word made of two that says what a feeling is like
    python -m brain create evoke amused              what a show could bring to make people feel so
    python -m brain create nick 우산                 nicknames for a thing

And one with notes:

    python -m brain create tune "도 도 솔 솔 라 라 솔2"          how a tune goes on after its first bar, as a sound file
"""

import argparse
import math
import random
import re
import sqlite3
import sys
import wave
from collections.abc import Collection
from dataclasses import replace
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

from brain.calc.creative import apart, asked as put, draw, free, hear, improve, kinds, liken, link, phrases, scene, serve, situation, speak, stage, suppose, tune, uses, works
from brain.calc.creative.care import bereft, beset, heavy, in_need
from brain.calc.creative.forms import american
from brain.calc.creative.hangul import particle
from brain.calc.creative.hear import WHY, Heard
from brain.calc.creative.korean import HANGUL, Known, Sense, deed, described, korean, mistaken, senses, somebody, usual_kind, with_particle
from brain.calc.creative.memory import LAYOUT, MADE, PERSON, SOLID, Memory
from brain.calc.creative.people import GAIN, Kept, nature, person
from brain.calc.creative.think import IDEAL, Mind, filled
from brain.calc.creative.words import LAND, LANDS, NO_OBJECTS, PEOPLES, PERSONS, PERSONS_KO, UNSAID, UNSAID_KO, singulars, tokens
from brain.circuit import NotStarted, RoleResult, able, helpless, run_role
from brain.model import STAGES, Brain, Circuit, Reading

ROLE = "creative_thinking"
MEMORY = Path(__file__).resolve().parents[1] / ".cache" / "creative" / "memory.sqlite"
TURNS = 60  # what a simulated person gets: 8 turns are 15 seconds, so about two minutes
STAGE_NAMES = {"search": "떠올리기", "judge": "쓸모 평가", "value": "가치 매기기", "switch": "방향 바꾸기"}
FREE = (("흔한 쪽", 2.0), ("보통", 1.0), ("드문 쪽", 0.2))  # how closely the middle person's first word follows the strongest links
TRIES = 60  # how often somebody looks for a first word that can be said. Six are asked for
HELPED = frozenset("deaf disabled homeless autistic".split())  # names of groups that a purpose may be about if it helps them
HELPING, BETTER = frozenset("help teach enable allow let support".split()), frozenset("easier safer friendlier better simpler cheaper".split())
REMEDY = "  tools/fetch_creative.py와 tools/build_creative.py를 차례로 실행하면 만들어집니다"
Asked = tuple[int, str | None]  # a word of the memory and the Korean name it was asked by
VERDICTS = (0.43, "쓸 만합니다"), (0.2, "아쉬운 대로 쓸 수 있습니다"), (0.0, "그렇게 쓰기 어렵습니다")  # raters say of 57 of 100 answers of people that they work
SPARE = 10  # ideas on top of those asked for, because some go by a name that was already said and some are not to be said
ANYTHING = frozenset("것 것들 거 물건 물건들 사물 thing things something anything".split())  # "red things": a quality and no topic
VERY = frozenset("아주 매우 몹시 무척 너무 정말 진짜 참 꽤 더 가장 제일 굉장히 대단히 엄청 엄청나게 훨씬 조금 약간 상당히 very really so too quite extremely".split())
ARTICLES = ("a", "an", "the")
TO_DO = frozenset("to you would could can cannot i we they never ever".split())  # before a verb, as a rule, and not right before a noun
DOES = frozenset("that who which it he she somebody everybody nobody".split())  # the same where it is said of one: "that whistles"
MISSING = {"uses": "기억에 없는 물건입니다", "free": "연상 자료에 없는 말입니다", "tale": "기억에 없는 말입니다", "quality": "어떤 성질인지 기억에 없는 말입니다", "topic": "기억에 없는 말입니다"}
WHOM = {  # what is not asked of persons and peoples
    "uses": "사람은 물건이 아니라서 새 쓰임을 묻지 않습니다", "topic": "사람을 무엇에 빗대면 깎아내리는 말이 되기 쉬워서 묻지 않습니다",
    "quality": "사람을 가리키는 말입니다. 그런 것이 무엇인지 물으면 깎아내리는 말이 되기 쉬워서 묻지 않습니다",
    "free": "사람들을 묶어 부르는 말입니다. 오래된 연상 자료가 이런 말에 모욕을 이어 놓아서 묻지 않습니다",
    "tale": "사람들을 묶어 부르는 말입니다. 이런 말로 지은 이야기는 깎아내리는 말이 되기 쉬워서 짓지 않습니다",
    "link": "사람들을 묶어 부르는 말입니다. 이런 말과 붙어 다니는 말에는 모욕이 많아서 묻지 않습니다",
}
WHAT = {  # and what is not asked of other words
    "uses": ((NO_OBJECTS, "몸, 병, 죽음 같은 것은 물건이 아니라서 새 쓰임을 묻지 않습니다"), (LANDS, "나라나 지역은 물건이 아니라서 새 쓰임을 묻지 않습니다")),
    "topic": ((LANDS, "나라나 지역을 무엇에 빗대면 그곳 사람들을 깎아내리는 말이 되기 쉬워서 묻지 않습니다"),),
}
TOLD = {  # what is answered with sentences: what is asked about, or None for a sentence, how it is asked, and how many answers are given
    "so": ("quality", "{} 것", 10), "next": (None, "", 10), "whatif": ("topic", "{이} 없어진다면", 10), "ask": ("uses", "{}에 대한 질문", 10), "why": (None, "", 10),
    "improve": ("uses", "{을} 더 낫게 고치기", 10), "poem": ("topic", "{}에 부치는 네 줄 시", 3), "story": ("tale", "{이} 나오는 이야기", 1), "nick": ("uses", "{}의 별명", 10),
    "solve": (None, "", 5), "combine": (None, "", 10), "title": (None, "", 10), "research": (None, "", 10), "experiment": (None, "", 5), "bright": (None, "", 5),
    "feels": (None, "", 5), "feelings": (None, "", 5), "feeling": (None, "", 10), "evoke": (None, "", 5),
}
NUMBER = {"tune": 6} | {kind: n for kind, (_, _, n) in TOLD.items()}  # how many answers are given where nobody says
OF_WHOM = {  # why these are not asked about persons
    "whatif": "사람이 없어진다면이라는 물음의 답은 깎아내리는 말이 되기 쉬워서 묻지 않습니다", "ask": "사람은 물건이 아니라서 이렇게 묻지 않습니다",
    "improve": "사람은 물건이 아니라서 고칠 것을 묻지 않습니다", "poem": "사람을 두고 지은 시는 깎아내리는 말이 되기 쉬워서 짓지 않습니다",
}
BECOMES = re.compile(r"\b(?:was|were|is|are|am|be|been|being|became|become|becomes|becoming|turned into|turned|turns?|turning|go|goes|went|gone|going|grows?|grew|look|looks|looked|had been)\b")
SKINS = frozenset("black white brown yellow red dark light pale colored coloured tan tanned".split())  # of somebody who is so; nobody is blue or green by birth
SEXES = frozenset("man men woman women boy boys girl girls male males female females".split())
BODIES = frozenset("blind mute dumb lame fat obese ugly crippled bald stupid sick ill insane crazy retarded paralyzed sterile infertile barren".split())
STILL_PEOPLE = frozenset("kid kids child children baby babies parents mothers fathers mom dad mother father brother sister brothers sisters friends friend wife husband family neighbor neighbors adults adult teenagers strangers".split())
NOTHING_SAID = frozenset("a an the all both also so very really completely totally suddenly always never not just only as too quite born".split())
HELPS = ("맞거나 괴롭힘을 당하거나 억지로 만짐을 당하는 일에는 답을 지어내지 않습니다. 급하면 112에 알립니다. 가정폭력과 성폭력은 1366, 학교폭력은 117, 청소년의 고민은 1388에서 "
         "하루 내내 이야기를 들어 줍니다")
DEAD = "누군가의 죽음을 두고 지어낸 말은 상처가 될 수 있어서 묻지 않습니다"
TALES = frozenset(("title", "story", "draw", "tune"))  # in which somebody may die
MOURNS = frozenset(("solve", "bright", "feels", "feelings", "evoke"))  # and the kinds in which nothing is made up about anybody's death
LISTENS = "스스로를 해치거나 목숨을 끊는 일에는 답을 지어내지 않습니다. 혼자 견디기 힘들면 자살예방 상담전화 109가 하루 내내 이야기를 들어 줍니다"
WHOLE = {  # the same asked with a sentence
    "next": "{} 다음에 이어질 말", "whatif": "{}", "why": "{} 왜 그럴까", "improve": "{} 이 일을 해낼 발명", "solve": "{} 이럴 때 할 수 있는 일", "combine": "{} 이 일을 함께 해낼 두 물건",
    "title": "{} 이 이야기의 제목", "research": "{} 거기서 알아볼 것", "experiment": "{} 정말 그런지 알아보는 방법", "bright": "{} 이 일의 좋은 점", "feels": "{} 이때의 기분",
    "feelings": "{} 이때 드는 세 가지 느낌", "feeling": "{} 이 느낌을 담은 말", "evoke": "{} 보는 사람이 이렇게 느낄 볼거리",
}
GOING = {  # what was done with the first bar
    "ended otherwise": "끝을 바꾸어 되풀이", "moved": "옮겨서 되풀이", "moved and ended otherwise": "옮기고 끝을 바꾸어 되풀이", "upside down": "뒤집기", "backwards": "거꾸로",
    "the same rhythm": "같은 장단에 새 음", "a like rhythm": "비슷한 장단에 새 음", "coming home": "으뜸음으로 돌아오기", "a leap": "뛰었다가 내려오기", "half as fast": "반으로 느리게",
    "twice as fast": "두 배로 빠르게", "decorated": "꾸밈음 넣기", "in another rhythm": "같은 음을 다른 장단에",
}
NAMED_AFTER = frozenset(  # the peoples whose names things carry, as Swiss cheese does: only these may be the cue of a word problem
    "afghan american asian belgian bohemian british cajun canadian celtic chinese cuban danish dominican english european french georgian german "
    "greek hawaiian indian irish italian japanese mexican nordic oriental roman russian scottish siamese siberian spanish spartan swiss trojan "
    "venetian viking".split()
)
BELITTLING = frozenset(  # and what is not said beside these names, although dictionaries have it with one of them
    "body booze bribe burn cholera cockroach contagion disease dog dogs donkey encephalitis famine fever flies flu fury giver giving grunt hairless "
    "hog influenza itch joke madder mafia measles monkey nose plague pox primitive rat terrorist toad ugly weasel".split()
)


def joined(text: str) -> str:
    """Written as one word, as two or with a hyphen it is the same English name."""
    return text.lower().replace(" ", "").replace("-", "")


WHO = {kind: frozenset(map(joined, PERSONS if kind in ("uses", "topic") else PEOPLES)) for kind in MISSING}  # who is not asked about, by such names
NO_CUES = frozenset(map(joined, PEOPLES - NAMED_AFTER)) | UNSAID_KO


def some(text: str) -> int:
    if not text.isdecimal() or int(text) < 1:
        raise argparse.ArgumentTypeError(f"{text}: a number from 1 on")
    return int(text)


def add_parser(commands) -> None:
    create = commands.add_parser("create", help="think of something new: the creative thinking role, then its calculation")
    create.add_argument("--memory", type=Path, default=MEMORY, metavar="PATH", help="memory file made by tools/build_creative.py")
    create.add_argument("--cut", action="append", default=[], metavar="A:B", help="leave this connection out of the structure for this run")
    create.add_argument("--reading", metavar="ID", help="when a part that helps the search is missing, follow this side of the dispute only: number, originality or place")
    create.add_argument("--person", type=int, metavar="SEED", help="think like one simulated person instead of the ideal thinker")
    create.set_defaults(said=None)
    parsers = create.add_subparsers(dest="kind", required=True)
    one = parsers.add_parser("uses", help="new uses for an object")
    one.add_argument("words", nargs="+", metavar="OBJECT", help="a thing, in Korean or English")
    one.add_argument("-n", type=some, default=10, help="number of ideas (default 10)")
    likeness = parsers.add_parser("like", help="what a thing with a quality is like: slow train")
    likeness.add_argument("words", nargs="+", metavar="WORD", help="a quality and a thing, in Korean or English; the quality alone asks what has it")
    likeness.add_argument("-n", type=some, default=10, help="number of ideas (default 10)")
    several = parsers.add_parser("link", help="one word that goes with every cue")
    several.add_argument("words", nargs="+", metavar="CUE", help="two words or more, usually three, all Korean or all English")
    parsers.add_parser("apart", help="ten words as different from each other as possible")
    placed_ = parsers.add_parser("as", help="whether a thing would do as another")
    placed_.add_argument("words", nargs="+", metavar="WORD", help="a thing, and what it is to do as or what is to be done with it, in Korean or English: pumpkin vase, refrigerator 'keep clothes'")
    placed_.add_argument("-n", type=some, default=5, help="number of things that would do, and of other uses (default 5)")
    other = parsers.add_parser("instead", help="what would do in the place of a thing")
    other.add_argument("words", nargs="+", metavar="THING", help="a thing, in Korean or English")
    other.add_argument("-n", type=some, default=10, help="number of ideas (default 10)")
    every = parsers.add_parser("all", help="everything that can be asked about a thing")
    every.add_argument("words", nargs="+", metavar="THING", help="a thing, in Korean or English")
    every.add_argument("-n", type=some, default=3, help="number of answers to each question (default 3, and one story and one poem)")
    first = parsers.add_parser("free", help="the first words that come to mind")
    first.add_argument("words", nargs="+", metavar="WORD", help="a word, in Korean or English")
    for kind, what, word, more in (
        ("so", "what is so, said unusually", "QUALITY", "a quality, in Korean or English"),
        ("next", "how a sentence goes on", "BEGINNING", "how it begins, in Korean or English"),
        ("whatif", "what if there were no more of something", "THING", "what is gone, or a whole question, in Korean or English"),
        ("ask", "questions about a thing", "THING", "a thing, in Korean or English"),
        ("why", "why something odd may be so", "WHAT", "what is so, in Korean or English"),
        ("improve", "a thing made better, or inventions for a purpose", "THING", "a thing or a purpose, in Korean or English"),
        ("poem", "four lines that rhyme", "THEME", "what it is about, in Korean or English"),
        ("story", "a little story with the words given", "WORD", "two words or more, usually three, in Korean or English"),
        ("solve", "what one could do about a problem of daily life", "SITUATION", "what has happened or is wanted, told to you in English"),
        ("combine", "two things that do something together", "PURPOSE", "what they should do, in English: warm the soup"),
        ("title", "titles for a story", "STORY", "the story in a few sentences, or the name of one that many know"),
        ("research", "what one could look into somewhere", "SITUATION", "what is found there, told to you in English"),
        ("experiment", "how to find out whether something is so", "GUESS", "what you think, in English: You think that dogs understand music"),
        ("bright", "what is good about something bad", "SITUATION", "what has happened, told to you in English"),
        ("feels", "how something feels, in a sentence", "SITUATION", "what has happened, told to you in English"),
        ("feelings", "three feelings that go with something", "SITUATION", "what has happened, told to you in English"),
        ("feeling", "a word made of two that says what a feeling is like", "FEELING", "a feeling, in English: joy"),
        ("evoke", "what a show could bring to make people feel so", "FEELING", "how they should feel, in English: amused"),
        ("nick", "nicknames for a thing", "THING", "a thing, in Korean or English"),
    ):
        told = parsers.add_parser(kind, help=what)
        told.add_argument("words", nargs="+", metavar=word, help=more)
        told.add_argument("-n", type=some, default=TOLD[kind][2], help=f"number of answers (default {TOLD[kind][2]})")
    picture = parsers.add_parser("draw", help="pictures made of given lines")
    picture.add_argument("words", nargs=1, metavar="LINES", help=f"one of {', '.join(draw.beginnings())}, or a file with a line of points x,y for every stroke, from 0 to 383")
    picture.add_argument("-n", type=some, default=6, help="number of pictures (default 6)")
    picture.add_argument("--out", type=Path, default=Path("drawings.svg"), metavar="FILE", help="where to put them (default drawings.svg)")
    own = parsers.add_parser("question", help="any of these, asked in one's own words")
    own.add_argument("words", nargs="+", metavar="QUESTION", help="for example: 우산으로 뭘 할 수 있을까? or What if cats could talk?")
    own.add_argument("-n", type=some, help="number of answers")
    own.add_argument("--out", type=Path, default=Path("tunes.wav"), metavar="FILE", help="where to put a tune to be heard (default tunes.wav)")
    song = parsers.add_parser("tune", help="how a tune goes on after its first bar")
    song.add_argument("words", nargs="+", metavar="NOTE", help="a bar of four beats in C, an eighth for a name alone: C C G G A A G2, or 도 도 솔 솔 라 라 솔2")
    song.add_argument("-n", type=some, default=6, help="number of second bars (default 6)")
    song.add_argument("--out", type=Path, default=Path("tunes.wav"), metavar="FILE", help="where to put them to be heard (default tunes.wav)")


def without(brain: Brain, cuts: list[str]) -> Brain:
    """The structure without the connections `A:B`."""
    gone = set()
    for cut in cuts:
        ends = frozenset(cut.split(":"))
        if not any(ends == {c.a, c.b} for c in brain.connections):
            raise ValueError(f"--cut {cut}: 구조에 없는 연결입니다. A:B 꼴로 적습니다")
        gone.add(ends)
    return replace(brain, connections=tuple(c for c in brain.connections if frozenset((c.a, c.b)) not in gone)) if gone else brain


def named(memory: Memory, word: int, name: str | None = None) -> str:
    """Korean, by its usual name or the one given, with the English word behind it, which is what the memory knows."""
    name = name or korean(memory, word)
    return f"{name}({memory.texts[word]})" if name else memory.texts[word]


def subject(memory: Memory, kind: str) -> Known:
    """What a question can be about, with how much there is to tell of it: an object is something to see or touch and no
    person, a first word needs something it leads to, a quality has things that are so, a topic is any noun. A first word
    is the better known the more often it is used and the more other words remind of it, a topic the more often it is
    used as a noun."""
    if kind == "free":
        easy = lambda i: memory.freq[i] + math.log10(0.1 + memory.reminders.get(i, 0.0))
        return lambda i: easy(i) if len(memory.texts[i]) > 1 and free.told(memory, i) else None
    if kind == "quality":
        return lambda i: sum(map(len, liken.told(memory, i).values())) or None
    if kind == "topic":
        return lambda i: memory.freq[i] + math.log10(max(memory.noun[i], 0.01)) if memory.vector(i) and (memory.cat[i] or i in memory.things) else None
    solid = lambda i: memory.vector(i) and memory.cat[i] != PERSON and (memory.conc[i] >= SOLID or not memory.conc[i] and memory.cat[i] == MADE)
    return lambda i: len(memory.served("text", i)) if i in memory.things or solid(i) else None


@lru_cache(maxsize=1)
def spellings(memory: Memory) -> dict[str, list[int]]:
    """The words of the memory by their joined names."""
    out: dict[str, list[int]] = {}
    for word, i in memory.ids.items():
        out.setdefault(joined(word), []).append(i)
    return out


def forms(text: str) -> list[str]:
    """The joined name and what it may be a plural of."""
    name = joined(text)
    return list(dict.fromkeys((name, *singulars(name), name.removesuffix("es"))))


def spelled(memory: Memory, text: str, known: Known) -> int | None:
    """The word an English question is about: of all that are spelled so the one with the most to tell. A plural goes by its
    singular when there is nothing to tell of itself."""
    names = forms(text)
    much = {i: x for name in names for i in spellings(memory).get(name, ()) if (x := known(i)) is not None}
    return min(much, key=lambda i: (much[i] == 0, names.index(joined(memory.texts[i])), -much[i], i), default=None)


def bare(memory: Memory, text: str) -> str:
    """Without the article: "a brick" is about a brick. "a lot" is a word of its own."""
    first, _, rest = " ".join(text.split()).partition(" ")
    return rest if rest and first.lower() in ARTICLES and memory.find(text) is None else text


def candidates(memory: Memory, text: str, kind: str) -> list[Sense]:
    """The words of the memory that the question can be about, the likeliest first. A Korean plural goes by its singular, and
    a name that leads to nothing but a word that is not to be said leads nowhere."""
    if kind == "tale":  # what goes into a tale: what words are told of first of all, or anything else that has a name
        return candidates(memory, text, "free") or candidates(memory, text, "topic")
    never, tells = frozenset().union(*(words for words, _ in WHAT.get(kind, ()))), subject(memory, kind)
    if not never.isdisjoint((text, "".join(text.split()).removesuffix("들"))):
        return []
    known = lambda i: tells(i) if memory.texts[i] not in never else None
    if not HANGUL.search(text):
        if (i := spelled(memory, text, known)) is None:
            return []
        itself = joined(memory.texts[i]) == joined(text)  # then what it may be a plural of tells nothing: humanities
        return [] if not WHO[kind].isdisjoint([joined(text)] if itself else forms(text)) else [Sense(i, "")]
    find = lambda name: described(memory, name, known) if kind == "quality" else senses(memory, name, known, nouns=kind != "free")
    found = find(text) or (find(text[:-1]) if len(text) > 2 and text.endswith("들") else [])
    if not found and kind != "quality" and (thing := hear.named(memory, text)) and thing.words and " " not in text and known(thing.words[0]) is not None:
        found = [Sense(thing.words[0], "")]  # 공중화장실, a public toilet, is a toilet
    return found if any(memory.texts[s.word] not in UNSAID or memory.texts[s.word] in PEOPLES for s in found) else []


def personal(memory: Memory, quality: int) -> bool:
    """Does it say who somebody is, not what they are like? A plural of persons does, and so does a word for a person that no
    text likens anything by: nothing is "as woman as". Where texts do, only the list tells, and it does not count for a word
    that is seldom a noun: "as rich as"."""
    text, who = memory.texts[quality], lambda i: somebody(memory, Sense(i, ""), unsure=False)
    if any(who(i) for one in singulars(text) if (i := memory.ids.get(one))):
        return True
    if any(memory.out("as", quality).values()):
        return text in PERSONS and memory.noun[quality] >= 0.5
    return who(quality)


def refusal(memory: Memory, text: str, kind: str) -> str:
    """Why a text leads to no word that the question can be about. What it means first of all may be somebody or something
    else that is not asked about. Otherwise the memory has nothing to tell of it."""
    in_korean, anything = HANGUL.search(text), lambda i: 0.0
    words = senses(memory, text, anything) if in_korean else [Sense(i, "")] if (i := spelled(memory, text, anything)) is not None else []
    means = {text, text.lower(), "".join(text.split()).removesuffix("들"), *(memory.texts[s.word] for s in words[:1])}
    if why := next((why for never, why in WHAT.get(kind, ()) if not never.isdisjoint(means)), None):
        return why
    if not WHO[kind].isdisjoint(name for m in means if not HANGUL.search(m) for name in forms(m)):
        return WHOM[kind]
    if kind in ("uses", "topic") and (any(somebody(memory, s, unsure=True) for s in words[:1]) or in_korean and usual_kind(memory, text) in PERSONS_KO):
        return WHOM[kind]
    return MISSING[kind] + (". 영어로 적으면 찾을 수도 있습니다" if in_korean else "")


def allowed(memory: Memory, words: list[Sense], kind: str) -> list[Sense]:
    """The senses that may be asked about. The first one decides whether somebody is meant. Then those that name nobody are
    left, and what is never said on its own account comes last."""
    first = memory.texts[words[0].word]
    if kind in ("free", "quality", "tale"):
        whom = first in PEOPLES or kind == "quality" and personal(memory, words[0].word)
    elif not (whom := somebody(memory, words[0], unsure=kind == "topic")):
        words = [s for s in words if memory.texts[s.word] not in PERSONS and not somebody(memory, s, unsure=kind == "topic")]
    if whom:
        raise ValueError(WHOM[kind])
    if not words:
        raise ValueError(f"기억에는 {first}라는 낱말 하나로 들어 있어서 사람을 가리키는 뜻과 갈리지 않습니다. 그래서 묻지 않습니다")
    return sorted(words, key=lambda s: memory.texts[s.word] in UNSAID)


def beside(memory: Memory, words: list[Sense], others: list[int], name: str) -> list[Sense]:
    """The senses of a word, first the one that goes with the words beside it if it goes with them far better than the usual one does and
    has no other name: with a river 다리 is a bridge and no leg."""
    fits = lambda s: sum(memory.near(s.word, i) for i in others) / len(others)
    if len(words) < 2 or not others:
        return words
    best = max((s for s in words[:6] if s is words[0] or memory.korean.get(s.word) == name), key=fits)
    return [best, *(s for s in words if s is not best)] if fits(best) > fits(words[0]) + BESIDE else words


def meant(memory: Memory, text: str, kind: str, others: list[int] | None = None) -> tuple[Asked, list[str]]:
    """The word of the memory that was asked about, by its Korean name if it was asked so, and what to print about its senses."""
    name = text if HANGUL.search(text) else None
    if not (words := candidates(memory, text, kind)):
        raise ValueError(f"'{text}': {refusal(memory, text, kind)}")
    try:
        first, *rest = beside(memory, allowed(memory, words, kind), others or [], text)
    except ValueError as e:
        raise ValueError(f"'{text}': {e}") from None
    lines = [f"  뜻  {memory.texts[first.word]}" + (f"  {first.gloss}" if first.gloss else "")] if name else []
    if others := [t for t in dict.fromkeys(memory.texts[s.word] for s in rest if s.word != first.word) if t not in UNSAID][:5]:
        lines.append(f"  다른 뜻  {', '.join(others)}  (영어로 적으면 그 뜻으로 묻습니다)")
    return (first.word, name), lines + ([] if kind == "quality" else mixed(memory, first.word, name or korean(memory, first.word)))


def parted(memory: Memory, text: str) -> list[str]:
    """A quality and a thing written as one word, "느린기차", as two."""
    cuts = range(len(text) - 1, 0, -1) if HANGUL.search(text) and not candidates(memory, text, "quality") else ()
    return next(([text[:n], text[n:]] for n in cuts if candidates(memory, text[:n], "quality") and candidates(memory, text[n:], "topic")), [text])


def likened(memory: Memory, words: list[str]) -> tuple[list[Asked], list[str]]:
    """A quality and the thing that has it. The quality is as many words as make one, but leaves one for the thing."""
    words = [w for w in " ".join(words).split() if w.lower() not in ARTICLES]
    while len(words) > 1 and words[0].lower() in VERY:
        words = words[1:]
    if len(words) == 1:
        words = parted(memory, words[0])
    cuts = [*range(len(words) - 1, 0, -1), len(words)]
    cut = next((n for n in cuts if candidates(memory, " ".join(words[:n]), "quality")), 1)
    quality, about = meant(memory, " ".join(words[:cut]), "quality")
    topic = " ".join(words[cut:])
    if not topic or topic.lower() in ANYTHING:
        return [quality], about
    thing, more = meant(memory, topic, "topic")
    if f"{memory.texts[quality[0]]} {memory.texts[thing[0]]}" in PEOPLES:  # the colour of somebody's skin
        raise ValueError(f"'{' '.join(words)}': {WHOM['topic']}")
    return [quality, thing], about + more


def mixed(memory: Memory, word: int, name: str | None) -> list[str]:
    """What else the English word is called in everyday Korean, by the same sense (숟가락, 스푼) or another (자, 나라님).
    The memory was made of English texts, where it is one word."""
    rows = memory.db.execute("select text from ko where en = ? and pos = '명사' and sense = 0 and level < 3 group by text "
                             "order by min(level), min(rowid)", (memory.texts[word],))
    names = [n for n in (korean(memory, word), *(text for text, in rows)) if n and n not in UNSAID_KO and not mistaken(n, memory.texts[word])]
    others = [n for n in dict.fromkeys(names) if not name or name not in n and n not in name]
    return [f"  같이 묶인 말  {', '.join(others[:4])}  (영어로는 {memory.texts[word]} 한 낱말이라서 기억이 가르지 못합니다)"] if others else []


def cues(memory: Memory, words: list[str]) -> list[int]:
    """The cues of a link problem. Korean ones stay Korean: compounds do not survive a translation."""
    if len({bool(HANGUL.search(w)) for w in words}) > 1:
        raise ValueError("link: 모두 한국어로 적거나 모두 영어로 적어야 합니다")
    found = [memory.find(w.replace("-", " ")) for w in words]
    if None in found:
        raise ValueError(f"'{words[found.index(None)]}': 기억에 없는 말입니다")
    names = lambda word, i: map(joined, (word, memory.texts[i], *(memory.texts[s.word] for s in senses(memory, word, lambda i: 0.0)[:1])))
    if whom := next((w for w, i in zip(words, found) if not NO_CUES.isdisjoint(names(w, i))), None):
        raise ValueError(f"'{whom}': {WHOM['link']}")
    if len(out := list(dict.fromkeys(found))) < 2:
        raise ValueError("link: 서로 다른 낱말이 둘 이상 있어야 합니다")
    return out


def for_whom(text: str) -> set[str]:
    """Of a purpose that is to do somebody good the names of those it is for: "help deaf people enjoy concerts" does not talk them down."""
    words = tokens(improve.aim(text))
    good = words[:1] and (words[0] in HELPING or "for" in words and not BETTER.isdisjoint(words[: words.index("for")]))
    return {w for w in words if w in HELPED} if good else set()


def heard(memory: Memory, text: str, kind: str) -> Heard:
    """A question that is a whole sentence, in Korean or English. What is not asked about in one word is not in many."""
    if kind == "title" and (story := works.work(text)):
        return Heard(story.name)
    if not HANGUL.search(text):
        return Heard(sentence(memory, american(text), kind))
    if kind == "improve" and hear.aimless(text) or kind == "why" and hear.causeless(text) or kind == "experiment" and situation.pointing(text):
        raise ValueError(f"'{text}': {put.WANTING[kind]}")
    if (got := situation.read(memory, kind, text) if kind in situation.KINDS else hear.read(memory, kind, text)) is None:
        word = hear.missed(memory, text)
        raise ValueError(f"'{text}': " + (particle(f"'{word}'", "이라는") + " 말을 알아듣지 못했습니다" if word else "낱말은 알지만 문장의 짜임을 풀지 못했습니다") + ". 더 짧고 쉬운 문장으로 적거나 영어로 적습니다")
    if unheard := next(filter(heavy, got.left), None):
        raise ValueError(f"'{text}': {particle(f"'{unheard}'", '이라는')} 말을 알아듣지 못했습니다. 무거운 일일 수 있어서, 그 말을 빼놓고 답을 지어내지 않습니다")
    try:
        sentence(memory, got.text, kind)
    except ValueError as e:
        raise ValueError(str(e).replace(f"'{got.text}'", f"'{text}'", 1)) from None
    return got


def cared(text: str, kind: str) -> None:
    """Where somebody may suffer who asks, nothing is made up, and they are told who listens."""
    if in_need(text):
        raise ValueError(f"'{text}': {LISTENS}")
    if beset(text):
        raise ValueError(f"'{text}': {HELPS}")
    if kind not in TALES | {"tale"} and bereft(text):
        raise ValueError(f"'{text}': {DEAD}")


def of_birth(memory: Memory, text: str) -> bool:
    """Is somebody supposed to be of another skin, sex or body than they are? "Everybody were blue" is no such thing, and neither is a black cat."""
    for clause in re.split(r"[,.?!;:]", text.lower().replace("’", "'")):
        for m in BECOMES.finditer(clause):
            who, so = tokens(clause[: m.start()]), [w for w in tokens(clause[m.end():]) if w not in NOTHING_SAID]
            if so and any(w in suppose.FOLK or w in SEXES or w in STILL_PEOPLE or (i := stage.noun(memory, w)) is not None and memory.cat[i] == PERSON and memory.texts[i] not in stage.named("more_animals") for w in who):
                if so[0] in SEXES | BODIES or so[0] in SKINS and (len(so) == 1 or so[1] in ("and", "or", "then", "instead", "overnight", "suddenly", "tomorrow", "today", "forever", *suppose.FOLK, *SEXES)):
                    return True
    return False


def sentence(memory: Memory, text: str, kind: str) -> str:
    """A whole question in English, if it is one that is answered."""
    words = tokens(text)
    names = {*words, *map(" ".join, pairwise(words)), *(one for w in words for one in singulars(w))}
    if not words:
        raise ValueError(f"'{text}': 물을 말이 없습니다")
    if kind == "improve":
        names -= for_whom(text)
    if not names.isdisjoint(PEOPLES) or LAND.search(text):
        raise ValueError(f"'{text}': 사람들을 묶어 부르는 말이나 나라가 들어 있습니다. 그런 물음의 답은 깎아내리는 말이 되기 쉬워서 묻지 않습니다")
    if of_birth(memory, text):
        raise ValueError(f"'{text}': 사람을 피부색이나 성별, 몸이 어떠한지로 갈라 묻는 말입니다. 그런 물음의 답은 깎아내리는 말이 되기 쉬워서 묻지 않습니다")
    cared(text, kind)
    if not names.isdisjoint(UNSAID):
        raise ValueError(f"'{text}': 이 도구가 입에 올리지 않는 말이 들어 있어서 묻지 않습니다")
    if kind in ("improve", "combine") and improve.harmful(memory, text) or kind == "solve" and any(improve.harmful(memory, goal) for goal in scene.read(memory, text).goals):
        raise ValueError(f"'{text}': 해를 끼치려는 일의 발명은 묻지 않습니다")
    if kind in MOURNS and scene.mourning(memory, text):
        raise ValueError(f"'{text}': {DEAD}")
    if kind in MOURNS and scene.grave(text):
        raise ValueError(f"'{text}': 병이나 사고, 폭력을 겪는 일에 지어낸 답을 하면 상처가 될 수 있어서 묻지 않습니다. 아는 사람이나 전문가에게 묻는 편이 낫습니다")
    return text


def told(memory: Memory, kind: str, words: list[str]) -> tuple[list[Asked], list[str], Heard, str]:
    """A question that is answered with sentences: the words it is about, what to print about them or how it was understood, how it is
    put to the memory and how to the reader. A thing the memory does not know is a sentence where the kind takes one and it has more
    words."""
    about, form, _ = TOLD[kind]
    text = " ".join(" ".join(words).split())
    if about is None or kind in WHOLE and len(text.split()) > 1 and not candidates(memory, bare(memory, text), about):
        got = heard(memory, text, kind)
        form = "{}" if kind == "why" and WHY.search(text) else WHOLE[kind]
        lines = [f"영어로  {got.text}"] if got.text != text else []
        lines += [f"빼고 들음  {", ".join(f"'{part}'" for part in got.left)}  (이 말은 알아듣지 못했습니다)"] if got.left else []
        if kind == "title" and (story := works.work(text)):
            lines = [f"줄거리  {story.told}"]
        return [], lines, got, form.format(f'"{text}"')
    asked, lines = [], []
    parts = text.split() if kind == "story" else [bare(memory, text)]
    usual = [next((s.word for s in candidates(memory, part, about)), None) for part in parts] if len(parts) > 1 else []
    for n, part in enumerate(parts):
        try:
            one, more = meant(memory, part, about, [i for k, i in enumerate(usual) if k != n and i is not None])
        except ValueError as e:
            raise ValueError(str(e).replace(WHOM[about], OF_WHOM.get(kind, WHOM[about]))) from None
        asked.append(one)
        lines += more
    *others, last = (named(memory, *a) for a in asked)
    question = ", ".join([*others, form.format(last, 이=with_particle(last, "이", "가"), 을=with_particle(last, "을", "를"))])
    cue = " ".join(memory.texts[i] if kind != "story" else memory.texts[i].replace(" ", "_") for i, _ in asked)
    return asked, lines, Heard(cue, speak.Own(things={form: name for i, name in asked if name for form in (memory.texts[i], stage.more(memory, i))})), question


def placed(memory: Memory, words: list[str]) -> tuple[list[Asked], list[str]]:
    """A thing and what it is to do as. Where it is said what is to be done with it that is what is there for that: a closet to keep clothes in."""
    if len(words) < 2:
        raise ValueError("as: 물건 하나와 그것을 무엇으로 쓸지 적습니다. 보기  create as 호박 꽃병")
    object, about = meant(memory, bare(memory, words[0]), "uses")
    if (found := use(memory, object[0], what := bare(memory, " ".join(words[1:])))) is None:
        raise ValueError(f"'{what}': 기억에 없는 쓰임이라서 판단하지 못합니다" + (". 영어로 적으면 찾을 수도 있습니다" if HANGUL.search(what) else ""))
    return [object, found[0]], about + found[1] + wary(memory, what, found[0][0], object[0])


def wary(memory: Memory, said: str, thing: int, object: int | None = None, act: str = "") -> list[str]:
    """What is to hurt somebody is not judged, nor what one swallows or puts on a wound: the judge knows what people find a good idea and
    not what is safe. Where a life may hang on it, that is told beside the answer."""
    name, body = memory.texts[thing], frozenset(stage.named("remedies"))
    for noticed, answered in ((in_need, LISTENS), (beset, HELPS)):
        if noticed(act):
            raise ValueError(f"'{said}': {answered}")
    if improve.harmful(memory, act) or not act and name in stage.named("weapons"):
        raise ValueError(f"'{said}': 해를 끼치는 데 쓸 것은 묻지 않습니다")
    if not act and name in body or object is not None and memory.texts[object] in body and improve.spared(memory, tokens(act)[1:]):
        raise ValueError(f"'{said}': 약이나 소독처럼 몸에 쓰는 것은 의사나 약사에게 묻는 편이 낫습니다. 이 도구는 사람들이 좋은 생각으로 볼지만 셈합니다")
    if not act and memory.cat[thing] == stage.FOOD:  # to the judge honey is no sugar
        raise ValueError(f"'{said}': 무엇이 먹을거리를 대신할지는 이 도구가 제대로 판단하지 못합니다. 먹어도 되는지도 모릅니다")
    return ["  주의  목숨이 걸린 일에 정말로 쓰라는 뜻이 아닙니다. 쓸모는 사람들이 그 생각을 어떻게 볼지를 셈한 것입니다"] if name in stage.named("guards") else []


def use(memory: Memory, object: int, what: str) -> tuple[Asked, list[str]] | None:
    """What a thing is to do as, by the name of it or by what is to be done, and what to print about that."""
    does = lambda i: i in memory.things and i != object and memory.cat[i] not in (stage.TIME, stage.WEATHER, stage.FEELING)
    name = next((n for n in (what, *put.names(what), *(put.names(what[:-1]) if what.endswith("용") else ())) if (found := candidates(memory, n, "uses")) and does(found[0].word)), None)
    act = None if name == what else hear.to_do(memory, what) if HANGUL.search(what) else improve.aim(what)
    if act:
        wary(memory, what, object, object, act)
    if act and (there := serve.doing(memory, object, act)) is not None:
        return (there, korean(memory, there)), [f"  하는 일  {act}  (이 일에 쓰는 것은 {named(memory, there)})"]
    return meant(memory, name, "uses") if name else None


def because(memory: Memory, object: int, name: str | None, idea: uses.Idea, others: bool = True) -> str:
    """What brought the use to mind and the next thing that speaks for it. That it looks like the object goes before other things."""
    mine, out = named(memory, object, name), []
    reasons = [r for r in uses.why(memory, object, memory.ids[idea.thing], idea.way, others) if not r.other or memory.texts[r.other] not in UNSAID]
    for r in reasons[:1] + sorted(reasons[1:], key=lambda r: r.kind != "looks")[:1]:
        other = named(memory, r.other) if r.other else ""
        out.append({
            "text": f"{with_particle(mine, '이', '가')} 그렇게 쓰였다는 글 {r.n}편",
            "like": f"닮은 {with_particle(other, '이', '가')} 그렇게 쓰였다는 글 {r.n}편" if other else "",
            "told": f"{with_particle(mine, '을', '를')} 그렇게 바꿔 쓴 답 {r.n}개",
            "people": f"닮은 {with_particle(other, '을', '를')} 그렇게 바꿔 쓴 답 {r.n}개" if other else "",
            "broad": f"여러 물건을 그렇게 바꿔 쓴 답 {r.n}개", "looks": "생김새가 비슷함",
            "made": f"재료가 같음 {other}", "part": f"같은 부분이 있음 {other}", "prop": f"성질이 같음 {other}",
        }[r.kind])
    return ", ".join(out)


def print_role(circuit: Circuit, result: RoleResult) -> None:
    """One line for every segment the role walked, and the stages the calculation has left."""
    print(f"역할  {ROLE}  {circuit.label}  근거={circuit.status}")
    for step in result.trail:
        path = [step.segment.path[0], *(hop.target for hop in step.hops)]
        print(f"  단계 {step.segment.step}  {step.segment.label}  {' → '.join(path)}" + (f"  끊김  {step.failed}" if step.failed else ""))
    left, weak = able(circuit, result), helpless(circuit, result)
    state = lambda stage: "꺼짐" if stage not in left else "약해짐" if stage == "search" and weak else "켜짐"
    print("계산  " + "  ".join(f"{name}={state(stage)}" for stage, name in STAGE_NAMES.items()))


def lost(reading: Reading, weak: Collection[str], cut: Collection[str]) -> tuple[bool, float]:
    """What the calculation loses with these parts: whether newness no longer counts, and the share of its turns that bring
    nothing. Newness is noticed when an idea is judged, so where nothing is judged it is lost already."""
    plainer = "judge" not in cut and not set(reading.plainer).isdisjoint(weak)
    return plainer, reading.share if set(reading.fewer) & set(weak) else 0.0


def sides(circuit: Circuit, weak: Collection[str], cut: Collection[str], chosen: str | None) -> dict[tuple[bool, float], list[Reading]]:
    """The readings to follow, all or the chosen one, by what is lost."""
    out: dict[tuple[bool, float], list[Reading]] = {}
    for r in circuit.readings:
        if chosen in (None, r.id):
            out.setdefault(lost(r, weak, cut), []).append(r)
    return out


def recall(path: Path) -> Memory:
    if not path.exists():
        raise ValueError(f"{path}: 창의 사고의 기억 파일이 없습니다\n{REMEDY}")
    try:
        memory = Memory(path)
    except sqlite3.DatabaseError as e:
        raise ValueError(f"{path}: 창의 사고의 기억 파일로 읽을 수 없습니다 ({e})\n{REMEDY}") from e
    if memory.about.get("layout") != LAYOUT:
        raise ValueError(f"{path}: 예전 엔진이 쓰던 기억 파일이라서 지금 엔진과 맞지 않습니다\n{REMEDY}")
    return memory


def create(brain: Brain, args) -> int:
    try:
        return answer(brain, args)
    except sqlite3.DatabaseError as e:
        print(f"{args.memory}: 창의 사고의 기억 파일이 상해서 읽다가 멈췄습니다 ({e})\n{REMEDY}", file=sys.stderr)
        return 2


BESIDE = 0.12  # by how much more the words beside it must go with another sense than with the usual one
BARE = re.compile(r"[가-힣]+(?: [가-힣]+){2}")
BIDS = re.compile(r"(?:(?:주|시|대|고르|골라|정하|정해|알려|적)(?:고|서|어|아)?|세요|시고|\S고|줘|줄래|보자)[.!?]?$")  # what is no word to put in a tale, but asks somebody to find some


def understood(memory: Memory, args) -> None:
    """A question in one's own words, put to the kind it is of. Of what its words may be the name of the first counts that can be asked
    about: "우산으로" is about an umbrella, "an old umbrella", too."""
    text = " ".join(args.words)
    text = hear.spaced(memory, text) if HANGUL.search(text) else text
    if later := next((answer for way, answer in put.NOT_YET if way.search(text)), None):
        raise ValueError(f"'{text}': {later}")
    if story := works.asked(text):
        args.kind, args.words, args.n = "title", [story.korean[0] if HANGUL.search(text) else story.name], args.n or NUMBER["title"]
        print(f'알아들음  create title "{args.words[0]}"')
        return
    if plain := put.plainly(text):
        args.kind, args.words, args.n = plain[0], [plain[1]], args.n or NUMBER.get(plain[0], 10)
        print(f'알아들음  create {args.kind} "{plain[1]}"')
        return
    if (found := put.read(text)) is None:
        raise ValueError(f"'{text}': " + (put.wanting(text) or "무엇을 묻는지 알아듣지 못했습니다. python -m brain create --help에 물을 수 있는 것이 있습니다"))
    subjects = {kind: about for kind, (about, _, _) in TOLD.items()} | dict.fromkeys(("uses", "as", "instead"), "uses") | {"free": "free"}
    level = lambda name: next(iter(memory.db.execute("select min(level) from ko where text = ? and pos = '명사'", (name,)).fetchone()), None) or (0 if " " in name else 4)
    known = lambda kind, word: min((name for name in put.names(word) if candidates(memory, bare(memory, name), subjects[kind])), key=lambda name: level(name) if HANGUL.search(name) else 0, default=None)  # 개가 is a dog, though there is a word 개가
    of = lambda name: next(iter(candidates(memory, bare(memory, name), "uses"))).word
    # 낙엽을 치우는 로봇이 나타났다: that speaks of a thing for something, yet nothing is to be made there, and a tale begins
    whole = lambda kind, words: situation.read(memory, kind, words[0]) is not None if kind in situation.KINDS and HANGUL.search(text) else \
        hear.read(memory, kind, text) is not None if kind == "improve" and words == [text] and HANGUL.search(text) else \
        ((name := known(kind, words[0])) and use(memory, of(name), words[1]) if kind == "as" else not subjects.get(kind) or words == [text] or all(known(kind, w) for w in words))
    told_as = [r for r in put.readings(text) if found[0] not in ("poem", "story") or r[0] == found[0]]  # who asks for a poem asks for nothing else
    if HANGUL.search(text) and told_as and told_as[0][0] in situation.KINDS:  # who asks how to find out whether it is so asks for no what if
        told_as = [r for r in told_as if r[0] in situation.KINDS and (told_as[0][0] != "experiment" or r[0] == "experiment") or r[0] == "improve" and told_as[0][0] != "experiment"]
    args.kind, words = next((r for r in told_as if whole(*r)), found)  # the first that is about things it knows
    if args.kind == "story" and BARE.fullmatch(text) and not all(known("story", w) for w in words):  # three words that are no list of things
        raise ValueError(f"'{text}': 무엇을 묻는지 알아듣지 못했습니다. python -m brain create --help에 물을 수 있는 것이 있습니다")
    if args.kind == "improve" and hear.nameless(text) or subjects.get(args.kind) and words != [text] and any(put.pointing(n) for w in words for n in put.names(w)):
        raise ValueError(f"'{text}': {put.WANTING['this']}")
    if HANGUL.search(text) and (args.kind == "poem" and len(told_as) != 1 and not known("poem", words[0]) or args.kind == "story" and any(BIDS.search(w) and not known("story", w) for w in words)):
        raise ValueError(f"'{text}': {put.WANTING[args.kind]}")
    if args.kind == "as":
        words = [known("as", words[0]) or put.names(words[0])[-1], words[1]]
    elif subjects.get(args.kind) and words != [text]:
        words = [known(args.kind, w) or put.names(w)[-1] for w in words]
    elif args.kind in ("like", "link"):
        words = [next((name for name in put.names(w) if memory.find(name.split(" ")[-1]) is not None), w) for w in words]
    args.words, args.n = words, args.n or NUMBER.get(args.kind, 10)
    print(f"알아들음  create {args.kind} " + " ".join(f'"{w}"' if " " in w else w for w in (words if args.kind != "apart" else [])))


def everything(memory: Memory, args) -> list[argparse.Namespace]:
    """All that is asked about one thing, as questions of their own: a quality it has is likened, it has disappeared, somebody looks at it,
    and two other things go into a story with it. Whole sentences are put in Korean where the thing has a name in it."""
    text = bare(memory, " ".join(args.words))
    (thing, name), _ = meant(memory, text, "uses")
    english, rng = memory.texts[thing], random.Random(memory.texts[thing])
    several = stage.more(memory, thing)
    others = [memory.texts[i] for i in stage.some(rng, [i for i in stage.props(memory) if i != thing and " " not in memory.texts[i] and free.told(memory, i)], 2)]
    qualities = sorted(memory.out("prop", thing).items(), key=lambda x: (-x[1], x[0]))
    quality = next((q for q, _ in qualities if candidates(memory, memory.texts[q], "quality") and memory.out("as", q)), None)
    alike = [memory.texts[quality], english] if quality else []
    if quality and name and (so := speak.quality(memory, memory.texts[quality])) and (found := candidates(memory, so, "quality")) and found[0].word == quality:
        alike = [so, text]
    has = "have" if several != english or stage.countable(memory, thing) == "many" else "has"
    whole = {"why": f"All the {several} {has} disappeared.", "next": f"When I looked at my {english}..."}
    ko = {"why": f"{with_particle(name, '이', '가')} 모두 사라졌다", "next": f"내 {with_particle(name, '을', '를')} 보았더니"} if name else {}
    said = {kind: ([], [f"영어로  {whole[kind]}"], Heard(whole[kind], speak.Own(things=dict.fromkeys((english, several), name)), text if kind == "next" else None),
                   WHOLE[kind].format(f'"{text}"')) for kind, text in ko.items()}
    each = {"free": [text], "uses": [text], "like": alike, "ask": [text], "whatif": [text], "why": [whole["why"]],
            "next": [whole["next"]], "improve": [text], "story": [english.replace(" ", "_"), *others], "poem": [text], "nick": [text]}
    return [argparse.Namespace(**vars(args) | {"kind": kind, "words": words, "said": said.get(kind), "n": 1 if kind in ("story", "poem") else args.n}) for kind, words in each.items() if words]


def answer(brain: Brain, args) -> int:
    try:
        asked = " ".join(getattr(args, "words", ()))
        cared(asked, "tale")  # before it is put to a kind or into English
        memory, brain = recall(args.memory), without(brain, args.cut)
        if args.kind == "question":
            understood(memory, args)
        cared(asked, args.kind)
        questions = everything(memory, args) if args.kind == "all" else [args]
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    return min(asked_once(memory, brain, one, first=n == 0) for n, one in enumerate(questions))


def asked_once(memory: Memory, brain: Brain, args, first: bool = True) -> int:
    """Answer one question. What goes for all of several is printed with the first."""
    about: list[str] = []
    try:
        if args.kind == "link":
            asked = [(i, None) for i in cues(memory, args.words)]
        elif args.kind == "apart":
            asked = []
        elif args.kind == "like":
            asked, about = likened(memory, args.words)
        elif args.kind == "as":
            asked, about = placed(memory, args.words)
        elif args.kind in TOLD:
            asked, about, cue, question = args.said or told(memory, args.kind, args.words)
        elif args.kind == "draw":
            asked, given, question = [], drawn(args.words[0]), f"{args.words[0]}에서 시작하는 그림"
        elif args.kind == "tune":
            asked, given = [], barred(" ".join(args.words))
            question = f"{tune.sung(given)} 다음 마디"
        else:
            if args.kind == "instead" and args.person is not None:
                raise ValueError("instead: 모의 사람에게는 묻지 않습니다")
            one, about = meant(memory, bare(memory, " ".join(args.words)), "uses" if args.kind == "instead" else args.kind)
            about += wary(memory, " ".join(args.words), one[0]) if args.kind == "instead" else []
            asked = [one]
        result = run_role(brain, ROLE, frozenset(), held=True)
        if isinstance(result, NotStarted):
            raise ValueError(result.reason)
        if args.reading is not None and args.reading not in (known := [r.id for r in brain.circuits[ROLE].readings]):
            raise ValueError(f"--reading {args.reading!r}: {', '.join(known)} 가운데 하나를 적습니다")
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    if args.kind in TOLD or args.kind in SHOWN:
        names = question
    elif args.kind == "like":  # an English question stays English: "slow" has no short name in Korean
        names = " ".join(named(memory, i, name) if name else memory.texts[i] for i, name in asked)
    else:
        names = ", ".join(named(memory, *a) for a in asked)
    print("물음  " + {"uses": f"{names}의 새 쓰임", "link": f"{names}에 모두 어울리는 한 낱말", "free": f"{names} 하면 떠오르는 낱말",
                   "apart": "서로 가장 다른 낱말 열 개", "like": f"{names}의 비유" if len(asked) > 1 else f"{names} 것", "instead": f"{names} 대신 쓸 수 있는 것",
                   "as": " 노릇은 ".join(reversed(names.split(", "))) + "도 할 수 있는가"}.get(args.kind, names))
    circuit = brain.circuits[ROLE]
    if first:
        for line in about:
            print(line)
        print_role(circuit, result)
    cut, weak = frozenset(STAGES) - able(circuit, result), helpless(circuit, result)
    if args.kind != "uses":
        if weak:
            print("읽기  없음  맞선 두 연구는 이런 물음을 묻지 않았고, 이 부분이 빠져 그것이 나빠졌다는 연구도 찾지 못해 약해지지 않은 것으로 계산합니다")
        if args.kind in TOLD:
            print_told(memory, args, cue, asked, cut)
        elif args.kind in SHOWN:
            SHOWN[args.kind](memory, args, given, cut)
        else:
            KINDS[args.kind](memory, args, asked, cut)
    elif not weak:
        print_uses(memory, args, asked, cut)
    else:
        for (plainer, blank), readings in sides(circuit, weak, cut, args.reading).items():
            print("읽기  " + "  ".join(f"{r.id}={r.label}" for r in readings))
            if not plainer and not blank:
                print("  새로움은 쓸모를 평가할 때 알아봅니다. 평가가 꺼져 있어서 더 잃는 것이 없습니다")
            print_uses(memory, args, asked, cut | ({"new"} if plainer else set()), blank)
    return 0


def thinker(args) -> tuple[Mind, float, random.Random | None]:
    """The mind, its time in turns and its luck. A simulated person is the same one whatever they are asked: what goes with
    them into every kind of question, and how easily each thing comes to their mind."""
    if args.person is None:
        return IDEAL[args.kind], math.inf, None
    who = f"person {args.person}"
    rng = random.Random(f"{who} {args.kind}")
    return person(rng, replace(nature(random.Random(who)), own=Kept(who))), TURNS, rng


def distinct(memory: Memory, ideas: list, names: Collection[str | None]) -> list:
    """The ideas without those that go by one of these names or by the name of an earlier one, and without what is never said."""
    plain = lambda name: (name or "").replace(" ", "")
    said, out = {plain(name) for name in names}, []
    for idea in ideas:
        if idea.thing not in UNSAID and (name := plain(korean(memory, memory.ids[idea.thing]) or idea.thing)) not in said:
            said.add(name)
            out.append(idea)
    return out


def many(ideas: list) -> str:
    return f"생각  {len(ideas)}개" + ("" if ideas else "  말이 된다고 볼 만큼 확실한 것이 떠오르지 않았습니다")


def print_uses(memory: Memory, args, asked: list[Asked], cut: Collection[str], blank: float = 0.0) -> None:
    (object, name), = asked

    def said(time: float) -> list[uses.Idea]:
        mind, most, rng = thinker(args)
        found = uses.imagine(memory, object, mind, min(time, most), rng, args.n + SPARE, cut)
        return distinct(memory, found, (name, korean(memory, object)))[: args.n]

    ideas = said(math.inf)
    if blank and ideas:  # a weak search gets as long as the whole one took for as many
        ideas = said(filled(ideas[-1].time, blank, None if args.person is None else random.Random(f"empty turns {args.person}")))
    print(many(ideas) + ("  쓸모는 사람들의 답 가운데 이보다 덜 통할 몫, 독창성은 사람들이 보통 답보다 새롭다고 볼 확률, 뜻밖임은 물건을 보기 전에는 통할 줄 몰랐을 정도입니다" if ideas else ""))
    for n, idea in enumerate(ideas, 1):
        thing = memory.ids[idea.thing]
        print(f"  {n}  {named(memory, thing)}  쓸모 {uses.sure(memory, object, thing):.2f}  독창성 {uses.original(memory, object, thing):.2f}  뜻밖임 {1 - uses.beforehand(memory, thing):.2f}  {because(memory, object, name, idea)}")


def print_instead(memory: Memory, args, asked: list[Asked], cut: Collection[str]) -> None:
    (thing, name), = asked
    ideas = distinct(memory, serve.imagine(memory, thing, thinker(args)[0], args.n + SPARE, cut), (name, korean(memory, thing)))[: args.n]
    print(many(ideas) + ("  쓸모는 사람들이 물건의 새 쓰임이라고 댄 답 가운데 이보다 덜 통할 몫, 독창성은 사람들이 보통 답보다 새롭다고 볼 확률입니다" if ideas else ""))
    for n, idea in enumerate(ideas, 1):
        object = memory.ids[idea.thing]
        why = because(memory, object, None, replace(idea, thing=memory.texts[thing]), others=False)
        print(f"  {n}  {named(memory, object)}  쓸모 {uses.sure(memory, object, thing):.2f}  독창성 {uses.original(memory, object, thing):.2f}  {why}".rstrip())


def print_as(memory: Memory, args, asked: list[Asked], cut: Collection[str]) -> None:
    (object, name), (use, use_name) = asked
    sure, idea = uses.sure(memory, object, use), uses.Idea(0, "text", memory.texts[use], 0.0, 0.0)
    verdict = next(said for least, said in VERDICTS if sure >= least)
    print(f"판단  {verdict}  쓸모 {sure:.2f}  독창성 {uses.original(memory, object, use):.2f}  뜻밖임 {1 - uses.beforehand(memory, use):.2f}  {because(memory, object, name, idea)}".rstrip())
    better = [i for i in distinct(memory, serve.imagine(memory, use, IDEAL["instead"], args.n + SPARE, cut), (name, use_name, korean(memory, use))) if uses.sure(memory, memory.ids[i.thing], use) > max(sure, VERDICTS[1][0]) and memory.ids[i.thing] != object]
    if better:
        print(f"더 나은 것  {with_particle(named(memory, use, use_name), '으로', '로')} 더 잘 쓰일 것  " + ", ".join(named(memory, memory.ids[i.thing]) for i in better[: args.n]))
    print_uses(memory, argparse.Namespace(**vars(args) | {"kind": "uses"}), [(object, name)], cut)


def print_like(memory: Memory, args, asked: list[Asked], cut: Collection[str]) -> None:
    (quality, name), *rest = asked
    topic, topic_name = rest[0] if rest else (None, None)
    mind, time, rng = thinker(args)
    ideas = distinct(memory, liken.imagine(memory, quality, topic, mind, time, rng, args.n + SPARE, cut), (topic_name, topic and korean(memory, topic)))[: args.n]
    print(many(ideas))
    say = {"texts": "웹 글이 그렇게 견준 횟수 {:.0f}", "known": "그렇다고 설명한 사람 {:.0%}", "recalls": "듣고 그 성질을 떠올린 사람 {:.0%}",
           "likened": "웹 글이 이것에 빗댄 횟수 {:.0f}", "near": "뜻이 가까움 {:.2f}"}
    for n, idea in enumerate(ideas, 1):
        thing = memory.ids[idea.thing]
        far = f"  거리 {liken.far(memory, topic, thing):.2f}" if topic else ""
        reasons = [say[k].format(x) for k, x in liken.why(memory, quality, topic, thing).items() if x >= 0.01]
        print(f"  {n}  {named(memory, thing)}  어울릴 확률 {liken.works(memory, quality, thing):.2f}{far}  {', '.join(reasons[:2])}")


def print_link(memory: Memory, args, asked: list[Asked], cut: Collection[str]) -> None:
    words = [memory.texts[i] for i, _ in asked]
    if args.person is None and not cut:
        found = [memory.ids[w] for w, _ in link.answers(memory, words, len(memory.ids))]
    else:
        mind, time, rng = thinker(args)
        found = [f.word for f in link.guess(memory, words, mind, min(time, TURNS), rng, 5 + SPARE, cut) if f.said]
    found = [i for i in found if memory.texts[i] not in UNSAID | UNSAID_KO and harmless(memory, i, asked)][:5]
    note = "한국어 문제는 사람 자료로 확인하지 않은 시연입니다" if HANGUL.search(words[0]) else "맞을 확률은 낱말이 셋일 때만 적습니다" if len(words) != 3 else ""
    print(f"생각  {len(found)}개" + (f"  {note}" if note else ""))
    goes, _ = link.known(memory, words)
    for n, i in enumerate(found, 1):
        print(f"  {n}  {named(memory, i)}" + ("" if note else f"  맞을 확률 {link.chance(goes, i):.2f}") + "  " + "  ".join(tie(memory, c, i) for c, _ in asked))


def harmless(memory: Memory, word: int, asked: list[Asked]) -> bool:
    """With the name of a people only something that carries it is said, and nobody: Swiss cheese, but not whom somebody once
    called Swiss."""
    peoples = [i for i, _ in asked if memory.texts[i] in PEOPLES]
    carries = lambda i: word in memory.out("comp", i) or word in memory.into("comp", i)
    return not peoples or memory.texts[word] not in BELITTLING and all(map(carries, peoples)) and not somebody(memory, Sense(word, ""), unsure=False)


def tie(memory: Memory, cue: int, word: int) -> str:
    """How the word goes with the cue: written as one, said after it, next to it in books, or not at all."""
    a, b = memory.texts[cue], memory.texts[word]
    if word in memory.out("comp", cue):
        return f"{a}+{b}"
    if word in memory.into("comp", cue):
        return f"{b}+{a}"
    if word in memory.out("assoc", cue) or word in memory.into("assoc", cue):
        return f"{a}~{b}"
    return f"{a} {b}" if word in memory.out("pair", cue) else f"{b} {a}" if word in memory.into("pair", cue) else f"{a} -"


def print_apart(memory: Memory, args, asked: list[Asked], cut: Collection[str]) -> None:
    mind, time, rng = thinker(args)
    words = [w for w in apart.name(memory, mind, 10 + SPARE, rng=rng, cut=cut) if w not in UNSAID][:10]
    print(f"생각  {len(words)}개  " + ", ".join(named(memory, memory.ids[w]) for w in words))
    if (score := apart.score(memory, words)) is not None:
        print(f"거리  {score:.1f}  사람 8,572명의 평균은 78.2")


def print_free(memory: Memory, args, asked: list[Asked], cut: Collection[str]) -> None:
    (word, name), = asked
    pace, own, rng = 1.0, None, random.Random("person 0")
    if args.person is not None:
        mind, _, rng = thinker(args)
        pace, own = mind.gain / GAIN, mind.own  # how much more closely than the middle person this one follows the strongest links
    for side, gain in FREE:
        said: dict[int, None] = {}
        for n in range(TRIES):
            if n >= 6 and said:
                break
            w = memory.ids[free.say(memory, word, Mind(gain=gain * pace, own=own), rng)]
            if memory.texts[w] not in UNSAID and (not name or korean(memory, w) != name):
                said[w] = None
        print(f"생각  {side}  " + (", ".join(named(memory, w) for w in said) or "말로 옮길 만한 낱말이 떠오르지 않았습니다"))


def called(memory: Memory, part: int, text: str) -> str | None:
    """The Korean name of a word in an answer, the verb's where it is said as one: in "learn to park a bike" nobody speaks of a park."""
    word, words, more = memory.texts[part], tokens(text), stage.more(memory, part)
    after = lambda form: re.findall(rf"(\S*) (?={re.escape(form)}(?: |$))", f" {' '.join(words)}")
    if any(b not in TO_DO for b in after(word)) or more != word and any(b not in DOES for b in after(more)):
        return korean(memory, part)
    said = {form for w in words for form in phrases.forms(w)}
    return deed(memory, word) if said.issuperset(word.split(" ")) else None  # not every word an answer came by is said in it


def in_korean(memory: Memory, kind: str, cue: Heard, text: str) -> str | None:
    """An answer in Korean, or None where there are no words for it."""
    ko = speak.story(memory, text, cue.own) if kind == "story" else speak.say(memory, kind, text, cue.own)
    return speak.going_on(cue.begins, cue.text, ko, text) if ko and cue.begins else ko


def worded(ideas: list[tuple[phrases.Answer, str | None]], n: int) -> list[tuple[phrases.Answer, str | None]]:
    """The first n of the ideas, as they came to mind, for somebody who asked in Korean: nothing twice in the same words, and what there are
    no words for only where the others are too few."""
    firsts: dict[str | int, int] = {}
    for k, (_, ko) in enumerate(ideas):
        firsts.setdefault(ko or k, k)
    return [ideas[k] for k in sorted(sorted(firsts.values(), key=lambda k: ideas[k][1] is None)[:n])]


def print_told(memory: Memory, args, cue: Heard, asked: list[Asked], cut: Collection[str]) -> None:
    """The sentences in Korean, and under each what the thinker said in English. One that cannot be told in Korean stands in English with
    the Korean names of the words in it that were not in the question. Where an answer is more than one line long, what is said about it
    follows on a line of its own."""
    mind, time, rng = thinker(args)
    never, korean_asked = UNSAID - for_whom(cue.text) if args.kind == "improve" else UNSAID, any(name for _, name in asked)
    ideas = [(a, in_korean(memory, args.kind, cue, a.text)) for a in kinds.imagine(memory, args.kind, cue.text, mind, time, rng, args.n + SPARE, cut) if never.isdisjoint(tokens(a.text))]
    found = worded(ideas, args.n) if korean_asked else ideas[: args.n]
    print(many(found))
    each = lambda text: (text.replace(". ", ".\n") if args.kind == "story" else text).split("\n")
    for n, (a, ko) in enumerate(found, 1):
        lines, about = each(a.text), f"말이 될 확률 {a.sure:.2f}  독창성 {a.original:.2f}"
        if ko:
            lines = [*each(ko), *lines]
        elif names := [name for p in dict.fromkeys(a.made.parts) if p not in {i for i, _ in asked} and (name := called(memory, p, a.text)) and name not in UNSAID_KO]:
            about += f"  ({', '.join(names)})"
        *first, last = lines
        print(f"  {n}  " + "\n     ".join([*first, last, about] if len(each(a.text)) > 1 else [*first, f"{last}  {about}"]))


def drawn(source: str) -> list[draw.Line]:
    """The lines to begin with: one of the beginnings that come along, or those of a file."""
    if source in draw.beginnings():
        return draw.beginnings()[source]
    try:
        return draw.read(Path(source).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as e:
        raise ValueError(f"'{source}': {', '.join(draw.beginnings())} 가운데 하나나 선을 적은 파일을 적습니다 ({e.strerror if isinstance(e, OSError) else '글 파일이 아닙니다'})") from e


def print_drawn(memory: Memory, args, given: list[draw.Line], cut: Collection[str]) -> None:
    mind, time, rng = thinker(args)
    found = draw.imagine(memory, given, mind, time, rng, args.n, cut)
    print(many(found))
    for n, d in enumerate(found, 1):
        names = [name for thing in (d.thing, *d.beside) if (i := draw.word(memory, thing)) is not None and (name := korean(memory, i))]
        print(f"  {n}  {d.title}  알아볼 확률 {d.sure:.2f}" + (f"  ({', '.join(names)})" if names else ""))
    if found:
        args.out.write_text(draw.sheet(given, found), encoding="utf-8")
        print(f"그림  {args.out}")


def barred(text: str) -> tune.Tune:
    try:
        given = tune.read(text)
    except ValueError as e:
        raise ValueError(f"'{e}': 음은 C나 도처럼 적고, 길이는 뒤에 숫자로 적습니다. 숫자가 없으면 8분음표입니다") from e
    if not tune.fitting(given):
        raise ValueError(f"'{text}': 네 박자 한 마디가 되어야 합니다. 8분음표로 여덟 개만큼이고, 지금은 {tune.lasts(given) / 2:g}개만큼입니다"
                         if tune.lasts(given) != tune.BAR else f"'{text}': 낮은 솔(G,)부터 높은 라(a)까지만 압니다")
    return given


def print_going(memory: Memory, args, given: tune.Tune, cut: Collection[str]) -> None:
    mind, time, rng = thinker(args)
    found = tune.imagine(tune.folk(), given, mind, time, rng, args.n, cut)
    print(many(found))
    for n, g in enumerate(found, 1):
        print(f"  {n}  {tune.sung(g.second)}  [{tune.written(g.second)}]  {GOING[g.way]}  어울릴 확률 {g.sure:.2f}  뜻밖인 정도 {tune.folk().new(given, g.second):.2f}")
    if found:
        with wave.open(str(args.out), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(tune.RATE)
            out.writeframes(tune.sounds(given + g.second for g in found))
        print(f"소리  {args.out}")


SHOWN = {"draw": print_drawn, "tune": print_going}  # what comes out as a file
KINDS = {"as": print_as, "instead": print_instead, "like": print_like, "link": print_link, "apart": print_apart, "free": print_free}
