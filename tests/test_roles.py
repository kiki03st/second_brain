import json
import re
import tempfile
import tomllib
from pathlib import Path

import pytest

from brain import Connection, load
from brain.circuit import helpless, NotStarted, Ran, RoleFailed, able
from brain.pathway import passable
from brain.roles.sensory_relay import Signal, default_gates
from brain.run import ROLES, State, process, reached
from test_attention import GOLDEN, GOLDEN_RUNS

SURVEY = Path(__file__).resolve().parent.parent / "docs" / "brain-roles.md"
CIRCUITS = list(load().circuits)
EXAMPLES = {
    "sensory_processing": ["relay", "attachment", "report.pdf 봐줘", "--role", "sensory_processing"],
    "language": ["relay", "human_text", "report 초안 봐줘", "--role", "language"],
    "reorienting": [
        "relay", "attachment", "서버 장애 알림.png", "--urgent",
        "--role", "sensory_processing", "--role", "reorienting",
    ],
    "salience": ["relay", "human_text", "서버가 내려갔어", "--urgent", "--role", "salience"],
    "declarative_memory": [
        "relay", "attachment", "회의록.pdf", "--role", "sensory_processing", "--role", "declarative_memory",
    ],
    "self_generated_thought": ["relay", "human_text", "x", "--idle", "--role", "self_generated_thought"],
    "creative_thinking": [
        "relay", "human_text", "벽돌로 뭘 하지", "--question", "벽돌의 새 쓰임새", "--role", "creative_thinking",
    ],
    "action_selection": ["relay", "tool_result", "빌드 실패", "--role", "action_selection"],
    "conflict_monitoring": ["relay", "human_text", "x", "--conflict", "--role", "conflict_monitoring"],
    "evidence_accumulation": [
        "relay", "attachment", "점 움직임.gif", "--role", "sensory_processing", "--role", "evidence_accumulation",
    ],
    "motor_control": ["relay", "attachment", "버튼.png", "--role", "sensory_processing", "--role", "motor_control"],
    "habit": [
        "relay", "attachment", "견적서.pdf",
        "--role", "sensory_processing", "--role", "valuation", "--role", "habit",
    ],
    "interoception": ["relay", "human_text", "x", "--body", "--role", "interoception"],
    "valuation": ["relay", "attachment", "견적서.pdf", "--role", "sensory_processing", "--role", "valuation"],
    "reward_prediction_error": ["relay", "human_text", "x", "--surprise", "--role", "reward_prediction_error"],
    "working_memory": ["relay", "tool_result", "빌드 실패", "--goal", "빌드 고치기", "--role", "working_memory"],
    "arousal": ["relay", "human_text", "x", "--role", "arousal"],
    "threat_learning": [
        "relay", "human_text", "배포해줘", "--goal", "배포", "--role", "threat_learning", "--memory", "{learned}",
    ],
}
"""Role id -> `python -m brain` arguments that run the role to completion on the packaged data."""
ALSO = {
    "working_memory": [["relay", "human_text", "빌드 실패", "--goal", "빌드 고치기", "--role", "working_memory"]],
    "threat_learning": [["relay", "human_text", "배포해줘", "--role", "threat_learning", "--memory", "{extinguished}"]],
    "arousal": [["relay", "human_text", "x", "--sleep", "--role", "arousal"]],
}
"""More commands for a role whose `if_reached` or `needs` segments depend on where the input arrived
or on what its memory holds."""

CUE = {"kind": "human_text", "region": "ctx-A1", "context": "배포", "quiet": 0}
MEMORIES = {
    "learned": ({**CUE, "extinguished": False}, {"learned", "same_context"}),
    "extinguished": ({**CUE, "quiet": 3, "extinguished": True}, {"extinguished"}),
}
"""Memory file name in a command -> its one trace, and the `needs` the threat role holds for it."""


def commands(role):
    """The role's commands. A `{name}` memory argument becomes a fresh file, since a run updates it."""
    return [[fill(arg) for arg in argv] for argv in [EXAMPLES[role], *ALSO.get(role, [])]]


def fill(arg):
    if not (arg.startswith("{") and arg.endswith("}")):
        return arg
    path = Path(tempfile.mkdtemp()) / f"{arg[1:-1]}.json"
    write_memory(path, [MEMORIES[arg[1:-1]][0]])
    return str(path)


def write_memory(path, traces):
    path.write_text(json.dumps({"traces": traces}), encoding="utf-8")


def holds_of(argv):
    """The `needs` a command's state holds: the threat memory's, and asleep or awake."""
    memory = MEMORIES[Path(argv[argv.index("--memory") + 1]).stem][1] if "--memory" in argv else set()
    return memory | {"asleep" if "--sleep" in argv else "awake"}


def arrival(plain):
    return next((line.split()[1] for line in plain.splitlines() if line.startswith("도착  ")), None)
