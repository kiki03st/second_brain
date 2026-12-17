"""Conversion invariants of the KLUE-MRC data (docs/bench/klue_criteria.md)."""

import collections
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

DIR = Path(__file__).resolve().parent.parent / "bench" / "data" / "klue"
KINDS = ("lexical", "paraphrase", "noanswer")
SHA256 = "b31bb073e47cdeb19f2f1bae03d916ecabf945140334c75842d6994f700d4f47"


@pytest.fixture(scope="module")
def data():
    load = lambda n: json.loads((DIR / n).read_text(encoding="utf-8"))  # noqa: E731
    return load("episodes.json"), load("queries.json"), load("meta.json")


@pytest.fixture(scope="module")
def convert():
    spec = importlib.util.spec_from_file_location("klue_convert", DIR / "convert.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_sha256_of_the_raw_file(convert):
    assert hashlib.sha256((DIR / "klue-mrc-v1.1_dev.json").read_bytes()).hexdigest() == SHA256
    assert convert.SHA256 == SHA256


def test_committed_files_equal_a_fresh_conversion():
    # the raw file is untrusted: it is only read by convert.py in an isolated interpreter
    r = subprocess.run([sys.executable, "-I", str(DIR / "convert.py"), "--check"],
                       capture_output=True, text=True, cwd=DIR.parent)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "sha256 ok" in r.stdout


def test_counts(data):
    eps, qs, meta = data
    assert len(eps) == meta["n_episodes"] == 5310
    assert len(qs) == meta["n_queries"] == 5841
    assert meta["n_documents"] == len({e["doc"] for e in eps}) == 5075
    assert collections.Counter(q["kind"] for q in qs) == {
        "lexical": 2437, "paraphrase": 1571, "noanswer": 1833}
    assert len({e["id"] for e in eps}) == len(eps)
    assert len({q["id"] for q in qs}) == len(qs)


def test_fields(data):
    eps, qs, _ = data
    assert all(set(e) == {"id", "doc", "run", "text", "important"} for e in eps)
    assert all(e["important"] is False and e["run"] == 1 and e["text"] for e in eps)
    assert all(e["id"].split(":")[0] == str(e["doc"]) for e in eps)
    assert all(set(q) == {"id", "doc", "kind", "question_type", "split", "text", "now", "gold"}
               for q in qs)
    assert all(q["kind"] == KINDS[q["question_type"] - 1] and q["now"] == 2 for q in qs)


def test_gold_exists_and_is_visible(data):
    eps, qs, _ = data
    by_id = {e["id"]: e for e in eps}
    for q in qs:
        if q["kind"] == "noanswer":
            assert q["gold"] == []
            continue
        assert len(q["gold"]) == 1
        g = by_id[q["gold"][0]]
        assert g["doc"] == q["doc"]
        assert g["run"] < q["now"]


def test_split_is_stratified_and_deterministic(data, convert):
    _, qs, _ = data
    for k in KINDS:
        n = collections.Counter(q["split"] for q in qs if q["kind"] == k)
        assert n["dev"] + n["test"] == sum(1 for q in qs if q["kind"] == k)
        assert n["dev"] == (n["dev"] + n["test"]) // 2
    plain = [{k: q[k] for k in q if k != "split"} for q in qs]
    s1, s2 = convert.split(plain), convert.split(plain)
    assert s1 == s2 == {q["id"]: q["split"] for q in qs}


def test_sample_is_seeded_and_recorded(data, convert):
    eps, qs, meta = data
    sample = convert.sample_docs(meta["n_documents"])
    assert sample == convert.sample_docs(meta["n_documents"]) == meta["sample"]["documents"]
    assert len(set(sample)) == meta["sample"]["n_documents"] == 1000
    ss = set(sample)
    assert meta["sample"]["n_episodes"] == sum(1 for e in eps if e["doc"] in ss)
    assert meta["sample"]["n_queries"] == sum(1 for q in qs if q["doc"] in ss)
