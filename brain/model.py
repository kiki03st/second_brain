from collections.abc import Callable
from dataclasses import dataclass

EVIDENCE_KINDS: dict[str, bool] = {
    "pathway_textbook": True,
    "tractography_human": False,
}
"""Evidence kind -> whether a row of that kind may be directed."""

HEMISPHERES = ("L", "R", "LR")
PORT_DIRECTIONS = ("in", "out")
GATES = ("open", "closed")

MATCH_RULES: dict[str, Callable[[str, str], bool]] = {
    "substring_casefold": lambda focus, content: focus.casefold() in content.casefold(),
}
"""Match rule name -> (focus, content) -> whether the content matches the focus setting."""

CIRCUIT_SOURCES: dict[str, bool] = {
    "brain_roles": True,
    "design": False,
}
"""Source a circuit role row may cite -> whether the row needs a locator into docs/brain-roles.md."""


@dataclass(frozen=True)
class SourceFile:
    name: str
    url: str
    sha256: str


@dataclass(frozen=True)
class Source:
    id: str
    citation: str
    url: str | None = None
    retrieved: str | None = None
    file: tuple[SourceFile, ...] = ()


@dataclass(frozen=True)
class Region:
    id: str
    name: str
    source: str
    locator: str
    parent: str | None = None


@dataclass(frozen=True)
class Connection:
    a: str
    b: str
    directed: bool
    evidence: str
    species: str
    source: str
    locator: str
    weight: float | None = None
    note: str | None = None


@dataclass(frozen=True)
class Network:
    id: str
    name: str
    source: str
    locator: str


@dataclass(frozen=True)
class Membership:
    network: str
    region: str
    hemisphere: str
    parcels: int
    source: str
    locator: str


@dataclass(frozen=True)
class Port:
    id: str
    direction: str
    regions: tuple[str, ...]
    source: str
    note: str


@dataclass(frozen=True)
class Relay:
    input: str
    region: str
    target: str
    gate: str
    source: str
    note: str


@dataclass(frozen=True)
class AttentionRoute:
    path: tuple[str, ...]
    source: str
    note: str


@dataclass(frozen=True)
class MatchRule:
    rule: str
    source: str
    note: str


@dataclass(frozen=True)
class Segment:
    step: int
    label: str
    path: tuple[str, ...]
    source: str
    locator: str | None = None
    note: str | None = None
    entry: bool = False
    """A place the role can start. The first segment is always one."""
    if_reached: bool = False
    after_step: int | None = None
    """The step whose result this segment works on: it runs only if that step ran without a break."""
    needs: str | None = None
    """A condition from SEGMENT_NEEDS the role's module must hold for this segment to run."""
    helps: bool = False
    """Only helps its step: without it the step still runs, weaker. What is lost then the [[reading]] rows say."""


@dataclass(frozen=True)
class Omitted:
    step: int
    reason: str
    source: str
    locator: str | None = None


SEGMENT_NEEDS = ("asleep", "awake", "extinguished", "learned", "same_context")
"""Conditions a role's module decides from state outside the structure (the threat memory, the sleep mark)."""

TRIGGER_RULES = (
    "body_signal", "conflict", "goal_given", "idle", "memory_given", "outcome_differs", "question_given", "sleep_mark",
    "urgent", "urgent_and_not_enhanced",
)
"""Conditions, beyond a reached entry region, under which a circuit role starts. The role's module
implements its rule; the data row records that the rule is this project's own choice."""


@dataclass(frozen=True)
class Trigger:
    rule: str
    source: str
    locator: str | None = None
    note: str | None = None


STAGES = ("judge", "search", "switch", "value")
"""What a step of a role computes in `brain/calc`, for a role that has a calculation."""


@dataclass(frozen=True)
class Stage:
    step: int
    does: str
    source: str
    locator: str | None = None
    note: str | None = None


@dataclass(frozen=True)
class Reading:
    """One side of a dispute about what a role loses with its helping segments, which are named by their labels."""

    id: str
    label: str
    source: str
    fewer: tuple[str, ...] = ()
    """Without one of these less comes to mind: `share` of the turns bring nothing."""
    plainer: tuple[str, ...] = ()
    """Without one of these it goes unnoticed that something is new."""
    share: float = 0.0
    locator: str | None = None
    note: str | None = None


@dataclass(frozen=True)
class Circuit:
    id: str
    label: str
    status: str
    source: str
    locator: str
    stance: str | None = None
    note: str | None = None
    segments: tuple[Segment, ...] = ()
    omitted: tuple[Omitted, ...] = ()
    triggers: tuple[Trigger, ...] = ()
    stages: tuple[Stage, ...] = ()
    readings: tuple[Reading, ...] = ()


@dataclass(frozen=True)
class Brain:
    sources: dict[str, Source]
    regions: dict[str, Region]
    connections: tuple[Connection, ...]
    networks: dict[str, Network]
    memberships: tuple[Membership, ...]
    ports: dict[str, Port]
    relays: tuple[Relay, ...]
    attention_routes: tuple[AttentionRoute, ...]
    attention_match: MatchRule | None
    circuits: dict[str, Circuit]