LESIONS = list(
    dict.fromkeys(
        (role, a, b)
        for role, circuit in load().circuits.items()
        for segment in circuit.segments
        for a, b in zip(segment.path, segment.path[1:])
    )
)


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
    assert len(survey_status(text)) == 19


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
            assert heading == circuit.locator and number.isdigit() and int(number) in steps[heading], row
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
        "ctx-V1", "ctx-V4", "ctx-V3A", "ctx-V7", "ctx-PGp", "ctx-MT", "ctx-LO1", "ctx-IPS1", "ctx-DVT", "ctx-POS1", "ctx-PHA1"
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
    assert [step.segment for step in result.trail] == list(brain.circuits["sensory_processing"].segments)
    assert [step.failed is not None for step in result.trail] == [False] * (len(result.trail) - 1) + [True]
    assert pairs(result.trail[-1].hops) == [("ctx-IPS1", "ctx-DVT")]


def test_without_its_data_the_role_does_not_start(data):
    (data / "roles" / "sensory_processing.toml").unlink()
    [(_, result)] = visual(load(data)).roles
    assert isinstance(result, NotStarted)
    assert "sensory_processing" in result.reason


def without_roles(argv):
    kept = list(argv)
    while "--role" in kept:
        i = kept.index("--role")
        del kept[i : i + 2]
    return kept


def role_lines(cli, argv, data=None):
    """Run argv with and without its --role flags; check the role lines only follow the plain output."""
    code, out, err = cli(*argv, data=data)
    plain_code, plain, _ = cli(*without_roles(argv), data=data)
    assert (code, err) == (plain_code, "")
    assert out.startswith(plain)
    return plain, out[len(plain) :].splitlines()


def blocks(lines):
    """Role id -> that role's printed lines, in the order printed. The memory line after the roles
    belongs to none of them."""
    found: dict[str, list[str]] = {}
    for line in lines:
        if line.startswith("기억  "):
            continue
        if line.startswith("역할  "):
            current = found.setdefault(line.split()[1], [])
        current.append(line)
    return found


def printed_pairs(text):
    return {frozenset((line.split()[0], line.split()[2])) for line in text.splitlines() if " → " in line}


def test_every_circuit_file_is_a_registered_role_with_an_example():
    assert set(CIRCUITS) == set(ROLES) == set(EXAMPLES)


@pytest.mark.parametrize("role", CIRCUITS)
def test_example_runs_to_completion_along_structure_rows(cli, role):
    brain = load()
    circuit = brain.circuits[role]
    covered = set()
    for argv in commands(role):
        plain, printed = role_lines(cli, argv)
        lines = blocks(printed)[role]
        ran = [
            s
            for s in circuit.segments
            if (not s.if_reached or s.path[-1] == arrival(plain)) and (s.needs is None or s.needs in holds_of(argv))
        ]
        covered.update(ran)
        assert lines[0] == f"역할  {role}  {circuit.label}  근거={circuit.status}"
        assert lines[-1] == f"결과  완료  {ran[-1].path[-1]}"
        assert sum(line.startswith("  단계 ") for line in lines) == len(ran)
        assert [line for line in lines if line.startswith("  입장  ")] == ([f"  입장  {circuit.stance}"] if circuit.stance else [])
        assert sum(line.startswith("  조건  ") for line in lines) == len(circuit.triggers)
        hops = [line.split() for line in lines if line.startswith("    ")]
        assert [(h[0], h[2]) for h in hops] == [(a, b) for s in ran for a, b in zip(s.path, s.path[1:])]
        for a, _, b, kind, evidence, source in hops:
            row = passable(brain, a, b)
            assert row is not None
            assert (kind, evidence, source) == ("연결", row.evidence, f"출처={row.source}")
    assert covered == set(circuit.segments)


def test_cli_sensory_processing_completed(cli):
    _, lines = role_lines(cli, EXAMPLES["sensory_processing"])
    hop = "  연결 tractography_human  출처=rosen2021"
    omitted = [f"  생략 {o.step}  {o.reason}" for o in load().circuits["sensory_processing"].omitted]
    assert lines == [
        "역할  sensory_processing  감각 처리  근거=확립",
        "  단계 1  1차 시각피질에 도착  ctx-V1",
        "  단계 2  중간 단계 V4",
        f"    ctx-V1 → ctx-V4{hop}",
        "  단계 2  중간 단계 V3A",
        f"    ctx-V1 → ctx-V3A{hop}",
        "  단계 2  중간 단계 V7",
        f"    ctx-V3A → ctx-V7{hop}",
        "  단계 2  중간 단계 MT",
        f"    ctx-V7 → ctx-PGp{hop}",
        f"    ctx-PGp → ctx-MT{hop}",
        "  단계 3  복측 상위 단계 외측 후두 복합체",
        f"    ctx-V4 → ctx-LO1{hop}",
        "  단계 3  배측 상위 단계 두정내구 IPS1",
        f"    ctx-V7 → ctx-IPS1{hop}",
        "  단계 4  내측 측두엽으로 가는 갈래",
        f"    ctx-IPS1 → ctx-DVT{hop}",
        f"    ctx-DVT → ctx-POS1{hop}",
        f"    ctx-POS1 → ctx-PHA1{hop}",
        *omitted,
        "결과  완료  ctx-PHA1",
    ]
    assert len(omitted) == 3


