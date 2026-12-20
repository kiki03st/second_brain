"""Ko-RealtimeQA (policy news, months 2026-06 to 2026-11) as a retrieval bench in the KLUE shape
(docs/bench/rrsi_newdist_criteria.md).

    python -I bench/realtimeqa.py PATH [--months 2026-06,2026-07,2026-08]
                                            # sha256 check and counts; PATH: release/ or repo root

The data is not in this repository: neither the files nor a converted copy is committed. Source:
github.com/UpstageAI/Ko-RealtimeQA (commit f8f46b5), articles from korea.kr (KOGL type 1),
released under CC BY 4.0. Only `<yyyymm>_source.jsonl` (articles) and `<yyyymm>_qa_public.jsonl`
(questions, answers blanked) of each month are read, as JSON lines; the answer file and the
retrieval file are never opened. The files are untrusted data: they are parsed as JSON and their
strings are copied; nothing in them is executed. Every file's sha256 is checked before any is
parsed.

Conversion (deterministic, standard library only), mirroring bench/korquad.py:

- One memory per article: id = the article id, doc = its position (months in order, file
  order), text = title, a newline, the article text (no date: no timestamps), important false,
  run 1.
- Query = the question with the same id as its article (one per article): text = the question,
  now = 2. The HELD_OUT(n) = ceil(n / 3) articles with the smallest sha256 (hex) of their UTF-8 id
  are left out of the store; their questions are kind "noanswer" (gold empty). The other
  questions are kind "answerable", gold = their own article.
- Split: the questions ranked by sha256 of the id over all articles; even ranks (0, 2, ...) dev
  (calibration), odd test. Every question is scored either way.

Month subsets (`load(path, months=...)`, docs/bench/rrsi_rule_criteria.md): MONTHS_V (2026-06
to 2026-08, V_rt, validation) and MONTHS_T (2026-09 to 2026-11, T_rt, test), each built as above
over its own months only (its own ceil third held out, its own hash-rank split); only those
months' files are read and checked.
"""

import hashlib
import json
import math
import sys
from pathlib import Path

REPO = "github.com/UpstageAI/Ko-RealtimeQA"
REPO_COMMIT = "f8f46b5"
# month -> (source sha256, qa_public sha256), docs/bench/rrsi_newdist_criteria.md
SHA256 = {
    "2026-06": ("08e4ac74bd4704b897e9c562f41d8c45d3b0f8524f03644d0048ae82d58ad640",
                "a02364128ead3c761b9cc5015018bc57b3e31d389647c5c43c646b49320b535c"),
    "2026-07": ("0ae6ea45b119ca4e4589d227578c6559236e3374551fa3a30ac907a0e5f3d8e9",
                "a7c634cc86850b5ed433db2ec49653edc5af89950dcdefaf72d97e7e7bb00199"),
    "2026-08": ("35d38cfe346590a65ca23e0166529d3b5eec42f1d65e5fe829d44ea90f07f383",
                "123ccc387ae749769badd1d18d1bd70cc41978324af24fd1b59892ae98007cb5"),
    "2026-09": ("1d36378a2a43d283f4eb2bb637652a3c169079a8c39dfa83ff6260c24ca4ee74",
                "8018592ef71c2d0ad2013a145d028ca24b9312dcd8919f99476014abe0e538bc"),
    "2026-10": ("85e561e97467e603276de8dad572b4c08cd354695c10bf15c0372a4fd82245a1",
                "270714b49abb9abd83ece07e8ce61dba5130de3a98bb70973255c5dcb67a042c"),
    "2026-11": ("c77d8fad2fb2727d5a6ea5cfda6d8f9017c168621b3b363db0ddd5a390b175c6",
                "99d6f56aac8676907eeb653c9a4ba4497574bf283ae1fc327cac651a2964f297"),
}
N_ARTICLES = 1478
N_HELD_OUT = 493
# articles per month (docs/bench/rrsi_newdist.md); a month subset must have exactly these
N_PER_MONTH = {"2026-06": 256, "2026-07": 272, "2026-08": 242, "2026-09": 251, "2026-10": 227,
               "2026-11": 230}
# the selection-rule rerun's sets (docs/bench/rrsi_rule_criteria.md)
MONTHS_V = ("2026-06", "2026-07", "2026-08")   # V_rt, validation
MONTHS_T = ("2026-09", "2026-10", "2026-11")   # T_rt, test
RUN = 1
NOW = 2
LICENCE = ("CC BY 4.0 (Ko-RealtimeQA, Upstage; articles: korea.kr, KOGL type 1); not committed")


def sha256_hex(b):
    return hashlib.sha256(b).hexdigest()


def id_hash(i):
    return sha256_hex(i.encode("utf-8"))


def held_out(n):
    """How many articles leave the store: the smallest third, rounded up (493 of 1478)."""
    return math.ceil(n / 3)


