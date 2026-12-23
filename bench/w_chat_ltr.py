"""Rankers fitted on chats with an assistant (docs/bench/w6_criteria.md).

    python -m bench.w_chat_ltr --scratch DIR --readers hsb ms a8m hsb+ms hsb+ms+a8m --out runs/w6/learned.json

A question is ranked among the candidates of bench/w_read.py: the 20 best turns of the user and the 10 best of the assistant.
Groups of signs, each a block of columns:

    old      what the trees of stage 2 read (bench/w_ltr.FEATURES)
    who      who speaks, who is asked for, whether that is the same
    turn     the turn alone: length, digits, names, questions, first person, how much of it tells, place in the session, whether
             it states a wish or a change
    text     best passage, best telling sentence, other length normalisations, the words outside the frame
    pair     what the turn before and the reply add: echo, hand-back, acknowledgement, borrowed words
    chat     the conversation: its best turn, its sum, the turn's place in it
    time     how old the turn is, whether a later one of the same speaker holds as much, the days the question names
    vec      static vectors
    ask      what kind of question it is
    prior    how likely such a turn is to answer anything (fitted without the question's fold)
    read_x   the small model x that reads question and turn together; "best later" is its best mark for a later turn of the
             same speaker

`Trees` are scikit-learn's HistGradientBoostingClassifier as in stage 2 (31 leaves, rate 0.05, 200 trees), `Linear` the pairwise
logistic ranker of brain/calc/w1/ltr.py. Every data set counts the same, every question of a set too.
"""

import argparse
import re
import sys
import time

import numpy as np

from bench import w_chat as C, w_chat_table as T, w_decide, w_read
from brain.calc.w1 import ltr
from brain.calc.w6 import ago, asks, turns, whose

OLD = tuple(T.OLD[:-1])                              # the twelve arms; the last of T.OLD is the coverage with near words
BLOCKS = {
    "old": ("score", "score / best", "1 / rank", "BM25", "coverage", "near coverage", "other speaker", "question turn", "size", "terms",
            *OLD, *(a + " / best" for a in OLD)),
    "who": ("assistant", "user asked for", "assistant asked for", "both asked for", "asked for"),
    "turn": (*T.LOOK, "wish", "change"),
    "text": ("passage 50", "passage 100", "passage 50 / best", "telling sentence", "telling / best", "BM25 b 1", "BM25 b 0.3", "BM25 without frame",
             "words held", "words missing", "heaviest word held", "told BM25"),
    "pair": ("repeats", "handed back", "echoed BM25", "acknowledged BM25", "borrowed BM25", "pair BM25", "turn before", "turn after"),
    "chat": ("session best", "of session best", "session sum", "rank in session", "session of best", "turns that match"),
    "time": ("days ago", "newer candidates", "outdone", "newest with its words", "named days"),
    "vec": (*C.SHORT, *(m + " / best" for m in C.SHORT)),
    "ask": ("how many", "when", "who where which", "yes or no", "wants advice", "order", "words asked", "request", "past", "state"),
    "prior": ("tells something", "tells / best"),
    **{f"read_{m}": (f"{m} logit", f"{m} logit - best", f"{m} 1 / rank", f"{m} logit - best later") for m in (*w_read.FILES, "a8m", *w_read.REASKED)}}
_ASK = [re.compile(p, re.I) for p in (
    r"\bhow\s+(?:many|much|long|often|old|far)\b|\btotal\b|몇|얼마", r"\bwhen\b|\bwhat\s+(?:time|date|day|month|year)\b|언제|며칠", r"\b(?:who|whose|where|which)\b|누구|어디|어느",
    r"^\W*(?:have|has|did|do|does|is|are|was|were|am)\b", r"\b(?:should|suggest|recommend|advice|tips?|ideas?|how\s+(?:can|do|should|would)\s+i|can\s+you\s+help|best\s+way)\b|추천|어떻게",
    r"\border\b|\bfirst\b|\bearliest\b|\blatest\b|순서|먼저")]


def over_best(x):
    m = x.max(initial=0.0)
    return x / m if m > 0 else x


def one_over_rank(x):
    """1 / rank, the largest first, ties to the later one."""
    r = np.empty(len(x))
    r[np.lexsort((-np.arange(len(x)), -x))] = np.arange(1, len(x) + 1)
    return 1.0 / r