@pytest.mark.parametrize("role, a, b", LESIONS, ids=[f"{r}:{a}-{b}" for r, a, b in LESIONS])
def test_cut_hop_fails_the_role_and_leaves_earlier_records_alone(data, cli, role, a, b):
    """The focus is the example's own content, so attention matches and walks its route too. A role
    with a trigger keeps its own flags. A record that uses the cut connection itself may change."""
    argv = next(list(c) for c in commands(role) if f"    {a} → {b}  " in cli(*c)[1])
    if not load().circuits[role].triggers:
        argv += ["--focus", argv[2]]
    before, before_lines = role_lines(cli, argv)
    cut(data, a, b)
    code, out, _ = cli("validate", data=data)
    assert code == 0 and out.endswith("OK\n")
    plain, lines = role_lines(cli, argv, data=data)
    after = blocks(lines)
    assert after[role][-1].startswith("결과  실패  ") and a in after[role][-1] and b in after[role][-1]
    if frozenset((a, b)) not in printed_pairs(before):
        assert plain == before
    for earlier, printed in blocks(before_lines).items():
        if earlier != role and frozenset((a, b)) not in printed_pairs("\n".join(printed)):
            assert after[earlier] == printed


def test_cli_sensory_processing_failed_prints_the_steps_and_hops_done(data, cli):
    _, done = role_lines(cli, EXAMPLES["sensory_processing"])
    cut(data, "ctx-DVT", "ctx-POS1")
    _, failed = role_lines(cli, EXAMPLES["sensory_processing"], data=data)
    stop = done.index("    ctx-IPS1 → ctx-DVT  연결 tractography_human  출처=rosen2021")
    reason = "ctx-DVT에서 ctx-POS1로 지나갈 수 있는 연결이 구조에 없습니다"
    assert failed == [*done[: stop + 1], f"    끊김  {reason}", f"결과  실패  {reason}"]


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("name", GOLDEN_RUNS)
def test_role_lines_follow_the_unchanged_relay_lines(cli, name, role):
    code, out, err = cli("relay", *GOLDEN_RUNS[name], "--role", role)
    golden = (GOLDEN / name).read_text(encoding="utf-8")
    assert (code, err) == (1 if name == "relay_unknown_kind.txt" else 0, "")
    assert out.startswith(golden + f"역할  {role}")


@pytest.mark.parametrize(
    "args", [("human_text", "report"), ("tool_result", "report"), ("attachment", "report", "--gate", "LGd=closed")]
)
def test_cli_input_that_did_not_arrive_at_v1_does_not_start_sensory_processing(cli, args):
    _, lines = role_lines(cli, ["relay", *args, "--role", "sensory_processing"])
    assert lines == [
        "역할  sensory_processing  감각 처리  근거=확립",
        "결과  시작 안 함  ctx-V1에 도착한 앞 역할의 결과가 없습니다",
    ]


def test_cli_role_flag_position_and_repeats_do_not_change_the_output(cli):
    expected = cli(*EXAMPLES["sensory_processing"])
    assert cli("relay", "--role", "sensory_processing", "attachment", "report.pdf 봐줘") == expected
    assert cli(*EXAMPLES["sensory_processing"], "--role", "sensory_processing") == expected


def test_cli_unknown_role_exits_2_and_lists_the_roles(cli):
    code, out, err = cli("relay", "attachment", "x", "--role", "sensory_processing", "--role", "dreaming")
    assert (code, out) == (2, "")
    assert "dreaming" in err
    for role in ROLES:
        assert role in err


def test_cli_show_lists_the_circuit_role_steps_on_a_region(cli):
    _, out, _ = cli("show", "ctx-V1")
    assert out.endswith(
        "역할 (4)\n"
        "  attention  강화 영역  경로=ctx-IPS1 → ctx-DVT → ctx-V1\n"
        "  sensory_processing  단계 1  경로=ctx-V1\n"
        "  sensory_processing  단계 2  경로=ctx-V1 → ctx-V4\n"
        "  sensory_processing  단계 2  경로=ctx-V1 → ctx-V3A\n"
    )
    _, out, _ = cli("show", "ctx-POS1")
    assert out.endswith("역할 (1)\n  sensory_processing  단계 4  경로=ctx-IPS1 → ctx-DVT → ctx-POS1 → ctx-PHA1\n")


def test_cli_validate_counts_circuit_roles(cli):
    _, out, _ = cli("validate")
    assert out.endswith(f"주의 경로 1\n회로 역할 {len(CIRCUITS)}\nOK\n")


@pytest.mark.parametrize("kind", ["attachment", "tool_result"])
def test_cli_input_that_is_not_text_does_not_start_language(cli, kind):
    _, lines = role_lines(cli, ["relay", kind, "report", "--role", "language"])
    assert lines[-1].startswith("결과  시작 안 함  ")


