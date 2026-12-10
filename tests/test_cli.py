import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def test_tree_prints_root_first_and_indents_children(cli):
    code, out, _ = cli("tree", "--depth", "2")
    lines = out.splitlines()
    assert code == 0
    assert lines[0] == "Br  brain"
    assert lines[1] == "  GM  gray matter"
    assert "    Tel  telencephalon" in lines
    assert all(not line.startswith("      ") for line in lines)


def test_tree_from_a_region(cli):
    code, out, _ = cli("tree", "--root", "sec-primary_visual_cortex_v1")
    assert code == 0
    assert out.splitlines() == ["sec-primary_visual_cortex_v1  Primary Visual Cortex (V1)", "  ctx-V1  V1"]


def test_show_by_id_and_by_name_agree(cli):
    by_id = cli("show", "ctx-V1")
    by_name = cli("show", "V1")
    assert by_id[0] == by_name[0] == 0
    assert by_id[1] == by_name[1]
    assert by_id[1].startswith("ctx-V1  V1\n")


def test_show_prints_chain_connections_networks_and_ports(cli):
    code, out, _ = cli("show", "ctx-4")
    assert code == 0
    assert "상위 (5)\n  sec-somatosensory_and_motor_cortex  Somatosensory and Motor Cortex\n  Cx  cerebral cortex\n" in out
    assert "  Br  brain\n하위 (0)\n" in out
    assert "  file_edit  out  " in out
    assert "  somatomotor  Somatomotor  반구=LR  구획=2" in out


def test_region_added_in_new_files_shows_up_without_code_changes(data, cli):
    (data / "regions" / "manual.toml").write_text(
        '[[region]]\nid = "TestNuc"\nname = "test nucleus"\nparent = "LGd"\nsource = "design"\nlocator = "manual"\n',
        encoding="utf-8",
    )
    (data / "connections" / "manual.toml").write_text(
        '[[connection]]\na = "TestNuc"\nb = "ctx-V1"\ndirected = true\nevidence = "pathway_textbook"\n'
        'species = "human"\nsource = "design"\nlocator = "manual"\n',
        encoding="utf-8",
    )
    (data / "networks" / "manual.toml").write_text(
        '[[membership]]\nnetwork = "visual1"\nregion = "TestNuc"\nhemisphere = "L"\nparcels = 1\n'
        'source = "design"\nlocator = "manual"\n',
        encoding="utf-8",
    )
    code, out, _ = cli("show", "test nucleus", data=data)
    assert code == 0
    chain = [line.split()[0] for line in out.split("상위 (6)\n")[1].split("하위")[0].splitlines()]
    assert out.startswith("TestNuc  test nucleus\n출처  design  manual\n상위 (6)\n")
    assert chain == ["LGd", "DT", "TH", "DiE", "GM", "Br"]
    assert "연결 나감 (1)\n  ctx-V1  V1  근거=pathway_textbook  출처=design\n" in out
    assert "네트워크 (1)\n  visual1  Visual1  반구=L  구획=1\n" in out
    _, v1, _ = cli("show", "ctx-V1", data=data)
    assert "  TestNuc  test nucleus  근거=pathway_textbook  출처=design" in v1.split("연결 들어옴")[1].split("연결 무방향")[0]


def test_show_unknown_or_ambiguous_exits_2_with_candidates(data, cli):
    code, _, err = cli("show", "th")
    assert code == 2
    assert "  TH  thalamus" in err
    (data / "regions" / "manual.toml").write_text(
        '[[region]]\nid = "Twin1"\nname = "twin"\nparent = "TH"\nsource = "design"\nlocator = "m"\n'
        '[[region]]\nid = "Twin2"\nname = "Twin"\nparent = "TH"\nsource = "design"\nlocator = "m"\n',
        encoding="utf-8",
    )
    code, _, err = cli("show", "TWIN", data=data)
    assert code == 2
    assert "Twin1" in err and "Twin2" in err


def test_validate_reports_ok_or_every_error(data, cli):
    code, out, _ = cli("validate", data=data)
    assert code == 0
    assert out.rstrip().endswith("OK")
    (data / "connections" / "bad.toml").write_text(
        '[[connection]]\na = "Ghost"\nb = "TH"\ndirected = false\nevidence = "pathway_textbook"\n'
        'species = "human"\nsource = "design"\n',
        encoding="utf-8",
    )
    code, out, err = cli("validate", data=data)
    assert code == 1
    assert "OK" not in out
    assert "locator" in err


def test_python_m_brain_validate():
    result = subprocess.run(
        [sys.executable, "-m", "brain", "validate"], cwd=REPO, capture_output=True, text=True, encoding="utf-8"
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.rstrip().endswith("OK")
