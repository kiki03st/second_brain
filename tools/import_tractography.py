"""Rosen & Halgren 2021 average F_pt connectome -> brain/data/connections/tractography.toml.

The CSV is a 360x360 log10 F_pt matrix with no header and a NaN diagonal. Its order is the "Idx."
column of the xlsx sheet SHEET: 1..180 left hemisphere, 181..360 the same parcels on the right.
Each unordered pair of distinct areas gets the mean of its left-left and right-right values.
"""

import csv
import math
import statistics
import xml.etree.ElementTree as ET
import zipfile

from emit import DATA, fail, parse_args, write_rows

MATRIX = "rosen2021_averageConnectivity_Fpt.csv"
TABLES = "rosen2021_allTables.xlsx"
SHEET = "table 2"
THRESHOLD = -2.0

NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}


def read_sheet(path, sheet: str) -> list[dict[str, str]]:
    """Rows of one sheet as {column letter: cell text}."""
    with zipfile.ZipFile(path) as z:
        workbook = ET.fromstring(z.read("xl/workbook.xml"))
        rel_id = next(
            (s.get(f"{{{NS['r']}}}id") for s in workbook.iterfind("m:sheets/m:sheet", NS) if s.get("name") == sheet),
            None,
        )
        if rel_id is None:
            fail(f"{path.name}: no sheet named {sheet!r}")
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = next(r.get("Target") for r in rels.iterfind("rel:Relationship", NS) if r.get("Id") == rel_id)
        shared = [
            "".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t"))
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iterfind("m:si", NS)
        ]
        rows = []
        for row in ET.fromstring(z.read(f"xl/{target}")).iter(f"{{{NS['m']}}}row"):
            cells = {}
            for c in row.iterfind("m:c", NS):
                v = c.find("m:v", NS)
                if v is not None:
                    cells[c.get("r").rstrip("0123456789")] = shared[int(v.text)] if c.get("t") == "s" else v.text
            rows.append(cells)
        return rows


def parcel_order(rows: list[dict[str, str]]) -> list[str]:
    """Parcel names by Idx. (1..180); the sheet lays Idx./Parcel pairs side by side."""
    header = rows[0]
    idx_columns = [col for col, text in header.items() if text == "Idx."]
    by_idx = {}
    for row in rows[1:]:
        for col in idx_columns:
            parcel_col = chr(ord(col) + 1)
            if col in row:
                if header.get(parcel_col) != "Parcel":
                    fail(f"column {parcel_col} next to Idx. is {header.get(parcel_col)!r}, not Parcel")
                by_idx[int(row[col])] = row[parcel_col]
    if sorted(by_idx) != list(range(1, 181)):
        fail(f"sheet {SHEET!r}: Idx. values are not exactly 1..180")
    return [by_idx[i] for i in range(1, 181)]


def main():
    args = parse_args(DATA / "connections" / "tractography.toml")
    names = parcel_order(read_sheet(args.cache / TABLES, SHEET))
    with open(args.cache / MATRIX, newline="", encoding="utf-8") as f:
        m = [[float(x) for x in row] for row in csv.reader(f)]
    if len(m) != 360 or any(len(row) != 360 for row in m):
        fail(f"{MATRIX}: expected 360x360")
    if not all(math.isnan(m[i][i]) for i in range(360)):
        fail(f"{MATRIX}: diagonal is not all NaN")

    asymmetry = max(abs(m[i][j] - m[j][i]) for i in range(360) for j in range(i + 1, 360))
    if asymmetry:
        print(f"matrix is not symmetric (max |M - M^T| = {asymmetry}); averaging the two triangles")
        m = [[(m[i][j] + m[j][i]) / 2 for j in range(360)] for i in range(360)]
    else:
        print("matrix is symmetric")

    means = {(i, j): (m[i][j] + m[i + 180][j + 180]) / 2 for i in range(180) for j in range(i + 1, 180)}
    values = sorted(means.values())
    q = statistics.quantiles(values, n=100, method="inclusive")
    print(f"{len(values)} pairs; min {values[0]:.3f}, max {values[-1]:.3f}")
    print("percentiles: " + ", ".join(f"p{p} {q[p - 1]:.3f}" for p in (5, 25, 50, 75, 90, 95, 99)))
    for t in [x / 10 for x in range(-30, -14)]:
        kept = sum(v >= t for v in values)
        print(f"  threshold {t:.1f} keeps {kept:5d} pairs ({100 * kept / len(values):.2f}%)")

    rows = []
    for (i, j), mean in means.items():
        if mean < THRESHOLD:
            continue
        (a, ia), (b, ib) = sorted([(f"ctx-{names[i]}", i + 1), (f"ctx-{names[j]}", j + 1)])
        rows.append(
            {
                "a": a,
                "b": b,
                "directed": False,
                "evidence": "tractography_human",
                "species": "human",
                "source": "rosen2021",
                "locator": f"Fpt[{ia},{ib}]",
                "weight": round(mean, 3),
            }
        )
    rows.sort(key=lambda r: (r["a"], r["b"]))
    print(f"THRESHOLD = {THRESHOLD} keeps {len(rows)} of {len(values)} pairs ({100 * len(rows) / len(values):.2f}%)")
    write_rows(args.out, "import_tractography.py", [MATRIX, TABLES], [("connection", r) for r in rows])


if __name__ == "__main__":
    main()
