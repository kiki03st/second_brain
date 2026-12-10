"""Allen Human Brain Atlas structure graph 10 -> brain/data/regions/allen.toml.

Keeps the gray-matter subtree under the root "brain". Drops right-hemisphere nodes with their
subtrees, folds left wrappers that repeat their parent's acronym, and keeps "cerebral cortex"
without its Allen subtree (the Glasser importer fills cortex).
"""

import json
import re
from collections import defaultdict

from emit import DATA, fail, parse_args, write_rows

RAW = "allen_structure_graph_10.json"
ROOT_ID = 4005
GRAY_MATTER_ID = 4006
CORTEX_ID = 4008
RIGHT = re.compile(r",\s*right\b")
LEFT = re.compile(r",\s*left\b")


def select(root: dict) -> list[dict]:
    by_id = {}

    def index(node):
        by_id[node["id"]] = node
        for child in node["children"]:
            index(child)

    index(root)
    rows = []

    def row(node, parent):
        return {
            "id": node["acronym"].replace(" ", "_"),
            "name": LEFT.sub("", node["name"]),
            "parent": parent,
            "source": "allen_hba",
            "locator": f"structure_id={node['id']}",
        }

    def walk(node, parent):
        if RIGHT.search(node["name"]):
            return
        if LEFT.search(node["name"]) and node["acronym"] == by_id[node["parent_structure_id"]]["acronym"]:
            for child in node["children"]:
                walk(child, parent)
            return
        kept = row(node, parent)
        rows.append(kept)
        if node["id"] != CORTEX_ID:
            for child in node["children"]:
                walk(child, kept["id"])

    rows.append(row(by_id[ROOT_ID], None))
    walk(by_id[GRAY_MATTER_ID], rows[0]["id"])
    return rows


def main():
    args = parse_args(DATA / "regions" / "allen.toml")
    graph = json.loads((args.cache / RAW).read_text(encoding="utf-8"))
    rows = select(graph["msg"][0])
    locators = defaultdict(list)
    for r in rows:
        locators[r["id"]].append(r["locator"])
    clashes = {k: v for k, v in locators.items() if len(v) > 1}
    if clashes:
        fail("kept nodes share an acronym:\n" + "\n".join(f"  {k}: {', '.join(v)}" for k, v in clashes.items()))
    write_rows(args.out, "import_allen.py", [RAW], [("region", r) for r in rows])


if __name__ == "__main__":
    main()