def test_cli_two_roles_print_in_registry_order_and_do_not_feed_each_other(cli):
    _, out, _ = cli("relay", "human_text", "report", "--role", "language", "--role", "sensory_processing")
    roles = [line.split()[1] for line in out.splitlines() if line.startswith("역할  ")]
    assert roles == ["sensory_processing", "language"]
    results = [line for line in out.splitlines() if line.startswith("결과  ")]
    assert results[0].startswith("결과  시작 안 함") and results[1].startswith("결과  완료")


REORIENT = ["relay", "attachment", "서버 장애 알림.png", "--role", "sensory_processing", "--role", "reorienting"]


def reorienting_result(cli, *extra):
    _, out, _ = cli(*REORIENT, *extra)
    return [line for line in out.splitlines() if line.startswith("결과  ")][-1]


def test_cli_reorienting_needs_the_urgent_mark(cli):
    assert reorienting_result(cli) == "결과  시작 안 함  입력에 중요 표시가 없습니다"


def test_cli_reorienting_skips_an_input_attention_enhanced(cli):
    assert reorienting_result(cli, "--urgent", "--focus", "장애") == "결과  시작 안 함  설정에 맞아 이미 강화된 입력입니다"


def test_cli_reorienting_runs_for_an_urgent_input_outside_the_focus(cli):
    assert reorienting_result(cli, "--urgent", "--focus", "예산") == "결과  완료  ctx-IPS1"


def test_cli_reorienting_needs_sensory_processing_to_have_reached_its_entry(cli):
    _, out, _ = cli("relay", "attachment", "x", "--urgent", "--role", "reorienting")
    assert out.splitlines()[-1] == "결과  시작 안 함  ctx-MT에 도착한 앞 역할의 결과가 없습니다"


def test_cli_urgent_alone_changes_nothing(cli):
    assert cli("relay", "attachment", "x", "--urgent")[1] == cli("relay", "attachment", "x")[1]


def test_trigger_rows_are_design_or_cite_the_survey():
    steps = survey_steps(SURVEY.read_text(encoding="utf-8"))
    for circuit in load().circuits.values():
        for trigger in circuit.triggers:
            assert trigger.source in ("brain_roles", "design"), trigger
            if trigger.source == "brain_roles":
                heading, _, number = (trigger.locator or "").rpartition(" ")
                assert heading == circuit.locator and number.isdigit() and int(number) in steps[heading], trigger


def test_stage_rows_are_design_or_cite_the_survey():
    steps = survey_steps(SURVEY.read_text(encoding="utf-8"))
    for circuit in load().circuits.values():
        for stage in circuit.stages:
            assert stage.source in ("brain_roles", "design"), stage
            assert (stage.note or "").strip(), stage
            if stage.source == "brain_roles":
                assert stage.locator == f"{circuit.locator} {stage.step}" and stage.step in steps[circuit.locator], stage


def test_reading_rows_are_design_or_cite_the_survey_which_names_their_study_and_number():
    text = SURVEY.read_text(encoding="utf-8")
    for circuit in load().circuits.values():
        for reading in circuit.readings:
            assert reading.source in ("brain_roles", "design") and (reading.note or "").strip(), reading
            if reading.source == "brain_roles":
                assert reading.locator == circuit.locator
                section = text.split(f"### {circuit.locator}\n")[1].split("\n## ")[0].split("\n### ")[0]
                assert reading.label.split("(")[1].rstrip(")") in section
                assert not reading.fewer or f"{reading.share:.0%}" in section


def test_a_debated_role_states_the_side_it_follows():
    for circuit in load().circuits.values():
        if "논쟁" in circuit.status:
            assert (circuit.stance or "").strip(), circuit.id


def test_circuit_role_modules_do_not_import_each_other():
    for path in sorted((SURVEY.parent.parent / "brain" / "roles").glob("*.py")):
        text = path.read_text(encoding="utf-8")
        assert "brain.roles" not in text, path.name


def test_a_cut_in_one_language_stream_leaves_the_other_running(data, cli):
    """The survey's evidence for the two streams is that they fail separately."""
    cut(data, "ctx-STSdp", "ctx-TE1p")
    _, lines = role_lines(cli, EXAMPLES["language"], data=data)
    assert "    끊김  ctx-STSdp에서 ctx-TE1p로 지나갈 수 있는 연결이 구조에 없습니다" in lines
    assert "    ctx-43 → ctx-6v  연결 tractography_human  출처=rosen2021" in lines
    assert lines[-1].startswith("결과  실패  ctx-STSdp에서 ctx-TE1p")


def test_a_segment_downstream_of_a_cut_does_not_run(data, cli):
    cut(data, "ctx-STSdp", "ctx-STV")
    _, lines = role_lines(cli, EXAMPLES["language"], data=data)
    assert not any("ctx-PSL → ctx-PBelt" in line for line in lines)
    assert any("ctx-STSdp → ctx-TE1p" in line for line in lines)


