"""Sentence vectors as arms and signs: the formulas by hand, and the wiring on a small store with made-up vectors."""

import json
import struct
from types import SimpleNamespace

import numpy as np
import pytest
from kiwipiepy import Kiwi
from scipy.sparse import csr_matrix

from bench import w_dense, w_embed, w_outside, w_run, w_techniques, w_top
from brain.calc.w5 import vectors
from tests.test_w3_wiring import NOTES, TALK, arms_of


# ---------------------------------------------------------------- formulas

def test_a_share_is_the_way_from_the_average_memory_to_the_question():
    cos = np.array([0.2, 0.6, 0.7, 0.5])                     # mean 0.5
    assert np.allclose(vectors.share(cos), [0, 0.2, 0.4, 0])
    assert np.allclose(vectors.share(0.5 * cos + 0.5), vectors.share(cos))       # a model with higher cosines says the same
    assert vectors.share(np.ones(3)).tolist() == [0, 0, 0] and len(vectors.share(np.zeros(0))) == 0


def test_a_text_is_the_mean_of_its_tokens():
    table = np.array([[1, 0], [0, 1], [3, 4]], dtype=np.float16)
    assert vectors.pooled(table, [[0, 1], [2], []]).tolist() == [[0.5, 0.5], [3, 4], [0, 0]]
    assert np.allclose(vectors.unit(np.array([[3.0, 4.0], [0.0, 0.0]])), [[0.6, 0.8], [0, 0]])
    assert vectors.best_part(np.array([0.1, 0.9, 0.3, 0.2]), np.array([0, 2])).tolist() == [0.9, 0.3]


def test_neighbour_codes_score_like_bm25_on_what_a_token_also_means():
    # token 0 is worth 2 and speaks half as much for token 1; token 1 is worth 1 and speaks only for itself
    codes = csr_matrix(np.array([[2.0, 0.5], [0.0, 1.0]]))
    d = vectors.told(csr_matrix(np.array([[1.0, 0.0], [0.0, 2.0]])), codes, k1=1.0, length_exponent=1.0, pool_exponent=1.0)
    # first text: length 2, w = (2, 0.5) / 2; second: length 2, w = (0, 2) / 2; value 2 / (1 + 1 / w)
    assert np.allclose(d.toarray(), [[1.0, 0.4], [0.0, 1.0]])
    q = vectors.asked(csr_matrix(np.array([[4.0, 1.0]])), codes, norm_coefficient=2.0)
    assert np.allclose(q.toarray(), [[2 * 4.0, 1.0]])


def test_other_words_stand_in_for_the_missing_ones():
    asked = np.array([[1.0, 0.0], [0.0, 1.0]])               # two words of the question
    held = np.array([[True, False], [True, True], [False, False]])
    shared = held.astype(float)
    # memory 0 holds word 0 and says something close to word 1; memory 1 holds both; memory 2 speaks against word 0
    total = np.array([[1.0, 2.0], [1.0, 1.0], [-1.0, 0.0]])
    assert np.allclose(vectors.rest(asked, held, total, shared), [1.0, 0.0, 0.0])


def test_apart_counts_from_the_middle_of_the_pool():
    x = vectors.unit(np.array([[1.0, 0.1, 0.0], [1.0, -0.1, 0.0], [0.0, 0.0, 1.0]]))
    q = vectors.unit(np.array([1.0, 0.3, 0.0]))
    a = vectors.apart(q, x, np.array([0, 1]))
    assert a[0] > 0.9 and a[1] == 0 and a[2] == 0            # the two differ only by the sign of the second part
    assert not vectors.apart(q, x, np.array([0])).any()


def test_a_turn_is_read_with_its_neighbours():
    x = np.eye(3)
    y = vectors.with_neighbours(x, np.array([-1, 0, 1]), np.array([1, 2, -1]), 0.5)
    assert np.allclose(y, vectors.unit(np.array([[1, 0.5, 0], [0.5, 1, 0.5], [0, 0.5, 1]])))


# ---------------------------------------------------------------- files

