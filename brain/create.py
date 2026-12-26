"""The command `create`: the role "창의 사고" on the structure, then the calculation with the stages the role still has.

    python -m brain create uses 벽돌                 new uses for an object
    python -m brain create like 느린 기차            what a thing with a quality is like
    python -m brain create link cottage swiss cake   one word that goes with all of them
    python -m brain create apart                     ten words as different from each other as possible
    python -m brain create free 의자                 the first words that come to mind
"""

import argparse
import math
import random
import sqlite3
import sys
from collections.abc import Collection
from dataclasses import replace
from pathlib import Path

from brain.calc.creative import apart, free, liken, link, uses
from brain.calc.creative.korean import HANGUL, Known, Sense, described, korean, senses, somebody, with_particle
from brain.calc.creative.memory import LAYOUT, MADE, PERSON, SOLID, Memory
from brain.calc.creative.people import GAIN, person
from brain.calc.creative.think import Mind, filled
from brain.calc.creative.words import PEOPLES, PERSONS, UNSAID, UNSAID_KO, singulars
from brain.circuit import NotStarted, RoleResult, able, helpless, run_role
from brain.model import STAGES, Brain, Circuit, Reading

ROLE = "creative_thinking"
MEMORY = Path(__file__).resolve().parents[1] / ".cache" / "creative" / "memory.sqlite"
IDEAL = {  # all the time in the world and everything weighed; how sure one must be differs with what is judged
    "uses": Mind(reach=10**9, strict=0.75, hold=0.5),
    "link": Mind(reach=10**9, strict=0.0, hold=0.0),
    "apart": Mind(reach=10**9, strict=0.0, hold=0.5),
    "like": Mind(reach=10**9, strict=0.65, hold=0.5),
}
TURNS = 60  # what a simulated person gets: 8 turns are 15 seconds, so about two minutes
STAGE_NAMES = {"search": "떠올리기", "judge": "쓸모 평가", "value": "가치 매기기", "switch": "방향 바꾸기"}
FREE = (("흔한 쪽", 2.0), ("보통", 1.0), ("드문 쪽", 0.2))  # how closely the middle person's first word follows the strongest links
REMEDY = "  tools/fetch_creative.py와 tools/build_creative.py를 차례로 실행하면 만들어집니다"
Asked = tuple[int, str | None]  # a word of the memory and the Korean name it was asked by
SPARE = 10  # ideas on top of those asked for, because some go by a name that was already said and some are not to be said
ANYTHING = frozenset("것 것들 거 물건 물건들 사물 thing things something anything".split())  # "red things": a quality and no topic
VERY = frozenset("아주 매우 몹시 무척 너무 정말 진짜 참 꽤 더 가장 제일 굉장히 대단히 엄청 엄청나게 훨씬 조금 약간 상당히 very really so too quite extremely".split())
MISSING = {"uses": "기억에 없는 물건입니다", "free": "연상 자료에 없는 말입니다", "quality": "어떤 성질인지 기억에 없는 말입니다", "topic": "기억에 없는 말입니다"}
WHOM = {  # what is not asked of persons and peoples
    "uses": "사람은 물건이 아니라서 새 쓰임을 묻지 않습니다", "topic": "사람을 무엇에 빗대면 깎아내리는 말이 되기 쉬워서 묻지 않습니다",
    "quality": "사람을 가리키는 말입니다. 그런 것이 무엇인지 물으면 깎아내리는 말이 되기 쉬워서 묻지 않습니다",
    "free": "사람들을 묶어 부르는 말입니다. 오래된 연상 자료가 이런 말에 모욕을 이어 놓아서 묻지 않습니다",
}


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
    kinds = create.add_subparsers(dest="kind", required=True)
    one = kinds.add_parser("uses", help="new uses for an object")
    one.add_argument("words", nargs="+", metavar="OBJECT", help="a thing, in Korean or English")
    one.add_argument("-n", type=some, default=10, help="number of ideas (default 10)")
    likeness = kinds.add_parser("like", help="what a thing with a quality is like: slow train")
    likeness.add_argument("words", nargs="+", metavar="WORD", help="a quality and a thing, in Korean or English; the quality alone asks what has it")
    likeness.add_argument("-n", type=some, default=10, help="number of ideas (default 10)")
    several = kinds.add_parser("link", help="one word that goes with every cue")
    several.add_argument("words", nargs="+", metavar="CUE", help="two words or more, usually three, all Korean or all English")
    kinds.add_parser("apart", help="ten words as different from each other as possible")
    first = kinds.add_parser("free", help="the first words that come to mind")
    first.add_argument("words", nargs="+", metavar="WORD", help="a word, in Korean or English")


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


