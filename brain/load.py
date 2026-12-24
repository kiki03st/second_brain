import tomllib
from dataclasses import MISSING, fields, is_dataclass
from pathlib import Path
from types import UnionType
from typing import get_args, get_origin

from brain.model import (
    CIRCUIT_SOURCES,
    EVIDENCE_KINDS,
    GATES,
    HEMISPHERES,
    MATCH_RULES,
    PORT_DIRECTIONS,
    SEGMENT_NEEDS,
    STAGES,
    AttentionRoute,
    Brain,
    Circuit,
    Connection,
    MatchRule,
    Membership,
    Network,
    Omitted,
    Port,
    Reading,
    Region,
    Relay,
    Segment,
    Stage,
    TRIGGER_RULES,
    Trigger,
    Source,
)

DATA_DIR = Path(__file__).parent / "data"

LAYOUT = {
    "sources.toml": {"source": Source},
    "regions/*.toml": {"region": Region},
    "connections/*.toml": {"connection": Connection},
    "networks/*.toml": {"network": Network, "membership": Membership},
    "interface.toml": {"port": Port},
    "roles/sensory_relay.toml": {"relay": Relay},
    "roles/attention.toml": {"route": AttentionRoute, "match": MatchRule},
}
"""Every other roles/*.toml is a circuit role: one [role] table plus CIRCUIT_TABLES."""

CIRCUIT_TABLES = {"segment": Segment, "omitted": Omitted, "trigger": Trigger, "stage": Stage, "reading": Reading}

_BAD = object()


class ValidationError(Exception):
    def __init__(self, errors: list[str]):
        super().__init__(f"{len(errors)} validation error(s):\n" + "\n".join(errors))
        self.errors = errors


def load(data_dir: Path | str = DATA_DIR) -> Brain:
    data_dir = Path(data_dir)
    errors: list[str] = []
    rows: dict[str, list[tuple[str, object]]] = {}
    for pattern, tables in LAYOUT.items():
        for path in sorted(data_dir.glob(pattern)):
            _read_file(path, path.relative_to(data_dir).as_posix(), tables, rows, errors)
    circuits: dict[str, Circuit] = {}
    for path in sorted(data_dir.glob("roles/*.toml")):
        rel = path.relative_to(data_dir).as_posix()
        if rel not in LAYOUT and (circuit := _read_circuit(path, rel, errors)) is not None:
            circuits[path.stem] = circuit
    brain = _check(rows, circuits, errors)
    if errors:
        raise ValidationError(errors)
    return brain


def _read_circuit(path, rel, errors) -> Circuit | None:
    """The file's Circuit, or None after reporting why. One bad row drops the whole circuit,
    because each segment is checked against the segments before it."""
    before = len(errors)
    rows: dict[str, list[tuple[str, object]]] = {}
    head = _read_file(path, rel, CIRCUIT_TABLES, rows, errors, header="role")
    if head is _BAD:
        return None
    if not isinstance(head, dict):
        errors.append(f"{rel}: expected one [role] table")
        return None
    given = {
        "segments": tuple(r for _, r in rows.get("segment", [])),
        "omitted": tuple(r for _, r in rows.get("omitted", [])),
        "triggers": tuple(r for _, r in rows.get("trigger", [])),
        "stages": tuple(r for _, r in rows.get("stage", [])),
        "readings": tuple(r for _, r in rows.get("reading", [])),
    }
    circuit = _parse(Circuit, head, f"{rel} [role]", errors, given)
    return None if len(errors) > before else circuit


def _read_file(path, rel, tables, rows, errors, header=None):
    """Collect the file's rows into `rows`. Returns the plain table named `header`, if one is asked for."""
    try:
        doc = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        errors.append(f"{rel}: TOML parse error: {e}")
        return _BAD
    head = doc.pop(header, None) if header else None
    for table, entries in doc.items():
        if table not in tables:
            errors.append(f"{rel}: unexpected table {table!r} (allowed here: {', '.join(tables)})")
            continue
        if not isinstance(entries, list):
            errors.append(f"{rel}: {table!r} must be an array of tables ([[{table}]])")
            continue
        for i, raw in enumerate(entries, 1):
            where = f"{rel} [[{table}]] #{i}"
            row = _parse(tables[table], raw, where, errors)
            if row is not _BAD:
                rows.setdefault(table, []).append((where, row))
    return head


