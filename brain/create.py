"""The command `create`: the role "창의 사고" on the structure, then the calculation with the stages the role still has.

    python -m brain create uses 벽돌                 new uses for an object
    python -m brain create link cottage swiss cake   one word that goes with all of them
    python -m brain create apart                     ten words as different from each other as possible
    python -m brain create free 의자                 the first words that come to mind
"""

import argparse
import math
import random
import sys
from collections.abc import Collection
from dataclasses import replace
from pathlib import Path

from brain.calc.creative import apart, free, link, uses
from brain.calc.creative.korean import HANGUL, korean, senses, with_particle
from brain.calc.creative.memory import Memory
from brain.calc.creative.people import person
from brain.calc.creative.think import Mind
from brain.circuit import RoleResult, able, run_role
from brain.model import STAGES, Brain

ROLE = "creative_thinking"
MEMORY = Path(__file__).resolve().parents[1] / ".cache" / "creative" / "memory.sqlite"
IDEAL = {  # all the time in the world and everything weighed; how sure one must be differs with what is judged
    "uses": Mind(reach=10**9, strict=0.7, hold=0.5),
    "link": Mind(reach=10**9, strict=0.0, hold=0.0),
    "apart": Mind(reach=10**9, strict=0.0, hold=0.5),
}
TURNS = 60  # what a simulated person gets: 8 turns are 15 seconds, so about two minutes
STAGE_NAMES = {"search": "떠올리기", "judge": "쓸모 평가", "value": "가치 매기기", "switch": "방향 바꾸기"}
FREE = (("흔한 쪽", 2.0), ("보통", 1.0), ("드문 쪽", 0.2))  # how closely the first word follows the strongest links


def add_parser(commands) -> None:
    create = commands.add_parser("create", help="think of something new: the creative thinking role, then its calculation")
    create.add_argument("--memory", type=Path, default=MEMORY, metavar="PATH", help="memory file made by tools/build_creative.py")
    create.add_argument("--cut", action="append", default=[], metavar="A:B", help="leave this connection out of the structure for this run")
    create.add_argument("--person", type=int, metavar="SEED", help="think like one simulated person instead of the ideal thinker")
    kinds = create.add_subparsers(dest="kind", required=True)
    one = kinds.add_parser("uses", help="new uses for an object")
    one.add_argument("words", nargs="+", metavar="OBJECT", help="a thing, in Korean or English")
    one.add_argument("-n", type=int, default=10, help="number of ideas (default 10)")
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


def named(memory: Memory, word: int) -> str:
    """Korean with the English word behind it, which is what the memory knows."""
    name = korean(memory, word)
    return f"{name}({memory.texts[word]})" if name else memory.texts[word]


def meant(memory: Memory, text: str) -> tuple[int, list[str]]:
    """The word of the memory that was asked about, and what to print about the senses of a Korean one."""
    if not HANGUL.search(text):
        if (i := memory.find(text)) is None:
            raise ValueError(f"'{text}': 기억에 없는 말입니다")
        return i, []
    first, *rest = senses(memory, text) or [None]
    if first is None:
        raise ValueError(f"'{text}': 기억에 없는 말입니다. 영어로 적으면 찾을 수도 있습니다")
    lines = [f"  뜻  {memory.texts[first.word]}" + (f"  {first.gloss}" if first.gloss else "")]
    if rest:
        lines.append(f"  다른 뜻  {', '.join(memory.texts[s.word] for s in rest[:5])}  (영어로 적으면 그 뜻으로 묻습니다)")
    return first.word, lines


def cues(memory: Memory, words: list[str]) -> list[int]:
    """The cues of a link problem. Korean ones stay Korean: compounds do not survive a translation."""
    if len(words) < 2:
        raise ValueError("link: 낱말이 둘 이상 있어야 합니다")
    if len({bool(HANGUL.search(w)) for w in words}) > 1:
        raise ValueError("link: 모두 한국어로 적거나 모두 영어로 적어야 합니다")
    out = [memory.find(w) for w in words]
    if None in out:
        raise ValueError(f"'{words[out.index(None)]}': 기억에 없는 말입니다")
    return out


def because(memory: Memory, object: int, thing: int) -> str:
    """What brings the use to mind, the two reasons that weigh most."""
    mine, out = korean(memory, object) or memory.texts[object], []
    for r in uses.why(memory, object, thing)[:2]:
        other = named(memory, r.other) if r.other else ""
        out.append({
            "text": f"{with_particle(mine, '이', '가')} 그렇게 쓰였다는 글 {r.n}편",
            "like": f"닮은 {with_particle(other, '이', '가')} 그렇게 쓰였다는 글 {r.n}편" if other else "",
            "people": f"{with_particle(other, '을', '를')} 그렇게 바꿔 쓴 사람 {r.n}명" if other else "",
            "made": f"재료가 같음 {other}", "part": f"같은 부분이 있음 {other}", "prop": f"성질이 같음 {other}",
        }[r.kind])
    return ", ".join(out)


