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
         "r_said": rng.random(n), "r_pass50": rng.random(n) * 0.8, "r_pass100": rng.random(n) * 0.8, "r_holds": np.zeros(n, bool),
         "w_tf": tf.ravel(), "w_opening": (tf // 2).ravel(), "w_told": (tf // 2).ravel()}
    q = C.Q({k: np.array(v) for k, v in z.items()}, 0, 0, 0, 0)
    q.more = {"words": idf * 0.5, "fact": rng.random(n)}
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


CHOSEN = {"len": {"b": 1.0}, "lend": {"lend": 0.5}, "ack": {"ack": 1.0}, "echoed": {"echoed": 1.0}, "passage": {"mix": {"pass50": 0.8}},
          "fact": {"mix": {"fact": 0.3}}, "vec_blink": {"mix": {"blink": 0.4}}, "said": {"mix": {"said": 0.2}}, "nodisc": {"ask": 0},
          "back": {"back": 0.8}, "role": {"role": 0.75}, "who": {"who": 0.25}, "twin": {"twin": 0.7}}


@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize("text", ["What did I plant?", "What did you recommend?", "Can you give me a summary?"])
def test_all_combinations_at_once_give_what_one_by_one_gives(seed, text):
    q = question(seed, text)
    parts = M.plan(CHOSEN)
    got = M.tops(q, CHOSEN, parts)
    rng = np.random.default_rng(seed)
    for _ in range(120):
        i, j, k = (int(rng.integers(len(p))) for p in (parts[0], parts[2], parts[1]))
        cfg = M.merged([CHOSEN[n] for n in (*parts[0][i], *parts[1][k], *parts[2][j])])
        assert got[i, j, k] == C.first(q, C.score(q, cfg), cfg)[0], cfg
