from collections import namedtuple

from brain.calc import bm25
from brain.calc import combo as C
from brain.calc import hop as H

Tok = namedtuple("Tok", "form tag")


class FakeKiwi:
    """Whitespace words; a capitalised word is NNP, an all-caps ASCII word SL, the rest NNG."""

    def tokenize(self, text):
        out = []
        for w in text.split():
            if w.isascii() and w.isupper():
                out.append(Tok(w, "SL"))
            elif w[0].isupper():
                out.append(Tok(w, "NNP"))
            else:
                out.append(Tok(w, "NNG"))
        return out


K = FakeKiwi()
COMBO = ("none", "bm25", "none", "none", None, "none", "fixed")


def visible(texts):
    toks = [bm25.tokenize(t, K) for t in texts]
    return texts, toks, [f"e{i:03d}" for i in range(len(texts))]


def test_coverage_is_idf_weighted_share_of_query_tokens_in_top():
    texts, toks, _ = visible(["teacher Choi phone", "Choi retired", "lunch menu"])
    idx = bm25.bm25_index(toks)
    q = ["teacher", "news"]
    r = H.coverage(q, toks[0], idx)
    want = bm25.idf(idx, "teacher") / (bm25.idf(idx, "teacher") + bm25.idf(idx, "news"))
    assert abs(r - want) < 1e-12
    assert H.coverage([], toks[0], idx) == 0.0
    assert H.coverage(["teacher"], toks[0], idx) == 1.0


def test_entities_are_proper_foreign_and_rare_common_nouns():
    df = {"phone": 4, "retired": 1}
    ents = H.episode_entities("Choi KTX phone retired", K, df)
    # SL lowercased like BM25 tokens; a common noun in more than 3 episodes is not an entity
    assert ents == {"Choi", "ktx", "retired"}


def test_bridge_entities_skip_query_words_and_widely_held_entities():
    deg = {"Choi": 2, "Seoul": 6, "teacher": 2}
    # Seoul is in 5 other episodes (> 3); teacher is in the query
    assert H.bridge_entities({"Choi", "Seoul", "teacher"}, ["teacher"], deg) == {"Choi"}
    # an entity only the top episode holds bridges nowhere
    assert H.bridge_entities({"Choi"}, [], {"Choi": 1}) == set()


def test_rule_moves_answer_from_bridge_to_episode_sharing_its_entity():
    texts, toks, ids = visible([
        "my teacher is Choi",          # bridge: names the query's teacher and the entity Choi
        "Choi retired this year",      # gold: shares Choi with the bridge, nothing with the query
        "lunch menu was noodles",
    ])
    q = bm25.tokenize("teacher news anything", K)
    scores = bm25.bm25_scores(bm25.bm25_index(toks), q)
    info = H.hop(q, 0, texts, toks, ids, scores, K, c=0.5)
    assert info["r"] < 0.5 and info["bridge"] == {"Choi"}
    assert info["fired"] and info["answer"] == 1
    # high coverage: the rule does not fire and the answer stays on the top episode
    info = H.hop(q, 0, texts, toks, ids, scores, K, c=0.1)
    assert not info["fired"] and info["answer"] == 0
    # forced (diagnostic): fires regardless of coverage
    assert H.hop(q, 0, texts, toks, ids, scores, K, c=0.1, force=True)["answer"] == 1


def test_candidates_prefer_specific_shared_entities_then_b_score_then_id():
    ents = [{"Choi", "Han"}, {"Choi"}, {"Han"}, {"Han"}, {"Choi"}]
    deg = H.degrees(ents)  # Choi in 3 episodes, Han in 3
    ids = ["e0", "e1", "e2", "e3", "e4"]
    got = H.candidates(0, ents, {"Choi", "Han"}, [], deg, [0, 0.1, 0.2, 0.2, 0.1], ids)
    # all share one entity of degree 3: B score first (e2, e3 tie -> smaller id), then e1, e4
    assert [ids[p] for p, _ in got] == ["e2", "e3", "e1", "e4"]
    ents[4] = {"Choi", "Han"}
    deg = H.degrees(ents)
    got = H.candidates(0, ents, {"Choi", "Han"}, [], deg, [0, 0.1, 0.2, 0.2, 0.1], ids)
    assert ids[got[0][0]] == "e4"  # two shared entities outscore one


def test_reorder_moves_the_answer_group_first():
    ranked = [(0.9, 0), (0.5, 2), (0.3, 1)]
    assert H.reorder(ranked, [0, 1, 2], 1) == [(0.3, 1), (0.9, 0), (0.5, 2)]
    # a group B did not rank is put first with B's top score
    assert H.reorder(ranked, [0, 1, 2, 3], 3) == [(0.9, 3), (0.9, 0), (0.5, 2), (0.3, 1)]


def _store():
    eps = [{"id": "e000", "run": 0, "text": "my teacher is Choi"},
           {"id": "e001", "run": 1, "text": "Choi retired this year"},
           {"id": "e002", "run": 2, "text": "lunch menu was noodles"}]
    return C.ingest(eps, "none", K)


def test_recall_answers_with_the_hop_and_keeps_b_abstention():
    store = _store()
    query = "teacher news anything"
    b_answer, _ = C.recall(COMBO, store, query, 5, K, {"threshold": -1e9})
    assert b_answer == "e000"
    answer, ranking, info = H.recall(COMBO, store, query, 5, K, {"threshold": -1e9})
    assert info["fired"] and answer == "e001" and ranking[0][1] == ["e001"]
    # the decision uses B's top score against B's threshold: abstains exactly when B abstains
    answer, ranking, info = H.recall(COMBO, store, query, 5, K, {"threshold": 1e9})
    assert answer is None and info["fired"]
    assert C.recall(COMBO, store, query, 5, K, {"threshold": 1e9})[0] is None


def test_recall_sees_only_the_visible_store():
    store = _store()
    # at now=0 only the bridge exists: nothing to hop to
    answer, _, info = H.recall(COMBO, store, "teacher news anything", 0, K, {"threshold": -1e9})
    assert answer == "e000" and not info["fired"]
    # no candidate at all: abstain, no rule record
    assert H.recall(COMBO, store, "zzz", 5, K, {"threshold": -1e9}) == (None, [], None)
