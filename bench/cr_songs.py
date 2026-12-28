"""Songs and dances in ABC notation, for the second judge of tunes. They only test: nothing learned from them is in this repository.

The source is MelodyHub (https://huggingface.co/datasets/sander-wood/melodyhub, Wu and others 2024), 261,900 tunes without words or names. It is tagged MIT and
says at its end that it is for research and not for commercial purposes. Two collections in it are left out: The Session asks that its tunes are not used with
language models, and the Dutch one forbids commercial use.
"""

import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1])]

from brain.calc.creative import tune
from tools.build_tunes import known, phrases

LEFT_OUT = {"Meertens Tune Collections", "The Session"}


def read(path: Path) -> list[tune.Tune]:
    found: list[tune.Tune] = []
    with path.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:  # the last line of a part of the file
                break
            if row["task"] == "cataloging" and row["dataset"] not in LEFT_OUT:
                found += phrases(row["input"])
    return known(found)
