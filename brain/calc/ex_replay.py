"""Prioritized replay in a grid maze (ex-replay, docs/bench/ex_criteria.md).

Experiment only: nothing on the run path imports this module.

A tabular Q-learning agent with a learned deterministic model takes real steps in a maze and,
after each real step, makes a fixed number of one-step replay backups from its model. Four ways
of choosing the backups:

- "md": Mattar & Daw (2018): the remembered state-action with the largest gain x need.
  Gain: sum_a (pi_new(a|s) - pi_old(a|s)) Q_new(s, a), the rise in expected value at s from the
  policy change the backup causes. Need: row of the successor representation
  M = (I - gamma T)^-1 for the agent's current state, T built from the learned model under the
  current softmax policy. One-step backups only (no n-step sequences).
- "ps": prioritized sweeping (Moore & Atkeson 1993): priority |TD error|, predecessors of a
  backed-up state are re-prioritized, threshold on insertion.
- "uniform": Dyna-Q, remembered state-actions drawn uniformly with replacement.
- "none": no replay.

All functions are pure: no file IO, no global state, randomness only from an explicit seed.
The optional `clock` argument of `run` is injected by the caller (benchmark timing only).

Design choices where the criteria leave details open:
- A state-action not yet in the model counts as a self-transition in T (unknown outcome).
- A transition the model marks terminal contributes nothing to T (the episode ends there).
- After a terminal step the "current state" for need is the start state (the agent is placed
  back at the start, as in Mattar & Daw).
- Ties in gain x need (e.g. all zero before any reward is seen) are broken uniformly at random
  with the replay random stream.
- Prioritized sweeping treats the real-step Q update as a backup: the experienced pair and the
  predecessors of its state are (re)prioritized after it. If the queue is empty, the remaining
  replay slots of that step are left unused (classic behaviour); the count of backups actually
  made is returned.
"""

import random

import numpy as np

ACTION_ORDER = ("up", "down", "left", "right")
TIE_TOL = 1e-12


# --- environment -------------------------------------------------------------------------------

def make_maze(rows, cols, walls, start, actions, action_order=ACTION_ORDER):
    """Static maze: next-state table (S x A) for every cell, wall cells and the start index."""
    wall_set = {tuple(w) for w in walls}
    deltas = [tuple(actions[name]) for name in action_order]
    n = rows * cols
    nxt = np.zeros((n, len(deltas)), dtype=np.int64)
    for r in range(rows):
        for c in range(cols):
            s = r * cols + c
            for a, (dr, dc) in enumerate(deltas):
                r2, c2 = r + dr, c + dc
                if 0 <= r2 < rows and 0 <= c2 < cols and (r2, c2) not in wall_set:
                    nxt[s, a] = r2 * cols + c2
                else:
                    nxt[s, a] = s
    return {"rows": rows, "cols": cols, "n_states": n, "n_actions": len(deltas), "next": nxt,
            "walls": sorted(r * cols + c for r, c in wall_set), "start": start[0] * cols + start[1]}


def env_step(maze, goal, s, a, reward_goal=1.0, reward_step=0.0):
    """One deterministic move: (next state, reward, terminal)."""
    s2 = int(maze["next"][s, a])
    if s2 == goal:
        return s2, reward_goal, True
    return s2, reward_step, False


# --- policy and values -------------------------------------------------------------------------

def softmax(q, beta):
    """Softmax over the last axis with inverse temperature beta."""
    z = beta * np.asarray(q, dtype=float)
    z = z - z.max(axis=-1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=-1, keepdims=True)


def backup_target(Q, model, s, a, gamma):
    """One-step target from the model: r + gamma * max_a' Q(s', a') (no bootstrap if terminal)."""
    s2 = model["next"][s, a]
    if model["term"][s, a]:
        return float(model["reward"][s, a])
    return float(model["reward"][s, a] + gamma * Q[s2].max())


def gain(q_row, a, new_value, beta):
    """Mattar-Daw gain of setting Q(s, a) to new_value: sum_a (pi_new - pi_old) * Q_new."""
    q_old = np.asarray(q_row, dtype=float)
    q_new = q_old.copy()
    q_new[a] = new_value
    return float(((softmax(q_new, beta) - softmax(q_old, beta)) * q_new).sum())


def transition_matrix(Q, model, beta):
    """State-to-state matrix T under the current softmax policy and the learned model."""
    S, A = Q.shape
    pi = softmax(Q, beta)
    known = model["known"]
    dest = np.where(known, model["next"], np.arange(S)[:, None])
    weight = pi * ~(known & model["term"])
    T = np.zeros((S, S))
    np.add.at(T, (np.repeat(np.arange(S), A), dest.ravel()), weight.ravel())
    return T


def need_row(Q, model, s_cur, gamma, beta):
    """Row s_cur of the successor representation (I - gamma T)^-1."""
    S = Q.shape[0]
    T = transition_matrix(Q, model, beta)
    e = np.zeros(S)
    e[s_cur] = 1.0
    return np.linalg.solve((np.eye(S) - gamma * T).T, e)


def md_evb(Q, model, s_cur, gamma, beta, alpha=1.0):
    """Gain x need for every state-action (S x A); entries not in the model are -inf."""
    S, A = Q.shape
    known = model["known"]
    vmax = Q.max(axis=1)
    target = model["reward"] + gamma * np.where(model["term"], 0.0, vmax[model["next"]])
    new_val = Q + alpha * (target - Q)                       # (S, A): value after backing up (s, a)
    q_new = np.repeat(Q[:, None, :], A, axis=1)              # (S, a_backed, a)
    idx = np.arange(A)
    q_new[:, idx, idx] = new_val
    pi_old = softmax(Q, beta)[:, None, :]
    pi_new = softmax(q_new, beta)
    g = ((pi_new - pi_old) * q_new).sum(axis=2)              # (S, A)
    need = need_row(Q, model, s_cur, gamma, beta)
    evb = g * need[:, None]
    return np.where(known, evb, -np.inf)


