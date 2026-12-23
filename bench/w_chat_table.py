"""Everything the techniques for chats with an assistant read of a set, as flat arrays (docs/bench/w6_criteria.md).

    python -m bench.w_chat_table --scratch DIR --sets lme_01 beam_a1 ...

One file per set under <scratch>/w_cache/chat. A question has `n` rows, one per memory it may see, in the order of the store,
and `t` words; a words x turns matrix is kept flat, one question after the other.

  per question   id kind group text no (no answer) m s (mem0's curve) A (the most BM25 can give) current window now weekday
                 lo (where its rows begin) tlo (its words) wlo (its words x turns)
  per word       term exempt (recency) covers (counts for the coverage) kept (not only in the frame of the question)
                 shape (brain/calc/w3/expect.py)
  per row        run session turn role (0 user, 1 assistant) size (words of the index) lex temporal share cov other
                 answers (the harness's reply, -1) prev next (in the session, -1) gold said pass50 pass100 look (signs of
                 the turn alone, LOOK) wish change (brain/calc/w6/wishes.py) arm (ARMS) holds (LongMemEval: all words of
                 the answer)
  words x turns  tf   opening (in the first two sentences)   told (in sentences that tell)
"""

import argparse
import datetime
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np

from bench import w_arms, w_data, w_ltr, w_view
from brain.calc.harness import dialogue, english
from brain.calc.harness import pipeline as P
from brain.calc.w1 import prior
from brain.calc.w3 import expect
from brain.calc.w6 import talk, tells, wishes

K1 = P.BM25_K1
OLD = (*w_ltr.ARMS, "cover:syn:loose")
STATIC = ("vec:blink:near", "vec:bekko:near", "vec:amgix:near", "vec:shimmer")
ARMS = (*OLD, *STATIC)
LOOK = ("place", "lateness", "log words", "digits", "asks", "names", "first person", "second person", "tells", "lines")
PASSAGES = (50, 100)
_FIRST = re.compile(r"\b(?:i|me|my|mine|we|us|our)\b", re.I)
_SECOND = re.compile(r"\b(?:you|your|yours)\b", re.I)


def folder(scratch):
    d = Path(scratch) / "w_cache" / "chat"
    d.mkdir(parents=True, exist_ok=True)
    return d


def cut(f, d, want):
    """[(raw words, size, {word of a question: how often}, tells?)] of the sentences of memory `d`."""
    text = f.texts[d]
    head = len(text) - len(dialogue.body(text))
    where = [(a + head, b + head) for a, b in tells.sentences(text[head:])] or [(head, len(text))]
    begins, parts = np.array([a for a, _ in where]), [[] for _ in where]
    for m in f.morph[text]:
        if m[2] >= head:
            parts[max(int(np.searchsorted(begins, m[2], side="right")) - 1, 0)].append(m)
    out = []
    for (a, b), p in zip(where, parts):
        tokens = [t for t, _ in w_view.surface_tokens(p, text)]
        n = {}
        for t in tokens:
            if t in want:
                n[t] = n.get(t, 0) + 1
        out.append((len(text[a:b].split()), len(tokens), n, tells.tells(text[a:b])))
    return out


def windows(words, most):
    """(first, last + 1) of runs of sentences that hold up to `most` words, one from every sentence that begins a run no
    other run contains."""
    out, b, total = [], 0, 0
    for a in range(len(words)):
        if b < a + 1:
            b, total = a + 1, words[a]
        while b < len(words) and total + words[b] <= most:
            total += words[b]
            b += 1
        if not out or b > out[-1][1]:
            out.append((a, b))
        total -= words[a]
    return out


class Cut:
    """The sentences of a store as counts of the words its questions use."""

    def __init__(self, f):
        self.vocab = {t: k for k, t in enumerate(sorted({t for q in f.qtok for t in q}))}
        some = [cut(f, d, self.vocab) for d in range(len(f.texts))]
        self.starts = np.cumsum([0, *map(len, some)])
        flat = [s for m in some for s in m]
        self.raw, self.size = np.array([s[0] for s in flat]), np.array([s[1] for s in flat], dtype=np.float64)
        self.count = np.zeros((len(self.vocab), len(flat)), dtype=np.float32)
        for k, s in enumerate(flat):
            for t, n in s[2].items():
                self.count[self.vocab[t], k] = n
        self.tells = np.array([s[3] for s in flat])
        self.nth = np.concatenate([np.arange(len(m)) for m in some])
        self.runs = {}

    def some(self, use):
        """(words x memories, size of each memory) of the sentences `use`."""
        c = np.add.reduceat(np.where(use, self.count, 0.0), self.starts[:-1], axis=1)
        return c, np.add.reduceat(np.where(use, self.size, 0.0), self.starts[:-1])

    def passages(self, most):
        """(words x passages, size, where the passages of each memory begin)."""
        if most not in self.runs:
            runs, begin = [], [0]
            for a, b in zip(self.starts, self.starts[1:]):
                runs += [(a + x, a + y) for x, y in windows(self.raw[a:b].tolist(), most)]
                begin.append(len(runs))
            r = np.array(runs)
            total = np.concatenate([np.zeros((len(self.vocab), 1)), np.cumsum(self.count, axis=1, dtype=np.float64)], axis=1)
            size = np.r_[0.0, np.cumsum(self.size)]
            self.runs[most] = (total[:, r[:, 1]] - total[:, r[:, 0]]).astype(np.float32), size[r[:, 1]] - size[r[:, 0]], np.array(begin)
        return self.runs[most]