def signs(q, at, readings=()):
    """{block: candidates x signs} of question `q` for the candidates `at`; `readings` {model: logits}."""
    top, out = float(q.ask("A")), {}
    lex, share, held = q.row("lex"), q.row("lex") / top, q.tf > 0
    base = C.score(q, {})
    arm = q.row("arm").astype(np.float64)
    old = arm[:, :len(OLD)]
    n = len(at)
    out["old"] = np.column_stack([base[at], over_best(base)[at], one_over_rank(base)[at], share[at], q.row("cov")[at], arm[at, len(OLD)],
                                  q.row("other")[at], q.row("share")[at], q.row("size")[at], np.full(n, q.t), old[at],
                                  old[at] / np.where(old.max(axis=0) > 0, old.max(axis=0), 1.0)])
    r, w = q.reply, q.whose
    out["who"] = np.column_stack([r[at], *(np.full(n, w == k) for k in (whose.USER, whose.ASSISTANT, whose.BOTH)),
                                  np.ones(n) if w == whose.BOTH else (r == (w == whose.ASSISTANT))[at]])
    out["turn"] = np.column_stack([q.row("look")[at], q.row("wish")[at], q.row("change")[at]])
    size, idf = q.row("size"), q.idf
    full = lambda cfg: (lambda s: s[0] / s[1])(C.lexical(q, cfg))  # noqa: E731
    got = idf @ held if q.t else np.zeros(q.n)
    told = C.bm25(q, q.count("told"), q.row("told_size"), idf) / top
    heavy = held[int(np.argmax(idf))] if q.t else np.zeros(q.n, dtype=bool)
    p50, said = q.row("pass50"), q.row("said")
    out["text"] = np.column_stack([p50[at], q.row("pass100")[at], over_best(p50)[at], said[at], over_best(said)[at], full({"b": 1.0})[at], full({"b": 0.3})[at],
                                   full({"frame": 1})[at], held.sum(axis=0)[at], (q.t - held.sum(axis=0))[at], heavy[at], told[at]])
    rep = turns.repeated(held, idf, q.prompt) if q.t else np.zeros(q.n)
    back = turns.hand_back(share, rep, q.prompt, r, 1.0)
    side = arm[:, [C.ARM["turn:prev"], C.ARM["turn:next"]]]
    out["pair"] = np.column_stack([rep[at], back[at], full({"echoed": 1.0})[at], full({"ack": 1.0})[at], full({"lend": 0.5})[at], full({"pair": 1})[at], side[at]])
    sess = q.row("session")
    best, total, hits = np.zeros(sess[-1] + 1), np.zeros(sess[-1] + 1), np.zeros(sess[-1] + 1)
    np.maximum.at(best, sess, share)
    np.add.at(total, sess, share)
    np.add.at(hits, sess, share > 0)
    b = best[sess]
    order = np.array([int(((sess == sess[d]) & (share > share[d])).sum()) for d in at])
    out["chat"] = np.column_stack([b[at], np.divide(share, b, out=np.zeros(q.n), where=b > 0)[at], total[sess][at], 1.0 / (1 + order), over_best(best)[sess][at],
                                   hits[sess][at]])
    run, now = q.row("run"), int(q.ask("now"))
    span = ago.window(str(q.ask("text")), now, int(q.ask("weekday"))) if q.ask("weekday") >= 0 else None
    same = np.array([int(((at > d) & (r[at] == r[d]) & (got[at] >= got[d] - 1e-9)).sum()) for d in at])
    done = turns.outdone(held, r) if q.t else np.zeros(q.n, dtype=bool)
    out["time"] = np.column_stack([np.log1p(np.maximum(now - run[at], 0)), np.arange(n)[::-1] / max(n - 1, 1), done[at], same == 0,
                                   np.array(ago.nearness(run[at], span)) if span else np.full(n, -1.0)])
    v = arm[:, [C.ARM[a] for a in C.SHORT.values()]]
    out["vec"] = np.column_stack([v[at], v[at] / np.where(v.max(axis=0) > 0, v.max(axis=0), 1.0)])
    text = str(q.ask("text"))
    out["ask"] = np.tile([*(float(bool(p.search(text))) for p in _ASK), len(text.split()), *(q.kind == k for k in (asks.REQUEST, asks.PAST, asks.STATE))],
                         (n, 1))
    f = q.more["fact"]
    out["prior"] = np.column_stack([f[at], f[at] / f[at].max(initial=1e-9)])
    for m, x in readings.items() if readings else ():
        later = np.array([max((x[k] for k in range(j + 1, n) if r[at[k]] == r[at[j]]), default=x[j] - 10.0) for j in range(n)])
        out[f"read_{m}"] = np.column_stack([x, x - x.max(), one_over_rank(x), x - later])
    return {k: np.asarray(x, dtype=np.float64).reshape(n, len(BLOCKS[k])) for k, x in out.items()}


