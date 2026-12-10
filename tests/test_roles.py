import re
import tomllib
from pathlib import Path

import pytest

from brain import Connection, load
from brain.circuit import NotStarted, Ran, RoleFailed
from brain.pathway import passable
from brain.roles.sensory_relay import Signal, default_gates
from brain.run import State, process, reached

SURVEY = Path(__file__).resolve().parent.parent / "docs" / "brain-roles.md"
CIRCUITS = list(load().circuits)


def survey_steps(text: str) -> dict[str, set[int]]:
    """`###` heading -> the numbers of the numbered steps under it."""
    steps: dict[str, set[int]] = {}
    heading = None
    for line in text.splitlines():
        if line.startswith("#"):
            heading = line.removeprefix("### ") if line.startswith("### ") else None
            if heading is not None:
                steps[heading] = set()
        elif heading is not None and (m := re.match(r"(\d+)\. ", line)):
            steps[heading].add(int(m[1]))
    return steps


def survey_status(text: str) -> dict[str, str]:
    """Role name -> its 근거 상태 cell in the summary table."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("|") and "근거 상태" in line)

    def cells(line):
        return [cell.strip() for cell in line.strip().strip("|").split("|")]

    names = cells(lines[start])
    status = {}
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        row = dict(zip(names, cells(line)))
        status[row["역할"]] = row["근거 상태"]
    return status


def test_the_survey_parses():
    text = SURVEY.read_text(encoding="utf-8")
    assert survey_steps(text)["감각 처리"] == {1, 2, 3, 4}
    assert len(survey_status(text)) == 18


@pytest.mark.parametrize("role", CIRCUITS)
def test_every_row_cites_a_step_of_the_survey_or_design(role):
    text = SURVEY.read_text(encoding="utf-8")
    steps = survey_steps(text)
    circuit = load().circuits[role]
    assert circuit.source in ("brain_roles", "design")
    if circuit.source == "brain_roles":
        assert circuit.locator in steps
        assert circuit.label == circuit.locator
        assert circuit.status == survey_status(text)[circuit.locator]
    for row in circuit.segments + circuit.omitted:
        assert row.source in ("brain_roles", "design"), row
        if row.source == "brain_roles":
            heading, _, number = row.locator.rpartition(" ")
            assert heading in steps and number.isdigit() and int(number) in steps[heading], row
            assert row.step == int(number), row


def pairs(hops):
    return [(h.source, h.target) for h in hops]


def visual(brain, roles=frozenset({"sensory_processing"}), kind="attachment", gates=None):
    state = State(default_gates(brain) if gates is None else gates, None, roles)
    return process(brain, state, Signal(kind, "report.pdf 봐줘"))


def cut(data, a, b):
    """Remove every connection row that lets a signal pass from a to b, in whichever file holds it."""
    while (row := passable(load(data), a, b)) is not None:
        removed = 0
        for path in sorted((data / "connections").glob("*.toml")):
            head, *blocks = re.split(r"(?m)^\[\[connection\]\]\n", path.read_text(encoding="utf-8"))
            kept = [b for b in blocks if Connection(**tomllib.loads(b)) != row]
            removed += len(blocks) - len(kept)
            path.write_text("[[connection]]\n".join([head, *kept]), encoding="utf-8")
        assert removed


def test_sensory_processing_walks_every_segment_from_the_relay_arrival():
    brain = load()
    outcome = visual(brain)
    assert outcome.relay == visual(brain, roles=frozenset()).relay
    [(role, result)] = outcome.roles
    assert role == "sensory_processing"
    assert result == Ran("sensory_processing", "ctx-PHA1", result.trail)
    assert [step.segment for step in result.trail] == list(brain.circuits[role].segments)
    for step in result.trail:
        assert pairs(step.hops) == list(zip(step.segment.path, step.segment.path[1:]))
        assert all(any(c is hop.row for c in brain.connections) for hop in step.hops)
    assert reached(outcome) == {
        "ctx-V1", "ctx-V4", "ctx-V3A", "ctx-V7", "ctx-LO1", "ctx-IPS1", "ctx-DVT", "ctx-POS1", "ctx-PHA1"
    }


def test_without_enabled_roles_no_role_runs():
    assert visual(load(), roles=frozenset()).roles == ()


@pytest.mark.parametrize("kind", ["human_text", "tool_result", "smell"])
def test_an_input_that_did_not_arrive_at_the_entry_does_not_start_the_role(kind):
    [(_, result)] = visual(load(), kind=kind).roles
    assert result == NotStarted("sensory_processing", "ctx-V1에 도착한 앞 역할의 결과가 없습니다")


def test_a_blocked_input_does_not_start_the_role():
    brain = load()
    [(_, result)] = visual(brain, gates=default_gates(brain) | {"LGd": "closed"}).roles
    assert isinstance(result, NotStarted)


def test_a_cut_connection_stops_the_role_where_it_is_missing(data):
    cut(data, "ctx-DVT", "ctx-POS1")
    brain = load(data)
    [(_, result)] = visual(brain).roles
    assert isinstance(result, RoleFailed)
    assert result.region == "ctx-DVT"
    assert "ctx-DVT" in result.reason and "ctx-POS1" in result.reason
    assert [step.segment for step in result.trail] == list(brain.circuits["sensory_processing"].segments[:-1])
    assert result.stopped.segment == brain.circuits["sensory_processing"].segments[-1]
    assert pairs(result.stopped.hops) == [("ctx-IPS1", "ctx-DVT")]


def test_without_its_data_the_role_does_not_start(data):
    (data / "roles" / "sensory_processing.toml").unlink()
    [(_, result)] = visual(load(data)).roles
    assert isinstance(result, NotStarted)
    assert "sensory_processing" in result.reason
