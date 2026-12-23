import argparse
import json
import os
import sys
from pathlib import Path

from brain import create
from brain.circuit import NotStarted, RoleFailed, RoleResult
from brain.load import DATA_DIR, ValidationError, load
from brain.model import GATES, Brain, Port
from brain.pathway import Hop
from brain.roles.attention import Enhanced, EnhancementFailed
from brain.roles.sensory_relay import Delivered, Failed, Signal, default_gates
from brain.record import Trace
from brain.roles.threat_learning import learn
from brain.run import ROLES, State, process


def children_of(brain: Brain) -> dict[str, list[str]]:
    children: dict[str, list[str]] = {rid: [] for rid in brain.regions}
    for r in brain.regions.values():
        if r.parent is not None:
            children[r.parent].append(r.id)
    return children


def resolve(brain: Brain, query: str) -> str | None:
    if query in brain.regions:
        return query
    folded = query.casefold()
    matches = [r for r in brain.regions.values() if r.name.casefold() == folded]
    if len(matches) == 1:
        return matches[0].id
    if matches:
        print(f"'{query}': 이름이 여러 영역과 일치합니다", file=sys.stderr)
    else:
        matches = [r for r in brain.regions.values() if r.id.casefold() == folded] or [
            r for r in brain.regions.values() if folded in r.id.casefold() or folded in r.name.casefold()
        ]
        print(f"'{query}': 영역 없음. 후보 {len(matches)}개", file=sys.stderr)
    for r in matches:
        print(f"  {r.id}  {r.name}", file=sys.stderr)
    return None


def tree(brain: Brain, args) -> int:
    start = next(r.id for r in brain.regions.values() if r.parent is None)
    if args.root is not None:
        start = resolve(brain, args.root)
        if start is None:
            return 2
    children = children_of(brain)
    stack = [(start, 0)]
    while stack:
        rid, depth = stack.pop()
        print(f"{'  ' * depth}{rid}  {brain.regions[rid].name}")
        if args.depth is None or depth < args.depth:
            stack.extend((child, depth + 1) for child in reversed(children[rid]))
    return 0


def show(brain: Brain, args) -> int:
    rid = resolve(brain, args.region)
    if rid is None:
        return 2
    region = brain.regions[rid]
    print(f"{region.id}  {region.name}")
    print(f"출처  {region.source}  {region.locator}")

    chain = []
    parent = region.parent
    while parent is not None:
        chain.append(brain.regions[parent])
        parent = brain.regions[parent].parent
    section("상위", [f"{r.id}  {r.name}" for r in chain])
    print(f"하위 ({len(children_of(brain)[rid])})")

    outgoing, incoming, undirected = [], [], []
    for c in brain.connections:
        if rid not in (c.a, c.b):
            continue
        other = c.b if c.a == rid else c.a
        line = f"{other}  {brain.regions[other].name}  근거={c.evidence}  출처={c.source}"
        if c.weight is not None:
            line += f"  가중치={c.weight}"
        if c.note is not None:
            line += f"  메모={c.note}"
        if not c.directed:
            undirected.append(line)
        elif c.a == rid:
            outgoing.append(line)
        else:
            incoming.append(line)
    section("연결 나감", outgoing)
    section("연결 들어옴", incoming)
    section("연결 무방향", undirected)

    section(
        "네트워크",
        [
            f"{m.network}  {brain.networks[m.network].name}  반구={m.hemisphere}  구획={m.parcels}"
            for m in brain.memberships
            if m.region == rid
        ],
    )
    section("포트", [f"{p.id}  {p.direction}  {p.note}" for p in brain.ports.values() if rid in p.regions])
    roles = [f"sensory_relay  입력={r.input}  대상={r.target}  기본 조절={r.gate}" for r in brain.relays if r.region == rid]
    for route in brain.attention_routes:
        if rid in route.path:
            place = "설정 보유" if rid == route.path[0] else "강화 영역" if rid == route.path[-1] else "경유"
            roles.append(f"attention  {place}  경로={' → '.join(route.path)}")
    for circuit in brain.circuits.values():
        for segment in circuit.segments:
            if rid in segment.path:
                roles.append(f"{circuit.id}  단계 {segment.step}  경로={' → '.join(segment.path)}")
    section("역할", roles)
    return 0


def section(label: str, lines: list[str]) -> None:
    print(f"{label} ({len(lines)})")
    for line in lines:
        print(f"  {line}")


def validate(brain: Brain, args) -> int:
    print(f"출처 {len(brain.sources)}")
    print(f"영역 {len(brain.regions)}")
    print(f"연결 {len(brain.connections)}")
    print(f"네트워크 {len(brain.networks)}")
    print(f"소속 {len(brain.memberships)}")
    print(f"포트 {len(brain.ports)}")
    print(f"중계 {len(brain.relays)}")
    print(f"주의 경로 {len(brain.attention_routes)}")
    print(f"회로 역할 {len(brain.circuits)}")
    print("OK")
    return 0


