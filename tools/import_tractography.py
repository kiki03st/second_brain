"""Rosen & Halgren 2021 average F_pt connectome -> brain/data/connections/tractography.toml.

The CSV is a 360x360 log10 F_pt matrix with no header and a NaN diagonal. Its rows are in the original
HCP-MMP1.0 parcel order, 1..180 left hemisphere and 181..360 the same parcels on the right. That order
is rows 1..360 of the CAB-NP label key, which equals `originalParcelIDs` in the dataset's
parcelOrder_and_networkAssignment.mat. The dataset's allTables.xlsx labels its rows in a different,
network-sorted order and must not be used to name the CSV rows: under that order connection strength
is unrelated to distance and V1's strongest partner is MST instead of V2.
Each unordered pair of distinct areas gets the mean of its left-left and right-right values.
"""

import csv
import math
import statistics

from emit import DATA, fail, parse_args, write_rows

MATRIX = "rosen2021_averageConnectivity_Fpt.csv"
LABEL_KEY = "cabnp_labelkey.txt"
THRESHOLD = -2.0


def parcel_order(path) -> list[str]:
    """Area labels of matrix rows 1..180; rows 181..360 must be the same areas on the right."""
    with open(path, newline="", encoding="utf-8") as f:
        labels = [row["GLASSERLABELNAME"].removesuffix("_ROI") for row in csv.DictReader(f, delimiter="\t")][:360]
    left, right = labels[:180], labels[180:]
    if [x.removeprefix("L_") for x in left] != [x.removeprefix("R_") for x in right] or not left[0].startswith("L_"):
        fail(f"{path.name}: rows 1..360 are not 180 left areas followed by the same 180 on the right")
    return [x.removeprefix("L_") for x in left]


def main():
    args = parse_args(DATA / "connections" / "tractography.toml")
    names = parcel_order(args.cache / LABEL_KEY)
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

    v1 = names.index("V1")
    strongest = max((j for j in range(180) if j != v1), key=lambda j: m[v1][j])
    if names[strongest] != "V2":
        fail(f"row order check failed: V1's strongest partner is {names[strongest]}, expected V2")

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
    write_rows(args.out, "import_tractography.py", [MATRIX, LABEL_KEY], [("connection", r) for r in rows])


if __name__ == "__main__":
    main()
