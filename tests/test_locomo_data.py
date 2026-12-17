"""Conversion invariants of the LoCoMo data (docs/bench/locomo_criteria.md)."""

import collections
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

DIR = Path(__file__).resolve().parent.parent / "bench" / "data" / "locomo"
KINDS = ("multihop", "temporal", "open", "single", "noanswer")


@pytest.fixture(scope="module")
def data():
    load = lambda n: json.loads((DIR / n).read_text(encoding="utf-8"))  # noqa: E731
    return load("episodes.json"), load("queries.json"), load("meta.json")


def test_sha256_and_committed_files_equal_a_fresh_conversion():
    # the raw file is untrusted: it is only read by convert.py in an isolated interpreter
    r = subprocess.run([sys.executable, "-I", str(DIR / "convert.py"), "--check"],
                       capture_output=True, text=True, cwd=DIR.parent)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "sha256 ok" in r.stdout


def test_counts(data):
    eps, qs, meta = data
    assert len(eps) == meta["n_episodes"] == 5882
    assert len(qs) == meta["n_queries"] == 1977
    assert meta["n_dropped"] == len(meta["dropped"]) == 9
    assert len({e["conv"] for e in eps}) == len({q["conv"] for q in qs}) == 10
    by_kind = collections.Counter(q["kind"] for q in qs)
    assert by_kind == {"single": 841, "noanswer": 446, "temporal": 320, "multihop": 281, "open": 89}
    assert len({e["id"] for e in eps}) == len(eps)
    assert len({q["id"] for q in qs}) == len(qs)
    assert not {d["id"] for d in meta["dropped"]} & {q["id"] for q in qs}


def test_fields(data):
    eps, qs, _ = data
    assert all(set(e) == {"id", "conv", "run", "text", "important"} for e in eps)
    assert all(e["important"] is False and e["run"] >= 1 for e in eps)
    assert all(set(q) == {"id", "conv", "kind", "category", "split", "text", "now", "gold"}
               for q in qs)
    assert all(q["kind"] == KINDS[q["category"] - 1] for q in qs)


def test_gold_exists_in_its_own_conversation_and_is_visible(data):
    eps, qs, _ = data
    by_id = {e["id"]: e for e in eps}
    for q in qs:
        if q["kind"] == "noanswer":
            assert q["gold"] == []
            continue
        assert q["gold"]
        for g in q["gold"]:
            assert g in by_id
            assert by_id[g]["conv"] == q["conv"]
            assert by_id[g]["run"] < q["now"]


def test_now_is_last_session_plus_one(data):
    eps, qs, _ = data
    last = collections.defaultdict(int)
    for e in eps:
        last[e["conv"]] = max(last[e["conv"]], e["run"])
    assert all(q["now"] == last[q["conv"]] + 1 for q in qs)
    assert all(min(e["run"] for e in eps if e["conv"] == c) == 1 for c in last)


def test_split_is_stratified_and_deterministic(data):
    _, qs, _ = data
    for k in KINDS:
        n = collections.Counter(q["split"] for q in qs if q["kind"] == k)
        assert n["dev"] + n["test"] == sum(1 for q in qs if q["kind"] == k)
        assert n["dev"] == (n["dev"] + n["test"]) // 2
    spec = importlib.util.spec_from_file_location("locomo_convert", DIR / "convert.py")
    convert = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(convert)
    plain = [{k: q[k] for k in q if k != "split"} for q in qs]
    s1, s2 = convert.split(plain), convert.split(plain)
    assert s1 == s2 == {q["id"]: q["split"] for q in qs}
