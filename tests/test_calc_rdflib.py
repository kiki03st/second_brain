import json
from pathlib import Path

import pytest

from brain import load
from brain.calc import baseline
from brain.calc import rdflib as calc
from brain.calc.rdflib import EX, REGION
from brain.model import Brain, Connection, Region, Source

DATA = Path(__file__).parent.parent / "bench" / "data"


def tiny(*connections: Connection) -> Brain:
    """Root Br holding ctx-A1, X and Hy, with the given connections."""
    regions = {"Br": Region("Br", "brain", "s", "l")}
    regions |= {r: Region(r, r, "s", "l", parent="Br") for r in ("ctx-A1", "X", "Hy")}
    return Brain({"s": Source("s", "c")}, regions, connections, {}, (), {}, (), (), None, {})


def link(a, b, directed=True, evidence="pathway_textbook", source="s"):
    return Connection(a, b, directed, evidence, "human", source, "l")


def test_an_undirected_connection_links_both_ways_and_a_directed_one_only_forward():
    g = calc.export(tiny(link("ctx-A1", "X"), link("X", "Hy", directed=False, evidence="tractography_human")), ())
    assert (REGION["ctx-A1"], EX.linksTo, REGION["X"]) in g
    assert (REGION["X"], EX.linksTo, REGION["ctx-A1"]) not in g
    assert (REGION["X"], EX.linksTo, REGION["Hy"]) in g and (REGION["Hy"], EX.linksTo, REGION["X"]) in g
    assert (REGION["ctx-A1"], EX["to:pathway_textbook"], REGION["X"]) in g
    assert not any(g.triples((None, EX["to:tractography_human"], None)))


@pytest.mark.parametrize(
    "connections, hops",
    [
        ((link("ctx-A1", "X"), link("X", "Hy", directed=False)), 2),
        ((link("ctx-A1", "Hy"),), 1),
        ((link("Hy", "ctx-A1"),), None),
        ((link("X", "ctx-A1", directed=False), link("Hy", "X")), None),
    ],
)
def test_shortest_hops_agrees_with_breadth_first_search(connections, hops):
    brain = tiny(*connections)
    assert baseline.shortest_hops(brain, ()) == hops
    assert calc.shortest_hops(calc.export(brain, ()), limit=5) == hops


def test_textbook_reach_follows_only_directed_textbook_rows():
    brain = tiny(link("ctx-A1", "X"), link("X", "Hy", directed=False, evidence="tractography_human"))
    assert calc.answer(calc.export(brain, ()), "textbook_reach") == baseline.textbook_reach(brain, ()) == {"X"}


def test_answer_shapes_match_the_python_answers_on_a_tiny_brain():
    brain = tiny(link("ctx-A1", "X", source="s"), link("X", "Hy", source="s"))
    g = calc.export(brain, ())
    assert calc.answer(g, "count_by_source") == baseline.count_by_source(brain, ()) == {("s", 2)}
    assert calc.answer(g, "first_extinction") is baseline.first_extinction(brain, ()) is None
    assert calc.answer(g, "language_walk_order") == baseline.language_walk_order(brain, ()) == []


@pytest.fixture(scope="module")
def recorded():
    brain = load()
    memory = baseline.traces(json.loads((DATA / "memory.json").read_text(encoding="utf-8")))
    runs = json.loads((DATA / "runs.json").read_text(encoding="utf-8"))["runs"]
    return brain, baseline.replay(brain, memory, runs)


def test_replay_learns_then_extinguishes_the_text_cue(recorded):
    _, records = recorded
    steps = [getattr(baseline.results(r, "threat_learning"), "trail", None) for r in records]
    steps = [None if trail is None else [s.segment.step for s in trail] for trail in steps]
    assert steps[:3] == [[1], [1, 3, 2], [1, 2]]
    assert steps[9] == [1, 4]
    assert records[8].memory[-1].extinguished and not records[-1].memory[-1].extinguished


def test_every_question_gets_the_same_answer_both_ways(recorded):
    brain, records = recorded
    graph = calc.export(brain, records)
    for qid, python in baseline.ANSWERS.items():
        assert calc.answer(graph, qid) == python(brain, records), qid


def test_export_is_deterministic_in_size(recorded):
    brain, records = recorded
    assert len(calc.export(brain, records)) == len(calc.export(brain, records))
