from pathlib import Path

import pytest

from brain import load
from brain.pathway import Arrival, passable
from brain.roles.attention import EnhancementFailed, Enhanced, NotEnhanced, attend
from brain.roles.sensory_relay import Blocked, Delivered, Failed, Signal, default_gates, relay
from brain.run import State, process

ROUTE = [("ctx-IPS1", "ctx-DVT"), ("ctx-DVT", "ctx-V1")]
GOLDEN = Path(__file__).resolve().parent / "golden"
GOLDEN_RUNS = {
    "relay_human_text.txt": ("human_text", "report 안녕"),
    "relay_attachment.txt": ("attachment", "report 안녕"),
    "relay_tool_result.txt": ("tool_result", "report 안녕"),
    "relay_blocked.txt": ("human_text", "report 안녕", "--gate", "MG=closed"),
    "relay_unknown_kind.txt": ("smell", "report 안녕"),
}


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


def cli_focus(cli, args, focus, data=None):
    code, out, err = cli("relay", *args, "--focus", focus, data=data)
    plain_code, plain_out, _ = cli("relay", *args, data=data)
    assert code == plain_code
    assert out.startswith(plain_out)
    return code, out[len(plain_out) :], err


@pytest.mark.parametrize("name", GOLDEN_RUNS)
def test_cli_without_focus_matches_the_golden_output(cli, name):
    code, out, err = cli("relay", *GOLDEN_RUNS[name])
    assert (out.encode("utf-8"), err) == ((GOLDEN / name).read_bytes(), "")
    assert code == (1 if name == "relay_unknown_kind.txt" else 0)


@pytest.mark.parametrize("name", GOLDEN_RUNS)
def test_cli_focus_appends_attention_after_unchanged_relay_lines(cli, name):
    _, attention, _ = cli_focus(cli, GOLDEN_RUNS[name], "report")
    assert attention.startswith("주의  설정=report\n")


def test_cli_enhanced(cli):
    code, attention, err = cli_focus(cli, ("attachment", "report.pdf 봐줘"), "report")
    assert (code, err) == (0, "")
    assert attention == (
        "주의  설정=report\n"
        "주의 경로\n"
        "  ctx-IPS1 → ctx-DVT  연결 tractography_human  출처=rosen2021\n"
        "  ctx-DVT → ctx-V1  연결 tractography_human  출처=rosen2021\n"
        "강화  강화됨  ctx-V1\n"
    )


@pytest.mark.parametrize(
    "args, focus, code, area",
    [
        (("attachment", "report.pdf 봐줘"), "예산", 0, "예산"),
        (("human_text", "report"), "report", 0, "ctx-A1"),
        (("tool_result", "report"), "report", 0, "ctx-3b"),
        (("attachment", "report", "--gate", "LGd=closed"), "report", 0, ""),
        (("smell", "report"), "report", 1, ""),
    ],
)
def test_cli_not_enhanced(cli, args, focus, code, area):
    got, attention, _ = cli_focus(cli, args, focus)
    assert got == code
    first, second = attention.splitlines()
    assert first == f"주의  설정={focus}"
    assert second.startswith("강화  강화 안 됨  ") and area in second


@pytest.mark.parametrize("step", [0, 1])
def test_cli_enhancement_failed_prints_existing_hops_and_exits_0(data, cli, step):
    a, b = ROUTE[step]
    cut(data, *sorted((a, b)))
    code, attention, _ = cli_focus(cli, ("attachment", "report"), "report", data=data)
    assert code == 0
    hops = "".join(f"  {s} → {t}  연결 tractography_human  출처=rosen2021\n" for s, t in ROUTE[:step])
    assert attention == (
        "주의  설정=report\n"
        + ("주의 경로\n" + hops if hops else "")
        + f"강화  실패  {a}에서 {b}로 지나갈 수 있는 연결이 구조에 없습니다\n"
    )


def test_cli_empty_focus_exits_2(cli):
    code, out, err = cli("relay", "attachment", "report", "--focus", "")
    assert (code, out) == (2, "")
    assert "--focus" in err


@pytest.mark.parametrize("region, place", [("ctx-IPS1", "설정 보유"), ("ctx-DVT", "경유"), ("ctx-V1", "강화 영역")])
def test_cli_show_lists_the_attention_role(cli, region, place):
    _, out, _ = cli("show", region)
    assert f"\n  attention  {place}  경로=ctx-IPS1 → ctx-DVT → ctx-V1\n" in out.split("\n역할 (")[1]


def test_cli_validate_counts_attention_routes(cli):
    _, out, _ = cli("validate")
    assert "주의 경로 1\n" in out
