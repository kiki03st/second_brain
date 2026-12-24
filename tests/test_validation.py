import pytest

from brain import ValidationError, load


def write(data, rel, text):
    path = data / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def errors_of(data) -> list[str]:
    with pytest.raises(ValidationError) as info:
        load(data)
    return info.value.errors


def connection(a, b, directed="false", evidence="pathway_textbook", source="openstax_ap2e"):
    return f"""
[[connection]]
a = "{a}"
b = "{b}"
directed = {directed}
evidence = "{evidence}"
species = "human"
source = "{source}"
locator = "test"
"""


def region(id, parent, source="design"):
    return f"""
[[region]]
id = "{id}"
name = "{id} name"
parent = "{parent}"
source = "{source}"
locator = "test"
"""


def test_connection_to_missing_region_fails_and_names_it(data):
    write(data, "connections/extra.toml", connection("TH", "NoSuchRegion"))
    errors = errors_of(data)
    assert len(errors) == 1
    assert "NoSuchRegion" in errors[0]
    assert "connections/extra.toml" in errors[0]


def test_directed_tractography_fails(data):
    write(data, "connections/extra.toml", connection("ctx-V1", "ctx-V2", directed="true", evidence="tractography_human"))
    [error] = errors_of(data)
    assert "tractography_human" in error


def test_directed_textbook_pathway_loads(data):
    write(data, "connections/extra.toml", connection("ctx-V1", "ctx-V2", directed="true"))
    assert any(c.directed and c.b == "ctx-V2" for c in load(data).connections)


def test_unknown_evidence_kind_fails(data):
    write(data, "connections/extra.toml", connection("ctx-V1", "ctx-V2", evidence="rumor"))
    [error] = errors_of(data)
    assert "rumor" in error


def test_self_connection_fails(data):
    write(data, "connections/extra.toml", connection("TH", "TH"))
    [error] = errors_of(data)
    assert "TH" in error


def test_unknown_source_fails(data):
    write(data, "regions/manual.toml", region("X1", "TH", source="hearsay"))
    [error] = errors_of(data)
    assert "hearsay" in error


def test_parent_cycle_fails(data):
    write(data, "regions/manual.toml", region("X1", "X2") + region("X2", "X1"))
    [error] = errors_of(data)
    assert "X1" in error and "X2" in error


def test_unknown_parent_fails(data):
    write(data, "regions/manual.toml", region("X1", "Nowhere"))
    [error] = errors_of(data)
    assert "Nowhere" in error


def test_second_root_fails(data):
    write(data, "regions/manual.toml", '[[region]]\nid = "X1"\nname = "x"\nsource = "design"\nlocator = "test"\n')
    [error] = errors_of(data)
    assert "X1" in error and "Br" in error


@pytest.mark.parametrize(
    "rel, text, dup",
    [
        ("regions/manual.toml", region("TH", "Br"), "TH"),
        ("networks/manual.toml", '[[network]]\nid = "default"\nname = "d"\nsource = "design"\nlocator = "t"\n', "default"),
        ("interface.toml", '[[port]]\nid = "human_text"\ndirection = "in"\nregions = ["TH"]\nsource = "design"\nnote = "n"\n', "human_text"),
    ],
)
def test_duplicate_id_fails(data, rel, text, dup):
    with open(data / rel, "a", encoding="utf-8") as f:
        f.write(text)
    [error] = errors_of(data)
    assert dup in error


def test_duplicate_source_id_fails(data):
    with open(data / "sources.toml", "a", encoding="utf-8") as f:
        f.write('\n[[source]]\nid = "design"\ncitation = "again"\n')
    [error] = errors_of(data)
    assert "design" in error


def test_all_errors_are_reported_in_one_run(data):
    write(
        data,
        "connections/extra.toml",
        connection("TH", "Ghost1")
        + connection("Ghost2", "TH")
        + connection("ctx-V1", "ctx-V2", directed="true", evidence="tractography_human"),
    )
    write(
        data,
        "networks/manual.toml",
        '[[membership]]\nnetwork = "nonet"\nregion = "Ghost3"\nhemisphere = "both"\nparcels = 1\nsource = "design"\nlocator = "t"\n',
    )
    write(data, "regions/manual.toml", region("X1", "TH").replace('locator = "test"', 'colour = "red"'))
    write(data, "interface.toml", '[[port]]\nid = "p"\ndirection = "sideways"\nregions = ["Ghost4"]\nsource = "design"\nnote = "n"\n')
    errors = "\n".join(errors_of(data))
    for expected in ("Ghost1", "Ghost2", "tractography_human", "nonet", "Ghost3", "both", "locator", "colour", "sideways", "Ghost4"):
        assert expected in errors