def test_cli_salience_needs_the_urgent_mark(cli):
    _, out, _ = cli("relay", "human_text", "x", "--role", "salience")
    assert out.splitlines()[-1] == "결과  시작 안 함  입력에 중요 표시가 없습니다"


@pytest.mark.parametrize("kind", ["attachment", "tool_result"])
def test_cli_salience_starts_only_from_the_auditory_area(cli, kind):
    _, out, _ = cli("relay", kind, "x", "--urgent", "--role", "salience")
    assert out.splitlines()[-1] == "결과  시작 안 함  ctx-A1에 도착한 앞 역할의 결과가 없습니다"


def test_a_segment_may_start_at_a_region_that_contains_a_walked_area(cli):
    _, out, _ = cli(*EXAMPLES["motor_control"])
    assert "    sec-superior_parietal_cortex → sec-premotor_cortex  연결 pathway_textbook  출처=openstax_ibn" in out


@pytest.mark.parametrize(
    "a, b, absent",
    [
        ("ctx-IPS1", "ctx-MIP", ("단계 2", "단계 3", "단계 4")),
        ("sec-premotor_cortex", "ctx-4", ("단계 4",)),
    ],
)
def test_motor_control_steps_that_work_on_a_broken_step_do_not_run(data, cli, a, b, absent):
    cut(data, a, b)
    _, out, _ = cli("--data", str(data), *EXAMPLES["motor_control"])
    block = out[out.index("역할  motor_control"):]
    assert f"끊김  {a}에서 {b}로" in block
    assert not any(step in block for step in absent)


def test_cli_working_memory_needs_a_goal(cli):
    _, out, _ = cli("relay", "tool_result", "x", "--role", "working_memory")
    assert out.splitlines()[-1] == "결과  시작 안 함  유지할 목표가 없습니다"


@pytest.mark.parametrize(
    "argv, end",
    [
        (("tool_result", "x"), "ctx-3b"),
        (("human_text", "x"), "ctx-A1"),
        (("attachment", "x"), "ctx-45"),
        (("attachment", "x", "--gate", "LGd=closed"), "ctx-45"),
    ],
)
def test_cli_working_memory_directs_attention_only_to_where_the_input_arrived(cli, argv, end):
    """It starts from its goal whatever arrived; step 3 goes only to a representation that exists."""
    _, out, _ = cli("relay", *argv, "--goal", "g", "--role", "working_memory")
    assert out.splitlines()[-1] == f"결과  완료  {end}"
    assert ("ctx-3b" in out.split("역할  working_memory")[1]) == (end == "ctx-3b")


def test_cli_goal_alone_changes_nothing_and_an_empty_goal_exits_2(cli):
    assert cli("relay", "attachment", "x", "--goal", "g")[1] == cli("relay", "attachment", "x")[1]
    assert cli("relay", "attachment", "x", "--goal", " ")[0] == 2


def test_cli_declarative_memory_needs_sensory_processing_to_reach_its_entry(cli):
    _, out, _ = cli("relay", "attachment", "x", "--role", "declarative_memory")
    assert out.splitlines()[-1] == "결과  시작 안 함  ctx-PHA1, ctx-V4에 도착한 앞 역할의 결과가 없습니다"


def test_cli_self_generated_thought_needs_the_idle_mark(cli):
    _, out, _ = cli("relay", "human_text", "x", "--role", "self_generated_thought")
    assert out.splitlines()[-1].startswith("결과  시작 안 함  바깥 과제에 매여 있습니다")
    assert cli("relay", "human_text", "x", "--idle")[1] == cli("relay", "human_text", "x")[1]


def test_cli_interoception_needs_the_body_mark(cli):
    _, out, _ = cli("relay", "human_text", "x", "--role", "interoception")
    assert out.splitlines()[-1] == "결과  시작 안 함  몸의 상태 신호가 없습니다 (--body 표시 없음)"
    assert cli("relay", "human_text", "x", "--body")[1] == cli("relay", "human_text", "x")[1]


def test_interoception_ascent_ends_at_the_section_and_the_posterior_area_is_its_own_entry():
    brain = load()
    ascent, posterior = brain.circuits["interoception"].segments[:2]
    assert brain.regions[posterior.path[0]].parent == ascent.path[-1]
    assert passable(brain, ascent.path[-2], posterior.path[0]) is None
    assert posterior.entry


def test_cli_valuation_needs_sensory_processing_to_reach_its_entry(cli):
    _, out, _ = cli("relay", "attachment", "x", "--role", "valuation")
    assert out.splitlines()[-1] == "결과  시작 안 함  ctx-PHA1에 도착한 앞 역할의 결과가 없습니다"


def test_cli_evidence_accumulation_needs_sensory_processing_to_reach_its_entry(cli):
    _, out, _ = cli("relay", "attachment", "x", "--role", "evidence_accumulation")
    assert out.splitlines()[-1] == "결과  시작 안 함  ctx-MT에 도착한 앞 역할의 결과가 없습니다"