def _parse(cls, raw, where, errors, given=None):
    """Build `cls` from the table `raw`. Fields in `given` come from the caller, not from `raw`."""
    if not isinstance(raw, dict):
        errors.append(f"{where}: expected a table")
        return _BAD
    given = given or {}
    known = {f.name: f for f in fields(cls) if f.name not in given}
    ok = True
    for key in raw.keys() - known.keys():
        errors.append(f"{where}: unknown key {key!r}")
        ok = False
    values = dict(given)
    for name, f in known.items():
        if name not in raw:
            if f.default is MISSING:
                errors.append(f"{where}: missing {name!r}")
                ok = False
            continue
        value = _convert(f.type, raw[name], f"{where} {name}", errors)
        if value is _BAD:
            ok = False
        values[name] = value
    return cls(**values) if ok else _BAD


def _convert(tp, value, where, errors):
    if isinstance(tp, UnionType):
        tp = get_args(tp)[0]
    if get_origin(tp) is tuple:
        if not isinstance(value, list):
            errors.append(f"{where}: expected a list")
            return _BAD
        items = [_convert(get_args(tp)[0], v, f"{where}[{i}]", errors) for i, v in enumerate(value)]
        return _BAD if any(v is _BAD for v in items) else tuple(items)
    if is_dataclass(tp):
        return _parse(tp, value, where, errors)
    if tp is float and isinstance(value, int) and not isinstance(value, bool):
        return float(value)
    if not isinstance(value, tp) or (isinstance(value, bool) and tp is not bool):
        errors.append(f"{where}: expected {tp.__name__}, got {type(value).__name__}")
        return _BAD
    return value


def _index(rows, table, errors):
    out = {}
    for where, row in rows.get(table, []):
        if row.id in out:
            errors.append(f"{where}: duplicate {table} id {row.id!r}")
        else:
            out[row.id] = row
    return out


