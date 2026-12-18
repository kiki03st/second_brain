"""KorQuAD 1.0 dev conversion (bench/korquad.py) on a tiny inline fixture; no network, no data."""

import hashlib
import json

import pytest

from bench import korquad as K
from bench import rrsi_ood_diag as D


def raw():
    para = lambda ctx, *qs: {"context": ctx, "qas": [  # noqa: E731
        {"id": i, "question": q, "answers": [{"text": "x", "answer_start": 0}]} for i, q in qs]}
    return {"version": "KorQuAD_v1.0_dev", "data": [
        {"title": "나", "paragraphs": [para("가 문단", ("q1", "가는?")),
                                      para("나 문단", ("q2", "나는?"), ("q3", "나도?"))]},
        {"title": "가", "paragraphs": [para("같은 문단", ("q4", "같은?")),
                                      para("다른 문단", ("q5", "다른?")),
                                      para("같은 문단", ("q6", "또 같은?"))]},
        {"title": "다", "paragraphs": [para("다 문단", ("q7", "다는?"))]},
    ]}


def test_episodes_and_queries():
    eps, qs, meta = K.convert(raw())
    assert [e["id"] for e in eps] == ["0:0", "0:1", "1:0", "1:1", "1:2", "2:0"]
    assert all(set(e) == {"id", "doc", "run", "text", "important"} for e in eps)
    assert all(e["run"] == 1 and e["important"] is False for e in eps)
    assert eps[1]["text"] == "나 문단" and eps[1]["doc"] == 0
    assert [q["id"] for q in qs] == ["q1", "q2", "q3", "q4", "q5", "q6", "q7"]
    by = {q["id"]: q for q in qs}
    assert by["q2"]["gold"] == by["q3"]["gold"] == ["0:1"]
    assert by["q3"]["text"] == "나도?" and by["q3"]["now"] == 2 and by["q3"]["doc"] == 0
    # identical paragraphs: either copy is the right memory
    assert by["q4"]["gold"] == by["q6"]["gold"] == ["1:0", "1:2"]
    assert by["q5"]["gold"] == ["1:1"]
    assert {q["kind"] for q in qs} == {"answerable"}
    assert all(q["gold"] for q in qs)
    assert meta["n_documents"] == 3 and meta["n_episodes"] == 6 and meta["n_queries"] == 7
    assert meta["duplicate_paragraph_groups"] == 1


def test_split_by_sorted_title_alternate():
    # sorted titles: 가 (article 1) dev, 나 (article 0) test, 다 (article 2) dev
    assert K.article_split(["나", "가", "다"]) == {1: "dev", 0: "test", 2: "dev"}
    _, qs, meta = K.convert(raw())
    assert {q["id"]: q["split"] for q in qs} == {
        "q1": "test", "q2": "test", "q3": "test", "q4": "dev", "q5": "dev", "q6": "dev",
        "q7": "dev"}
    assert meta["counts"] == {"answerable/dev": 4, "answerable/test": 3}
    with pytest.raises(ValueError):
        K.article_split(["a", "a"])


def test_unanswered_question_is_refused():
    r = raw()
    r["data"][0]["paragraphs"][0]["qas"][0]["answers"] = []
    with pytest.raises(ValueError):
        K.convert(r)


def test_load_checks_the_hash(tmp_path, monkeypatch):
    b = json.dumps(raw(), ensure_ascii=False).encode("utf-8")
    (tmp_path / K.FILE).write_bytes(b)
    with pytest.raises(SystemExit):
        K.load(tmp_path)  # the real dev file's hash, not the fixture's
    monkeypatch.setattr(K, "SHA256", hashlib.sha256(b).hexdigest())
    eps, qs, _ = K.load(tmp_path)
    assert len(eps) == 6 and len(qs) == 7
    assert K.load(tmp_path / K.FILE)[1] == qs
    with pytest.raises(SystemExit):
        K.load(tmp_path / "missing" / K.FILE)  # absent and no fetch: never downloads


def test_diag_store_shape(tmp_path, monkeypatch):
    b = json.dumps(raw(), ensure_ascii=False).encode("utf-8")
    (tmp_path / K.FILE).write_bytes(b)
    monkeypatch.setattr(K, "SHA256", hashlib.sha256(b).hexdigest())
    st = D.load_store("korquad", str(tmp_path))
    assert set(st) == {"episodes", "queries"}
    assert [e["id"] for e in st["episodes"]] == ["0:0", "0:1", "1:0", "1:1", "1:2", "2:0"]
    assert set(st["episodes"][0]) == {"id", "run", "text", "important"}
    q = st["queries"][3]
    assert q == {"text": "같은?", "now": 2, "gold": ["1:0", "1:2"], "kind": "answerable",
                 "split": "dev", "id": "q4"}
