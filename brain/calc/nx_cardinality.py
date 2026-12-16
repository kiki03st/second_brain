"""Ontology cardinality on top of the bi-temporal edge store.

A SHACL schema (Turtle text) declares per relation whether it is single-valued (sh:maxCount 1).
The base's invalidation rule (brain.calc.om_bitemporal.add_edge) is applied only to single-valued
relations; edges of other relations are added without invalidating anything (exact duplicates are
still skipped). Each as-of snapshot of a store can be exported to RDF and validated with pySHACL
against the same schema.

Pure functions: the schema arrives as a string, nothing is read from disk, no clock, no global
state.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable
from urllib.parse import quote

from rdflib import RDF, RDFS, Graph, Literal, Namespace, URIRef
from rdflib.namespace import SH

from brain.calc import om_bitemporal as bt
from brain.calc.om_bitemporal import Edge

EX = Namespace("http://example.org/brain/")
PERSON = EX.Person


@dataclass(frozen=True)
class Schema:
    """Relation label -> property IRI, and the labels declared single-valued."""
    iri: dict[str, URIRef]
    single: frozenset[str]

    @property
    def multi(self) -> frozenset[str]:
        return frozenset(self.iri) - self.single


def parse_schema(ttl: str) -> tuple[Schema, Graph]:
    """Parse the Turtle schema; return the relation table and the shapes graph."""
    g = Graph().parse(data=ttl, format="turtle")
    iri: dict[str, URIRef] = {}
    for p in g.subjects(RDF.type, RDF.Property):
        label = g.value(p, RDFS.label)
        if label is not None:
            iri[str(label)] = URIRef(p)
    single_iris = set()
    for shape in g.subjects(SH.path, None):
        mc = g.value(shape, SH.maxCount)
        if mc is not None and int(mc) == 1:
            single_iris.add(g.value(shape, SH.path))
    single = frozenset(lbl for lbl, p in iri.items() if p in single_iris)
    return Schema(iri=iri, single=single), g


def add_edge(store: tuple[Edge, ...], subject: str, relation: str, obj: str, valid_at: int,
             now: int, single: frozenset[str]) -> tuple[Edge, ...]:
    """Base rule for single-valued relations; plain append (duplicates skipped) otherwise."""
    if relation in single:
        return bt.add_edge(store, subject, relation, obj, valid_at, now)
    for e in store:
        if (e.subject, e.relation, e.obj, e.valid_at) == (subject, relation, obj, valid_at):
            return store
    return store + (Edge(subject, relation, obj, valid_at, created_at=now),)


def build(stream: Iterable[tuple[str, str, str, int]], single: frozenset[str]) -> tuple[Edge, ...]:
    """Add (subject, relation, object, valid_at) facts in arrival order; now = arrival index."""
    store: tuple[Edge, ...] = ()
    for now, (s, r, o, v) in enumerate(stream):
        store = add_edge(store, s, r, o, v, now, single)
    return store


as_of = bt.as_of


def person_iri(name: str) -> URIRef:
    return URIRef(EX["person/" + quote(name, safe="")])


def snapshot_graph(store: Iterable[Edge], t: int, schema: Schema,
                   keys: Iterable[tuple[str, str]] | None = None) -> Graph:
    """RDF view of the store as of t: one ex:Person node per subject, one triple per valid object.

    keys limits the snapshot to those (subject, relation) pairs; None exports every key.
    Relations missing from the schema raise KeyError.
    """
    store = tuple(store)
    if keys is None:
        keys = sorted({e.key for e in store})
    g = Graph()
    for s, r in keys:
        node = person_iri(s)
        g.add((node, RDF.type, PERSON))
        for o in sorted(as_of(store, s, r, t)):
            g.add((node, schema.iri[r], Literal(o)))
    return g


def validate(data: Graph, shapes: Graph) -> tuple[bool, tuple[tuple[str, str], ...]]:
    """pySHACL validation; returns (conforms, sorted (focus node, path) pairs of violations)."""
    from pyshacl import validate as shacl_validate

    conforms, report, _text = shacl_validate(data, shacl_graph=shapes, inference="none",
                                             advanced=False, debug=False)
    hits = set()
    for res in report.subjects(RDF.type, SH.ValidationResult):
        hits.add((str(report.value(res, SH.focusNode)), str(report.value(res, SH.resultPath))))
    return bool(conforms), tuple(sorted(hits))
