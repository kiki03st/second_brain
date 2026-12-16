"""Run records for the rdflib experiment, and the baseline: each question answered in plain Python
over the loaded Brain and the records. Pure: no file IO, no clock."""

from collections import Counter, deque
from dataclasses import dataclass, replace

from brain.circuit import NotStarted, RoleFailed, RoleResult
from brain.model import Brain
from brain.record import Outcome, State, Trace
from brain.roles.sensory_relay import Signal, default_gates
from brain.roles.threat_learning import learn
from brain.run import process


@dataclass(frozen=True)
class Record:
    number: int
    outcome: Outcome
    memory: tuple[Trace, ...]
    """The threat memory after this run."""


def traces(doc: dict) -> tuple[Trace, ...]:
    """The memory file's traces (the CLI's --memory format)."""
    return tuple(Trace(**raw) for raw in doc["traces"])


def replay(brain: Brain, memory: tuple[Trace, ...], runs: list[dict]) -> tuple[Record, ...]:
    """Run each spec through the model in order, carrying the threat memory between runs.
    A spec's `cut` removes connections (a, b) for that run only."""
    records = []
    for number, spec in enumerate(runs, 1):
        cut = {tuple(pair) for pair in spec.get("cut", ())}
        here = replace(brain, connections=tuple(c for c in brain.connections if (c.a, c.b) not in cut))
        gates = {**default_gates(brain), **spec.get("gates", {})}
        state = State(gates, spec.get("focus"), frozenset(spec["roles"]), goal=spec.get("goal"), memory=memory)
        outcome = process(here, state, Signal(spec["kind"], spec["content"]))
        if "threat_learning" in spec["roles"]:
            memory, _ = learn(memory, outcome, spec.get("goal"))
        records.append(Record(number, outcome, memory))
    return tuple(records)


def results(record: Record, role: str) -> RoleResult | None:
    return dict(record.outcome.roles).get(role)


def ancestors(brain: Brain, region: str) -> list[str]:
    found, parent = [], brain.regions[region].parent
    while parent is not None:
        found.append(parent)
        parent = brain.regions[parent].parent
    return found


def connected(brain: Brain) -> set[str]:
    return {end for c in brain.connections for end in (c.a, c.b)}


# One function per question in bench/data/questions.json. Lines of these bodies are what criterion 2 counts.


def threat_ibn(brain: Brain, records: tuple[Record, ...]):
    found = set()
    for record in records:
        result = results(record, "threat_learning")
        if result is None or isinstance(result, NotStarted):
            continue
        for step in result.trail:
            found |= {(h.source, h.target) for h in step.hops if h.row.source == "openstax_ibn"}
    return found


def amg_connected(brain: Brain, records: tuple[Record, ...]):
    linked = connected(brain)
    return {r for r in brain.regions if "Amg" in ancestors(brain, r) and r in linked}


def cue_under_cx(brain: Brain, records: tuple[Record, ...]):
    memory = records[-1].memory if records else ()
    return {(t.kind, t.region) for t in memory if not t.extinguished and "Cx" in ancestors(brain, t.region)}


def count_by_source(brain: Brain, records: tuple[Record, ...]):
    return set(Counter(c.source for c in brain.connections).items())


def textbook_reach(brain: Brain, records: tuple[Record, ...]):
    seen, todo = set(), ["ctx-A1"]
    while todo:
        here = todo.pop()
        for c in brain.connections:
            if c.directed and c.evidence == "pathway_textbook" and c.a == here and c.b not in seen:
                seen.add(c.b)
                todo.append(c.b)
    return seen


def failed_roles(brain: Brain, records: tuple[Record, ...]):
    return {(r.number, role) for r in records for role, result in r.outcome.roles if isinstance(result, RoleFailed)}


def th_isolated_children(brain: Brain, records: tuple[Record, ...]):
    linked = connected(brain)
    return {r.id for r in brain.regions.values() if r.parent == "TH" and r.id not in linked}


def first_extinction(brain: Brain, records: tuple[Record, ...]):
    for record in records:
        result = results(record, "threat_learning")
        if result is not None and not isinstance(result, NotStarted):
            if any(step.segment.step == 4 for step in result.trail):
                return record.number
    return None


def auditory_sections(brain: Brain, records: tuple[Record, ...]):
    return {brain.regions[m.region].parent for m in brain.memberships if m.network == "auditory"}


def language_walk_order(brain: Brain, records: tuple[Record, ...]):
    result = results(records[0], "language") if records else None
    order: list[str] = []
    for step in () if result is None or isinstance(result, NotStarted) else result.trail:
        for region in (step.segment.path[0], *(h.target for h in step.hops)):
            if region not in order:
                order.append(region)
    return order


def shortest_hops(brain: Brain, records: tuple[Record, ...]):
    step: dict[str, set[str]] = {}
    for c in brain.connections:
        step.setdefault(c.a, set()).add(c.b)
        if not c.directed:
            step.setdefault(c.b, set()).add(c.a)
    distance, todo = {"ctx-A1": 0}, deque(["ctx-A1"])
    while todo:
        here = todo.popleft()
        for there in step.get(here, ()):
            if there not in distance:
                distance[there] = distance[here] + 1
                todo.append(there)
    return distance.get("Hy")


ANSWERS = {
    f.__name__: f
    for f in (
        threat_ibn, amg_connected, cue_under_cx, count_by_source, textbook_reach, failed_roles,
        th_isolated_children, first_extinction, auditory_sections, language_walk_order, shortest_hops,
    )
}
"""Question id -> its plain Python answer."""