def test_a_file_is_read_only_when_it_is_the_official_one(tmp_path, monkeypatch):
    head = json.dumps({"__metadata__": {"a": "b"}, "embeddings": {"dtype": "F16", "shape": [2, 2], "data_offsets": [0, 8]}}).encode()
    raw = struct.pack("<Q", len(head)) + head + np.array([[1, 2], [3, 4]], dtype=np.float16).tobytes()
    (tmp_path / "m").mkdir()
    (tmp_path / "m" / "model.safetensors").write_bytes(raw)
    t = w_embed.tensors(tmp_path / "m" / "model.safetensors")
    assert list(t) == ["embeddings"] and t["embeddings"].tolist() == [[1, 2], [3, 4]]
    monkeypatch.setitem(w_embed.FILES, "toy", ("m", {"model.safetensors": w_embed.hashlib.sha256(raw).hexdigest()}))
    assert w_embed.checked("toy", tmp_path) == tmp_path / "m"
    monkeypatch.setitem(w_embed.FILES, "toy", ("m", {"model.safetensors": "0" * 64}))
    with pytest.raises(SystemExit, match="sha256"):
        w_embed.checked("toy", tmp_path)


# ---------------------------------------------------------------- wiring

@pytest.fixture(scope="module")
def kiwi():
    return Kiwi(num_workers=1)


class Letters:
    """A stand-in for a model: a text is the mean of its letters' vectors, so texts that share letters are near."""

    def __init__(self, *_):
        self.table = np.random.default_rng(0).normal(size=(1 << 16, 24)).astype(np.float32)

    def tokens(self, texts):
        return [[ord(c) for c in t if not c.isspace()] for t in texts]

    def encode(self, texts):
        return vectors.unit(vectors.pooled(self.table, self.tokens(texts)))


@pytest.fixture
def fake(monkeypatch):
    letters = Letters()
    monkeypatch.setattr(w_embed, "model", lambda *_: letters)
    codes = csr_matrix((np.ones(1 << 16), (np.arange(1 << 16),) * 2))

    def counts(texts):
        out = np.zeros((len(texts), 1 << 16))
        for r, ids in enumerate(letters.tokens(texts)):
            np.add.at(out[r], ids, 1)
        return csr_matrix(out)
    monkeypatch.setattr(w_embed, "Codes", lambda *_: SimpleNamespace(
        config={"k1": 1.2}, asked=lambda t: vectors.asked(counts(t), codes, 1.0),
        told=lambda t: vectors.told(counts(t), codes, 1.2, 0.5, 1.0)))


def test_every_arm_is_a_share_of_what_a_question_may_see(kiwi, tmp_path, fake):
    a = arms_of(NOTES, [("세차장에서 왁스 발랐어?", 0), ("독감 주사는 어디서 맞았어?", 6)], kiwi, tmp_path)
    f = a.frames[0]
    names = {arm for slot, settings in w_techniques.STAGE5.values() for c in settings for k in ("w", "odds") for arm in c.get(k, ())}
    assert {n.split(":")[0] for n in names} == {"vec", "rest", "apart", "talk"}
    for arm in sorted(names):
        x = a.get(arm)[0]
        assert x.shape == f.lex.shape and x.min() >= 0 and x.max() <= 1, arm
        assert x.any() or arm.startswith("talk"), arm        # notes have no speakers, so no neighbours either
    assert a.get("vec:bekko:whole")[0][0].argmax() == 0 and a.get("vec:shimmer")[0][0].argmax() == 0
    near, whole = a.get("cos:bekko:near")[0], a.get("cos:bekko:whole")[0]
    assert (near >= whole - 1e-12).all()


def test_a_talk_is_read_with_the_turns_around(kiwi, tmp_path, fake):
    a = arms_of(TALK, [("What games did Ann play with her friends from church?", 2)], kiwi, tmp_path)
    v, f = w_embed.Vectors("toy", "bekko", a.frames, tmp_path), a.frames[0]
    t, q = v(f.texts).astype(float), v([f.queries[0]["text"]])[0].astype(float)
    beside = {0: [1], 1: [0, 2], 2: [1, 3], 3: [2], 4: [5], 5: [4]}            # a day's turns 0-3, the next day's 4 and 5
    want = np.array([t[d] + 0.5 * sum(t[x] for x in beside[d]) for d in range(6)])
    cos = want @ q / np.linalg.norm(want, axis=1)
    assert np.allclose(a.get("talk:bekko")[0][0], vectors.share(cos))


def test_the_vectors_of_other_texts_are_refused(kiwi, tmp_path, fake):
    a, b = (arms_of(NOTES[:n], [("세차장에서 왁스 발랐어?", 0)], kiwi, tmp_path) for n in (8, 7))
    v = w_embed.Vectors("toy", "bekko", a.frames, tmp_path)
    assert np.allclose(np.linalg.norm(v(a.frames[0].texts), axis=1), 1)
    with pytest.raises(SystemExit, match="other texts"):
        w_embed.Vectors("toy", "bekko", b.frames, tmp_path)