class Pool:
    """The candidates of every question of a half with their signs. `q[k]` is the number of the question of row k."""

    def __init__(self, half, readers=()):
        self.half, blocks, self.at, self.y, self.q = half, [], [], [], []
        read = {}
        for name in dict.fromkeys(half.sets):
            read[name] = {}
            for m in readers:
                with np.load(w_read.folder(half.scratch, m) / f"{name}.npz") as z:
                    read[name][m] = z["at"], z["begin"], z["logit"]
        seen = {}
        for k, q in enumerate(half.qs):
            name = half.sets[k]
            i = seen[name] = seen.get(name, -1) + 1
            at, logits = w_read.candidates(q), {}
            for m, (a, begin, x) in read[name].items():
                assert np.array_equal(a[begin[i]:begin[i + 1]], at)
                logits[m] = x[begin[i]:begin[i + 1]]
            blocks.append(signs(q, at, logits))
            self.at.append(at)
            self.y.append(q.row("gold")[at])
            self.q.append(np.full(len(at), k))
        self.begin = np.r_[0, np.cumsum([len(a) for a in self.at])]
        self.x = {b: np.concatenate([s[b] for s in blocks]) for b in blocks[0]}
        self.at, self.y, self.q = (np.concatenate(v) for v in (self.at, self.y, self.q))
        self.said = np.concatenate([q.reply[self.at[a:b]] for q, a, b in zip(half.qs, self.begin, self.begin[1:])])
        self.has = np.zeros(len(half.qs), dtype=bool)
        self.has[self.q[self.y]] = True

    def columns(self, blocks):
        return np.hstack([self.x[b] for b in blocks])

    def weights(self, use):
        """Per row: every data set 1, every question of a set the same, every candidate of a question the same."""
        w = np.zeros(len(self.q))
        for s in self.half.half:
            of = np.unique(self.q[use & (self.half.source[self.q] == s)])
            if len(of):
                n = np.diff(self.begin)[of]
                w[np.isin(self.q, of)] = np.repeat(1.0 / (len(of) * n), n)
        return np.where(use, w, 0.0)

    def firsts(self, p):
        """Positions of the first memories when the candidates are ordered by `p`; ties to the later turn."""
        out = np.full(len(self.half.qs), -1)
        for k, (a, b) in enumerate(zip(self.begin, self.begin[1:])):
            if b > a:
                out[k] = self.at[b - 1 - int(np.argmax(p[a:b][::-1]))]
        return out

    def order(self, p, k):
        """Rows of question `k`, best first."""
        a, b = self.begin[k], self.begin[k + 1]
        return a + np.lexsort((-np.arange(b - a), -p[a:b]))


class Trees:
    def __init__(self, blocks, seeds=1, **more):
        self.blocks, self.seeds, self.more = blocks, seeds, more

    def fit(self, pool, use):
        from sklearn.ensemble import HistGradientBoostingClassifier
        use = use & pool.has[pool.q]
        x, y, w = pool.columns(self.blocks)[use], pool.y[use], pool.weights(use)[use]
        setting = {"max_leaf_nodes": 31, "learning_rate": 0.05, "max_iter": 200, "l2_regularization": 1.0, "early_stopping": False,
                   **({"max_features": 0.5} if self.seeds > 1 else {}), **self.more}
        self.models = [HistGradientBoostingClassifier(random_state=r, **setting).fit(x, y, sample_weight=w * len(w) / w.sum()) for r in range(self.seeds)]
        return self

    def predict(self, pool, rows):
        x = pool.columns(self.blocks)[rows]
        return np.mean([m.predict_proba(x)[:, 1] for m in self.models], axis=0)


