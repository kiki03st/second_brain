import pytest

from brain import load
from brain.pathway import Arrival, passable
from brain.roles.attention import EnhancementFailed, Enhanced, NotEnhanced, attend
from brain.roles.sensory_relay import Blocked, Delivered, Failed, Signal, default_gates, relay
from brain.run import State, process

ROUTE = [("ctx-IPS1", "ctx-DVT"), ("ctx-DVT", "ctx-V1")]


def run(brain, kind, content, focus, gates=None):
    gates = default_gates(brain) if gates is None else gates
    outcome = process(brain, State(dict(gates), focus), Signal(kind, content))
    assert outcome.relay == relay(brain, dict(gates), Signal(kind, content))
    return outcome


def cut(data, a, b):
    path = data / "connections" / "tractography.toml"
    blocks = path.read_text(encoding="utf-8").split("\n[[connection]]\n")
    kept = [block for block in blocks if not block.startswith(f'a = "{a}"\nb = "{b}"\n')]
    assert len(kept) == len(blocks) - 1
    path.write_text("\n[[connection]]\n".join(kept), encoding="utf-8")


def add_directed(data, a, b):
    (data / "connections" / "manual.toml").write_text(
        f'[[connection]]\na = "{a}"\nb = "{b}"\ndirected = true\nevidence = "pathway_textbook"\n'
        'species = "human"\nsource = "openstax_ap2e"\nlocator = "test"\n',
        encoding="utf-8",
    )


def edit_route(data, old, new):
    path = data / "roles" / "attention.toml"
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")


def pairs(path):
    return [(h.source, h.target) for h in path]


@pytest.mark.parametrize("content, focus", [("report.pdf 봐줘", "report"), ("Q3 REPORT.pdf", "rEpOrT")])
def test_matching_attachment_is_enhanced_along_structure_rows(content, focus):
    brain = load()
    outcome = run(brain, "attachment", content, focus)
    assert outcome.relay == Delivered(outcome.relay.path, "ctx-V1", content)
    assert outcome.attention == Enhanced("ctx-V1", outcome.attention.path)
    assert pairs(outcome.attention.path) == ROUTE
    for hop in outcome.attention.path:
        assert any(c is hop.row for c in brain.connections)
        assert {hop.row.a, hop.row.b} == {hop.source, hop.target}


def test_attachment_without_the_focus_is_delivered_unchanged_and_not_enhanced():
    outcome = run(load(), "attachment", "report.pdf 봐줘", "예산")
    assert outcome.relay.content == "report.pdf 봐줘"
    assert isinstance(outcome.relay, Delivered)
    assert isinstance(outcome.attention, NotEnhanced)
    assert "예산" in outcome.attention.reason


@pytest.mark.parametrize("kind, area", [("human_text", "ctx-A1"), ("tool_result", "ctx-3b")])
def test_kinds_without_an_attention_route_are_delivered_and_not_enhanced(kind, area):
    outcome = run(load(), kind, "report 안녕", "report")
    assert outcome.relay == Delivered(outcome.relay.path, area, "report 안녕")
    assert isinstance(outcome.attention, NotEnhanced)
    assert area in outcome.attention.reason


def test_blocked_input_is_not_enhanced():
    brain = load()
    outcome = run(brain, "attachment", "report", "report", default_gates(brain) | {"LGd": "closed"})
    assert isinstance(outcome.relay, Blocked)
    assert isinstance(outcome.attention, NotEnhanced)


def test_failed_relay_is_not_enhanced():
    outcome = run(load(), "smell", "report", "report")
    assert isinstance(outcome.relay, Failed)
    assert isinstance(outcome.attention, NotEnhanced)


def test_without_a_focus_attention_does_not_run():
    outcome = run(load(), "attachment", "report", None)
    assert isinstance(outcome.relay, Delivered)
    assert outcome.attention is None


@pytest.mark.parametrize("step", [0, 1])
def test_cut_route_step_keeps_the_brain_valid_and_the_input_delivered(data, cli, step):
    a, b = ROUTE[step]
    cut(data, *sorted((a, b)))
    code, out, _ = cli("validate", data=data)
    assert code == 0 and out.rstrip().endswith("OK")
    outcome = run(load(data), "attachment", "report", "report")
    assert isinstance(outcome.relay, Delivered)
    assert isinstance(outcome.attention, EnhancementFailed)
    assert outcome.attention.region == "ctx-V1"
    assert a in outcome.attention.reason and b in outcome.attention.reason
    assert pairs(outcome.attention.path) == ROUTE[:step]


def test_passable_crosses_undirected_both_ways_and_directed_only_forward():
    brain = load()
    undirected = passable(brain, "ctx-IPS1", "ctx-DVT")
    assert undirected is not None and not undirected.directed
    assert passable(brain, "ctx-DVT", "ctx-IPS1") is undirected
    forward = passable(brain, "LGd", "ctx-V1")
    assert forward is not None and forward.directed
    assert passable(brain, "ctx-V1", "LGd") is None


def test_directed_connection_carries_attention_only_in_its_direction(data):
    cut(data, "ctx-DVT", "ctx-V1")
    add_directed(data, "ctx-V1", "ctx-DVT")
    outcome = run(load(data), "attachment", "report", "report")
    assert isinstance(outcome.attention, EnhancementFailed)
    assert "ctx-DVT" in outcome.attention.reason and "ctx-V1" in outcome.attention.reason

    add_directed(data, "ctx-DVT", "ctx-V1")
    outcome = run(load(data), "attachment", "report", "report")
    assert isinstance(outcome.attention, Enhanced)
    assert outcome.attention.path[-1].row.directed


def test_role_data_alone_reroutes_attention(data):
    edit_route(data, 'path = ["ctx-IPS1", "ctx-DVT", "ctx-V1"]', 'path = ["ctx-MIP", "ctx-DVT", "ctx-V2", "ctx-V1"]')
    outcome = run(load(data), "attachment", "report", "report")
    assert isinstance(outcome.attention, Enhanced)
    assert pairs(outcome.attention.path) == [("ctx-MIP", "ctx-DVT"), ("ctx-DVT", "ctx-V2"), ("ctx-V2", "ctx-V1")]


def test_a_second_kind_gains_enhancement_by_adding_a_route_row(data):
    assert isinstance(run(load(data), "tool_result", "report", "report").attention, NotEnhanced)
    with open(data / "roles" / "attention.toml", "a", encoding="utf-8") as f:
        f.write('\n[[route]]\npath = ["ctx-1", "ctx-3b"]\nsource = "design"\nnote = "test"\n')
    brain = load(data)
    outcome = run(brain, "tool_result", "report", "report")
    assert outcome.attention == Enhanced("ctx-3b", outcome.attention.path)
    assert pairs(outcome.attention.path) == [("ctx-1", "ctx-3b")]
    assert isinstance(run(brain, "attachment", "report", "report").attention, Enhanced)


def test_attend_without_attention_data_enhances_nothing(data):
    (data / "roles" / "attention.toml").unlink()
    result = attend(load(data), "report", Arrival("ctx-V1", "report"))
    assert isinstance(result, NotEnhanced)
    assert "ctx-V1" in result.reason
