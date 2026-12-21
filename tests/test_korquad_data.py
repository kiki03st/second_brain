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


# ---------------------------------------------------------------- train sample

def train_raw():
    """Six articles; the sample keeps the 4 with the smallest sha256 of the title."""
    para = lambda ctx, *qs: {"context": ctx, "qas": [  # noqa: E731
        {"id": i, "question": q, "answers": [{"text": "x", "answer_start": 0}]} for i, q in qs]}
    titles = ["t0", "t1", "t2", "t3", "t4", "t5"]
    return {"version": "KorQuAD_v1.0_train", "data": [
        {"title": t, "paragraphs": [para(f"{t} 문단 하나", (f"{t}a", f"{t} 하나?")),
                                    para(f"{t} 문단 둘", (f"{t}b", f"{t} 둘?"), (f"{t}c", "셋?"))]}
        for t in titles]}


def hash_order(titles):
    return sorted(range(len(titles)), key=lambda i: hashlib.sha256(titles[i].encode()).hexdigest())


def test_sample_split_smallest_title_hashes_even_rank_dev():
    titles = [a["title"] for a in train_raw()["data"]]
    order = hash_order(titles)
    sp = K.sample_split(titles, 4)
    assert set(sp) == set(order[:4])
    assert [sp[a] for a in order[:4]] == ["dev", "test", "dev", "test"]
    with pytest.raises(ValueError):
        K.sample_split(["a", "a"], 1)


def test_train_sample_convert():
    r = train_raw()
    titles = [a["title"] for a in r["data"]]
    keep = hash_order(titles)[:4]
    eps, qs, meta = K.convert(r, sample=4)
    assert {e["doc"] for e in eps} == set(keep)
    assert len(eps) == 8 and len(qs) == 12  # every paragraph and every question of the sample
    # ids keep the article's index in the file
    assert sorted(e["id"] for e in eps) == sorted(f"{d}:{p}" for d in keep for p in (0, 1))
    dev = {keep[0], keep[2]}
    assert all(q["split"] == ("dev" if q["doc"] in dev else "test") for q in qs)
    assert meta["n_documents"] == 4 and meta["n_file_documents"] == 6
    assert meta["sha256"] == K.TRAIN_SHA256 and meta["counts"] == {
        "answerable/dev": 6, "answerable/test": 6}


def test_load_train_checks_its_own_hash(tmp_path, monkeypatch):
    b = json.dumps(train_raw(), ensure_ascii=False).encode("utf-8")
    (tmp_path / K.TRAIN_FILE).write_bytes(b)
    with pytest.raises(SystemExit):
        K.load(tmp_path, which="train")  # the real train file's hash, not the fixture's
    monkeypatch.setattr(K, "TRAIN_SHA256", hashlib.sha256(b).hexdigest())
    monkeypatch.setattr(K, "SAMPLE_ARTICLES", 4)
    eps, qs, _ = K.load(tmp_path, which="train")
    assert len(eps) == 8 and len(qs) == 12
    with pytest.raises(SystemExit):
        K.load(tmp_path)  # dev is looked up under its own name: absent, never downloaded
    st = D.load_store("korquad", str(tmp_path), "train")
    assert len(st["episodes"]) == 8 and len(st["queries"]) == 12


# ---------------------------------------------------------------- second train sample (offset)

def test_offset_sample_is_the_next_hash_ranks_disjoint_from_the_first():
    titles = [a["title"] for a in train_raw()["data"]]
    order = hash_order(titles)
    first = K.sample_split(titles, 2)
    second = K.sample_split(titles, 2, offset=2)
    assert set(first) == set(order[:2]) and set(second) == set(order[2:4])
    assert not set(first) & set(second)
    # dev is the even rank counted from the sample's start
    assert [second[a] for a in order[2:4]] == ["dev", "test"]
    with pytest.raises(ValueError):
        K.sample_split(titles, 4, offset=4)  # past the last article


def test_offset_convert_and_load(tmp_path, monkeypatch):
    r = train_raw()
    order = hash_order([a["title"] for a in r["data"]])
    eps, qs, meta = K.convert(r, sample=2, offset=2)
    assert {e["doc"] for e in eps} == set(order[2:4]) and len(eps) == 4 and len(qs) == 6
    assert meta["sample_offset"] == 2 and "ranks 3-4" in meta["sample"]
    assert all(q["split"] == ("dev" if q["doc"] == order[2] else "test") for q in qs)
    b = json.dumps(r, ensure_ascii=False).encode("utf-8")
    (tmp_path / K.TRAIN_FILE).write_bytes(b)
    monkeypatch.setattr(K, "TRAIN_SHA256", hashlib.sha256(b).hexdigest())
    monkeypatch.setattr(K, "SAMPLE_ARTICLES", 2)
    eps2, _, _ = K.load(tmp_path, which="train", offset=2)
    assert [e["id"] for e in eps2] == [e["id"] for e in eps]
    with pytest.raises(ValueError):
        K.load(tmp_path, offset=2)  # dev has no sample
    st = D.load_store("korquad", str(tmp_path), "train", 2)
    first = D.load_store("korquad", str(tmp_path), "train")
    assert len(st["queries"]) == 6
    assert not {q["id"] for q in st["queries"]} & {q["id"] for q in first["queries"]}


