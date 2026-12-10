import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
CACHE = REPO / ".cache" / "sources"
DATA = REPO / "brain" / "data"

IMPORTERS = {
    "import_allen.py": "regions/allen.toml",
    "import_glasser.py": "regions/glasser.toml",
    "import_cabnp.py": "networks/cabnp.toml",
    "import_tractography.py": "connections/tractography.toml",
}

needs_cache = pytest.mark.skipif(
    not CACHE.is_dir(), reason=f"{CACHE} is missing; run tools/fetch_sources.py to download the raw files"
)


def run_importer(tool, out):
    return subprocess.run(
        [sys.executable, str(REPO / "tools" / tool), "--out", str(out)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )


@needs_cache
@pytest.mark.parametrize("tool, committed", IMPORTERS.items())
def test_importer_reproduces_committed_file(tmp_path, tool, committed):
    out = tmp_path / "out.toml"
    run_importer(tool, out)
    assert out.read_bytes() == (DATA / committed).read_bytes()


@needs_cache
def test_cabnp_importer_lists_unmapped_structures(tmp_path):
    stdout = run_importer("import_cabnp.py", tmp_path / "out.toml").stdout
    unmapped = {line.split()[1] for line in stdout.splitlines() if line.startswith("unmapped:")}
    assert unmapped == {"Brainstem", "Diencephalon"}
