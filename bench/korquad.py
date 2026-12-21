"""KorQuAD 1.0 dev, or a sample of train, as a retrieval bench in the KLUE shape
(docs/bench/rrsi_hopfix_criteria.md; train sample: docs/bench/rrsi_nohop_criteria.md).

    python -I bench/korquad.py PATH [--fetch] [--train [--offset N] [--n ARTICLES]]

The data is not in this repository: KorQuAD 1.0 is CC BY-ND 2.0 KR, so neither the raw file nor a
converted copy is committed. `load(path)` reads the raw dev file (`load(path, which="train")`
the raw train file) from `path` (with `fetch`, first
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

Train sample (which="train"; the train file is far larger than dev): the SAMPLE_ARTICLES articles
with the smallest sha256 (hex) of their UTF-8 title, all their paragraphs in one store, built as
above (ids keep the article's index in the train file). Split by rank in that hash order: ranks
0, 2, 4, ... are dev (calibration), 1, 3, 5, ... test; every question is scored either way.

Second train sample (`offset`, docs/bench/rrsi_coord_criteria.md): with offset N the sample is the
SAMPLE_ARTICLES articles at hash ranks N, N+1, ... (0-based; offset SAMPLE2_OFFSET = 280 is ranks
281-560 counted from 1), disjoint from the first sample; dev is the even rank counted from the
sample's start (with an even offset, the same as the even rank in the whole order).

Selection-rule sets (`load(..., which="train", offset, n)`, docs/bench/rrsi_rule_criteria.md):
V_KQ = 100 articles at hash ranks 561-660 (validation, read by the rules) and T_KQ = 280 articles
at ranks 841-1120 (test), each built as the samples above (one store, dev on even rank from the
sample's start, every question scored). T_KQ2 = 300 articles at ranks 1121-1420 (the R1 live
rounds' fresh test set, docs/bench/rrsi_r1_criteria.md), built the same way.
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
TRAIN_SOURCE = ("https://raw.githubusercontent.com/korquad/korquad.github.io/master/dataset/"
                "KorQuAD_v1.0_train.json")
TRAIN_FILE = "KorQuAD_v1.0_train.json"
TRAIN_SHA256 = "40d5115879a701751781df721d901abfa736d8db5f89000f2619433f39bf2dd2"
SAMPLE_ARTICLES = 280
SAMPLE2_OFFSET = 280  # the second train sample: hash ranks 281-560 (docs/bench/rrsi_coord_criteria.md)
# the selection-rule rerun's sets (docs/bench/rrsi_rule_criteria.md): (offset, articles)
V_KQ = (560, 100)   # validation: hash ranks 561-660
T_KQ = (840, 280)   # test: hash ranks 841-1120
T_KQ2 = (1120, 300)  # fresh test of the R1 live rounds: hash ranks 1121-1420 (rrsi_r1_criteria.md)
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


def title_hash(title):
    return hashlib.sha256(title.encode("utf-8")).hexdigest()


def sample_split(titles, n=SAMPLE_ARTICLES, offset=0):
    """{article index: 'dev' | 'test'} for the n articles at ranks offset, offset+1, ... when the
    articles are ordered by the sha256 of the UTF-8 title (ties, impossible for unique titles, to
    the file order); rank 0, 2, ... in the sample dev. offset 0: the n smallest hashes."""
    if len(set(titles)) != len(titles):
        raise ValueError("article titles are not unique")
    if offset < 0 or offset + n > len(titles):
        raise ValueError(f"sample ranks {offset}..{offset + n - 1} outside {len(titles)} articles")
    order = sorted(range(len(titles)), key=lambda i: (title_hash(titles[i]), i))[offset:offset + n]
    return {a: ("dev" if k % 2 == 0 else "test") for k, a in enumerate(order)}


def convert(raw, sample=None, offset=0):
    """(episodes, queries, meta) from the parsed raw file. With `sample` (a number of articles),
    only the train-sample articles (sample_split, from hash rank `offset`), split by their hash
    rank; else every article, split by sorted title (article_split)."""
    arts = raw["data"]
    titles = [a["title"] for a in arts]
    sp = article_split(titles) if sample is None else sample_split(titles, sample, offset)
    episodes, by_text = [], {}
    for d, art in enumerate(arts):
        if d not in sp:
            continue
        for p, para in enumerate(art["paragraphs"]):
            eid = f"{d}:{p}"
            episodes.append({"id": eid, "doc": d, "run": RUN, "text": para["context"],
                             "important": False})
            by_text.setdefault(para["context"], []).append(eid)
    queries = []
    for d, art in enumerate(arts):
        if d not in sp:
            continue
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
    if sample is None:
        src = {"source": SOURCE, "file": FILE, "sha256": SHA256,
               "split": "articles sorted by title, even positions dev, odd test"}
    else:
        src = {"source": TRAIN_SOURCE, "file": TRAIN_FILE, "sha256": TRAIN_SHA256,
               "sample": (f"{sample} articles with the smallest sha256 of the UTF-8 title"
                          if not offset else f"{sample} articles at sha256-of-title ranks "
                          f"{offset + 1}-{offset + sample} (1-based)"),
               "sample_offset": offset,
               "n_file_documents": len(arts),
               "split": "hash rank in the sample, even ranks dev, odd test"}
    meta = {**src, "version": raw.get("version"),
            "licence": "CC BY-ND 2.0 KR (not committed)", "run": RUN, "now": NOW,
            "n_documents": len(sp), "n_episodes": len(episodes), "n_queries": len(queries),
            "n_dev_documents": sum(1 for v in sp.values() if v == "dev"),
            "duplicate_paragraph_groups": sum(1 for v in by_text.values() if len(v) > 1),
            "counts": dict(sorted(counts.items()))}
    return episodes, queries, meta


def fetch(path, source=None):
    """Download `source` (default SOURCE) to `path` (its parent must exist); returns the bytes."""
    with urllib.request.urlopen(source or SOURCE, timeout=300) as r:  # noqa: S310 (fixed https)
        data = r.read()
    Path(path).write_bytes(data)
    return data


def load(path, fetch_missing=False, sha=None, which="dev", offset=0, n=None):
    """(episodes, queries, meta) from the raw file at `path` (a file, or a directory holding
    FILE, or TRAIN_FILE with which="train"), after the sha256 check. which="train" converts the
    train sample (`n` articles, default SAMPLE_ARTICLES, from hash rank `offset`)."""
    if which not in ("dev", "train"):
        raise ValueError(which)
    if (offset or n is not None) and which != "train":
        raise ValueError("offset and n are for the train sample only")
    train = which == "train"
    path = Path(path)
    if path.is_dir():
        path = path / (TRAIN_FILE if train else FILE)
    if not path.exists():
        if not fetch_missing:
            flag = " --train" if train else ""
            raise SystemExit(f"KorQuAD {which} not found at {path}; fetch it with "
                             f"`python -I bench/korquad.py {path.parent} --fetch{flag}` "
                             "(not committed: CC BY-ND)")
        fetch(path, TRAIN_SOURCE if train else SOURCE)
    data = path.read_bytes()
    got, sha = sha256_bytes(data), sha or (TRAIN_SHA256 if train else SHA256)
    if got != sha:
        raise SystemExit(f"{path}: sha256 {got} != {sha}")
    size = (SAMPLE_ARTICLES if n is None else n) if train else None
    return convert(json.loads(data.decode("utf-8")), size, offset)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        raise SystemExit(__doc__.split("\n\n")[1])
    offset = int(argv[argv.index("--offset") + 1]) if "--offset" in argv else 0
    n = int(argv[argv.index("--n") + 1]) if "--n" in argv else None
    _, _, meta = load(argv[0], fetch_missing="--fetch" in argv,
                      which="train" if "--train" in argv else "dev", offset=offset, n=n)
    print("sha256 ok; " + json.dumps(meta, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
