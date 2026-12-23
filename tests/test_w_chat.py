"""The techniques for chats with an assistant on a small made-up table (bench/w_chat.py, bench/w_chat_combo.py)."""

import numpy as np
import pytest

from bench import w_chat as C, w_chat_combo as M, w_chat_table as T


def question(seed, text="What did I plant in the garden?", n=24, t=4):
    """A made-up store: sessions of six turns, user and assistant in turns."""
    rng = np.random.default_rng(seed)
    tf = rng.poisson(0.35, (t, n)).astype(np.uint8)
    size = np.maximum(tf.sum(axis=0) + rng.integers(0, 40, n), 0).astype(float)
    session, turn, role = np.repeat(np.arange(n // 6), 6), np.tile(np.arange(6), n // 6), np.tile([0, 1], n // 2).astype(np.int8)
    at = np.arange(n)
    df = (tf > 0).sum(axis=1)
    idf = np.log((n - df + 0.5) / (df + 0.5) + 1.0)
    norm = C.K1 * (1 - C.B + C.B * size / size.mean())
    lex = (idf[:, None] * tf * (C.K1 + 1) / (tf + norm)).sum(axis=0)
    z = {"q_n": [n], "q_t": [t], "q_id": ["x"], "q_kind": ["k"], "q_group": ["g"], "q_text": [text], "q_no": [False], "q_m": [2.0], "q_s": [0.7],
         "q_A": [idf.sum() * (C.K1 + 1)], "q_current": [seed % 2 == 0], "q_window": [False], "q_now": [30], "q_weekday": [2], "q_answer_known": [False],
         "t_term": list("abcd"[:t]), "t_exempt": [False] * t, "t_covers": [True] * t, "t_kept": [True] * (t - 1) + [False],
         "t_shape": rng.integers(0, 2, (t, 16)).astype(np.float32),
         "r_run": session + 1, "r_session": session, "r_turn": turn, "r_role": role, "r_size": size, "r_lex": lex, "r_temporal": np.zeros(n),
         "r_share": np.where((lex > 0) & (role == 0), rng.choice([0, 0.5, 1.0], n), 0.0), "r_cov": rng.random(n), "r_other": np.zeros(n, bool),
         "r_answers": np.where(turn < 5, at + 1, -1), "r_prev": np.where(turn > 0, at - 1, -1), "r_next": np.where(turn < 5, at + 1, -1),
         "r_gold": at == 6, "r_look": rng.random((n, len(T.LOOK))), "r_opening_size": size / 3, "r_told_size": size / 2, "r_arm": rng.random((n, len(T.ARMS))) * 0.5,
         "r_said": rng.random(n), "r_pass50": rng.random(n) * 0.8, "r_pass100": rng.random(n) * 0.8, "r_holds": np.zeros(n, bool), "r_wish": rng.random(n) < 0.2, "r_change": rng.random(n) < 0.3,
         "w_tf": tf.ravel(), "w_opening": (tf // 2).ravel(), "w_told": (tf // 2).ravel()}
    q = C.Q({k: np.array(v) for k, v in z.items()}, 0, 0, 0, 0)
    q.more = {"words": idf * 0.5, "fact": rng.random(n)}
    q.read_at = np.sort(rng.choice(n, 10, replace=False))
    q.read = {"hs": rng.normal(0, 3, 10), "a8m": rng.random(10)}
    return q


def test_the_speaker_who_is_asked_for_comes_first():
    q = question(1)
    assert not q.reply[C.first(q, C.score(q, {"who": 0.0}), {})[0]]
    q = question(1, "What did you recommend for the garden?")
    assert q.reply[C.first(q, C.score(q, {"who": 0.0}), {})[0]]
    q = question(1, "Can you give me a summary of my garden?")
    assert np.array_equal(C.score(q, {"who": 0.0}), C.score(q, {}))


def test_words_of_the_frame_do_not_count():
    q = question(3)
    s, top = C.lexical(q, {"frame": 1})
    only = (q.tf[:-1] > 0).any(axis=0)
    assert (s[~only] == 0).all() and top < float(q.ask("A"))


def test_length_does_not_break_an_empty_turn():
    q = question(4)
    q.z["r_size"][2], q.z["w_tf"].reshape(q.t, q.n)[:, 2] = 0, 0
    assert np.isfinite(C.score(q, {"b": 1.0})).all()


def test_rank_counts_from_the_first_memory():
    q = question(5)
    s = np.zeros(q.n)
    s[6], s[7], s[8] = 0.5, 0.9, 0.5
    assert C.rank(q, s, 7) == 3 and C.rank(q, s, 6) == 1          # the newer of two equals stands before
    assert C.rank(q, np.zeros(q.n), -1) == 0


def test_one_reader_is_asked_in_one_way_at_a_time():
    reads = M.plan({f"read_{m}": {"read": {m: 0.5}} for m in ("hs", "ms", "hsa")})[3]
    assert sorted(reads) == [(), ("read_hs",), ("read_hs", "read_ms"), ("read_hsa",), ("read_ms",), ("read_ms", "read_hsa")]


def test_a_reader_may_read_the_best_few_only():
    q = question(6)
    cfg = {"who": 0.0, "read": {"hs": 0.7}}
    s, few = C.score(q, {"who": 0.0}), C.score(q, {**cfg, "best": 2})
    best = q.read_at[np.argsort(-s[q.read_at], kind="stable")[:2]]
    assert set(np.nonzero(few)[0]) <= set(best.tolist()) and few.max() > 0
    assert np.array_equal(C.score(q, {**cfg, "best": 99}), C.score(q, cfg))


def test_a_reader_orders_only_its_candidates():
    q = question(6)
    s = C.score(q, {"read": {"hs": 0.9}})
    assert not s[np.setdiff1d(np.arange(q.n), q.read_at)].any() and np.argmax(s) in q.read_at
    s = C.score(q, {"who": 0.0, "read": {"hs": 0.9}})
    assert not s[q.reply].any()


def test_a_request_wants_a_wish_and_a_state_wants_a_change():
    for text, sign, other in (("Any tips for my garden?", "wish", "change"), ("What is my budget?", "change", "wish")):
        q = question(7, text)
        s, w = C.score(q, {}), C.score(q, {sign: 0.5})
        assert np.allclose(w, np.where(q.row(sign), s, s / 2)) and np.array_equal(C.score(q, {other: 0.5}), s)


def test_the_newest_of_the_good_ones_goes_first_for_what_holds_now():
    s = np.zeros(24)
    s[[4, 10, 16]] = 0.9, 0.8, 0.3
    q = question(9, "Which bike do I ride?")
    assert C.first(q, s, {})[0] == 4 and C.first(q, s, {"fresh": 0.7})[0] == 10
    assert C.first(question(9, "Which bike did I ride?"), s, {"fresh": 0.7})[0] == 4


def test_the_turn_before_is_the_users_last_turn_in_the_session():
    q = question(8)
    assert q.before[:8].tolist() == [-1, 0, 0, 2, 2, 4, -1, 6]


CHOSEN = {"len": {"b": 1.0}, "lend": {"lend": 0.5}, "ack": {"ack": 1.0}, "echoed": {"echoed": 1.0}, "passage": {"mix": {"pass50": 0.8}},
          "fact": {"mix": {"fact": 0.3}}, "vec_blink": {"mix": {"blink": 0.4}}, "said": {"mix": {"said": 0.2}}, "nodisc": {"ask": 0},
          "back": {"back": 0.8}, "role": {"role": 0.75}, "who": {"who": 0.25}, "twin": {"twin": 0.7},
          "read_hs": {"read": {"hs": 0.7}}, "read_a8m": {"read": {"a8m": 0.3}}, "wish": {"wish": 0.5}, "change": {"change": 0.35},
          "askfor": {"askfor": 1}, "carry": {"carry": 0.25}, "fresh": {"fresh": 0.7}}


@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize("text", ["What did I plant?", "What did you recommend?", "Can you give me a summary?", "Any tips for my garden?", "What is my budget?"])
def test_all_combinations_at_once_give_what_one_by_one_gives(seed, text):
    q, rng = question(seed, text), np.random.default_rng([seed, len(text)])
    chosen = {n: CHOSEN[n] for n in CHOSEN if n in rng.choice(list(CHOSEN), 9, replace=False)}
    parts = M.plan(chosen)
    got = M.tops(q, chosen, parts)
    for _ in range(80):
        i, j, k, r = (int(rng.integers(len(p))) for p in (parts[0], parts[2], parts[1], parts[3]))
        cfg = M.merged([chosen[n] for n in (*parts[0][i], *parts[1][k], *parts[2][j], *parts[3][r])])
        assert got[i, j, k, r] == C.first(q, C.score(q, cfg), cfg)[0], cfg


def test_the_names_of_the_combinations_stand_in_the_order_of_the_results():
    parts = M.plan(CHOSEN)
    names = np.array([" ".join(l) for l in M.labels_of(parts)]).reshape([len(p) for p in (parts[0], parts[2], parts[1], parts[3])])
    assert set(names[3, 5, 6, 2].split()) == {*parts[0][3], *parts[2][5], *parts[1][6], *parts[3][2]}