def print_role(brain: Brain, result: RoleResult) -> frozenset[str]:
    """One line for every segment the role walked. Gives the stages the calculation has left."""
    circuit = brain.circuits[ROLE]
    print(f"역할  {ROLE}  {circuit.label}  근거={circuit.status}")
    for step in result.trail:
        path = [step.segment.path[0], *(hop.target for hop in step.hops)]
        print(f"  단계 {step.segment.step}  {step.segment.label}  {' → '.join(path)}" + (f"  끊김  {step.failed}" if step.failed else ""))
    left = able(circuit, result)
    print("계산  " + "  ".join(f"{name}={'켜짐' if stage in left else '꺼짐'}" for stage, name in STAGE_NAMES.items()))
    return left


def create(brain: Brain, args) -> int:
    if not args.memory.exists():
        print(f"{args.memory}: 창의 사고의 기억 파일이 없습니다", file=sys.stderr)
        print("  tools/fetch_creative.py와 tools/build_creative.py를 차례로 실행하면 만들어집니다", file=sys.stderr)
        return 2
    memory = Memory(args.memory)
    about: list[str] = []
    try:
        brain = without(brain, args.cut)
        if args.kind == "link":
            asked = cues(memory, args.words)
        elif args.kind == "apart":
            asked = []
        else:
            word, about = meant(memory, " ".join(args.words))
            asked = [word]
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    names = ", ".join(named(memory, i) for i in asked)
    print("물음  " + {"uses": f"{names}의 새 쓰임", "link": f"{names}에 모두 어울리는 한 낱말", "free": f"{names} 하면 떠오르는 낱말",
                   "apart": "서로 가장 다른 낱말 열 개"}[args.kind])
    for line in about:
        print(line)
    left = print_role(brain, run_role(brain, ROLE, frozenset(), held=True))
    if "search" not in left:
        print("생각  없음  떠올리는 단계가 끊겨 재료가 나오지 않습니다")
        return 0
    KINDS[args.kind](memory, args, asked, frozenset(STAGES) - left)
    return 0


def thinker(args) -> tuple[Mind, float, random.Random | None]:
    """The mind, its time in turns and its luck."""
    if args.person is None:
        return IDEAL[args.kind], math.inf, None
    rng = random.Random(f"person {args.person}")
    return person(rng), TURNS, rng


def print_uses(memory: Memory, args, asked: list[int], cut: Collection[str]) -> None:
    object, = asked
    ideas = uses.imagine(memory, object, *thinker(args), args.n, cut)
    print(f"생각  {len(ideas)}개")
    for n, idea in enumerate(ideas, 1):
        thing = memory.ids[idea.thing]
        print(f"  {n}  {named(memory, thing)}  될 확률 {uses.works(memory, object, thing):.2f}  독창성 {idea.new:+.1f}  {because(memory, object, thing)}")


def print_link(memory: Memory, args, asked: list[int], cut: Collection[str]) -> None:
    words = [memory.texts[i] for i in asked]
    if args.person is None and not cut:
        found = link.answers(memory, words, 5)
    else:
        mind, time, rng = thinker(args)
        found = [(memory.texts[f.word], f.worth) for f in link.guess(memory, words, mind, min(time, TURNS), rng, 5, cut) if f.said]
    checked = not HANGUL.search(words[0])
    print(f"생각  {len(found)}개" + ("" if checked else "  한국어 문제는 사람 자료로 확인하지 않은 시연입니다"))
    for n, (word, sure) in enumerate(found, 1):
        i = memory.ids[word]
        print(f"  {n}  {named(memory, i)}" + (f"  맞을 확률 {sure:.2f}" if checked else "") + "  " + "  ".join(tie(memory, c, i) for c in asked))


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


def print_apart(memory: Memory, args, asked: list[int], cut: Collection[str]) -> None:
    mind, time, rng = thinker(args)
    words = apart.name(memory, mind, rng=rng, cut=cut)
    print(f"생각  {len(words)}개  " + ", ".join(named(memory, memory.ids[w]) for w in words))
    if (score := apart.score(memory, words)) is not None:
        print(f"거리  {score:.1f}  사람 8,572명의 평균은 78.2")


def print_free(memory: Memory, args, asked: list[int], cut: Collection[str]) -> None:
    word, = asked
    if not free.links(memory, word):
        print("생각  없음  연상 자료에 없는 말입니다")
        return
    rng = random.Random(f"person {args.person or 0}")
    for name, gain in FREE:
        said = dict.fromkeys(free.say(memory, word, Mind(gain=gain), rng) for _ in range(6))
        print(f"생각  {name}  " + ", ".join(named(memory, memory.ids[w]) for w in said))


KINDS = {"uses": print_uses, "link": print_link, "apart": print_apart, "free": print_free}
