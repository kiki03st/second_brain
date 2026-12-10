import tomllib
from dataclasses import MISSING, fields, is_dataclass
from pathlib import Path
from types import UnionType
from typing import get_args, get_origin

from brain.model import (
    EVIDENCE_KINDS,
    GATES,
    HEMISPHERES,
    MATCH_RULES,
    PORT_DIRECTIONS,
    AttentionRoute,
    Brain,
    Connection,
    MatchRule,
    Membership,
    Network,
    Port,
    Region,
    Relay,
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
    brain = _check(rows, errors)
    if errors:
        raise ValidationError(errors)
    return brain


def _read_file(path, rel, tables, rows, errors):
    try:
        doc = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        errors.append(f"{rel}: TOML parse error: {e}")
        return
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


def _parse(cls, raw, where, errors):
    if not isinstance(raw, dict):
        errors.append(f"{where}: expected a table")
        return _BAD
    known = {f.name: f for f in fields(cls)}
    ok = True
    for key in raw.keys() - known.keys():
        errors.append(f"{where}: unknown key {key!r}")
        ok = False
    values = {}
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


def _check(rows, errors) -> Brain:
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
    )