def argmax_random_tie(values, rng):
    """Flat index of the maximum; ties (within TIE_TOL) broken by rng."""
    flat = np.asarray(values, dtype=float).ravel()
    best = flat.max()
    ties = np.flatnonzero(flat >= best - TIE_TOL)
    return int(ties[0]) if len(ties) == 1 else int(ties[rng.randrange(len(ties))])


def predecessors(model, s):
    """Remembered state-actions whose model outcome is s."""
    rows, cols = np.nonzero(model["known"] & (model["next"] == s))
    return list(zip(rows.tolist(), cols.tolist()))


def new_model(n_states, n_actions):
    return {"known": np.zeros((n_states, n_actions), dtype=bool),
            "next": np.zeros((n_states, n_actions), dtype=np.int64),
            "reward": np.zeros((n_states, n_actions)),
            "term": np.zeros((n_states, n_actions), dtype=bool)}


# --- replay strategies -------------------------------------------------------------------------

def _apply_backup(Q, model, s, a, gamma, alpha):
    Q[s, a] += alpha * (backup_target(Q, model, s, a, gamma) - Q[s, a])


def _ps_push(queue, Q, model, s, a, gamma, threshold):
    p = abs(backup_target(Q, model, s, a, gamma) - Q[s, a])
    if p > threshold and p > queue.get((s, a), 0.0):
        queue[(s, a)] = p


def _ps_pop(queue):
    """Highest priority; ties by lowest (state, action)."""
    key = min(queue, key=lambda k: (-queue[k], k))
    del queue[key]
    return key


def run(maze, phases, method, seed, alpha=1.0, gamma=0.9, beta=5.0, n_replay=5,
        ps_threshold=1e-4, reward_goal=1.0, reward_step=0.0, max_steps=100000, clock=None):
    """Simulate one agent over the phases.

    Returns steps per episode, replay counts, and the final values Q and model (fresh arrays).

    phases: list of (goal_index, n_episodes). method: "md", "ps", "uniform" or "none".
    clock: optional zero-argument timer; if given, the time spent choosing and making replay
    backups is summed into "replay_time".
    """
    if method not in ("md", "ps", "uniform", "none"):
        raise ValueError(f"unknown method {method!r}")
    S, A = maze["n_states"], maze["n_actions"]
    act_rng = random.Random(seed)
    rep_rng = random.Random(seed + 1)
    Q = np.zeros((S, A))
    model = new_model(S, A)
    queue = {}
    steps, truncated = [], 0
    n_backups, n_slots, replay_time = 0, 0, 0.0
    start = maze["start"]
    for goal, n_episodes in phases:
        for _ in range(n_episodes):
            s, k = start, 0
            while True:
                pi = softmax(Q[s], beta)
                a = _sample(pi, act_rng)
                s2, r, term = env_step(maze, goal, s, a, reward_goal, reward_step)
                model["known"][s, a] = True
                model["next"][s, a] = s2
                model["reward"][s, a] = r
                model["term"][s, a] = term
                _apply_backup(Q, model, s, a, gamma, alpha)
                k += 1
                s_need = start if term else s2
                t0 = clock() if clock else 0.0
                n_slots += n_replay
                n_backups += _replay(method, Q, model, queue, s, a, s_need, n_replay, gamma,
                                     alpha, beta, ps_threshold, rep_rng)
                if clock:
                    replay_time += clock() - t0
                if term:
                    break
                if k >= max_steps:
                    truncated += 1
                    break
                s = s2
            steps.append(k)
    return {"steps": steps, "truncated": truncated, "backups": n_backups, "slots": n_slots,
            "replay_time": replay_time, "Q": Q, "model": model}


def _sample(p, rng):
    u = rng.random()
    acc = 0.0
    for i, pi in enumerate(p):
        acc += pi
        if u < acc:
            return i
    return len(p) - 1


def _replay(method, Q, model, queue, s, a, s_need, n_replay, gamma, alpha, beta, threshold,
            rng):
    if method == "none":
        return 0
    if method == "uniform":
        keys = np.flatnonzero(model["known"].ravel())
        for _ in range(n_replay):
            i = int(keys[rng.randrange(len(keys))])
            _apply_backup(Q, model, i // Q.shape[1], i % Q.shape[1], gamma, alpha)
        return n_replay
    if method == "md":
        for _ in range(n_replay):
            i = argmax_random_tie(md_evb(Q, model, s_need, gamma, beta, alpha), rng)
            _apply_backup(Q, model, i // Q.shape[1], i % Q.shape[1], gamma, alpha)
        return n_replay
    # prioritized sweeping
    _ps_push(queue, Q, model, s, a, gamma, threshold)
    for ps_, pa in predecessors(model, s):
        _ps_push(queue, Q, model, ps_, pa, gamma, threshold)
    done = 0
    for _ in range(n_replay):
        if not queue:
            break
        bs, ba = _ps_pop(queue)
        _apply_backup(Q, model, bs, ba, gamma, alpha)
        done += 1
        for ps_, pa in predecessors(model, bs):
            _ps_push(queue, Q, model, ps_, pa, gamma, threshold)
    return done
