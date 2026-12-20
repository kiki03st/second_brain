"""Ko-RealtimeQA conversion (bench/realtimeqa.py) on a tiny inline fixture; no network, no data."""

import hashlib
import json

import pytest

from bench import realtimeqa as R
from bench import rrsi_ood_diag as D

MONTHS = ("2026-06", "2026-07")


def articles():
    """Two months, seven articles, one question each (the question id is the article id)."""
    rows = {"2026-06": [("202606_0001", "정책 하나", "본문 하나"),
                        ("202606_0002", "정책 둘", "본문 둘"),
                        ("202606_0003", "정책 셋", "본문 셋"),
                        ("202606_0004", "정책 넷", "본문 넷")],
            "2026-07": [("202607_0001", "정책 다섯", "본문 다섯"),
                        ("202607_0002", "정책 여섯", "본문 여섯"),
                        ("202607_0003", "정책 일곱", "본문 일곱")]}
    out = {}
    for m, arts in rows.items():
        src = [{"id": i, "date": m + "-01", "domain": "korea.kr", "source_url": "https://x",
                "title": t, "text": x} for i, t, x in arts]
        # questions in another order than the articles: the id links them
        qa = [{"id": i, "date": m + "-01", "question": f"{t} 질문?", "answer": ""}
              for i, t, _ in reversed(arts)]
        out[m] = (src, qa)
    return out


def write(root, months=None):
    """The fixture as release/<month>/<yyyymm>_{source,qa_public}.jsonl; returns its sha table."""
    table = {}
    for m, (src, qa) in (months or articles()).items():
        d = root / "release" / m
        d.mkdir(parents=True)
        shas = []
        for name, rows in zip(R.files(m), (src, qa)):
            b = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
            (d / name).write_bytes(b)
            shas.append(hashlib.sha256(b).hexdigest())
        table[m] = tuple(shas)
    return table


def by_hash(ids):
    return sorted(ids, key=lambda i: hashlib.sha256(i.encode("utf-8")).hexdigest())


def test_held_out_is_the_smallest_third():
    assert R.held_out(1478) == 493
    assert R.held_out(7) == 3 and R.held_out(6) == 2


def test_convert_store_queries_and_split():
    eps, qs, meta = R.convert({m: v for m, v in articles().items()})
    ids = [a["id"] for m in MONTHS for a in articles()[m][0]]
    order = by_hash(ids)
    out = set(order[:3])
    # the store: every article but the held-out third, title + newline + text, no date
    assert [e["id"] for e in eps] == [i for i in ids if i not in out]
    assert all(set(e) == {"id", "doc", "run", "text", "important"} for e in eps)
    src = {r["id"]: (d, r) for d, r in enumerate(r for m in MONTHS for r in articles()[m][0])}
    for e in eps:
        d, r = src[e["id"]]
        assert e["text"] == r["title"] + "\n" + r["text"] and e["doc"] == d
        assert "2026-" not in e["text"]
    # one query per article, in article order; held-out questions have no gold
    assert [q["id"] for q in qs] == ids
    for q in qs:
        assert q["kind"] == ("noanswer" if q["id"] in out else "answerable")
        assert q["gold"] == ([] if q["id"] in out else [q["id"]])
        assert q["now"] == R.NOW
        assert q["split"] == ("dev" if order.index(q["id"]) % 2 == 0 else "test")
    q = next(q for q in qs if q["id"] == "202606_0002")
    assert q["text"] == "정책 둘 질문?"
    assert meta["n_articles"] == 7 and meta["n_episodes"] == 4 and meta["n_held_out"] == 3
    assert meta["per_month"] == {"2026-06": 4, "2026-07": 3}
    assert sum(meta["counts"].values()) == 7
    assert meta["counts"]["noanswer/dev"] + meta["counts"]["noanswer/test"] == 3