def look(f, sessions, c):
    """The signs LOOK of every turn, read without a question."""
    n = len(f.ids)
    place, late = np.zeros(n), np.zeros(n)
    order = {s: k for k, s in enumerate(dict.fromkeys(sessions))}
    size = {}
    for s in sessions:
        size[s] = size.get(s, 0) + 1
    seen = {}
    out = np.zeros((n, len(LOOK)), dtype=np.float32)
    told = np.add.reduceat(np.where(c.tells, c.raw, 0), c.starts[:-1])
    for d, s in enumerate(sessions):
        k = seen.get(s, 0)
        seen[s] = k + 1
        place[d], late[d] = k / max(size[s] - 1, 1), order[s] / max(len(order) - 1, 1)
        body = dialogue.body(f.texts[d])
        words = max(len(body.split()), 1)
        out[d] = [*prior.shape(body, place[d], late[d]), len(_FIRST.findall(body)) / words, len(_SECOND.findall(body)) / words,
                  told[d] / words, body.count("\n") / words]
    return out


def states(f):
    """Per memory whether it states a wish and whether it tells of a change (brain/calc/w6/wishes.py)."""
    body = [dialogue.body(t) for t in f.texts]
    return np.array([wishes.wishes(b) for b in body]), np.array([wishes.changes(b) for b in body])


def add_states(name, scratch):
    """Writes the rows of `states` into a table that was made before there were any."""
    path = folder(scratch) / f"{name}.npz"
    with np.load(path, allow_pickle=False) as z:
        x = {k: z[k] for k in z.files}
    wish, change, k = [], [], 0
    for f in w_arms.frames(name, scratch):
        w, c = states(f)
        for i in range(len(f.queries)):
            n = int(x["q_n"][k])
            wish.append(w[:n])
            change.append(c[:n])
            k += 1
    x["r_wish"], x["r_change"] = np.concatenate(wish), np.concatenate(change)
    assert len(x["r_wish"]) == len(x["r_run"])
    tmp = path.with_suffix(f".{os.getpid()}.tmp.npz")
    np.savez(tmp, **x)
    os.replace(tmp, path)
    return x


def answer_words(name, scratch):
    """{question: the words of its answer} of a LongMemEval set, for short answers."""
    if name not in w_data.LME_SETS:
        return {}
    items = json.loads((w_data.lme_parts(Path(scratch)) / f"{name}.json").read_text(encoding="utf-8"))
    out = {}
    for x in items:
        t = set(english.normalise(re.findall(r"[a-z0-9]+", str(x["answer"]).lower())))
        if t and len(t) <= 6 and x["question_type"] != "single-session-preference":
            out[x["question_id"]] = t
    return out


