from pathlib import Path

import pytest

from brain import load
from brain.model import MATCH_RULES
from brain.roles.sensory_relay import Blocked, Delivered, Failed, Signal, default_gates, relay

BRAIN_CODE = Path(__file__).resolve().parent.parent / "brain"
ROLE_CODE = [BRAIN_CODE / p for p in ("pathway.py", "run.py", "circuit.py")] + sorted(BRAIN_CODE.glob("roles/*.py"))


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")


VPL_ROW = 'a = "VPL"\nb = "ctx-3b"\ndirected = true\n'


def cut_vpl(data):
    path = data / "connections" / "textbook.toml"
    blocks = path.read_text(encoding="utf-8").split("\n[[connection]]\n")
    kept = [b for b in blocks if not b.startswith(VPL_ROW)]
    assert len(kept) == len(blocks) - 1
    path.write_text("\n[[connection]]\n".join(kept), encoding="utf-8")


def send(brain, kind, content="hello", gates=None):
    return relay(brain, default_gates(brain) if gates is None else gates, Signal(kind, content))


@pytest.mark.parametrize(
    "kind, nucleus, target",
    [("human_text", "MG", "ctx-A1"), ("attachment", "LGd", "ctx-V1"), ("tool_result", "VPL", "ctx-3b")],
)
def test_each_kind_arrives_at_its_primary_area_through_structure_rows(kind, nucleus, target):
    brain = load()
    content = "안녕\n두 줄"
    result = send(brain, kind, content)
    assert result == Delivered(result.path, target, content)
    port_hop, connection_hop = result.path
    assert (port_hop.source, port_hop.target) == (None, nucleus)
    assert (connection_hop.source, connection_hop.target) == (nucleus, target)
    assert port_hop.row is brain.ports[kind]
    assert any(c is connection_hop.row for c in brain.connections)
    assert (connection_hop.row.a, connection_hop.row.b, connection_hop.row.directed) == (nucleus, target, True)


def test_closed_gate_blocks_only_its_nucleus():
    brain = load()
    gates = default_gates(brain) | {"MG": "closed"}
    blocked = send(brain, "human_text", gates=gates)
    assert isinstance(blocked, Blocked)
    assert blocked.region == "MG"
    assert [(h.source, h.target) for h in blocked.path] == [(None, "MG")]
    assert not hasattr(blocked, "content")
    assert isinstance(send(brain, "attachment", gates=gates), Delivered)
    assert isinstance(send(brain, "tool_result", gates=gates), Delivered)


def test_closed_gate_in_role_data_is_the_default(data):
    edit(data / "roles" / "sensory_relay.toml", 'region = "LGd"\ntarget = "ctx-V1"\ngate = "open"', 'region = "LGd"\ntarget = "ctx-V1"\ngate = "closed"')
    brain = load(data)
    assert isinstance(send(brain, "attachment"), Blocked)
    assert isinstance(send(brain, "attachment", gates=default_gates(brain) | {"LGd": "open"}), Delivered)


def test_missing_connection_is_still_a_valid_brain_but_relay_fails(data, cli):
    cut_vpl(data)
    code, out, _ = cli("validate", data=data)
    assert code == 0 and out.rstrip().endswith("OK")
    result = send(load(data), "tool_result")
    assert isinstance(result, Failed)
    assert "VPL" in result.reason and "ctx-3b" in result.reason
    assert [(h.source, h.target) for h in result.path] == [(None, "VPL")]


def test_undirected_connection_does_not_carry_the_signal(data):
    edit(data / "connections" / "textbook.toml", VPL_ROW, VPL_ROW.replace("true", "false"))
    brain = load(data)
    assert any({c.a, c.b} == {"VPL", "ctx-3b"} for c in brain.connections)
    result = send(brain, "tool_result")
    assert isinstance(result, Failed)
    assert "VPL" in result.reason and "ctx-3b" in result.reason


def test_undefined_kind_fails_and_lists_defined_kinds():
    result = send(load(), "smell")
    assert isinstance(result, Failed)
    assert result.path == ()
    for kind in ("smell", "human_text", "attachment", "tool_result"):
        assert kind in result.reason