# ---------------------------------------------------------------- selection-rule sets (n, V_KQ, T_KQ)

def test_rule_sets_are_the_criteria_ranks():
    assert K.V_KQ == (560, 100) and K.T_KQ == (840, 280)  # ranks 561-660 and 841-1120
    assert K.V_KQ[0] + K.V_KQ[1] <= K.T_KQ[0]  # disjoint, and from every earlier sample
    assert K.SAMPLE2_OFFSET + K.SAMPLE_ARTICLES <= K.V_KQ[0]


def test_load_train_sample_of_n_articles_and_rule_stores(tmp_path, monkeypatch):
    r = train_raw()
    order = hash_order([a["title"] for a in r["data"]])
    b = json.dumps(r, ensure_ascii=False).encode("utf-8")
    (tmp_path / K.TRAIN_FILE).write_bytes(b)
    monkeypatch.setattr(K, "TRAIN_SHA256", hashlib.sha256(b).hexdigest())
    eps, qs, meta = K.load(tmp_path, which="train", offset=1, n=3)
    assert {e["doc"] for e in eps} == set(order[1:4]) and meta["n_documents"] == 3
    assert "ranks 2-4" in meta["sample"]
    # dev is the even rank counted from the sample's start
    assert all(q["split"] == ("dev" if q["doc"] in (order[1], order[3]) else "test") for q in qs)
    with pytest.raises(ValueError):
        K.load(tmp_path, n=3)  # dev has no sample
    monkeypatch.setattr(K, "V_KQ", (1, 2))
    monkeypatch.setattr(K, "T_KQ", (3, 3))
    v = D.load_store("v_kq", str(tmp_path))
    t = D.load_store("t_kq", str(tmp_path))
    docs = lambda st: {e["id"].split(":")[0] for e in st["episodes"]}  # noqa: E731
    assert docs(v) == {str(d) for d in order[1:3]} and docs(t) == {str(d) for d in order[3:6]}
    assert not {q["id"] for q in v["queries"]} & {q["id"] for q in t["queries"]}
    with pytest.raises(SystemExit):
        D.main(["--data", "v_kq", "--json", str(tmp_path / "x.json")])  # no --korquad


# ---------------------------------------------------------------- R1 live rounds' fresh test set (T_KQ2)

def test_t_kq2_is_the_r1_criteria_ranks():
    assert K.T_KQ2 == (1120, 300)  # ranks 1121-1420 (docs/bench/rrsi_r1_criteria.md)
    assert K.T_KQ[0] + K.T_KQ[1] <= K.T_KQ2[0]  # disjoint from T_kq and every earlier sample


def test_t_kq2_store(tmp_path, monkeypatch):
    r = train_raw()
    order = hash_order([a["title"] for a in r["data"]])
    b = json.dumps(r, ensure_ascii=False).encode("utf-8")
    (tmp_path / K.TRAIN_FILE).write_bytes(b)
    monkeypatch.setattr(K, "TRAIN_SHA256", hashlib.sha256(b).hexdigest())
    monkeypatch.setattr(K, "T_KQ", (0, 2))
    monkeypatch.setattr(K, "T_KQ2", (2, 3))
    t = D.load_store("t_kq", str(tmp_path))
    t2 = D.load_store("t_kq2", str(tmp_path))
    docs = lambda st: {e["id"].split(":")[0] for e in st["episodes"]}  # noqa: E731
    assert docs(t2) == {str(d) for d in order[2:5]}
    assert not docs(t) & docs(t2)
    assert not {q["id"] for q in t["queries"]} & {q["id"] for q in t2["queries"]}
    # calibration on the even rank counted from the sample's start
    dev = {str(d) for d in (order[2], order[4])}
    assert all((q["split"] == "dev") == (q["gold"][0].split(":")[0] in dev) for q in t2["queries"])
    with pytest.raises(SystemExit):
        D.main(["--data", "t_kq2", "--json", str(tmp_path / "x.json")])  # no --korquad