class Linear:
    """Signs in units of their spread among the candidates of a question."""

    def __init__(self, blocks, l2=1.0):
        self.blocks, self.l2 = blocks, l2

    def fit(self, pool, use):
        x = pool.columns(self.blocks)
        use = use & pool.has[pool.q]
        self.sd = np.where(x[use].std(axis=0) > 1e-9, x[use].std(axis=0), 1.0)
        d, w, n = [], [], {s: 0 for s in pool.half.half}
        ks = np.unique(pool.q[use])
        for k in ks:
            n[pool.half.source[k]] += 1
        for k in ks:
            a, b = pool.begin[k], pool.begin[k + 1]
            dd, ww = ltr.pairs(x[a:b] / self.sd, pool.y[a:b])
            d.append(dd)
            w.append(ww * len(ks) / (len(n) * n[pool.half.source[k]]))
        self.w = ltr.fit(np.concatenate(d), np.concatenate(w), l2=self.l2)
        return self

    def predict(self, pool, rows):
        return pool.columns(self.blocks)[rows] / self.sd @ self.w


def cross_fitted(make, pool, only=None):
    """Per row what a ranker fitted without the question's fold gives it; `only`: data sets to fit on."""
    p, fold = np.zeros(len(pool.q)), pool.half.fold[pool.q]
    fit = np.ones(len(pool.q), dtype=bool) if only is None else np.isin(pool.half.source[pool.q], only)
    for f in range(w_decide.FOLDS):
        p[fold == f] = make().fit(pool, fit & (fold != f)).predict(pool, fold == f)
    return p


NEW = ("old", "who", "turn", "text", "pair", "chat", "time", "vec", "ask", "prior")


def rankers(groups):
    """The rankers to compare; `groups`: sets of readers like "hsb+ms", one ranker each."""
    out = {"trees_old": lambda: Trees(("old",)), "trees_old + who": lambda: Trees(("old", "who")), "trees_new": lambda: Trees(NEW), "linear": lambda: Linear(NEW)}
    for g in groups:
        blocks = (*NEW, *(f"read_{m}" for m in g.split("+")))
        out[f"trees_read {g}"] = lambda blocks=blocks: Trees(blocks)
    if groups:
        out[f"linear_read {groups[-1]}"] = lambda blocks=blocks: Linear(blocks)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--readers", nargs="*", default=[], help="sets of readers like hsb+ms, one ranker for each")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    t0 = time.time()
    half = C.Half(a.scratch)
    C.teach(half, ("fact",))
    base, who = (half.hits(half.firsts(c)[0]) for c in ({}, {"who": 0.0}))
    readers = list(dict.fromkeys(m for g in a.readers for m in g.split("+")))
    pool = Pool(half, readers)
    print(f"{len(pool.q)} candidates in {time.time() - t0:.0f} s; a right one among them: " + " ".join(f"{s} {v:.3f}" for s, v in half.by_source(pool.has).items()))
    out = {"reach": half.by_source(pool.has)}
    print(C.line("who", C.compare(half, who, base)))
    for m in readers:                                # the reader alone, and the reader with the rule for the speaker
        x = pool.x[f"read_{m}"][:, 0]
        wrong = pool.x["who"][:, BLOCKS["who"].index("asked for")] == 0
        for label, p in ((f"read_{m}", x), (f"read_{m} + who", x - 1e3 * wrong)):
            out[label] = C.compare(half, half.hits(pool.firsts(p)), base)
            print(C.line(label, out[label]), flush=True)
    for label, make in rankers(a.readers).items():
        if a.only and label not in a.only:
            continue
        t1 = time.time()
        ok = half.hits(pool.firsts(cross_fitted(make, pool)))
        out[label] = {**C.compare(half, ok, base), "against who": C.compare(half, ok, who)}
        print(C.line(label, out[label]), f"| against who {out[label]['against who']['delta']:+.4f} | {time.time() - t1:.0f} s", flush=True)
    if a.out:
        C.dump(a.out, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
