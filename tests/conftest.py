import shutil

import pytest

from brain import DATA_DIR
from brain.__main__ import main


@pytest.fixture
def data(tmp_path):
    """A writable copy of the packaged data directory."""
    copy = tmp_path / "data"
    shutil.copytree(DATA_DIR, copy)
    return copy


@pytest.fixture
def cli(capsys):
    """Run `python -m brain ...` in-process; returns (exit code, stdout, stderr)."""

    def run(*args, data=None):
        argv = (["--data", str(data)] if data else []) + list(args)
        code = main(argv)
        captured = capsys.readouterr()
        return code, captured.out, captured.err

    return run