def test_loads_without_interface(data):
    (data / "interface.toml").unlink()
    brain = load(data)
    assert brain.ports == {}
    assert "ctx-4" in brain.regions


def test_loads_without_textbook_connections(data):
    (data / "connections" / "textbook.toml").unlink(missing_ok=True)
    brain = load(data)
    assert all(c.evidence != "pathway_textbook" for c in brain.connections)


def relay_row(input, region, target, gate="open", source="design"):
    return f"""
[[relay]]
input = "{input}"
region = "{region}"
target = "{target}"
gate = "{gate}"
source = "{source}"
note = "test"
"""


@pytest.mark.parametrize(
    "row, expected",
    [
        (relay_row("x", "Ghost", "MG"), "Ghost"),
        (relay_row("x", "IC", "Ghost"), "Ghost"),
        (relay_row("x", "IC", "MG", gate="ajar"), "ajar"),
        (relay_row("x", "IC", "MG", source="hearsay"), "hearsay"),
        (relay_row("human_text", "IC", "MG"), "human_text"),
        (relay_row("x", "MG", "ctx-A1"), "MG"),
    ],
)
def test_bad_relay_row_fails(data, row, expected):
    with open(data / "roles" / "sensory_relay.toml", "a", encoding="utf-8") as f:
        f.write(row)
    [error] = errors_of(data)
    assert expected in error
    assert "roles/sensory_relay.toml" in error


def test_loads_without_relay_roles(data):
    (data / "roles" / "sensory_relay.toml").unlink()
    assert load(data).relays == ()


ATTENTION = "roles/attention.toml"
MATCH_ROW = '[[match]]\nrule = "substring_casefold"\nsource = "design"\nnote = "test"\n'


def route_row(*path, source="design"):
    regions = ", ".join(f'"{r}"' for r in path)
    return f'\n[[route]]\npath = [{regions}]\nsource = "{source}"\nnote = "test"\n'


@pytest.mark.parametrize(
    "row, expected",
    [
        (route_row("ctx-A1"), "at least 2"),
        (route_row("ctx-IPS1", "Ghost"), "Ghost"),
        (route_row("ctx-DVT", "ctx-V2", "ctx-DVT"), "repeats ctx-DVT"),
        (route_row("ctx-MIP", "ctx-DVT", "ctx-V1"), "already ends at 'ctx-V1'"),
        (route_row("ctx-1", "ctx-3b", source="hearsay"), "hearsay"),
        ("\n" + MATCH_ROW, "only one [[match]]"),
    ],
)
def test_bad_attention_row_fails(data, row, expected):
    with open(data / ATTENTION, "a", encoding="utf-8") as f:
        f.write(row)
    [error] = errors_of(data)
    assert expected in error
    assert ATTENTION in error


def test_unknown_match_rule_fails(data):
    path = data / ATTENTION
    path.write_text(path.read_text(encoding="utf-8").replace('"substring_casefold"', '"sounds_like"'), encoding="utf-8")
    [error] = errors_of(data)
    assert "sounds_like" in error and "substring_casefold" in error


def test_attention_routes_need_a_match_row(data):
    path = data / ATTENTION
    text = path.read_text(encoding="utf-8")
    path.write_text(text[: text.index("[[match]]")], encoding="utf-8")
    [error] = errors_of(data)
    assert ATTENTION in error and "[[match]]" in error


def test_loads_without_attention_roles(data):
    (data / ATTENTION).unlink()
    brain = load(data)
    assert brain.attention_routes == ()
    assert brain.attention_match is None


PROBE = "roles/probe.toml"
PROBE_ROLE = '[role]\nid = "probe"\nlabel = "probe"\nstatus = "모형"\nsource = "brain_roles"\nlocator = "감각 처리"\n'
PROBE_SEGMENTS = (
    '\n[[segment]]\nstep = 1\nlabel = "first"\npath = ["ctx-V1", "ctx-V4"]\nsource = "brain_roles"\nlocator = "감각 처리 2"\n'
    '\n[[segment]]\nstep = 2\nlabel = "second"\npath = ["ctx-V4", "ctx-LO1"]\nsource = "design"\n'
)
PROBE_OMITTED = '\n[[omitted]]\nstep = 2\nreason = "test"\nsource = "design"\n'
PROBE_TEXT = PROBE_ROLE + PROBE_SEGMENTS + PROBE_OMITTED


