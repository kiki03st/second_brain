"""The rdflib experiment: export the structure, a threat memory and run records to an RDF graph,
and answer questions with SPARQL. Pure: the graph is built in memory, no file IO, no clock."""

from collections.abc import Iterable

from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF

from brain.circuit import NotStarted
from brain.model import Brain, Connection
from brain.calc.baseline import Record

EX = Namespace("urn:brain:")
REGION = Namespace("urn:brain:region:")
SOURCE = Namespace("urn:brain:source:")
NETWORK = Namespace("urn:brain:network:")

PREFIXES = f"PREFIX ex: <{EX}>\nPREFIX r: <{REGION}>\nPREFIX s: <{SOURCE}>\nPREFIX n: <{NETWORK}>\n"


def export(brain: Brain, records: Iterable[Record]) -> Graph:
    """Regions with part-of, sources, connections (each a node with its ends, evidence and source,
    plus region-to-region edges: `linksTo` for every way it can be passed, and `to:<evidence>` for a
    directed one, since a property path cannot filter on the connection node), networks and memberships,
    every run's record, and the threat memory after the last run."""
    g = Graph()
    for s in brain.sources.values():
        g.add((SOURCE[s.id], RDF.type, EX.Source))
    for r in brain.regions.values():
        node = REGION[r.id]
        g.add((node, RDF.type, EX.Region))
        g.add((node, EX.id, Literal(r.id)))
        g.add((node, EX.source, SOURCE[r.source]))
        if r.parent is not None:
            g.add((node, EX.partOf, REGION[r.parent]))
    index: dict[int, URIRef] = {}
    for i, c in enumerate(brain.connections):
        index[id(c)] = node = EX[f"connection:{i}"]
        g.add((node, RDF.type, EX.Connection))
        g.add((node, EX.a, REGION[c.a]))
        g.add((node, EX.b, REGION[c.b]))
        g.add((node, EX.directed, Literal(c.directed)))
        g.add((node, EX.evidence, Literal(c.evidence)))
        g.add((node, EX.source, SOURCE[c.source]))
        g.add((REGION[c.a], EX.linksTo, REGION[c.b]))
        if c.directed:
            g.add((REGION[c.a], EX[f"to:{c.evidence}"], REGION[c.b]))
        if not c.directed:
            g.add((REGION[c.b], EX.linksTo, REGION[c.a]))
    for n in brain.networks.values():
        g.add((NETWORK[n.id], RDF.type, EX.Network))
    for m in brain.memberships:
        node = BNode()
        g.add((node, RDF.type, EX.Membership))
        g.add((node, EX.network, NETWORK[m.network]))
        g.add((node, EX.region, REGION[m.region]))
    last = None
    for record in records:
        _run(g, record, index)
        last = record
    for t in last.memory if last is not None else ():
        node = BNode()
        g.add((node, RDF.type, EX.Trace))
        g.add((node, EX.kind, Literal(t.kind)))
        g.add((node, EX.region, REGION[t.region]))
        g.add((node, EX.quiet, Literal(t.quiet)))
        g.add((node, EX.extinguished, Literal(t.extinguished)))
        if t.context is not None:
            g.add((node, EX.context, Literal(t.context)))
    return g


def _run(g: Graph, record: Record, index: dict[int, URIRef]) -> None:
    run = EX[f"run:{record.number}"]
    g.add((run, RDF.type, EX.Run))
    g.add((run, EX.number, Literal(record.number)))
    g.add((run, EX.relay, Literal(type(record.outcome.relay).__name__)))
    for role, result in record.outcome.roles:
        node = BNode()
        g.add((node, RDF.type, EX.RoleResult))
        g.add((node, EX.run, run))
        g.add((node, EX.role, Literal(role)))
        g.add((node, EX.status, Literal(type(result).__name__)))
        if isinstance(result, NotStarted):
            continue
        order = 0
        for done in result.trail:
            step = BNode()
            g.add((step, EX.result, node))
            g.add((step, EX.step, Literal(done.segment.step)))
            g.add((step, EX.failed, Literal(done.failed is not None)))
            visit = BNode()
            g.add((visit, EX.result, node))
            g.add((visit, EX.order, Literal(order)))
            g.add((visit, EX.region, REGION[done.segment.path[0]]))
            for hop in done.hops:
                order += 1
                visit = BNode()
                g.add((visit, EX.result, node))
                g.add((visit, EX.order, Literal(order)))
                g.add((visit, EX.region, REGION[hop.target]))
                if isinstance(hop.row, Connection):
                    g.add((visit, EX.connection, index[id(hop.row)]))
            order += 1


