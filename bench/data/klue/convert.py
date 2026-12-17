"""Convert KLUE-MRC v1.1 dev (klue-mrc-v1.1_dev.json) into the bench format
(docs/bench/klue_criteria.md).

    python -I bench/data/klue/convert.py [--check]

Reads klue-mrc-v1.1_dev.json beside this file (checked against its sha256 first), writes
episodes.json, queries.json and meta.json beside it (--check: writes nothing, exits 1 unless the
committed files equal a fresh conversion). Deterministic; standard library only. The raw file is
untrusted data: it is parsed as JSON and its strings are copied, nothing in it is executed.

- One memory store: every paragraph of the dev file is one episode. id "<doc index>:<paragraph
  index>" (positions in the file, from 0), doc = the document index, text = the paragraph's
  context (the title is not added), important false, run 1 (the data has no time).
- Query = one qas item: id = its guid, doc = the document of its paragraph, text = the question,
  now = 2. Kind from question_type: 1 lexical, 2 paraphrase, 3 noanswer. noanswer
  (is_impossible true) keeps no gold: the correct behaviour is to abstain, and its paragraph is
  not gold. Otherwise gold = the paragraph the question was written on.
- Split: stratified by kind, random.Random(7); per kind (in KINDS order) the query ids in file
  order are shuffled, the first half (rounded down) is dev, the rest test.
- Sample: sample_docs() is the seeded (seed 7) sample of 1000 documents the criteria name for a
  run of the full grid that would not fit in 90 minutes; meta.json records it.
"""

import hashlib
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = "klue-mrc-v1.1_dev.json"
SHA256 = "b31bb073e47cdeb19f2f1bae03d916ecabf945140334c75842d6994f700d4f47"
COMMIT = "3efd98708a40ff49251fddde35453f8fbb11f536"
SOURCE = ("https://github.com/KLUE-benchmark/KLUE/blob/" + COMMIT
          + "/klue_benchmark/klue-mrc-v1.1/klue-mrc-v1.1_dev.json")
SEED = 7
SAMPLE_DOCS = 1000
TYPE_KIND = {1: "lexical", 2: "paraphrase", 3: "noanswer"}
KINDS = ("lexical", "paraphrase", "noanswer")
RUN = 1
NOW = 2


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def convert_docs(docs):
    """(episodes, queries) before the split."""
    episodes, queries = [], []
    for d, doc in enumerate(docs):
        for p, para in enumerate(doc["paragraphs"]):
            eid = f"{d}:{p}"
            episodes.append({"id": eid, "doc": d, "run": RUN, "text": para["context"],
                             "important": False})
            for qa in para["qas"]:
                kind = TYPE_KIND[qa["question_type"]]
                if (kind == "noanswer") != bool(qa["is_impossible"]):
                    raise ValueError(f"{qa['guid']}: question_type and is_impossible disagree")
                queries.append({"id": qa["guid"], "doc": d, "kind": kind,
                                "question_type": qa["question_type"], "text": qa["question"],
                                "now": NOW, "gold": [] if kind == "noanswer" else [eid]})
    return episodes, queries


def split(queries, seed=SEED):
    """{query id: 'dev' | 'test'}, stratified by kind."""
    rng = random.Random(seed)
    out = {}
    for kind in KINDS:
        ids = [q["id"] for q in queries if q["kind"] == kind]
        rng.shuffle(ids)
        half = len(ids) // 2
        out.update({i: "dev" for i in ids[:half]})
        out.update({i: "test" for i in ids[half:]})
    return out


def sample_docs(n_docs, k=SAMPLE_DOCS, seed=SEED):
    """The seeded sample of k document indices, sorted."""
    return sorted(random.Random(seed).sample(range(n_docs), k))


def convert(raw):
    """(episodes, queries, meta) from the parsed raw file."""
    docs = raw["data"]
    episodes, queries = convert_docs(docs)
    sp = split(queries)
    queries = [{**{k: q[k] for k in ("id", "doc", "kind", "question_type")}, "split": sp[q["id"]],
                **{k: q[k] for k in ("text", "now", "gold")}} for q in queries]
    counts = {}
    for q in queries:
        key = f"{q['kind']}/{q['split']}"
        counts[key] = counts.get(key, 0) + 1
    sample = sample_docs(len(docs))
    ss = set(sample)
    meta = {
        "source": SOURCE, "commit": COMMIT, "file": RAW, "sha256": SHA256,
        "version": raw.get("version"), "seed": SEED, "licence": "CC BY-SA 4.0",
        "kinds": {str(t): k for t, k in TYPE_KIND.items()},
        "run": RUN, "now": NOW,
        "n_documents": len(docs), "n_episodes": len(episodes), "n_queries": len(queries),
        "counts": dict(sorted(counts.items())),
        "sample": {"seed": SEED, "n_documents": len(sample),
                   "n_episodes": sum(1 for e in episodes if e["doc"] in ss),
                   "n_queries": sum(1 for q in queries if q["doc"] in ss),
                   "documents": sample},
    }
    return episodes, queries, meta


def dump_text(obj):
    return json.dumps(obj, ensure_ascii=False, indent=1) + "\n"


def main(argv=None, here=HERE):
    argv = sys.argv[1:] if argv is None else argv
    raw_path = Path(here) / RAW
    got = sha256(raw_path)
    if got != SHA256:
        raise SystemExit(f"sha256 mismatch: {got} != {SHA256}")
    episodes, queries, meta = convert(json.loads(raw_path.read_text(encoding="utf-8")))
    files = ((episodes, "episodes.json"), (queries, "queries.json"), (meta, "meta.json"))
    if "--check" in argv:
        for obj, n in files:
            if (Path(here) / n).read_text(encoding="utf-8") != dump_text(obj):
                print(f"{n} differs from a fresh conversion")
                return 1
        print("sha256 ok; committed files equal a fresh conversion")
        return 0
    for obj, n in files:
        (Path(here) / n).write_text(dump_text(obj), encoding="utf-8")
    print(f"{meta['n_documents']} documents, {meta['n_episodes']} episodes, "
          f"{meta['n_queries']} queries; " + ", ".join(f"{k} {v}" for k, v in meta["counts"].items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
