import argparse
import os
import sys
from pathlib import Path

from brain.load import DATA_DIR, ValidationError, load
from brain.model import Brain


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
    print("OK")
    return 0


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
    args = parser.parse_args(argv)

    try:
        brain = load(args.data)
    except ValidationError as e:
        for error in e.errors:
            print(error, file=sys.stderr)
        print(f"오류 {len(e.errors)}개", file=sys.stderr)
        return 1
    return {"tree": tree, "show": show, "validate": validate}[args.command](brain, args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(1)