def test_circuit_role_file_loads_in_file_name_order(data):
    write(data, PROBE, PROBE_TEXT)
    brain = load(data)
    assert list(brain.circuits) == sorted(brain.circuits) and "probe" in brain.circuits
    probe = brain.circuits["probe"]
    assert [s.path for s in probe.segments] == [("ctx-V1", "ctx-V4"), ("ctx-V4", "ctx-LO1")]
    assert [o.reason for o in probe.omitted] == ["test"]


@pytest.mark.parametrize(
    "old, new, expected",
    [
        ('status = "모형"\n', 'status = "모형"\ncolour = "red"\n', "unknown key 'colour'"),
        ('status = "모형"\n', 'status = "모형"\nsegments = []\n', "unknown key 'segments'"),
        (PROBE_OMITTED, PROBE_OMITTED + "\n[[step]]\nx = 1\n", "unexpected table 'step'"),
        (PROBE_ROLE, "", "expected one [role] table"),
        ('id = "probe"', 'id = "other"', "must equal the file name 'probe'"),
        (PROBE_SEGMENTS, "", "at least one [[segment]]"),
        ('path = ["ctx-V4", "ctx-LO1"]', "path = []", "at least 1 region"),
        ('"ctx-LO1"', '"Ghost"', "'Ghost' is not a region"),
        ('"ctx-V4", "ctx-LO1"]', '"ctx-V4", "ctx-LO1", "ctx-V4"]', "repeats ctx-V4"),
        ('source = "design"\n\n[[omitted]]', 'source = "openstax_ap2e"\n\n[[omitted]]', "is not one of brain_roles, design"),
        ('locator = "감각 처리 2"\n', "", "'brain_roles' needs a locator"),
        ('locator = "감각 처리 2"\n', 'locator = " "\n', "'brain_roles' needs a locator"),
        ('path = ["ctx-V4", "ctx-LO1"]', 'path = ["ctx-V2", "ctx-LO1"]', "starts at 'ctx-V2'"),
        ('status = "모형"', 'status = ""', "empty status"),
        ("step = 2\nreason", "step = 0\nreason", "step must be 1 or more"),
        ('path = ["ctx-V4", "ctx-LO1"]', 'path = ["ctx-V4", "ctx-LO1"]\nafter_step = 9', "after_step 9 is not the step of an earlier segment"),
        ('path = ["ctx-V4", "ctx-LO1"]', 'path = ["ctx-V4", "ctx-LO1"]\nneeds = "angry"', "needs 'angry' is not one of"),
    ],
)
def test_bad_circuit_role_fails(data, old, new, expected):
    assert old in PROBE_TEXT
    write(data, PROBE, PROBE_TEXT.replace(old, new, 1))
    [error] = errors_of(data)
    assert expected in error
    assert PROBE in error


def test_circuit_rows_need_the_brain_roles_source_registered(data):
    path = data / "sources.toml"
    text = path.read_text(encoding="utf-8")
    path.write_text(text[: text.index('[[source]]\nid = "brain_roles"')], encoding="utf-8")
    errors = errors_of(data)
    assert errors and all("unknown source 'brain_roles'" in e for e in errors)


def test_loads_without_circuit_roles(data):
    for name in load(data).circuits:
        (data / "roles" / f"{name}.toml").unlink()
    assert load(data).circuits == {}


def test_circuit_trigger_rule_must_be_known(data):
    path = data / "roles" / "reorienting.toml"
    path.write_text(path.read_text(encoding="utf-8").replace("urgent_and_not_enhanced", "whenever"), encoding="utf-8")
    assert any("rule 'whenever' is not one of" in e for e in errors_of(data))


def test_circuit_has_at_most_one_trigger(data):
    with open(data / "roles" / "reorienting.toml", "a", encoding="utf-8") as f:
        f.write('\n[[trigger]]\nrule = "urgent_and_not_enhanced"\nsource = "design"\n')
    assert any("at most one [[trigger]]" in e for e in errors_of(data))


