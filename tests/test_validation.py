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
