"""Glasser 2016 HCP-MMP1.0 areas and sections -> brain/data/regions/glasser.toml.

Areas come from the CAB-NP label key (GLASSERLABELNAME, cortex rows 1..360). Sections come from the
`groups` literal in MNE-Python's mne/datasets/utils.py, read with ast and never executed.
"""

import ast
import csv
import re

from emit import DATA, fail, parse_args, write_rows

LABEL_KEY = "cabnp_labelkey.txt"
MNE_UTILS = "mne_datasets_utils.py"
CORTEX_PARENT = "Cx"


def read_areas(path) -> dict[str, int]:
    """Area label -> label-key INDEX of its left-hemisphere row."""
    left: dict[str, int] = {}
    seen: set[str] = set()
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            index = int(row["INDEX"])
            if index > 360:
                continue
            name = row["GLASSERLABELNAME"]
            if not (name[:2] in ("L_", "R_") and name.endswith("_ROI")):
                fail(f"INDEX {index}: unexpected GLASSERLABELNAME {name!r}")
            seen.add(name[2:-4])
            if row["HEMISPHERE"] == "L":
                left[name[2:-4]] = index
    if seen != left.keys():
        fail("areas without a left-hemisphere row: " + ", ".join(sorted(seen - left.keys())))
    return left


def read_groups(path) -> list[tuple[str, tuple[str, ...]]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Assign)
            and [getattr(t, "id", None) for t in node.targets] == ["groups"]
            and isinstance(node.value, ast.Call)
            and getattr(node.value.func, "id", None) == "OrderedDict"
        ):
            return ast.literal_eval(node.value.args[0])
    fail(f"no `groups = OrderedDict([...])` literal in {path}")


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def main():
    args = parse_args(DATA / "regions" / "glasser.toml")
    areas = read_areas(args.cache / LABEL_KEY)
    groups = read_groups(args.cache / MNE_UTILS)
    section_rows, area_rows, placed = [], [], {}
    for n, (section, members) in enumerate(groups):
        real = [a for a in members if a in areas]
        if not real:
            print(f"skipped MNE group {n} {section!r}: {members} are not area labels")
            continue
        if len(real) != len(members):
            fail(f"MNE group {n} {section!r} mixes area labels with unknown names: {members}")
        section_id = f"sec-{slug(section)}"
        section_rows.append(
            {
                "id": section_id,
                "name": section,
                "parent": CORTEX_PARENT,
                "source": "glasser2016",
                "locator": f"mne utils.py groups[{n}]",
            }
        )
        for area in members:
            placed.setdefault(area, []).append(section_id)
            area_rows.append(
                {
                    "id": f"ctx-{area}",
                    "name": area,
                    "parent": section_id,
                    "source": "glasser2016",
                    "locator": f"labelkey INDEX={areas[area]}",
                }
            )
    wrong = {a: placed.get(a, []) for a in areas if len(placed.get(a, [])) != 1}
    if wrong:
        fail("areas not in exactly one section: " + ", ".join(f"{a} {s}" for a, s in wrong.items()))
    print(f"{len(section_rows)} sections, {len(area_rows)} areas")
    rows = []
    for section in section_rows:
        rows.append(("region", section))
        rows += [("region", a) for a in area_rows if a["parent"] == section["id"]]
    write_rows(args.out, "import_glasser.py", [LABEL_KEY, MNE_UTILS], rows)


if __name__ == "__main__":
    main()