def test_cli_conflict_monitoring_needs_the_conflict_mark(cli):
    _, out, _ = cli("relay", "human_text", "x", "--role", "conflict_monitoring")
    assert out.splitlines()[-1] == "결과  시작 안 함  맞서는 반응이 없습니다 (--conflict 표시 없음)"
    assert cli("relay", "human_text", "x", "--conflict")[1] == cli("relay", "human_text", "x")[1]


@pytest.mark.parametrize("kind", ["human_text", "attachment", "tool_result"])
def test_cli_action_selection_starts_from_any_cortical_arrival(cli, kind):
    _, out, _ = cli("relay", kind, "x", "--role", "action_selection")
    assert out.splitlines()[-1] == "결과  완료  GPi"


def test_cli_action_selection_does_not_start_when_the_relay_is_closed(cli):
    _, out, _ = cli("relay", "tool_result", "x", "--gate", "VPL=closed", "--role", "action_selection")
    assert out.splitlines()[-1] == "결과  시작 안 함  Cx에 도착한 앞 역할의 결과가 없습니다"


def test_cli_motor_control_needs_sensory_processing_to_reach_its_entry(cli):
    _, out, _ = cli("relay", "attachment", "x", "--role", "motor_control")
    assert out.splitlines()[-1] == "결과  시작 안 함  ctx-IPS1에 도착한 앞 역할의 결과가 없습니다"


def test_cli_reward_prediction_error_needs_the_surprise_mark(cli):
    _, out, _ = cli("relay", "human_text", "x", "--role", "reward_prediction_error")
    assert out.splitlines()[-1] == "결과  시작 안 함  예측과 다른 결과가 없습니다 (--surprise 표시 없음)"
    assert cli("relay", "human_text", "x", "--surprise")[1] == cli("relay", "human_text", "x")[1]


def test_cli_habit_needs_valuation_to_reach_its_entry(cli):
    _, out, _ = cli("relay", "attachment", "x", "--role", "sensory_processing", "--role", "habit")
    assert out.splitlines()[-1] == "결과  시작 안 함  ctx-OFC에 도착한 앞 역할의 결과가 없습니다"


THREAT = ["relay", "human_text", "배포해줘", "--role", "language", "--role", "threat_learning"]
"""The language role runs first; with its first connection cut it fails, and that failure is the harm."""


def threat_run(cli, data, memory, *extra):
    """The threat role's step numbers and its last printed line."""
    _, out, _ = cli(*THREAT, "--memory", str(memory), *extra, data=data)
    threat = out[out.index("역할  threat_learning") :].splitlines()
    return [line.split()[1] for line in threat if line.startswith("  단계 ")], threat[-1]


def test_cli_threat_learning_needs_a_memory_file(cli):
    _, out, _ = cli("relay", "human_text", "x", "--role", "threat_learning")
    assert out.splitlines()[-1] == "결과  시작 안 함  위협 기억 파일이 없습니다 (--memory 표시 없음)"


@pytest.mark.parametrize("text", [None, "{", json.dumps({"traces": [{**CUE, "extinguished": False}]})])
def test_cli_memory_without_the_role_is_not_read_and_changes_nothing(cli, tmp_path, text):
    memory = tmp_path / "m.json"
    if text is not None:
        memory.write_text(text, encoding="utf-8")
    plain = cli("relay", "human_text", "x", "--role", "language")
    assert cli("relay", "human_text", "x", "--role", "language", "--memory", str(memory)) == plain
    assert cli("relay", "human_text", "x", "--memory", str(memory)) == cli("relay", "human_text", "x")
    assert (memory.read_text(encoding="utf-8") if memory.exists() else None) == text


def test_cli_a_memory_file_that_cannot_be_written_exits_2_without_a_traceback(data, cli, tmp_path):
    memory = tmp_path / "missing" / "m.json"
    cut(data, "ctx-A1", "ctx-A4")
    code, out, err = cli(*THREAT, "--memory", str(memory), data=data)
    assert code == 2
    assert out.splitlines()[-1] == "결과  완료  LA"
    assert err.startswith(f"--memory {memory}: 쓸 수 없습니다")


def test_cli_threat_learning_pairs_a_failure_then_responds_then_extinguishes(data, cli, tmp_path):
    memory = tmp_path / "m.json"
    cut(data, "ctx-A1", "ctx-A4")
    steps, last = threat_run(cli, data, memory, "--goal", "배포")
    assert (steps, last) == (["1"], "기억  human_text ctx-A1  새로 짝지어짐  실패=역할 language 실패")
    assert json.loads(memory.read_text(encoding="utf-8")) == {"traces": [{**CUE, "extinguished": False}]}
    steps, last = threat_run(cli, data, memory, "--goal", "배포")
    assert (steps, last) == (["1", "3", "2"], "기억  human_text ctx-A1  다시 짝지어짐  실패=역할 language 실패")
    assert threat_run(cli, data, memory, "--goal", "다른 일")[0] == ["1", "2"]
    lines = []
    for _ in range(4):
        steps, last = threat_run(cli, None, memory)
        lines.append((steps, last))
    assert lines == [
        (["1", "2"], "기억  human_text ctx-A1  실패 없이 지나감  1/3"),
        (["1", "2"], "기억  human_text ctx-A1  실패 없이 지나감  2/3"),
        (["1", "2"], "기억  human_text ctx-A1  소거됨"),
        (["1", "4"], "결과  완료  Amg"),
    ]
    trace = json.loads(memory.read_text(encoding="utf-8"))["traces"]
    assert trace == [{**CUE, "context": "다른 일", "quiet": 3, "extinguished": True}]