def build(name, scratch):
    arms = w_arms.Arms(name, scratch)
    got = {a: arms.get(a) for a in ARMS}
    answers, q_, t_, r_, w_ = answer_words(name, scratch), [], [], [], []
    for j, f in enumerate(arms.frames):
        assert not f.multi, "a store with merged memories"
        c = Cut(f)
        open_, open_size = c.some(c.nth < 2)
        told, told_size = c.some(c.tells)
        session = [i.rsplit(":", 1)[0] for i in f.ids]
        number = {s: k for k, s in enumerate(dict.fromkeys(session))}
        sess = np.array([number[s] for s in session])
        assert (np.diff(sess) >= 0).all(), "sessions out of order"
        n = len(f.ids)
        turn = np.arange(n) - np.searchsorted(sess, sess)
        same = np.r_[False, sess[1:] == sess[:-1]]
        prev = np.where(same, np.arange(n) - 1, -1)
        nxt = np.where(np.r_[same[1:], False], np.arange(n) + 1, -1)
        answers_ = np.full(n, -1)
        answers_[f.pairs[:, 0]] = f.pairs[:, 1]
        role = np.array([a == "assistant" for a in f.author], dtype=np.int8)
        signs, stated = look(f, session, c), states(f)
        sizes = np.array([len(t) for t in f.tokens], dtype=np.float64)
        body = [{} for _ in range(n)]
        for d, toks in enumerate(f.tokens):
            for t in toks:
                if t in c.vocab:
                    body[d][t] = body[d].get(t, 0) + 1
        for i, q in enumerate(f.queries):
            nv, terms = f.nv[i], list(f.terms[i])
            at = [c.vocab[t] for t in terms]
            tf = np.array([[body[d].get(t, 0) for d in range(nv)] for t in terms], dtype=np.float32).reshape(len(terms), nv)
            idf = np.array([f.terms[i][t] for t in terms])
            A = float(idf.sum() * (K1 + 1) or 1.0)
            row = {"run": f.runs[:nv], "session": sess[:nv], "turn": turn[:nv], "role": role[:nv], "size": sizes[:nv],
                   "lex": f.lex[i, :nv], "temporal": f.temporal[i, :nv], "share": f.share[i, :nv], "cov": f.cov[i, :nv], "other": f.other[i, :nv],
                   "answers": np.where(answers_[:nv] < nv, answers_[:nv], -1), "prev": prev[:nv], "next": np.where(nxt[:nv] < nv, nxt[:nv], -1),
                   "gold": np.isin(np.arange(nv), f.gold_reps[i]), "look": signs[:nv], "opening_size": open_size[:nv], "told_size": told_size[:nv],
                   "arm": np.stack([got[a][j][i, :nv] for a in ARMS], axis=1).astype(np.float32)}
            # the best sentence that tells something, by the share of the question's weight it holds
            if terms and idf.sum() > 0:
                s = np.where(c.tells, idf @ (c.count[at] > 0), 0.0) / idf.sum()
                row["said"] = np.maximum.reduceat(s, c.starts[:-1])[:nv]
            else:
                row["said"] = np.zeros(nv)
            row["wish"], row["change"] = (x[:nv] for x in stated)
            for most in PASSAGES:
                count, size, begin = c.passages(most)
                upto = begin[nv]
                count, size = count[at][:, :upto], size[:upto]
                norm = K1 * (1 - P.BM25_B + P.BM25_B * size / max(size.mean(), 1e-9))
                s = (idf[:, None] * count * (K1 + 1) / (count + norm)).sum(axis=0) if terms else np.zeros(upto)
                row[f"pass{most}"] = np.maximum.reduceat(s, begin[:nv]) / A
            need = answers.get(q["id"].removesuffix("_abs"))
            row["holds"] = np.array([need <= set(f.tokens[d]) for d in range(nv)]) if need else np.zeros(nv, dtype=bool)
            r_.append(row)
            w_.append({"tf": np.minimum(tf, 255), "opening": np.minimum(open_[at][:, :nv], 255), "told": np.minimum(told[at][:, :nv], 255)})
            text, m = q["text"], f.morph[q["text"]]
            outside = talk.kept(text, [(t, x[2]) for x in m for t, _ in w_view.surface_tokens([x], text)])
            shape = expect.features(m)
            t_ += [(t, t in f.exempt.get(i, ()), t in f.cov_terms[i], outside.get(t, True),
                    shape.get(t, np.zeros(len(expect.NAMES)))) for t in terms]
            day = datetime.date.fromisoformat(f.epoch) + datetime.timedelta(days=int(q["now"]) - 1) if f.epoch else None
            q_.append({"id": q["id"], "kind": q["kind"], "group": f.groups[i], "text": text, "no": bool(f.no_answer[i]), "m": f.mem0[i, 0], "s": f.mem0[i, 1],
                       "A": A, "current": i in f.exempt, "window": bool(f.window[i]), "now": q["now"], "weekday": day.weekday() if day else -1,
                       "n": nv, "t": len(terms), "answer_known": bool(need)})
        arms.frames[j] = None                    # its texts are read
    out = {"q_" + k: np.array([x[k] for x in q_]) for k in q_[0]}
    out.update({"t_term": np.array([x[0] for x in t_]), "t_exempt": np.array([x[1] for x in t_]), "t_covers": np.array([x[2] for x in t_]),
                "t_kept": np.array([x[3] for x in t_]), "t_shape": np.array([x[4] for x in t_], dtype=np.float32)})
    out.update({"r_" + k: np.concatenate([x[k] for x in r_]) for k in r_[0]})
    out.update({"w_" + k: np.concatenate([x[k].astype(np.uint8).ravel() for x in w_]) for k in w_[0]})
    path = folder(scratch) / f"{name}.npz"
    tmp = path.with_suffix(f".{os.getpid()}.tmp.npz")
    np.savez(tmp, **out)
    os.replace(tmp, path)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--sets", nargs="+", required=True)
    ap.add_argument("--add", action="store_true", help="only add what a table of an earlier version lacks")
    a = ap.parse_args(argv)
    for name in a.sets:
        t0 = time.time()
        x = (add_states if a.add else build)(name, a.scratch)
        print(f"{name}: {len(x['q_id'])} questions, {len(x['r_run'])} rows, {len(x['t_term'])} words, {time.time() - t0:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