def _check(rows, circuits, errors) -> Brain:
    sources = _index(rows, "source", errors)
    regions = _index(rows, "region", errors)
    networks = _index(rows, "network", errors)
    ports = _index(rows, "port", errors)
    connections = [r for _, r in rows.get("connection", [])]
    memberships = [r for _, r in rows.get("membership", [])]
    relays = [r for _, r in rows.get("relay", [])]

    for table in ("region", "connection", "network", "membership", "port", "relay", "route", "match"):
        for where, row in rows.get(table, []):
            if row.source not in sources:
                errors.append(f"{where}: unknown source {row.source!r}")

    roots = [r.id for r in regions.values() if r.parent is None]
    if len(roots) != 1:
        errors.append(f"regions: expected exactly one root (row without parent), found {len(roots)}: {roots}")
    for where, r in rows.get("region", []):
        if r.parent is not None and r.parent not in regions:
            errors.append(f"{where}: region {r.id!r} has unknown parent {r.parent!r}")
    done: set[str] = set()
    for start in regions:
        trail: list[str] = []
        node = start
        while node in regions and node not in done and node not in trail:
            trail.append(node)
            node = regions[node].parent
        if node in trail:
            cycle = trail[trail.index(node):] + [node]
            errors.append("regions: parent cycle " + " -> ".join(cycle))
        done.update(trail)

    for where, c in rows.get("connection", []):
        for end in (c.a, c.b):
            if end not in regions:
                errors.append(f"{where}: connection endpoint {end!r} is not a region")
        if c.a == c.b:
            errors.append(f"{where}: connection from {c.a!r} to itself")
        if c.evidence not in EVIDENCE_KINDS:
            errors.append(f"{where}: unknown evidence kind {c.evidence!r} (known: {', '.join(EVIDENCE_KINDS)})")
        elif c.directed and not EVIDENCE_KINDS[c.evidence]:
            errors.append(f"{where}: evidence {c.evidence!r} cannot be directed")

    for where, m in rows.get("membership", []):
        if m.network not in networks:
            errors.append(f"{where}: unknown network {m.network!r}")
        if m.region not in regions:
            errors.append(f"{where}: membership region {m.region!r} is not a region")
        if m.hemisphere not in HEMISPHERES:
            errors.append(f"{where}: bad hemisphere {m.hemisphere!r} (expected one of {', '.join(HEMISPHERES)})")

    for where, p in rows.get("port", []):
        if p.direction not in PORT_DIRECTIONS:
            errors.append(f"{where}: bad port direction {p.direction!r} (expected in or out)")
        for region in p.regions:
            if region not in regions:
                errors.append(f"{where}: port region {region!r} is not a region")

    inputs: set[str] = set()
    nuclei: set[str] = set()
    for where, r in rows.get("relay", []):
        for end in (r.region, r.target):
            if end not in regions:
                errors.append(f"{where}: relay region {end!r} is not a region")
        if r.gate not in GATES:
            errors.append(f"{where}: bad gate {r.gate!r} (expected one of {', '.join(GATES)})")
        if r.input in inputs:
            errors.append(f"{where}: duplicate relay input {r.input!r}")
        if r.region in nuclei:
            errors.append(f"{where}: duplicate relay region {r.region!r} (one gate per nucleus)")
        inputs.add(r.input)
        nuclei.add(r.region)

    routes = rows.get("route", [])
    ends: set[str] = set()
    for where, r in routes:
        if len(r.path) < 2:
            errors.append(f"{where}: attention path needs at least 2 regions, got {list(r.path)}")
        for region in r.path:
            if region not in regions:
                errors.append(f"{where}: attention path region {region!r} is not a region")
        repeated = sorted({region for region in r.path if r.path.count(region) > 1})
        if repeated:
            errors.append(f"{where}: attention path repeats {', '.join(repeated)}")
        if r.path and r.path[-1] in ends:
            errors.append(f"{where}: another attention route already ends at {r.path[-1]!r}")
        if r.path:
            ends.add(r.path[-1])
    matches = rows.get("match", [])
    for where, m in matches:
        if m.rule not in MATCH_RULES:
            errors.append(f"{where}: unknown match rule {m.rule!r} (known: {', '.join(MATCH_RULES)})")
    for where, _ in matches[1:]:
        errors.append(f"{where}: only one [[match]] row is allowed")
    if routes and not matches:
        errors.append(f"{routes[0][0]}: attention routes need a [[match]] row")

    for stem, c in circuits.items():
        rel = f"roles/{stem}.toml"
        if c.id != stem:
            errors.append(f"{rel} [role]: id {c.id!r} must equal the file name {stem!r}")
        if not c.status.strip():
            errors.append(f"{rel} [role]: empty status")
        if not c.segments:
            errors.append(f"{rel}: a circuit role needs at least one [[segment]]")
        segments = [(f"{rel} [[segment]] #{i}", s) for i, s in enumerate(c.segments, 1)]
        omitted = [(f"{rel} [[omitted]] #{i}", o) for i, o in enumerate(c.omitted, 1)]
        triggers = [(f"{rel} [[trigger]] #{i}", t) for i, t in enumerate(c.triggers, 1)]
        stages = [(f"{rel} [[stage]] #{i}", t) for i, t in enumerate(c.stages, 1)]
        readings = [(f"{rel} [[reading]] #{i}", r) for i, r in enumerate(c.readings, 1)]
        if len(triggers) > 1:
            errors.append(f"{rel}: a circuit role has at most one [[trigger]]")
        for where, t in triggers:
            if t.rule not in TRIGGER_RULES:
                errors.append(f"{where}: rule {t.rule!r} is not one of {', '.join(TRIGGER_RULES)}")
        for where, t in stages:
            if t.does not in STAGES:
                errors.append(f"{where}: does {t.does!r} is not one of {', '.join(STAGES)}")
            if not any(s.step == t.step for s in c.segments):
                errors.append(f"{where}: step {t.step} is not the step of a segment")
        for does in sorted({t.does for t in c.stages if sum(o.does == t.does for o in c.stages) > 1}):
            errors.append(f"{rel}: more than one [[stage]] does {does!r}")
        helping = sorted(s.label for s in c.segments if s.helps)
        searches = {t.step for t in c.stages if t.does == "search"}
        for where, s in segments:
            if s.helps and (s.step not in searches or all(o.helps for o in c.segments if o.step == s.step)):
                errors.append(f"{where}: helps belongs to the step that searches, next to a segment that does not only help")
            if s.helps and sum(o.label == s.label for o in c.segments) > 1:
                errors.append(f"{where}: [[reading]] rows go by the label, but another segment is called {s.label!r}, too")
        for where, r in readings:
            for field in ("id", "label"):
                if not getattr(r, field).strip():
                    errors.append(f"{where}: empty {field}")
            if sorted(r.fewer + r.plainer) != helping:
                errors.append(f"{where}: fewer and plainer together must name every segment that helps once: {', '.join(helping) or 'none'}")
            if not (0 < r.share < 1 if r.fewer else r.share == 0):
                errors.append(f"{where}: share must lie between 0 and 1 with fewer and be left out without it, got {r.share}")
        if helping and not readings:
            errors.append(f"{rel}: a segment helps, but no [[reading]] says what is lost without it")
        if readings and not helping:
            errors.append(f"{rel}: a [[reading]] says what is lost without a segment that helps, but none does")
        for field in ("id", "label"):
            names = [getattr(r, field) for r in c.readings]
            for name in sorted({n for n in names if names.count(n) > 1}):
                errors.append(f"{rel}: more than one [[reading]] has the {field} {name!r}")
        for where, row in [(f"{rel} [role]", c), *segments, *omitted, *triggers, *stages, *readings]:
            if row.source not in CIRCUIT_SOURCES:
                errors.append(f"{where}: source {row.source!r} is not one of {', '.join(CIRCUIT_SOURCES)}")
            elif row.source not in sources:
                errors.append(f"{where}: unknown source {row.source!r}")
            elif CIRCUIT_SOURCES[row.source] and not (row.locator or "").strip():
                errors.append(f"{where}: source {row.source!r} needs a locator")
        for where, row in segments + omitted:
            if row.step < 1:
                errors.append(f"{where}: step must be 1 or more, got {row.step}")
        earlier: set[str] = set()
        for where, s in segments:
            if not s.path:
                errors.append(f"{where}: path needs at least 1 region")
            for region in s.path:
                if region not in regions:
                    errors.append(f"{where}: path region {region!r} is not a region")
            repeated = sorted({region for region in s.path if s.path.count(region) > 1})
            if repeated:
                errors.append(f"{where}: path repeats {', '.join(repeated)}")
            if s.after_step is not None and not any(o.step == s.after_step for _, o in segments[: segments.index((where, s))]):
                errors.append(f"{where}: after_step {s.after_step} is not the step of an earlier segment")
            if s.needs is not None and s.needs not in SEGMENT_NEEDS:
                errors.append(f"{where}: needs {s.needs!r} is not one of {', '.join(SEGMENT_NEEDS)}")
            if earlier and s.path and not s.entry and s.path[0] not in earlier | _ancestors_of(earlier, regions):
                errors.append(f"{where}: path starts at {s.path[0]!r}, which no earlier segment reaches (nor an area inside it)")
            earlier.update(s.path)

    return Brain(
        sources,
        regions,
        tuple(connections),
        networks,
        tuple(memberships),
        ports,
        tuple(relays),
        tuple(r for _, r in routes),
        matches[0][1] if matches else None,
        circuits,
    )


def _ancestors_of(found, regions) -> set[str]:
    """Every region that contains one of `found`."""
    out: set[str] = set()
    for rid in found:
        parent = regions[rid].parent if rid in regions else None
        while parent is not None and parent in regions and parent not in out:
            out.add(parent)
            parent = regions[parent].parent
    return out