def spelled(memory: Memory, text: str, known: Known) -> int | None:
    """The word an English question is about. Written as one word, as two or with a hyphen it is the same: of these the
    one with the most to tell. A plural goes by its singular when there is nothing to tell of itself."""
    joined = lambda t: t.lower().replace(" ", "").replace("-", "")
    name = joined(text)
    forms = list(dict.fromkeys((name, *singulars(name), name.removesuffix("es"))))
    much = {i: x for word, i in memory.ids.items() if joined(word) in forms and (x := known(i)) is not None}
    return min(much, key=lambda i: (much[i] == 0, forms.index(joined(memory.texts[i])), -much[i], i), default=None)


def candidates(memory: Memory, text: str, kind: str) -> list[Sense]:
    """The words of the memory that the question can be about, the likeliest first. A Korean plural goes by its singular, and
    a name that leads to nothing but a word that is not to be said leads nowhere."""
    known = subject(memory, kind)
    if not HANGUL.search(text):
        return [] if (i := spelled(memory, text, known)) is None else [Sense(i, "")]
    find = lambda name: described(memory, name, known) if kind == "quality" else senses(memory, name, known, nouns=kind != "free")
    found = find(text) or (find(text[:-1]) if len(text) > 2 and text.endswith("들") else [])
    return found if any(memory.texts[s.word] not in UNSAID or memory.texts[s.word] in PEOPLES for s in found) else []


def allowed(memory: Memory, words: list[Sense], kind: str) -> list[Sense]:
    """The senses that may be asked about. The first one decides whether somebody is meant. Then those that name nobody are
    left, and what is never said on its own account comes last."""
    first, noun = memory.texts[words[0].word], memory.noun[words[0].word]
    if kind in ("free", "quality"):
        whom = first in PEOPLES or kind == "quality" and first in PERSONS and noun >= 0.5
    elif not (whom := somebody(memory, words[0], unsure=kind == "topic")):
        words = [s for s in words if memory.texts[s.word] not in PERSONS and not somebody(memory, s, unsure=kind == "topic")]
    if whom:
        raise ValueError(WHOM[kind])
    if not words:
        raise ValueError(f"기억에는 {first}라는 낱말 하나로 들어 있어서 사람을 가리키는 뜻과 갈리지 않습니다. 그래서 묻지 않습니다")
    return sorted(words, key=lambda s: memory.texts[s.word] in UNSAID)


def meant(memory: Memory, text: str, kind: str) -> tuple[Asked, list[str]]:
    """The word of the memory that was asked about, by its Korean name if it was asked so, and what to print about its senses."""
    name = text if HANGUL.search(text) else None
    if not (words := candidates(memory, text, kind)):
        raise ValueError(f"'{text}': {MISSING[kind]}" + (". 영어로 적으면 찾을 수도 있습니다" if name else ""))
    try:
        first, *rest = allowed(memory, words, kind)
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
    words = [w for w in " ".join(words).split() if w.lower() not in ("a", "an", "the")]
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
    return [quality, thing], about + more


def mixed(memory: Memory, word: int, name: str | None) -> list[str]:
    """What else the English word is called in everyday Korean, by the same sense (숟가락, 스푼) or another (자, 나라님).
    The memory was made of English texts, where it is one word."""
    rows = memory.db.execute("select text from ko where en = ? and pos = '명사' and sense = 0 and level < 3 group by text "
                             "order by min(level), min(rowid)", (memory.texts[word],))
    called = [n for n in (korean(memory, word), *(text for text, in rows)) if n and n not in UNSAID_KO]
    others = [n for n in dict.fromkeys(called) if not name or name not in n and n not in name]
    return [f"  같이 묶인 말  {', '.join(others[:4])}  (영어로는 {memory.texts[word]} 한 낱말이라서 기억이 가르지 못합니다)"] if others else []


def cues(memory: Memory, words: list[str]) -> list[int]:
    """The cues of a link problem. Korean ones stay Korean: compounds do not survive a translation."""
    if len({bool(HANGUL.search(w)) for w in words}) > 1:
        raise ValueError("link: 모두 한국어로 적거나 모두 영어로 적어야 합니다")
    found = [memory.find(w.replace("-", " ")) for w in words]
    if None in found:
        raise ValueError(f"'{words[found.index(None)]}': 기억에 없는 말입니다")
    if len(out := list(dict.fromkeys(found))) < 2:
        raise ValueError("link: 서로 다른 낱말이 둘 이상 있어야 합니다")
    return out


def because(memory: Memory, object: int, name: str | None, idea: uses.Idea) -> str:
    """What brought the use to mind and the next thing that speaks for it. That it looks like the object goes before other things."""
    mine, out = named(memory, object, name), []
    reasons = [r for r in uses.why(memory, object, memory.ids[idea.thing], idea.way) if not r.other or memory.texts[r.other] not in UNSAID]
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