def test_convert_refuses_mismatched_or_duplicate_ids():
    a = articles()
    src, qa = a["2026-06"]
    a["2026-06"] = (src, qa[:-1])
    with pytest.raises(ValueError):
        R.convert(a)
    a = articles()
    src, qa = a["2026-07"]
    a["2026-07"] = (src + [articles()["2026-06"][0][0]], qa + [articles()["2026-06"][1][-1]])
    with pytest.raises(ValueError):
        R.convert(a)


def test_load_checks_every_hash_and_counts(tmp_path, monkeypatch):
    table = write(tmp_path)
    with pytest.raises(SystemExit):
        R.load(tmp_path)  # the real table, not the fixture's
    monkeypatch.setattr(R, "SHA256", table)
    with pytest.raises(SystemExit):
        R.load(tmp_path)  # the criteria's counts (1478, 493), not the fixture's
    monkeypatch.setattr(R, "N_ARTICLES", 7)
    monkeypatch.setattr(R, "N_HELD_OUT", 3)
    eps, qs, _ = R.load(tmp_path)  # the repo root
    assert len(eps) == 4 and len(qs) == 7
    assert R.load(tmp_path / "release")[1] == qs  # or the release directory
    # one changed byte in one file: refused before anything is parsed
    f = tmp_path / "release" / "2026-07" / R.files("2026-07")[1]
    f.write_bytes(f.read_bytes() + b"\n")
    with pytest.raises(SystemExit):
        R.load(tmp_path)
    f.unlink()
    with pytest.raises(SystemExit):
        R.load(tmp_path)  # missing


def test_only_source_and_public_questions_are_read(tmp_path, monkeypatch):
    table = write(tmp_path)
    for m in MONTHS:  # an answer file and a retrieval file that must not be opened
        p = m.replace("-", "")
        (tmp_path / "release" / m / f"{p}_qa.jsonl").write_text("not json", encoding="utf-8")
        (tmp_path / "release" / m / f"{p}_retrieve.jsonl").write_text("not json",
                                                                      encoding="utf-8")
    monkeypatch.setattr(R, "SHA256", table)
    eps, qs, _ = R.load(tmp_path, expect=False)
    assert len(qs) == 7


def test_diag_store_and_cli(tmp_path, monkeypatch):
    table = write(tmp_path)
    monkeypatch.setattr(R, "SHA256", table)
    monkeypatch.setattr(R, "N_ARTICLES", 7)
    monkeypatch.setattr(R, "N_HELD_OUT", 3)
    st = D.load_store("realtimeqa", realtimeqa=str(tmp_path))
    assert set(st) == {"episodes", "queries"} and len(st["episodes"]) == 4
    assert set(st["episodes"][0]) == {"id", "run", "text", "important"}
    q = st["queries"][0]
    assert set(q) == {"text", "now", "gold", "kind", "split", "id"}
    with pytest.raises(SystemExit):
        D.main(["--data", "realtimeqa", "--json", str(tmp_path / "x.json")])  # no PATH
    assert D.ALIASES["K1"] == "8da3b53" and D.ALIASES["K3"] == "7528425"
    assert D.ALIASES["K4"] == "e79c818" and D.ALIASES["N"] == "034dc62"


def test_per_query_holds_ids_and_numbers_only():
    rows = [{"q": {"id": "a", "split": "dev", "kind": "answerable", "text": "질문"},
             "rank": 1, "hit": True, "answered": True, "correct": True},
            {"q": {"id": "b", "split": "test", "kind": "noanswer", "text": "질문"},
             "rank": 0, "hit": False, "answered": False, "correct": True}]
    assert D.per_query(rows) == [["a", "dev", "answerable", 1, 1, 1, 1],
                                 ["b", "test", "noanswer", 0, 0, 0, 1]]


