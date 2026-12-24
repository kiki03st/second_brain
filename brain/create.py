"""The command `create`: the role "창의 사고" on the structure, then the calculation with the stages the role still has.

    python -m brain create uses 벽돌                 new uses for an object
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

from brain.calc.creative import apart, free, link, uses
from brain.calc.creative.korean import HANGUL, Known, korean, senses, somebody, with_particle
from brain.calc.creative.memory import MADE, PERSON, SOLID, Memory
from brain.calc.creative.people import GAIN, person
from brain.calc.creative.think import Mind
from brain.calc.creative.words import singulars
from brain.circuit import NotStarted, RoleResult, able, helpless, run_role
from brain.model import STAGES, Brain, Circuit, Reading

ROLE = "creative_thinking"
MEMORY = Path(__file__).resolve().parents[1] / ".cache" / "creative" / "memory.sqlite"
IDEAL = {  # all the time in the world and everything weighed; how sure one must be differs with what is judged
    "uses": Mind(reach=10**9, strict=0.7, hold=0.5),
    "link": Mind(reach=10**9, strict=0.0, hold=0.0),
    "apart": Mind(reach=10**9, strict=0.0, hold=0.5),
}
TURNS = 60  # what a simulated person gets: 8 turns are 15 seconds, so about two minutes
STAGE_NAMES = {"search": "떠올리기", "judge": "쓸모 평가", "value": "가치 매기기", "switch": "방향 바꾸기"}
FREE = (("흔한 쪽", 2.0), ("보통", 1.0), ("드문 쪽", 0.2))  # how closely the middle person's first word follows the strongest links
REMEDY = "  tools/fetch_creative.py와 tools/build_creative.py를 차례로 실행하면 만들어집니다"
Asked = tuple[int, str | None]  # a word of the memory and the Korean name it was asked by
SPARE = 10  # ideas on top of those asked for, because some go by a name that was already said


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
        if len(ends) != 2 or not any(ends == {c.a, c.b} for c in brain.connections):
            raise ValueError(f"--cut {cut}: 구조에 없는 연결입니다. A:B 꼴로 적습니다")
        gone.add(ends)
    return replace(brain, connections=tuple(c for c in brain.connections if frozenset((c.a, c.b)) not in gone)) if gone else brain


def named(memory: Memory, word: int, name: str | None = None) -> str:
    """Korean, by its usual name or the one given, with the English word behind it, which is what the memory knows."""
    name = name or korean(memory, word)
    return f"{name}({memory.texts[word]})" if name else memory.texts[word]


def subject(memory: Memory, kind: str) -> Known:
    """What a question can be about, with how much there is to tell of it: an object is something to see or touch and no
    person, a first word needs something it leads to."""
    if kind == "free":
        return lambda i: sum(free.told(memory, i).values()) or None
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


def meant(memory: Memory, text: str, kind: str) -> tuple[int, str | None, list[str]]:
    """The word of the memory that was asked about, the Korean name it was asked by, and what to print about its senses."""
    known, missing = subject(memory, kind), {"uses": "기억에 없는 물건입니다", "free": "연상 자료에 없는 말입니다"}[kind]
    if HANGUL.search(text):
        name, found = text, [(s.word, s.gloss) for s in senses(memory, text, known, nouns=kind == "uses")]
        missing += ". 영어로 적으면 찾을 수도 있습니다"
    else:
        name, i = None, spelled(memory, text, known)
        found = [] if i is None else [(i, "")]
    if not found:
        raise ValueError(f"'{text}': {missing}")
    (word, gloss), *rest = found
    if kind == "uses" and somebody(memory, word, name):
        raise ValueError(f"'{text}': 사람은 물건이 아니라서 새 쓰임을 묻지 않습니다")
    lines = [f"  뜻  {memory.texts[word]}" + (f"  {gloss}" if gloss else "")] if name else []
    if rest:
        lines.append(f"  다른 뜻  {', '.join(memory.texts[i] for i, _ in rest[:5])}  (영어로 적으면 그 뜻으로 묻습니다)")
    return word, name, lines + mixed(memory, word, name or korean(memory, word))


def mixed(memory: Memory, word: int, name: str | None) -> list[str]:
    """What else the English word is called in everyday Korean, by the same sense (숟가락, 스푼) or another (자, 나라님).
    The memory was made of English texts, where it is one word."""
    rows = memory.db.execute("select text from ko where en = ? and pos = '명사' and sense = 0 and level < 3 group by text "
                             "order by min(level), min(rowid)", (memory.texts[word],))
    called = [n for n in (korean(memory, word), *(text for text, in rows)) if n]
    others = [n for n in dict.fromkeys(called) if not name or name not in n and n not in name]
    return [f"  같이 묶인 말  {', '.join(others[:4])}  (영어로는 모두 {with_particle(memory.texts[word], '이라서', '라서')} 기억이 가르지 못합니다)"] if others else []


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
    """What brought the use to mind and the next thing that speaks for it."""
    mine, out = named(memory, object, name), []
    for r in uses.why(memory, object, memory.ids[idea.thing], idea.way)[:2]:
        other = named(memory, r.other) if r.other else ""
        out.append({
            "text": f"{with_particle(mine, '이', '가')} 그렇게 쓰였다는 글 {r.n}편",
            "like": f"닮은 {with_particle(other, '이', '가')} 그렇게 쓰였다는 글 {r.n}편" if other else "",
            "people": f"{with_particle(other, '을', '를')} 그렇게 바꿔 쓴 답 {r.n}개" if other else "",
            "broad": f"여러 물건을 그렇게 바꿔 쓴 답 {r.n}개",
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


def lost(reading: Reading, weak: Collection[str]) -> tuple[frozenset[str], float]:
    """What the calculation loses with these parts: what to cut from it, and the share of its turns that bring nothing."""
    return frozenset({"new"} if set(reading.plainer) & set(weak) else ()), reading.share if set(reading.fewer) & set(weak) else 0.0


def sides(circuit: Circuit, weak: Collection[str], chosen: str | None) -> dict[tuple[frozenset[str], float], list[Reading]]:
    """The readings to follow, all or the chosen one, by what is lost."""
    out: dict[tuple[frozenset[str], float], list[Reading]] = {}
    for r in circuit.readings:
        if chosen in (None, r.id):
            out.setdefault(lost(r, weak), []).append(r)
    return out


def recall(path: Path) -> Memory:
    if not path.exists():
        raise ValueError(f"{path}: 창의 사고의 기억 파일이 없습니다\n{REMEDY}")
    try:
        return Memory(path)
    except sqlite3.DatabaseError as e:
        raise ValueError(f"{path}: 창의 사고의 기억 파일로 읽을 수 없습니다 ({e})\n{REMEDY}") from e


def create(brain: Brain, args) -> int:
    about: list[str] = []
    try:
        memory, brain = recall(args.memory), without(brain, args.cut)
        if args.kind == "link":
            asked = [(i, None) for i in cues(memory, args.words)]
        elif args.kind == "apart":
            asked = []
        else:
            word, name, about = meant(memory, " ".join(args.words), args.kind)
            asked = [(word, name)]
        if args.reading and args.reading not in (known := [r.id for r in brain.circuits[ROLE].readings]):
            raise ValueError(f"--reading {args.reading}: {', '.join(known)} 가운데 하나를 적습니다")
        result = run_role(brain, ROLE, frozenset(), held=True)
        if isinstance(result, NotStarted):
            raise ValueError(result.reason)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    names = ", ".join(named(memory, *a) for a in asked)
    print("물음  " + {"uses": f"{names}의 새 쓰임", "link": f"{names}에 모두 어울리는 한 낱말", "free": f"{names} 하면 떠오르는 낱말",
                   "apart": "서로 가장 다른 낱말 열 개"}[args.kind])
    for line in about:
        print(line)
    circuit = brain.circuits[ROLE]
    cut, weak = frozenset(STAGES) - print_role(circuit, result), helpless(circuit, result)
    if args.kind != "uses":
        if weak:
            print("읽기  없음  떠올리기가 약해지면 무엇이 줄어드는지 본 연구는 새 쓰임만 물었으므로, 이 물음은 약해지지 않은 것으로 계산합니다")
        KINDS[args.kind](memory, args, asked, cut)
    elif not weak:
        print_uses(memory, args, asked, cut)
    else:
        for (gone, blank), readings in sides(circuit, weak, args.reading).items():
            print("읽기  " + "  ".join(f"{r.id}={r.label}" for r in readings))
            print_uses(memory, args, asked, cut | gone, blank)
    return 0


def thinker(args) -> tuple[Mind, float, random.Random | None]:
    """The mind, its time in turns and its luck."""
    if args.person is None:
        return IDEAL[args.kind], math.inf, None
    rng = random.Random(f"person {args.person}")
    return person(rng), TURNS, rng


def distinct(memory: Memory, ideas: list[uses.Idea], names: Collection[str | None]) -> list[uses.Idea]:
    """The ideas without those that go by one of these names or by the name of an earlier one."""
    plain = lambda name: (name or "").replace(" ", "")
    said, out = {plain(name) for name in names}, []
    for idea in ideas:
        if (name := plain(korean(memory, memory.ids[idea.thing]) or idea.thing)) not in said:
            said.add(name)
            out.append(idea)
    return out


def print_uses(memory: Memory, args, asked: list[Asked], cut: Collection[str], blank: float = 0.0) -> None:
    (object, name), = asked

    def said(time: float, blank: float) -> list[uses.Idea]:
        mind, most, rng = thinker(args)
        found = uses.imagine(memory, object, mind, min(time, most), rng, args.n + SPARE, cut, blank)
        return distinct(memory, found, (name, korean(memory, object)))[: args.n]

    ideas = said(math.inf, 0.0)
    if blank and ideas:  # a weak search gets as long as the whole one took for as many
        ideas = said(ideas[-1].time, blank)
    print(f"생각  {len(ideas)}개")
    for n, idea in enumerate(ideas, 1):
        thing = memory.ids[idea.thing]
        print(f"  {n}  {named(memory, thing)}  될 확률 {uses.works(memory, object, thing):.2f}  독창성 {idea.new:+.1f}  {because(memory, object, name, idea)}")


def print_link(memory: Memory, args, asked: list[Asked], cut: Collection[str]) -> None:
    words = [memory.texts[i] for i, _ in asked]
    if args.person is None and not cut:
        found = [memory.ids[w] for w, _ in link.answers(memory, words, 5)]
    else:
        mind, time, rng = thinker(args)
        found = [f.word for f in link.guess(memory, words, mind, min(time, TURNS), rng, 5, cut) if f.said]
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
    words = apart.name(memory, mind, rng=rng, cut=cut)
    print(f"생각  {len(words)}개  " + ", ".join(named(memory, memory.ids[w]) for w in words))
    if (score := apart.score(memory, words)) is not None:
        print(f"거리  {score:.1f}  사람 8,572명의 평균은 78.2")


def print_free(memory: Memory, args, asked: list[Asked], cut: Collection[str]) -> None:
    (word, _), = asked
    pace, rng = 1.0, random.Random("person 0")
    if args.person is not None:
        mind, _, rng = thinker(args)
        pace = mind.gain / GAIN  # how much more closely than the middle person this one follows the strongest links
    for name, gain in FREE:
        said = dict.fromkeys(free.say(memory, word, Mind(gain=gain * pace), rng) for _ in range(6))
        print(f"생각  {name}  " + ", ".join(named(memory, memory.ids[w]) for w in said))


KINDS = {"link": print_link, "apart": print_apart, "free": print_free}