def print_role(circuit: Circuit, result: RoleResult) -> frozenset[str]:
    """One line for every segment the role walked. Gives the stages the calculation has left."""
    print(f"역할  {ROLE}  {circuit.label}  근거={circuit.status}")
    for step in result.trail:
        path = [step.segment.path[0], *(hop.target for hop in step.hops)]
        print(f"  단계 {step.segment.step}  {step.segment.label}  {' → '.join(path)}" + (f"  끊김  {step.failed}" if step.failed else ""))
    left, weak = able(circuit, result), helpless(circuit, result)
    state = lambda stage: "꺼짐" if stage not in left else "약해짐" if stage == "search" and weak else "켜짐"
    print("계산  " + "  ".join(f"{name}={state(stage)}" for stage, name in STAGE_NAMES.items()))
    return left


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
    about: list[str] = []
    try:
        memory, brain = recall(args.memory), without(brain, args.cut)
        if args.kind == "link":
            asked = [(i, None) for i in cues(memory, args.words)]
        elif args.kind == "apart":
            asked = []
        elif args.kind == "like":
            asked, about = likened(memory, args.words)
        else:
            one, about = meant(memory, " ".join(args.words), args.kind)
            asked = [one]
        result = run_role(brain, ROLE, frozenset(), held=True)
        if isinstance(result, NotStarted):
            raise ValueError(result.reason)
        if args.reading is not None and args.reading not in (known := [r.id for r in brain.circuits[ROLE].readings]):
            raise ValueError(f"--reading {args.reading!r}: {', '.join(known)} 가운데 하나를 적습니다")
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    if args.kind == "like":  # an English question stays English: "slow" has no short name in Korean
        names = " ".join(named(memory, i, name) if name else memory.texts[i] for i, name in asked)
    else:
        names = ", ".join(named(memory, *a) for a in asked)
    print("물음  " + {"uses": f"{names}의 새 쓰임", "link": f"{names}에 모두 어울리는 한 낱말", "free": f"{names} 하면 떠오르는 낱말",
                   "apart": "서로 가장 다른 낱말 열 개", "like": f"{names}의 비유" if len(asked) > 1 else f"{names} 것"}[args.kind])
    for line in about:
        print(line)
    circuit = brain.circuits[ROLE]
    cut, weak = frozenset(STAGES) - print_role(circuit, result), helpless(circuit, result)
    if args.kind != "uses":
        if weak:
            print("읽기  없음  맞선 두 연구는 이런 물음을 묻지 않았고, 이 부분이 빠져 그것이 나빠졌다는 연구도 찾지 못해 약해지지 않은 것으로 계산합니다")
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
    """The mind, its time in turns and its luck."""
    if args.person is None:
        return IDEAL[args.kind], math.inf, None
    rng = random.Random(f"person {args.person}")
    return person(rng), TURNS, rng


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
    print(many(ideas))
    for n, idea in enumerate(ideas, 1):
        thing = memory.ids[idea.thing]
        print(f"  {n}  {named(memory, thing)}  될 확률 {uses.sure(memory, object, thing):.2f}  독창성 {idea.new:+.1f}  {because(memory, object, name, idea)}")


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
        found = [memory.ids[w] for w, _ in link.answers(memory, words, 5 + SPARE)]
    else:
        mind, time, rng = thinker(args)
        found = [f.word for f in link.guess(memory, words, mind, min(time, TURNS), rng, 5 + SPARE, cut) if f.said]
    found = [i for i in found if memory.texts[i] not in UNSAID][:5]
    note = "한국어 문제는 사람 자료로 확인하지 않은 시연입니다" if HANGUL.search(words[0]) else "맞을 확률은 낱말이 셋일 때만 적습니다" if len(words) != 3 else ""
    print(f"생각  {len(found)}개" + (f"  {note}" if note else ""))
    goes, _ = link.known(memory, words)
    for n, i in enumerate(found, 1):
        print(f"  {n}  {named(memory, i)}" + ("" if note else f"  맞을 확률 {link.chance(goes, i):.2f}") + "  " + "  ".join(tie(memory, c, i) for c, _ in asked))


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
        said = dict.fromkeys(memory.ids[free.say(memory, word, Mind(gain=gain * pace, own=own), rng)] for _ in range(6))
        print(f"생각  {side}  " + ", ".join(named(memory, w) for w in said if memory.texts[w] not in UNSAID and (not name or korean(memory, w) != name)))


KINDS = {"like": print_like, "link": print_link, "apart": print_apart, "free": print_free}