def test_run_one_on_the_fixture_dumps_per_query(tmp_path, monkeypatch):
    pytest.importorskip("kiwipiepy")
    table = write(tmp_path)
    monkeypatch.setattr(R, "SHA256", table)
    monkeypatch.setattr(R, "N_ARTICLES", 7)
    monkeypatch.setattr(R, "N_HELD_OUT", 3)
    # in a fresh process: run_one patches the harness modules it loads
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    monkeypatch.setenv("RRSI_TEST_SHA", json.dumps(table))
    with ProcessPoolExecutor(1, mp_context=mp.get_context("spawn")) as pool:
        r = pool.submit(_run_fixture, str(tmp_path)).result()
    assert r["n"] == 7 and set(r["per_kind"]) == {"answerable", "noanswer"}
    assert [p[0] for p in r["per_query"]] == [q["id"] for q in
                                              D.load_store("realtimeqa", realtimeqa=str(tmp_path))
                                              ["queries"]]
    assert sum(p[6] for p in r["per_query"]) == r["hits"]


def _run_fixture(path):
    """run_one on the fixture with this checkout's harness (in a worker process)."""
    import os
    R.SHA256 = {m: tuple(v) for m, v in json.loads(os.environ["RRSI_TEST_SHA"]).items()}
    R.N_ARTICLES, R.N_HELD_OUT = 7, 3
    return D.run_one(("this", "HEAD", None, "base", "realtimeqa", None, "dev", 0, path, True))


# ---------------------------------------------------------------- month subsets (V_rt, T_rt)

def test_month_subsets_are_built_over_their_own_months(tmp_path, monkeypatch):
    table = write(tmp_path)
    monkeypatch.setattr(R, "SHA256", table)
    monkeypatch.setattr(R, "N_PER_MONTH", {"2026-06": 4, "2026-07": 3})
    eps, qs, meta = R.load(tmp_path, months=["2026-06"])
    ids = [a["id"] for a in articles()["2026-06"][0]]
    order = by_hash(ids)
    out = set(order[:2])  # ceil(4 / 3) of this month alone
    assert [q["id"] for q in qs] == ids and meta["months"] == ["2026-06"]
    assert [e["id"] for e in eps] == [i for i in ids if i not in out]
    assert all(q["split"] == ("dev" if order.index(q["id"]) % 2 == 0 else "test") for q in qs)
    assert all(q["kind"] == ("noanswer" if q["id"] in out else "answerable") for q in qs)
    assert R.expected(["2026-06"]) == (4, 2) and R.expected() == (R.N_ARTICLES, R.N_HELD_OUT)
    # another month's files are not needed: remove them
    for f in (tmp_path / "release" / "2026-07").iterdir():
        f.unlink()
    assert R.load(tmp_path, months=["2026-06"])[1] == qs
    with pytest.raises(SystemExit):
        R.load(tmp_path, months=["2026-07"])
    with pytest.raises(ValueError):
        R.load(tmp_path, months=["2026-12"])
    monkeypatch.setattr(R, "N_PER_MONTH", {"2026-06": 5, "2026-07": 3})
    with pytest.raises(SystemExit):
        R.load(tmp_path, months=["2026-06"])  # counts other than the criteria's are refused


def test_rule_sets_and_diag_stores(tmp_path, monkeypatch):
    assert R.MONTHS_V == ("2026-06", "2026-07", "2026-08")
    assert R.MONTHS_T == ("2026-09", "2026-10", "2026-11")
    assert R.expected(R.MONTHS_V) == (770, 257) and R.expected(R.MONTHS_T) == (708, 236)
    assert sum(R.N_PER_MONTH.values()) == R.N_ARTICLES
    table = write(tmp_path)
    monkeypatch.setattr(R, "SHA256", table)
    monkeypatch.setattr(R, "N_PER_MONTH", {"2026-06": 4, "2026-07": 3})
    monkeypatch.setattr(R, "MONTHS_V", ("2026-06",))
    monkeypatch.setattr(R, "MONTHS_T", ("2026-07",))
    v = D.load_store("v_rt", realtimeqa=str(tmp_path))
    t = D.load_store("t_rt", realtimeqa=str(tmp_path))
    assert len(v["queries"]) == 4 and len(t["queries"]) == 3
    assert len(v["episodes"]) == 2 and len(t["episodes"]) == 2
    assert {q["id"][:6] for q in v["queries"]} == {"202606"}
    with pytest.raises(SystemExit):
        D.main(["--data", "t_rt", "--json", str(tmp_path / "x.json")])  # no --realtimeqa