def test_signs_of_vectors_are_filled_only_when_asked_for(kiwi, tmp_path, fake, monkeypatch):
    a = arms_of(NOTES, [("세차장에서 왁스 발랐어?", 0), ("독감 주사는 어디서 맞았어?", 6)], kiwi, tmp_path)
    for name in ("question_signs", "memory_signs"):
        monkeypatch.setattr(w_run, name, lambda *_: {})
    f = a.frames[0]
    rows = {k: v for k, v in f.finish(f.fuse(f.lex)).items() if k not in ("scores", "member", "via")}
    rows["two"] = np.zeros((2, 2))
    at = {c: w_run.COLUMNS.index(c) for g in w_dense.SIGNS.values() for c in g}
    plain, one = w_run.signs_of(a, rows), w_run.signs_of(a, rows, ["base", "vec_bekko"])
    assert not plain[:, list(at.values())].any()
    assert not one[:, [at[c] for g, cs in w_dense.SIGNS.items() if g != "vec_bekko" for c in cs]].any()
    rank, first, best = (one[:, at["bekko_" + s]] for s in ("rank", "first", "best"))
    assert (first <= best + 1e-12).all() and ((rank == 1) == (first >= best - 1e-12)).all()
    assert w_dense.asked_for(["base", "vec_a8m", "vec_bekko"]) == ("bekko", "a8m") and w_dense.asked_for(None) == ()


# ---------------------------------------------------------------- the combinations

def test_the_combinations_on_top_of_the_final_harness():
    c = w_top.combos()
    assert len(c) == len(set(c)) == 76 and c[0] == (None, ()) and w_top.spec(c[0]) == w_top.FINAL
    assert len(w_top.rankings()) == 34 and len(w_top.gates(None)) == 10
    s = w_top.spec(("every", ("list", "trees", "own", "gate")))
    assert sum(s["w"].values()) == pytest.approx(w_top.WEIGHT) and len(s["w"]) == 6
    assert s["features"][:7] == w_top.FINAL["features"] and len(s["features"]) == 7 + 11 + 3 == len(set(s["features"]))
    assert set(s["refuse"]) - set(w_top.FINAL["refuse"]) == set(w_dense.SIGNS)
    assert w_top.spec(("shimmer", ("list",)))["w"] == {"vec:shimmer": w_top.WEIGHT}
    assert w_top.size(("bekko", ("list",))) == 2 < w_top.size(("static", ("list",))) and w_top.size((None, ())) == 0


def test_every_model_is_measured_alone():
    for m in w_dense.MODELS:
        assert f"vec_{m}" in w_techniques.STAGE5 and w_techniques.STAGE5[f"gate_{m}"][1] == [{"refuse": ["base", f"vec_{m}"]}]


# ---------------------------------------------------------------- two measurements of the outside data as one

def outside(tmp_path, kept, finals, hits, ids=("a", "b")):
    n = len(ids)
    each = {f"{what}{k}": np.array(h) for k, h in enumerate(hits) for what in ("first", "right", "path", "pos")}
    np.savez(w_outside.folder(tmp_path, kept) / "lme_01.npz", finals=json.dumps(finals, sort_keys=True), ids=np.array(ids),
             no=np.zeros(n, dtype=bool), kinds=np.array(["k"] * n), latest=np.zeros(n, dtype=bool), groups=np.array(ids), **each)


def test_two_measurements_are_reported_as_one(tmp_path):
    old, new = {"baseline": {}, "stage 2 winner": {"ranker": "trees"}}, {"baseline": {}, "baseline + bekko": {"w": {"x": 0.2}}}
    outside(tmp_path, "one", old, [[1, 0], [1, 1]])
    outside(tmp_path, "two", new, [[1, 0], [0, 1]])
    z, finals = w_outside.joined(tmp_path, [(old, "one"), (new, "two")], ("lme_01",))
    assert list(finals) == ["baseline", "stage 2 winner", "baseline + bekko"]
    assert [z[f"first{k}"].tolist() for k in range(3)] == [[1, 0], [1, 1], [0, 1]]


def test_measurements_of_other_questions_are_not_joined(tmp_path):
    outside(tmp_path, "one", {"baseline": {}}, [[1, 0]])
    outside(tmp_path, "two", {"other": {}}, [[1, 0]], ids=("a", "c"))
    with pytest.raises(SystemExit):
        w_outside.joined(tmp_path, [({"baseline": {}}, "one"), ({"other": {}}, "two")], ("lme_01",))
