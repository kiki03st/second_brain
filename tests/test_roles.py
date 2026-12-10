import re
from pathlib import Path

import pytest

from brain import load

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