def relay_cmd(brain: Brain, args) -> int:
    if args.focus is not None and not args.focus.strip():
        print("--focus: 빈 설정은 쓸 수 없습니다", file=sys.stderr)
        return 2
    if args.goal is not None and not args.goal.strip():
        print("--goal: 빈 목표는 쓸 수 없습니다", file=sys.stderr)
        return 2
    if args.question is not None and not args.question.strip():
        print("--question: 빈 물음은 쓸 수 없습니다", file=sys.stderr)
        return 2
    gates = default_gates(brain)
    for item in args.gate:
        region, _, value = item.partition("=")
        if region not in gates or value not in GATES:
            print(f"--gate {item}: 중계 핵=조절 값 이어야 합니다", file=sys.stderr)
            print(f"  중계 핵: {', '.join(gates) or '없음'}", file=sys.stderr)
            print(f"  값: {', '.join(GATES)}", file=sys.stderr)
            return 2
        gates[region] = value
    for role in args.role:
        if role not in ROLES:
            print(f"--role {role}: 정의되지 않은 역할입니다", file=sys.stderr)
            print(f"  역할: {', '.join(ROLES)}", file=sys.stderr)
            return 2

    memory = None
    if args.memory is not None and "threat_learning" in args.role:
        memory = read_memory(args.memory)
        if isinstance(memory, str):
            print(f"--memory {args.memory}: {memory}", file=sys.stderr)
            return 2
    state = State(
        gates, args.focus, frozenset(args.role), args.urgent, args.goal, args.idle, args.body, args.conflict,
        args.surprise, args.sleep, memory, args.question,
    )
    outcome = process(brain, state, Signal(args.kind, args.content))
    result = outcome.relay
    print(f"입력  {args.kind}")
    if result.path:
        print("경로")
    print_hops(result.path)
    if isinstance(result, Failed):
        print(f"실패  {result.reason}")
    else:
        nucleus = result.path[0].target
        print(f"조절  {nucleus}={gates[nucleus]}")
        if isinstance(result, Delivered):
            print(f"도착  {result.region}  {brain.regions[result.region].name}")
            print(f"내용  {result.content}")
        else:
            print(f"차단  {result.region}  조절이 {gates[result.region]}라서 도착하지 않음")

    attention = outcome.attention
    if attention is not None:
        print(f"주의  설정={args.focus}")
        if isinstance(attention, Enhanced | EnhancementFailed) and attention.path:
            print("주의 경로")
            print_hops(attention.path)
        if isinstance(attention, Enhanced):
            print(f"강화  강화됨  {attention.region}")
        elif isinstance(attention, EnhancementFailed):
            print(f"강화  실패  {attention.reason}")
        else:
            print(f"강화  강화 안 됨  {attention.reason}")

    for role, role_result in outcome.roles:
        print_role(brain, role, role_result)
    if memory is not None:
        learned, change = learn(memory, outcome, args.goal)
        if change is not None:
            try:
                write_memory(args.memory, learned)
            except (OSError, ValueError) as e:
                print(f"--memory {args.memory}: 쓸 수 없습니다 ({e})", file=sys.stderr)
                return 2
            print(f"기억  {args.kind} {result.region}  {change}")
    return 1 if isinstance(result, Failed) else 0


MEMORY_FIELDS = {"kind": str, "region": str, "context": (str, type(None)), "quiet": int, "extinguished": bool}


def read_memory(path: Path) -> tuple[Trace, ...] | str:
    """The traces in the file, an empty memory if there is no file yet, or the reason it cannot be read."""
    if not path.exists():
        return ()
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as e:
        return f"읽을 수 없습니다 ({e})"
    if not isinstance(doc, dict) or not isinstance(doc.get("traces"), list) or doc.keys() != {"traces"}:
        return '{"traces": [...]} 형식이어야 합니다'
    traces = []
    for i, raw in enumerate(doc["traces"], 1):
        if not isinstance(raw, dict) or raw.keys() != MEMORY_FIELDS.keys():
            return f"traces #{i}: 키는 {', '.join(MEMORY_FIELDS)} 이어야 합니다"
        for key, kind in MEMORY_FIELDS.items():
            value = raw[key]
            if not isinstance(value, kind) or (isinstance(value, bool) and kind is int) or (key == "quiet" and value < 0):
                return f"traces #{i}: {key} 값이 맞지 않습니다"
        traces.append(Trace(**raw))
    if len({(t.kind, t.region) for t in traces}) != len(traces):
        return "같은 입력과 도착 영역의 기록이 둘 이상입니다"
    return tuple(traces)


