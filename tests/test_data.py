from brain import load


def test_packaged_data_has_one_root_that_every_region_reaches():
    brain = load()
    roots = [r.id for r in brain.regions.values() if r.parent is None]
    assert roots == ["Br"]
    for region in brain.regions.values():
        seen = set()
        node = region
        while node.parent is not None:
            assert node.id not in seen
            seen.add(node.id)
            node = brain.regions[node.parent]
        assert node.id == "Br"


def test_importer_contract_counts():
    brain = load()
    assert sum(rid.startswith("ctx-") for rid in brain.regions) == 180
    assert sum(rid.startswith("sec-") for rid in brain.regions) == 22
    assert len(brain.networks) == 12


def test_every_glasser_area_sits_in_a_section_under_cortex():
    brain = load()
    for rid, region in brain.regions.items():
        if rid.startswith("ctx-"):
            section = brain.regions[region.parent]
            assert section.id.startswith("sec-")
            assert section.parent == "Cx"


def test_ports_map_inputs_to_thalamic_relays_and_outputs_to_motor_cortex():
    brain = load()
    assert brain.ports["human_text"].regions == ("MG",)
    assert brain.ports["attachment"].regions == ("LGd",)
    assert brain.ports["tool_result"].regions == ("VPL",)
    for port in ("file_edit", "mcp_use", "skill_use"):
        assert brain.ports[port].direction == "out"
        assert brain.ports[port].regions == ("ctx-4",)


def test_relay_nuclei_sit_inside_the_thalamus_and_are_not_the_thalamus():
    brain = load()
    assert brain.relays
    for r in brain.relays:
        assert r.region != "TH"
        node = brain.regions[r.region].parent
        while node is not None and node != "TH":
            node = brain.regions[node].parent
        assert node == "TH", r.region
