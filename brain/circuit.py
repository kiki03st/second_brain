from dataclasses import dataclass

from brain.model import Brain, Circuit, Segment
from brain.pathway import Hop, passable


@dataclass(frozen=True)
class StepDone:
    """One segment as walked. `failed` is the reason it stopped short; `hops` are the ones it made."""

    segment: Segment
    hops: tuple[Hop, ...]
    failed: str | None = None


@dataclass(frozen=True)
class Ran:
    role: str
    region: str
    trail: tuple[StepDone, ...]


@dataclass(frozen=True)
class NotStarted:
    role: str
    reason: str


@dataclass(frozen=True)
class RoleFailed:
    """At least one segment met a missing connection. `region` and `reason` are the first one's.
    `trail` holds every segment that was walked, whole or in part, in order."""

    role: str
    region: str
    reason: str
    trail: tuple[StepDone, ...]


RoleResult = Ran | NotStarted | RoleFailed


def run_role(
    brain: Brain, role: str, reached: frozenset[str], held: bool = False, holds: frozenset[str] = frozenset()
) -> RoleResult:
    circuit = brain.circuits.get(role)
    if circuit is None:
        return NotStarted(role, f"역할 데이터 roles/{role}.toml 파일이 없습니다")
    return run_circuit(brain, circuit, reached, held, holds)


def entries(circuit: Circuit) -> tuple[str, ...]:
    """The regions an input can start the role at: the first segment's first region and every `entry`
    one without `needs`."""
    starts = [s.path[0] for i, s in enumerate(circuit.segments) if (i == 0 or s.entry) and s.needs is None]
    return tuple(dict.fromkeys(starts))


def usable(segment: Segment, holds: frozenset[str]) -> bool:
    return segment.needs is None or segment.needs in holds


def run_circuit(
    brain: Brain, circuit: Circuit, reached: frozenset[str], held: bool = False, holds: frozenset[str] = frozenset()
) -> RoleResult:
    """Walk the segments in file order. The role starts at each entry an earlier result points at,
    or at every entry when `held`: the role starts from state it holds itself, not from an input.
    A missing connection stops that segment; a later segment runs only if its first region was
    walked, so a branch that does not depend on the break goes on. An `if_reached` segment runs only
    when an earlier result points at its last region: it goes to something that is already there.
    An `after_step` segment runs only if that step ran and none of its segments broke, apart from
    those that only help (`helps`). A segment with `needs` runs only if the role's module says that
    condition holds; an entry one then starts from that held state, not from an input."""
    within = containing(brain, reached)
    seeds = {
        s.path[0]
        for i, s in enumerate(circuit.segments)
        if (i == 0 or s.entry) and usable(s, holds) and (held or s.needs is not None or s.path[0] in within)
    }
    not_started = NotStarted(circuit.id, f"{', '.join(entries(circuit))}에 도착한 앞 역할의 결과가 없습니다")
    if not seeds:
        return not_started
    trail: tuple[StepDone, ...] = ()
    walked = set(seeds)
    first: tuple[str, str] | None = None
    ran: set[int] = set()
    broken: set[int] = set()
    for segment in circuit.segments:
        if not usable(segment, holds):
            continue
        if segment.after_step is not None and (segment.after_step not in ran or segment.after_step in broken):
            continue
        if segment.path[0] not in containing(brain, walked):
            continue
        if segment.if_reached and segment.path[-1] not in within:
            continue
        walked.add(segment.path[0])
        hops: tuple[Hop, ...] = ()
        failed = None
        for a, b in zip(segment.path, segment.path[1:]):
            connection = passable(brain, a, b)
            if connection is None:
                failed = f"{a}에서 {b}로 지나갈 수 있는 연결이 구조에 없습니다"
                first = first or (a, failed)
                break
            hops += (Hop(a, b, connection),)
            walked.add(b)
        trail += (StepDone(segment, hops, failed),)
        if not failed:
            ran.add(segment.step)
        elif not segment.helps:
            broken.add(segment.step)
    if not trail:
        return not_started
    if first is not None:
        return RoleFailed(circuit.id, first[0], first[1], trail)
    return Ran(circuit.id, trail[-1].segment.path[-1], trail)


def able(circuit: Circuit, result: RoleResult) -> frozenset[str]:
    """What the role can compute after this run: a stage is there only if its step ran and none of
    its segments broke, apart from those that only help."""
    if isinstance(result, NotStarted):
        return frozenset()
    ran = {step.segment.step for step in result.trail if not step.failed}
    broken = {step.segment.step for step in result.trail if step.failed and not step.segment.helps}
    return frozenset(stage.does for stage in circuit.stages if stage.step in ran - broken)


def helpless(circuit: Circuit, result: RoleResult) -> frozenset[str]:
    """The labels of the segments that only help their step and did not run to their end."""
    whole = () if isinstance(result, NotStarted) else [step.segment.label for step in result.trail if not step.failed]
    return frozenset(s.label for s in circuit.segments if s.helps and s.label not in whole)


def containing(brain: Brain, regions) -> frozenset[str]:
    """The regions plus every region that contains one of them. A signal that is in an area is in
    the larger region around it; the reverse is not assumed."""
    found = set(regions)
    for region in regions:
        parent = brain.regions[region].parent if region in brain.regions else None
        while parent is not None and parent not in found:
            found.add(parent)
            parent = brain.regions[parent].parent
    return frozenset(found)


def walked(result: RoleResult) -> frozenset[str]:
    """Regions a circuit role actually passed through."""
    if isinstance(result, NotStarted):
        return frozenset()
    regions: set[str] = set()
    for step in result.trail:
        regions.add(step.segment.path[0])
        regions.update(hop.target for hop in step.hops)
    return frozenset(regions)
