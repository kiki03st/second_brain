"""KorQuAD 1.0 dev as a retrieval bench in the KLUE shape (docs/bench/rrsi_hopfix_criteria.md).

    python -I bench/korquad.py PATH [--fetch]

The data is not in this repository: KorQuAD 1.0 is CC BY-ND 2.0 KR, so neither the raw file nor a
converted copy is committed. `load(path)` reads the raw dev file from `path` (with `fetch`, first
downloads it there from SOURCE when it is absent), checks its sha256 and converts it in memory.
The raw file is untrusted data: it is parsed as JSON and its strings are copied; nothing in it is
executed. Keep it in a directory of its own, outside this checkout.

Conversion (deterministic, standard library only), mirroring bench/data/klue/convert.py:

- One memory store: every paragraph is one episode. id "<article index>:<paragraph index>"
  (positions in the file, from 0), doc = the article index, text = the paragraph's context (the
  title is not added), important false, run 1 (the data has no time).
- Query = one qas item: id = its id, doc = its article, text = the question, now = 2, kind
  "answerable" (KorQuAD 1.0 has no question types and every question has an answer). Gold = the
  paragraph the question was written on, plus any paragraph whose context is the identical
  string (the dev file holds two such groups, 3 and 2 paragraphs, each inside one article; the
  copies cannot be told apart, so either is the right memory).
- Split by article, as calibration needs a dev half that shares no article with the rest: the
  articles sorted by title (titles are unique), alternate halves in that order: positions 0, 2,
  4, ... are dev, 1, 3, 5, ... test. Every query of an article gets its split.
"""

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

SOURCE = ("https://raw.githubusercontent.com/korquad/korquad.github.io/master/dataset/"
          "KorQuAD_v1.0_dev.json")
FILE = "KorQuAD_v1.0_dev.json"
SHA256 = "25ffeb51e6c51ec02c071b60a10188e10005c144110f0d876b26079d80a35bdf"
KIND = "answerable"
RUN = 1
NOW = 2


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def article_split(titles):
    """{article index: 'dev' | 'test'}: sorted by title, alternate halves (even positions dev)."""
    if len(set(titles)) != len(titles):
        raise ValueError("article titles are not unique")
    order = sorted(range(len(titles)), key=lambda i: titles[i])
    return {a: ("dev" if k % 2 == 0 else "test") for k, a in enumerate(order)}


def convert(raw):
    """(episodes, queries, meta) from the parsed raw file."""
    arts = raw["data"]
    sp = article_split([a["title"] for a in arts])
    episodes, by_text = [], {}
    for d, art in enumerate(arts):
        for p, para in enumerate(art["paragraphs"]):
            eid = f"{d}:{p}"
            episodes.append({"id": eid, "doc": d, "run": RUN, "text": para["context"],
                             "important": False})
            by_text.setdefault(para["context"], []).append(eid)
    queries = []
    for d, art in enumerate(arts):
        for para in art["paragraphs"]:
            gold = list(by_text[para["context"]])
            for qa in para["qas"]:
                if not qa.get("answers"):
                    raise ValueError(f"{qa['id']}: no answer")
                queries.append({"id": qa["id"], "doc": d, "kind": KIND, "split": sp[d],
                                "text": qa["question"], "now": NOW, "gold": gold})
    if len({q["id"] for q in queries}) != len(queries):
        raise ValueError("duplicate question ids")
    counts = {}
    for q in queries:
        key = f"{q['kind']}/{q['split']}"
        counts[key] = counts.get(key, 0) + 1
    meta = {"source": SOURCE, "file": FILE, "sha256": SHA256, "version": raw.get("version"),
            "licence": "CC BY-ND 2.0 KR (not committed)", "run": RUN, "now": NOW,
            "split": "articles sorted by title, even positions dev, odd test",
            "n_documents": len(arts), "n_episodes": len(episodes), "n_queries": len(queries),
            "n_dev_documents": sum(1 for v in sp.values() if v == "dev"),
            "duplicate_paragraph_groups": sum(1 for v in by_text.values() if len(v) > 1),
            "counts": dict(sorted(counts.items()))}
    return episodes, queries, meta


def fetch(path):
    """Download SOURCE to `path` (its parent must exist); returns the bytes."""
    with urllib.request.urlopen(SOURCE, timeout=120) as r:  # noqa: S310 (fixed https URL)
        data = r.read()
    Path(path).write_bytes(data)
    return data


def load(path, fetch_missing=False, sha=None):
    """(episodes, queries, meta) from the raw dev file at `path` (a file, or a directory holding
    FILE), after the sha256 check."""
    path = Path(path)
    if path.is_dir():
        path = path / FILE
    if not path.exists():
        if not fetch_missing:
            raise SystemExit(f"KorQuAD dev not found at {path}; fetch it with "
                             f"`python -I bench/korquad.py {path} --fetch` (not committed: CC BY-ND)")
        fetch(path)
    data = path.read_bytes()
    got, sha = sha256_bytes(data), sha or SHA256
    if got != sha:
        raise SystemExit(f"{path}: sha256 {got} != {sha}")
    return convert(json.loads(data.decode("utf-8")))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        raise SystemExit(__doc__.split("\n\n")[1])
    _, _, meta = load(argv[0], fetch_missing="--fetch" in argv)
    print("sha256 ok; " + json.dumps(meta, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