QUERIES: dict[str, tuple[str, str]] = {
    # Question id -> (answer shape, SPARQL). Shapes: set, list (first column, in row order), scalar.
    "threat_ibn": ("set", """
SELECT DISTINCT ?a ?b WHERE {
  ?res ex:role "threat_learning" . ?v ex:result ?res ; ex:connection ?c .
  ?c ex:source s:openstax_ibn ; ex:a/ex:id ?a ; ex:b/ex:id ?b .
}"""),
    "amg_connected": ("set", """
SELECT DISTINCT ?id WHERE {
  ?r ex:partOf+ r:Amg ; ex:id ?id .
  { ?c ex:a ?r } UNION { ?c ex:b ?r }
}"""),
    "cue_under_cx": ("set", """
SELECT ?kind ?id WHERE {
  ?t a ex:Trace ; ex:kind ?kind ; ex:extinguished false ; ex:region ?r .
  ?r ex:partOf+ r:Cx ; ex:id ?id .
}"""),
    "count_by_source": ("set", """
SELECT ?src (COUNT(?c) AS ?n) WHERE {
  ?c a ex:Connection ; ex:source ?s .
  BIND(STRAFTER(STR(?s), "urn:brain:source:") AS ?src)
} GROUP BY ?src"""),
    "textbook_reach": ("set", """
SELECT DISTINCT ?id WHERE {
  r:ctx-A1 <urn:brain:to:pathway_textbook>+ ?r .
  ?r ex:id ?id .
}"""),
    "failed_roles": ("set", """
SELECT ?n ?role WHERE {
  ?res ex:status "RoleFailed" ; ex:role ?role ; ex:run/ex:number ?n .
}"""),
    "th_isolated_children": ("set", """
SELECT ?id WHERE {
  ?r ex:partOf r:TH ; ex:id ?id .
  FILTER NOT EXISTS { ?c ex:a ?r } FILTER NOT EXISTS { ?c ex:b ?r }
}"""),
    "first_extinction": ("scalar", """
SELECT (MIN(?n) AS ?first) WHERE {
  ?res ex:role "threat_learning" ; ex:run/ex:number ?n .
  ?s ex:result ?res ; ex:step 4 .
}"""),
    "auditory_sections": ("set", """
SELECT DISTINCT ?id WHERE {
  ?m ex:network n:auditory ; ex:region/ex:partOf/ex:id ?id .
}"""),
    "language_walk_order": ("list", """
SELECT ?id (MIN(?o) AS ?first) WHERE {
  ?res ex:role "language" ; ex:run/ex:number 1 .
  ?v ex:result ?res ; ex:order ?o ; ex:region/ex:id ?id .
} GROUP BY ?id ORDER BY ?first"""),
}
"""Question id -> its SPARQL answer. shortest_hops is not here: see `shortest_hops`."""

HOPS_QUERY = "ASK { r:ctx-A1 %s r:Hy }"


def query(graph: Graph, text: str):
    return graph.query(PREFIXES + text)


def answer(graph: Graph, qid: str):
    """The question's answer from SPARQL, in the same shape as the plain Python answer."""
    if qid == "shortest_hops":
        return shortest_hops(graph)
    shape, text = QUERIES[qid]
    rows = [tuple(v.toPython() if v is not None else None for v in row) for row in query(graph, text)]
    if shape == "scalar":
        return rows[0][0] if rows else None
    if shape == "list":
        return [row[0] for row in rows]
    return {row[0] if len(row) == 1 else row for row in rows}


def shortest_hops(graph: Graph, limit: int = 50):
    """SPARQL 1.1 property paths say whether a path exists, not how long it is. So ask for a walk
    of exactly n `linksTo` hops, n = 1, 2, ..., until one exists (or `limit`)."""
    for n in range(1, limit + 1):
        if query(graph, HOPS_QUERY % "/".join(["ex:linksTo"] * n)).askAnswer:
            return n
    return None