def test_cli_an_extinguished_cue_paired_again_responds_again(data, cli, tmp_path):
    memory = tmp_path / "m.json"
    write_memory(memory, [MEMORIES["extinguished"][0]])
    cut(data, "ctx-A1", "ctx-A4")
    assert threat_run(cli, data, memory)[1] == "기억  human_text ctx-A1  다시 짝지어짐  실패=역할 language 실패"
    assert threat_run(cli, None, memory)[0] == ["1", "2"]


def test_cli_the_role_own_failure_is_not_a_harm(data, cli, tmp_path):
    memory = tmp_path / "m.json"
    cut(data, "Amg", "Hy")
    write_memory(memory, [MEMORIES["learned"][0]])
    _, out, _ = cli("relay", "human_text", "x", "--role", "threat_learning", "--memory", str(memory), data=data)
    assert out.splitlines()[-2:] == [
        "결과  실패  Amg에서 Hy로 지나갈 수 있는 연결이 구조에 없습니다",
        "기억  human_text ctx-A1  실패 없이 지나감  1/3",
    ]


def test_cli_a_cue_that_did_not_reach_the_amygdala_is_not_learned(data, cli, tmp_path):
    memory = tmp_path / "m.json"
    cut(data, "ctx-A1", "LA")
    cut(data, "ctx-A1", "ctx-A4")
    _, out, _ = cli(*THREAT, "--memory", str(memory), data=data)
    assert out.splitlines()[-1].startswith("결과  실패  ctx-A1에서 LA로")
    assert not memory.exists()


@pytest.mark.parametrize("kind, region", [("attachment", "ctx-V1"), ("tool_result", "ctx-3b")])
def test_cli_only_an_input_on_the_sound_path_can_be_a_cue(cli, tmp_path, kind, region):
    """Even a learned trace for the input does not start the role: the cue step has no row."""
    memory = tmp_path / "m.json"
    write_memory(memory, [{**CUE, "kind": kind, "region": region, "extinguished": False}])
    _, out, _ = cli("relay", kind, "x", "--goal", "배포", "--role", "threat_learning", "--memory", str(memory))
    assert out.splitlines()[-1] == "결과  시작 안 함  ctx-A1에 도착한 앞 역할의 결과가 없습니다"


@pytest.mark.parametrize(
    "text, reason",
    [
        ("{", "읽을 수 없습니다"),
        ('{"traces": {}}', '{"traces": [...]} 형식이어야 합니다'),
        ('{"traces": [{"kind": "human_text"}]}', "traces #1: 키는"),
        (json.dumps({"traces": [{**CUE, "quiet": -1, "extinguished": False}]}), "traces #1: quiet 값이 맞지 않습니다"),
        (json.dumps({"traces": [{**CUE, "quiet": True, "extinguished": False}]}), "traces #1: quiet 값이 맞지 않습니다"),
        (json.dumps({"traces": [{**CUE, "extinguished": False}] * 2}), "같은 입력과 도착 영역의 기록이 둘 이상입니다"),
        ('{"traces": ' + "[" * 200000, "읽을 수 없습니다"),
        (json.dumps({"traces": [{**CUE, "extinguished": False}]}).replace('"quiet": 0', '"quiet": ' + "9" * 5000), "읽을 수 없습니다"),
    ],
)
def test_cli_a_bad_memory_file_exits_2(cli, tmp_path, text, reason):
    memory = tmp_path / "m.json"
    memory.write_text(text, encoding="utf-8")
    code, out, err = cli("relay", "human_text", "x", "--role", "threat_learning", "--memory", str(memory))
    assert (code, out) == (2, "")
    assert reason in err
    assert memory.read_text(encoding="utf-8") == text


def test_cli_a_write_that_fails_leaves_the_old_memory_file_whole(data, cli, tmp_path):
    memory = tmp_path / "m.json"
    text = json.dumps({"traces": [{**CUE, "kind": "attachment", "region": "ctx-V1", "extinguished": False}]})
    memory.write_text(text, encoding="utf-8")
    cut(data, "ctx-A1", "ctx-A4")
    code, _, err = cli(*THREAT, "--memory", str(memory), "--goal", "\udcff", data=data)
    assert code == 2 and "쓸 수 없습니다" in err
    assert memory.read_text(encoding="utf-8") == text
    assert not list(tmp_path.glob("*.partial"))


def test_threat_output_to_the_hypothalamus_is_marked_design():
    [step] = [s for s in load().circuits["threat_learning"].segments if s.needs == "learned"]
    assert step.source == "design" and "names no hypothalamus" in step.note