def test_circuit_stages_load(data):
    write(data, PROBE, PROBE_TEXT + '\n[[stage]]\nstep = 2\ndoes = "judge"\nsource = "design"\n')
    [stage] = load(data).circuits["probe"].stages
    assert (stage.step, stage.does) == (2, "judge")


@pytest.mark.parametrize(
    "rows, expected",
    [
        ([(2, "dream")], "does 'dream' is not one of judge, search, switch, value"),
        ([(3, "judge")], "step 3 is not the step of a segment"),
        ([(1, "judge"), (2, "judge")], "more than one [[stage]] does 'judge'"),
    ],
)
def test_bad_circuit_stage_fails(data, rows, expected):
    stages = "".join(f'\n[[stage]]\nstep = {step}\ndoes = "{does}"\nsource = "design"\n' for step, does in rows)
    write(data, PROBE, PROBE_TEXT + stages)
    [error] = errors_of(data)
    assert expected in error and PROBE in error


SEARCH = '\n[[stage]]\nstep = 1\ndoes = "search"\nsource = "design"\n'
HELPED = PROBE_TEXT.replace('step = 2\nlabel = "second"', 'step = 1\nlabel = "second"\nhelps = true') + SEARCH
READING = '\n[[reading]]\nid = "less"\nlabel = "less"\nfewer = ["second"]\nshare = 0.5\nsource = "design"\n'


def test_circuit_readings_load(data):
    write(data, PROBE, HELPED + READING + READING.replace("less", "plain").replace("fewer", "plainer").replace("share = 0.5\n", ""))
    probe = load(data).circuits["probe"]
    assert [s.helps for s in probe.segments] == [False, True]
    assert [(r.id, r.fewer, r.plainer, r.share) for r in probe.readings] == [("less", ("second",), (), 0.5), ("plain", (), ("second",), 0.0)]


@pytest.mark.parametrize(
    "text, expected",
    [
        (HELPED, "a segment helps, but no [[reading]] says what is lost without it"),
        (HELPED + READING.replace('"second"', '"first"'), "must name every segment that helps once: second"),
        (HELPED + READING.replace("source", 'plainer = ["second"]\nsource'), "must name every segment that helps once: second"),
        (PROBE_TEXT + READING.replace('fewer = ["second"]\nshare = 0.5\n', ""), "says what is lost without a segment that helps, but none does"),
        (HELPED + READING.replace("share = 0.5\n", ""), "share must lie between 0 and 1 with fewer"),
        (HELPED + READING.replace("0.5", "1.0"), "share must lie between 0 and 1 with fewer"),
        (HELPED + READING.replace("fewer", "plainer"), "be left out without it, got 0.5"),
        (HELPED + READING + READING.replace('label = "less"', 'label = "other"'), "more than one [[reading]] has the id 'less'"),
        (HELPED + READING + READING.replace('id = "less"', 'id = "other"'), "more than one [[reading]] has the label 'less'"),
        (HELPED + READING.replace('id = "less"', 'id = " "'), "empty id"),
        (HELPED + READING.replace('label = "less"', 'label = ""'), "empty label"),
        (HELPED.replace('label = "first"', 'label = "second"') + READING, "another segment is called 'second', too"),
        (HELPED.replace(SEARCH, "") + READING, "helps belongs to the step that searches"),
        (HELPED.replace(SEARCH, SEARCH.replace("search", "judge")) + READING, "helps belongs to the step that searches"),
        (HELPED + READING.replace('"design"', '"brain_roles"'), "source 'brain_roles' needs a locator"),
    ],
)
def test_bad_circuit_reading_fails(data, text, expected):
    write(data, PROBE, text)
    [error] = errors_of(data)
    assert expected in error and PROBE in error


def test_a_step_needs_a_segment_that_does_more_than_help(data):
    write(data, PROBE, HELPED.replace('label = "first"', 'label = "first"\nhelps = true') + READING.replace('["second"]', '["first", "second"]'))
    errors = errors_of(data)
    assert len(errors) == 2 and all("next to a segment that does not only help" in e for e in errors)


def test_an_entry_segment_may_start_anywhere(data):
    assert set(load(data).circuits["working_memory"].segments[1].path) == {"ctx-45"}
    path = data / "roles" / "working_memory.toml"
    path.write_text(path.read_text(encoding="utf-8").replace("entry = true\n", ""), encoding="utf-8")
    assert any("which no earlier segment reaches" in e for e in errors_of(data))