def write_memory(path: Path, memory: tuple[Trace, ...]) -> None:
    """Replace the file whole, or leave the old one as it was."""
    traces = [{key: getattr(t, key) for key in MEMORY_FIELDS} for t in memory]
    text = (json.dumps({"traces": traces}, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    partial = path.with_name(path.name + ".partial")
    try:
        partial.write_bytes(text)
        os.replace(partial, path)
    finally:
        partial.unlink(missing_ok=True)


def print_role(brain: Brain, role: str, result: RoleResult) -> None:
    circuit = brain.circuits.get(role)
    print(f"역할  {role}" + (f"  {circuit.label}  근거={circuit.status}" if circuit else ""))
    if circuit and circuit.stance:
        print(f"  입장  {circuit.stance}")
    for trigger in circuit.triggers if circuit else ():
        print(f"  조건  {trigger.rule}  출처={trigger.source}")
    if isinstance(result, NotStarted):
        print(f"결과  시작 안 함  {result.reason}")
        return
    for step in result.trail:
        segment = step.segment
        print(f"  단계 {segment.step}  {segment.label}" + (f"  {segment.path[0]}" if len(segment.path) == 1 else ""))
        print_hops(step.hops, indent="    ")
        if step.failed:
            print(f"    끊김  {step.failed}")
    if isinstance(result, RoleFailed):
        print(f"결과  실패  {result.reason}")
        return
    for omitted in circuit.omitted:
        print(f"  생략 {omitted.step}  {omitted.reason}")
    print(f"결과  완료  {result.region}")


def print_hops(path: tuple[Hop, ...], indent: str = "  ") -> None:
    for hop in path:
        row = f"포트 {hop.row.id}" if isinstance(hop.row, Port) else f"연결 {hop.row.evidence}"
        print(f"{indent}{hop.source or '외부'} → {hop.target}  {row}  출처={hop.row.source}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m brain", description="Structure-only model of the human brain.")
    parser.add_argument("--data", type=Path, default=DATA_DIR, help="data directory (default: packaged data)")
    commands = parser.add_subparsers(dest="command", required=True)
    tree_cmd = commands.add_parser("tree", help="print the region hierarchy")
    tree_cmd.add_argument("--depth", type=int, help="levels below the start region to print")
    tree_cmd.add_argument("--root", help="start region (id or name); default: the root")
    show_cmd = commands.add_parser("show", help="print one region's parents, connections, networks, ports")
    show_cmd.add_argument("region", help="region id, or a unique case-insensitive name")
    commands.add_parser("validate", help="check all data and print counts")
    relay_parser = commands.add_parser("relay", help="pass an outside input through its thalamic relay")
    relay_parser.add_argument("kind", help="input kind (an in-port id named by a relay row)")
    relay_parser.add_argument("content", help="the input's content")
    relay_parser.add_argument(
        "--gate", action="append", default=[], metavar="REGION=open|closed", help="override a relay nucleus's gate"
    )
    relay_parser.add_argument("--focus", metavar="WORD", help="focus setting: mark a matching input enhanced")
    relay_parser.add_argument(
        "--role", action="append", default=[], metavar="ID", help=f"also run a circuit role ({', '.join(ROLES)})"
    )
    relay_parser.add_argument(
        "--urgent", action="store_true", help="mark the input important (state for the reorienting role)"
    )
    relay_parser.add_argument("--goal", metavar="TEXT", help="goal to hold (state for the working memory role)")
    relay_parser.add_argument(
        "--idle", action="store_true", help="not tied to an outside task (state for self-generated thought)"
    )
    relay_parser.add_argument("--question", metavar="TEXT", help="open question to find ideas for (state for creative thinking)")
    relay_parser.add_argument(
        "--body", action="store_true", help="a body-state signal is present (state for interoception)"
    )
    relay_parser.add_argument(
        "--conflict", action="store_true", help="responses conflict (state for conflict monitoring)"
    )
    relay_parser.add_argument(
        "--surprise", action="store_true", help="an outcome differed from the prediction (state for reward prediction error)"
    )
    relay_parser.add_argument("--sleep", action="store_true", help="the model is asleep (state for arousal)")
    relay_parser.add_argument(
        "--memory", type=Path, metavar="PATH", help="threat memory file, read and updated (state for threat learning)"
    )
    create.add_parser(commands)
    args = parser.parse_args(argv)

    try:
        brain = load(args.data)
    except ValidationError as e:
        for error in e.errors:
            print(error, file=sys.stderr)
        print(f"오류 {len(e.errors)}개", file=sys.stderr)
        return 1
    return {"tree": tree, "show": show, "validate": validate, "relay": relay_cmd, "create": create.create}[args.command](brain, args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(1)
