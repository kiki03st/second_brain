"""Cole-Anticevic network partition label key -> brain/data/networks/cabnp.toml.

Parcels are grouped by (place, network), one membership row per group. A cortex place is a Glasser
area; a subcortex place is a structure, whose region comes from STRUCTURE_REGION. Cortex area H and the
subcortex Hippocampus share region ctx-H but stay separate rows.
"""

import csv
from collections import defaultdict

from emit import DATA, fail, parse_args, write_rows

LABEL_KEY = "cabnp_labelkey.txt"

STRUCTURE_REGION = {
    "Accumbens": "Acb",
    "Amygdala": "Amg",
    "Caudate": "Cd",
    "Putamen": "Pu",
    "Pallidum": "GP",
    "Thalamus": "TH",
    "Cerebellum": "Cb",
    "Hippocampus": "ctx-H",
    "Brainstem": None,
    "Diencephalon": None,
}
"""CAB-NP subcortical structure -> region id. None: no one-to-one Allen structure, so no rows."""


def network_id(name: str) -> str:
    return name.lower().replace("-", "_")


def main():
    args = parse_args(DATA / "networks" / "cabnp.toml")
    with open(args.cache / LABEL_KEY, newline="", encoding="utf-8") as f:
        parcels = list(csv.DictReader(f, delimiter="\t"))

    networks = {}
    for p in parcels:
        networks.setdefault(network_id(p["NETWORK"]), (int(p["NETWORKKEY"]), p["NETWORK"]))

    groups = defaultdict(lambda: (set(), []))
    unmapped = defaultdict(int)
    for p in parcels:
        index, side, net = int(p["INDEX"]), p["HEMISPHERE"], network_id(p["NETWORK"])
        if index <= 360:
            place = region = "ctx-" + p["GLASSERLABELNAME"][2:-4]
        else:
            token, structure = p["LABEL"].split("_", 1)[1].split("-", 1)
            if token != side:
                fail(f"INDEX {index}: LABEL side {token!r} disagrees with HEMISPHERE {side!r}")
            if structure not in STRUCTURE_REGION:
                fail(f"INDEX {index}: structure {structure!r} is not in STRUCTURE_REGION")
            place, region = structure, STRUCTURE_REGION[structure]
            if region is None:
                unmapped[(structure, net)] += 1
                continue
        sides, indices = groups[(place, region, net)]
        sides.add(side)
        indices.append(index)

    rank = {nid: key for nid, (key, _) in networks.items()}
    memberships = []
    for (_, region, net), (sides, indices) in sorted(groups.items(), key=lambda g: (rank[g[0][2]], g[1][1][0])):
        both = "LR" in sides or {"L", "R"} <= sides
        memberships.append(
            {
                "network": net,
                "region": region,
                "hemisphere": "LR" if both else sides.pop(),
                "parcels": len(indices),
                "source": "cabnp",
                "locator": "INDEX=" + ",".join(map(str, indices)),
            }
        )
    for (structure, net), count in sorted(unmapped.items(), key=lambda u: (u[0][0], rank[u[0][1]])):
        print(f"unmapped: {structure}  {net}  parcels={count}")
    rows = [
        ("network", {"id": nid, "name": name, "source": "cabnp", "locator": f"NETWORKKEY={key}"})
        for nid, (key, name) in sorted(networks.items(), key=lambda n: n[1][0])
    ]
    rows += [("membership", m) for m in memberships]
    write_rows(args.out, "import_cabnp.py", [LABEL_KEY], rows)


if __name__ == "__main__":
    main()