def files(month):
    """(source, qa_public) file names of `month` ("2026-06" -> 202606_...)."""
    p = month.replace("-", "")
    return f"{p}_source.jsonl", f"{p}_qa_public.jsonl"


def release_dir(path):
    """The release directory: `path` itself, or `path`/release when that holds the months."""
    path = Path(path)
    return path / "release" if (path / "release").is_dir() else path


def read_checked(path, sha=None, months=None):
    """{month: (source bytes, qa_public bytes)} after every file's sha256 check (`sha`: the
    table, default SHA256; `months`: only these, in this order, default every month of the
    table). Nothing is parsed before all files pass."""
    rel, sha = release_dir(path), sha or SHA256
    months = list(sha) if months is None else list(months)
    unknown = [m for m in months if m not in sha]
    if unknown or len(set(months)) != len(months):
        raise ValueError(f"months {months}: unknown or repeated")
    out = {}
    for month in months:
        s_sha, q_sha = sha[month]
        got = []
        for name, want in zip(files(month), (s_sha, q_sha)):
            f = rel / month / name
            if not f.is_file():
                raise SystemExit(f"Ko-RealtimeQA file missing: {f}")
            b = f.read_bytes()
            if sha256_hex(b) != want:
                raise SystemExit(f"{f}: sha256 {sha256_hex(b)} != {want}")
            got.append(b)
        out[month] = tuple(got)
    return out


def jsonl(b):
    return [json.loads(line) for line in b.decode("utf-8").splitlines() if line.strip()]


def convert(months):
    """(episodes, queries, meta) from {month: (source rows, question rows)} (parsed, in month
    order)."""
    arts, quest = [], {}
    for month, (src, qa) in months.items():
        arts += [(month, a) for a in src]
        ids = [a["id"] for a in src]
        if sorted(ids) != sorted(q["id"] for q in qa):
            raise ValueError(f"{month}: question ids differ from article ids")
        for q in qa:
            quest[q["id"]] = q
    ids = [a["id"] for _, a in arts]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate article ids")
    order = sorted(ids, key=id_hash)
    rank = {i: k for k, i in enumerate(order)}
    out = set(order[:held_out(len(ids))])
    episodes, queries = [], []
    for d, (_, a) in enumerate(arts):
        if a["id"] not in out:
            episodes.append({"id": a["id"], "doc": d, "run": RUN,
                             "text": a["title"] + "\n" + a["text"], "important": False})
    for d, (_, a) in enumerate(arts):
        q = quest[a["id"]]
        noans = a["id"] in out
        queries.append({"id": q["id"], "doc": d, "kind": "noanswer" if noans else "answerable",
                        "split": "dev" if rank[q["id"]] % 2 == 0 else "test",
                        "text": q["question"], "now": NOW, "gold": [] if noans else [a["id"]]})
    counts = {}
    for q in queries:
        key = f"{q['kind']}/{q['split']}"
        counts[key] = counts.get(key, 0) + 1
    meta = {"source": REPO, "commit": REPO_COMMIT, "months": list(months),
            "licence": LICENCE, "run": RUN, "now": NOW,
            "n_articles": len(ids), "n_episodes": len(episodes), "n_queries": len(queries),
            "n_held_out": len(out),
            "per_month": {m: sum(1 for x, _ in arts if x == m) for m in months},
            "split": "sha256 of the UTF-8 id over all articles, even rank dev, odd test",
            "held_out": "the ceil(n/3) smallest sha256 of the UTF-8 id, left out of the store",
            "counts": dict(sorted(counts.items()))}
    return episodes, queries, meta


def expected(months=None):
    """(articles, held out) the criteria expect: all months N_ARTICLES, N_HELD_OUT; a subset the
    sum of N_PER_MONTH and its ceil third."""
    if months is None:
        return N_ARTICLES, N_HELD_OUT
    n = sum(N_PER_MONTH[m] for m in months)
    return n, held_out(n)


def load(path, sha=None, expect=True, months=None):
    """(episodes, queries, meta) from the release directory (or the repo root) at `path`, after
    the sha256 check (`sha`: the table, default SHA256). `months`: only these months (e.g.
    MONTHS_V), built as the whole set but over them alone: the held-out third, the split and
    the doc positions are computed within the subset. With `expect` the counts must be the
    criteria's (expected(months))."""
    raw = read_checked(path, sha, months)
    data = {m: (jsonl(s), jsonl(q)) for m, (s, q) in raw.items()}
    eps, qs, meta = convert(data)
    want = expected(months)
    if expect and (meta["n_articles"], meta["n_held_out"]) != want:
        raise SystemExit(f"counts {meta['n_articles']}, {meta['n_held_out']} != "
                         f"{want[0]}, {want[1]}")
    return eps, qs, meta


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        raise SystemExit(__doc__.split("\n\n")[1])
    months = None
    if "--months" in argv:
        months = argv[argv.index("--months") + 1].split(",")
    _, _, meta = load(argv[0], months=months)
    print("sha256 ok; " + json.dumps(meta, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