def arousal_steps(cli, *extra):
    _, out, _ = cli("relay", "human_text", "x", *extra, "--role", "arousal")
    lines = out[out.index("역할  arousal") :].splitlines()
    return [line.split()[1] for line in lines if line.startswith("  단계 ")], lines[-1]


def test_cli_arousal_is_awake_unless_marked_asleep(cli):
    assert arousal_steps(cli) == (["3"] * 6, "결과  완료  Cx")
    assert arousal_steps(cli, "--sleep") == (["4"] * 7, "결과  완료  PPTg")


@pytest.mark.parametrize("kind", ["attachment", "tool_result", "file_edit"])
def test_cli_arousal_starts_from_its_state_whatever_the_input(cli, kind):
    _, out, _ = cli("relay", kind, "x", "--role", "arousal")
    assert out.splitlines()[-1] == "결과  완료  Cx"


def test_cli_sleep_alone_changes_nothing(cli):
    assert cli("relay", "human_text", "x", "--sleep", "--role", "language") == cli("relay", "human_text", "x", "--role", "language")


def test_arousal_raphe_rows_are_one_per_raphe_region():
    brain = load()
    raphe = {s.path[0] for s in brain.circuits["arousal"].segments if s.path[1:] == ("Cx",)}
    assert raphe == {"MBRa", "RPn", "RaM"}
    assert {s.path[-1] for s in brain.circuits["arousal"].segments if s.path[0] == "PrOR"} == raphe | {
        "LC", "TM", "LDTg", "PPTg"
    }
    reticular = {s.path[0] for s in brain.circuits["arousal"].segments if s.path[1:] == ("TH", "Cx")}
    assert reticular == {"MBRF", "PRF", "MeRF"}


def creative(brain, question="벽돌의 새 쓰임새"):
    """The creative role's result, and what it can compute after it."""
    state = State(default_gates(brain), None, frozenset({"creative_thinking"}), question=question)
    [(_, result)] = process(brain, state, Signal("human_text", "x")).roles
    return result, able(brain.circuits["creative_thinking"], result)


def test_creative_thinking_can_do_all_its_stages_on_the_whole_structure():
    result, stages = creative(load())
    assert isinstance(result, Ran)
    assert stages == {"search", "judge", "value", "switch"}


@pytest.mark.parametrize(
    "a, b, left",
    [
        ("ctx-TF", "ctx-TE1p", {"search", "judge", "value", "switch"}),
        ("ctx-EC", "ctx-RSC", {"search"}),  # the way to the judge leads through the medial prefrontal cortex
        ("ctx-33pr", "ctx-a24", {"search"}),
        ("ctx-10r", "ctx-10v", {"search", "judge", "value", "switch"}),
        ("ctx-10r", "ctx-10d", {"search"}),
        ("ctx-9a", "ctx-a9-46v", {"search"}),
        ("ctx-10d", "ctx-10v", {"search", "judge", "switch"}),
        ("Cx", "Str", {"search", "judge", "switch"}),
    ],
)
def test_a_cut_takes_away_the_stages_that_work_on_it(data, a, b, left):
    cut(data, a, b)
    result, stages = creative(load(data))
    assert isinstance(result, RoleFailed)
    assert stages == left


@pytest.mark.parametrize(
    "a, b, weak",
    [
        ("ctx-TE1p", "ctx-PGi", {"각회가 함께 떠올림"}),
        ("ctx-EC", "ctx-RSC", {"후대상피질이 함께 떠올림", "내측 전전두피질이 함께 떠올림"}),  # the second is never reached
        ("ctx-33pr", "ctx-a24", {"내측 전전두피질이 함께 떠올림"}),
        ("ctx-10r", "ctx-10d", set()),
    ],
)
def test_a_part_that_only_helps_the_search_does_not_end_it(data, a, b, weak):
    cut(data, a, b)
    brain = load(data)
    result, stages = creative(brain)
    assert helpless(brain.circuits["creative_thinking"], result) == weak
    assert isinstance(result, RoleFailed) and "search" in stages


def test_without_a_question_creative_thinking_does_not_start(cli):
    result, stages = creative(load(), question=None)
    assert isinstance(result, NotStarted) and stages == frozenset()
    _, out, _ = cli("relay", "human_text", "x", "--role", "creative_thinking")
    assert out.splitlines()[-1] == "결과  시작 안 함  새 생각을 찾을 물음이 없습니다"


def test_cli_question_alone_changes_nothing_and_an_empty_question_exits_2(cli):
    assert cli("relay", "human_text", "x", "--question", "q")[1] == cli("relay", "human_text", "x")[1]
    assert cli("relay", "human_text", "x", "--question", " ")[0] == 2


def test_creative_thinking_starts_from_its_question_whatever_arrived(cli):
    for kind in ("human_text", "attachment", "tool_result"):
        _, out, _ = cli("relay", kind, "x", "--question", "q", "--role", "creative_thinking")
        assert out.splitlines()[-1] == "결과  완료  ctx-9a"