def test_without_interface_the_brain_loads_but_relay_fails_at_the_port(data):
    (data / "interface.toml").unlink()
    brain = load(data)
    result = send(brain, "human_text")
    assert isinstance(result, Failed)
    assert result.path == ()
    assert "human_text" in result.reason and "포트" in result.reason


def test_port_that_does_not_reach_the_nucleus_fails(data):
    edit(data / "interface.toml", 'regions = ["MG"]', 'regions = ["LGd"]')
    result = send(load(data), "human_text")
    assert isinstance(result, Failed)
    assert "MG" in result.reason and "human_text" in result.reason


def test_role_data_alone_rewires_the_relay(data):
    edit(
        data / "roles" / "sensory_relay.toml",
        'input = "human_text"\nregion = "MG"\ntarget = "ctx-A1"',
        'input = "human_text"\nregion = "IC"\ntarget = "MG"',
    )
    edit(data / "interface.toml", 'id = "human_text"\ndirection = "in"\nregions = ["MG"]', 'id = "human_text"\ndirection = "in"\nregions = ["IC"]')
    brain = load(data)
    result = send(brain, "human_text", "hi")
    assert isinstance(result, Delivered)
    assert result.region == "MG"
    assert [(h.source, h.target) for h in result.path] == [(None, "IC"), ("IC", "MG")]
    assert isinstance(send(brain, "human_text", gates=default_gates(brain) | {"IC": "closed"}), Blocked)


def test_role_code_names_no_region_port_input_kind_or_rule():
    brain = load()
    names = set(brain.regions) | set(brain.ports) | {r.input for r in brain.relays} | set(MATCH_RULES)
    for path in ROLE_CODE:
        code = path.read_text(encoding="utf-8")
        found = sorted(n for n in names if f'"{n}"' in code or f"'{n}'" in code)
        assert found == [], path


def test_cli_relay_delivered(cli):
    code, out, err = cli("relay", "human_text", "안녕")
    assert (code, err) == (0, "")
    assert out == (
        "입력  human_text\n"
        "경로\n"
        "  외부 → MG  포트 human_text  출처=design\n"
        "  MG → ctx-A1  연결 pathway_textbook  출처=openstax_ap2e\n"
        "조절  MG=open\n"
        "도착  ctx-A1  A1\n"
        "내용  안녕\n"
    )


def test_cli_relay_blocked(cli):
    code, out, _ = cli("relay", "human_text", "안녕", "--gate", "MG=closed")
    assert code == 0
    assert out == (
        "입력  human_text\n"
        "경로\n"
        "  외부 → MG  포트 human_text  출처=design\n"
        "조절  MG=closed\n"
        "차단  MG  조절이 closed라서 도착하지 않음\n"
    )


def test_cli_relay_failed_reports_on_stdout_and_exits_1(data, cli):
    cut_vpl(data)
    code, out, _ = cli("relay", "tool_result", "x", data=data)
    assert code == 1
    assert out == (
        "입력  tool_result\n"
        "경로\n"
        "  외부 → VPL  포트 tool_result  출처=design\n"
        "실패  VPL에서 ctx-3b로 가는 방향 연결이 구조에 없습니다\n"
    )
    code, out, _ = cli("relay", "smell", "x")
    assert code == 1
    assert out.startswith("입력  smell\n실패  ")


@pytest.mark.parametrize("gate", ["TH=open", "ctx-A1=closed", "MG=half", "MG"])
def test_cli_gate_must_name_a_relay_nucleus_and_a_gate_value(cli, gate):
    code, out, err = cli("relay", "human_text", "x", "--gate", gate)
    assert code == 2
    assert out == ""
    for choice in ("MG", "LGd", "VPL", "open", "closed"):
        assert choice in err


def test_cli_show_lists_the_role_and_validate_counts_relays(cli):
    _, out, _ = cli("show", "MG")
    assert "역할 (1)\n  sensory_relay  입력=human_text  대상=ctx-A1  기본 조절=open\n" in out
    _, out, _ = cli("show", "TH")
    assert "sensory_relay" not in out
    _, out, _ = cli("validate")
    assert "중계 3\n" in out
