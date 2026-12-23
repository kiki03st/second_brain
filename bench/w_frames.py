"""The R1 final harness (brain/calc/harness, commit b4fa5df) as arrays: one row per question, one
column per memory. A technique changes a score matrix; everything after it is replayed unchanged.

    frame = build(store, dedup, kiwi)     # once per store
    base  = frame.fuse(frame.lex)         # stage 9 of the harness from a lexical score matrix
    rows  = frame.finish(base)            # stages 10-12: discounts, hand-off, groups, recency

`rows` is a dict of arrays over the questions: `top` (score of the first group, -inf when nothing
is retrieved), `rank` (1-based rank of the first group holding a gold memory, 0 when none), `hit`,
`cov` / `other` / `window` (what the harness's decision reads), `pos` (the first group's best
member). The calibration and the decision are in bench/w_decide.py.

The replay is exact: tests/test_w_frames.py compares it with `pipeline.search`, question by
question, and docs/bench/w1.md records that it reproduces the harness's published hits.

Every array is float64 and every sum runs in the harness's order, so equal evidence gives equal
floats and ties resolve the same way (the newest group first).
"""

import copy
import math

import numpy as np

from brain.calc import bm25, om_hybrid
from brain.calc.harness import dialogue, pipeline as P, recency


# ---------------------------------------------------------------- BM25 over postings

class Postings:
    """BM25 (and other scorers') inputs over the first `n` token lists, as arrays."""

    def __init__(self, docs):
        self.n = len(docs)
        self.len = np.array([len(d) for d in docs], dtype=np.float64)
        self.avgdl = sum(len(d) for d in docs) / self.n if self.n else 0.0
        post = {}
        for k, d in enumerate(docs):
            tf = {}
            for t in d:
                tf[t] = tf.get(t, 0) + 1
            for t, f in tf.items():
                post.setdefault(t, ([], []))
                post[t][0].append(k)
                post[t][1].append(f)
        self.post = {t: (np.array(p), np.array(f, dtype=np.float64)) for t, (p, f) in post.items()}

    def df(self, term):
        p = self.post.get(term)
        return 0 if p is None else len(p[0])

    def idf(self, term):
        """brain.calc.bm25.idf."""
        n = self.df(term)
        return math.log((self.n - n + 0.5) / (n + 0.5) + 1.0)

    def norm(self, k1=P.BM25_K1, b=P.BM25_B):
        if not self.avgdl:
            return np.full(self.n, k1)
        return k1 * (1 - b + b * self.len / self.avgdl)

    def bm25(self, terms, weights=None, k1=P.BM25_K1, b=P.BM25_B):
        """One score per document; `weights` {term: query weight} (1 when absent)."""
        s = np.zeros(self.n)
        norm = self.norm(k1, b)
        for t in terms:
            p = self.post.get(t)
            if p is None:
                continue
            pos, f = p
            v = self.idf(t) * f * (k1 + 1) / (f + norm[pos])
            s[pos] += v if weights is None else weights.get(t, 1.0) * v
        return s


# ---------------------------------------------------------------- one store

class Frame:
    """See the module docstring. Attributes ending in an underscore-free plural are lists over
    memories (`tokens`, `texts`, `author`) or questions (`queries`, `terms`, `qtok`)."""

    def ask(self, i, qtok, named, temporal):
        """Stages 5-8 of the harness for question `i` asked with the lexical tokens `qtok` and the named
        authors `named`; `temporal(lex)` gives the temporal arm's scores for the BM25 list."""
        store, nv = self.store, self.nv[i]
        post = self.post[nv]
        self.qtok[i], self.named[i] = qtok, named
        self.mem0[i] = om_hybrid.mem0_params(len(qtok))
        self.lex[i, :nv] = post.bm25(list(dict.fromkeys(qtok)))
        t = temporal(self.lex[i, :nv].tolist())
        self.temporal[i, :nv] = t
        self.window[i] = any(x > 0 for x in t)
        terms = P.query_terms(store, nv, qtok)
        self.terms[i] = terms
        ct = {t_: w for t_, w in terms.items()
              if not P.undated_calendar(t_, bool(self.window[i]), store, nv)}
        self.cov_terms[i] = ct
        total = sum(ct.values())
        if total <= 0:
            self.cov[i, :nv] = 1.0
        else:
            c = np.zeros(nv)
            for t_, w in ct.items():
                p = post.post.get(t_)
                if p is not None:
                    c[p[0]] += w
            self.cov[i, :nv] = c / total
        self.share[i] = 0.0
        for p in self.asks:
            if p < nv and self.lex[i, p] > 0:
                self.share[i, p] = dialogue.asked_share(store["bm25"][nv], terms, store["stated"][p], p)
        self.other[i], self.allow[i] = False, True
        if named:
            self.other[i, :nv] = [(a != "" and a not in named) for a in self._author[:nv]]
            if len(self.pairs):
                self.allow[i] = [self.author[b] in named for b in self.pairs[:, 1]]

    def fork(self):
        """A copy whose question rows can be asked again without touching this frame."""
        g = copy.copy(self)
        for k in ("lex", "temporal", "share", "cov", "other", "mem0", "allow", "window"):
            setattr(g, k, getattr(self, k).copy())
        for k in ("qtok", "terms", "cov_terms", "named"):
            setattr(g, k, list(getattr(self, k)))
        return g

    def fuse(self, lex, arms=()):
        """pipeline.fuse for every question: the mean of BM25 through mem0's logistic and each arm
        over its top; an arm that is empty for the whole question is left out of the mean."""
        parts = self.lex_norm(lex)
        count = np.ones((len(self.queries), 1))
        for a in (self.temporal, *arms):
            top = a.max(axis=1, keepdims=True) if a.shape[1] else np.zeros((a.shape[0], 1))
            on = top > 0
            parts = parts + np.where((a > 0) & on, a / np.where(on, top, 1.0), 0.0)
            count = count + on
        return parts / count

    def lex_norm(self, lex):
        """mem0's logistic curve of a BM25-scaled score, 0 where the score is 0."""
        m = self.mem0[:, :1]
        s = self.mem0[:, 1:]
        return np.where(lex > 0, 1.0 / (1.0 + np.exp(-s * (lex - m))), 0.0)

    def finish(self, fused, q_discount=P.Q_DISCOUNT, attr=P.ATTR_WEIGHT, handoff=P.HANDOFF,
               use_recency=True):
        """Discounts, question-to-reply hand-off, groups, recency; then what the decision reads."""
        Q, D = fused.shape
        s = np.where(self.share > 0, fused * (1 - q_discount * self.share), fused)
        s = np.where(self.other & (s > 0), s * attr, s)
        s = np.where(fused > 0, s, fused)
        via = {}
        if len(self.pairs):
            a, b = self.pairs[:, 0], self.pairs[:, 1]
            lift = handoff * fused[:, a] * self.share[:, a]
            ok = self.allow & (fused[:, a] > 0) & self.vis[:, b] & (lift > s[:, b])
            if ok.any():
                s = s.copy()
                qi, k = np.nonzero(ok)
                s[qi, b[k]] = lift[qi, k]
                via = {(int(i), int(b[j])): int(a[j]) for i, j in zip(qi, k)}
        # groups: the group's score sits at its newest visible member, 0 elsewhere
        g = s
        member = {}
        if self.multi:
            g = s.copy()
            for pos in self.multi:
                sub = s[:, pos]                       # Q x members, members in ingest order
                best = sub.argmax(axis=1)             # first of equal maxima, as the harness
                vis = self.vis[:, pos]
                last = vis.shape[1] - 1 - np.argmax(vis[:, ::-1], axis=1)
                some = vis.any(axis=1)
                g[:, pos] = 0.0
                rows = np.nonzero(some)[0]
                arr = np.array(pos)
                g[rows, arr[last[rows]]] = sub[rows, best[rows]]
                for i in rows:
                    member[(int(i), int(arr[last[i]]))] = int(arr[best[i]])
        top_pos = D - 1 - np.argmax(g[:, ::-1], axis=1)
        top = g[np.arange(Q), top_pos]
        rank = np.zeros(Q, dtype=np.int64)
        for i, reps in enumerate(self.gold_reps):
            if not len(reps):
                continue
            row = g[i]
            v = row[reps]
            k = np.lexsort((reps, v))[-1]
            if v[k] > 0:
                rank[i] = 1 + int((row > v[k]).sum()) + int(((row == v[k]) & (self.index > reps[k])).sum())
        if use_recency:
            for i in self.current:
                self._recency(i, g[i], member, top, top_pos, rank)
        found = top > 0
        cov = np.ones(Q)
        other = np.zeros(Q, dtype=bool)
        best_pos = np.full(Q, -1)
        for i in np.nonzero(found)[0]:
            i = int(i)
            r = int(top_pos[i])
            cov[i] = self.group_coverage(i, r, via)
            bp = member.get((i, r), r)
            best_pos[i] = bp
            other[i] = bool(self.other[i, bp])
        return {"top": np.where(found, top, -np.inf), "rank": rank, "hit": rank == 1, "cov": cov,
                "other": other, "window": self.window, "pos": best_pos, "scores": g, "member": member,
                "via": via}

    def group_coverage(self, i, rep, via):
        """The best coverage of question `i` by a member of the group whose newest visible member is `rep`."""
        members = [p for p in self.members.get(self.root[rep], [rep]) if self.vis[i, p]]
        return max(self._coverage(i, p, via.get((i, p))) for p in members)

    def _coverage(self, i, p, via):
        if via is None:
            return self.cov[i, p]
        toks = list(self.tokens[p]) + self.tokens[via]
        return max(P.coverage(self.cov_terms[i], toks), self.cov[i, p])

    def _recency(self, i, row, member, top, top_pos, rank):
        """pipeline.rescore for a question that asks for the current state."""
        reps = np.nonzero(row > 0)[0]
        if not len(reps):
            return
        groups = list(range(len(reps)))
        final = [float(row[r]) for r in reps]
        rep = {k: int(r) for k, r in enumerate(reps)}
        best_pos = {k: member.get((i, int(r)), int(r)) for k, r in enumerate(reps)}
        order = sorted(groups, key=lambda k: (-final[k], -rep[k]))
        order, final = P.rescore(order, groups, final, best_pos, rep, self.store, self.terms[i],
                                 True, self.exempt[i])
        top[i] = final[order[0]]
        top_pos[i] = rep[order[0]]
        gold = set(int(x) for x in self.gold_reps[i])
        rank[i] = next((k for k, o in enumerate(order, 1) if rep[o] in gold), 0)


def build(st, dedup, kiwi):
    """The Frame of one store {episodes, queries}."""
    f = Frame()
    if dedup:
        store = P.build(st["episodes"], kiwi)
    else:
        saved = P.dedup_roots
        P.dedup_roots = lambda texts, analyser: list(range(len(texts)))
        try:
            store = P.build(st["episodes"], kiwi)
        finally:
            P.dedup_roots = saved
    f.store = store
    f.queries = st["queries"]
    f.ids, f.runs, f.texts = store["ids"], store["runs"], store["texts"]
    f.tokens, f.author, f.root = store["tokens"], store["author"], store["root"]
    Q, D = len(f.queries), len(f.ids)
    f.index = np.arange(D)
    pos_of = {i: k for k, i in enumerate(f.ids)}
    members = {}
    for p, r in enumerate(f.root):
        members.setdefault(r, []).append(p)
    f.members = members
    f.multi = [m for m in members.values() if len(m) > 1]
    nxt = store["next_turn"]
    f.pairs = np.array(sorted(nxt.items()), dtype=np.int64).reshape(-1, 2)

    f.lex = np.zeros((Q, D))
    f.temporal = np.zeros((Q, D))
    f.share = np.zeros((Q, D))
    f.cov = np.zeros((Q, D))
    f.other = np.zeros((Q, D), dtype=bool)
    f.vis = np.zeros((Q, D), dtype=bool)
    f.mem0 = np.zeros((Q, 2))
    f.allow = np.ones((Q, len(f.pairs)), dtype=bool)
    f.window = np.zeros(Q, dtype=bool)
    f.nv, f.qtok, f.terms, f.cov_terms, f.named, f.exempt = [], [], [], [], [], {}
    f.current, f.gold_reps, f.no_answer = [], [], np.zeros(Q, dtype=bool)
    f.split = np.array([q["split"] == "dev" for q in f.queries])
    f.groups = [q["group"] for q in f.queries]
    f.epoch = st.get("epoch")
    analyser = store["analyser"]
    f.analyser = analyser
    f.post = {}
    f.asks = [p for p, x in enumerate(store["stated"]) if x is not None]
    f._author = np.array([a if a is not None else "" for a in f.author], dtype=object)
    for i, q in enumerate(f.queries):
        nv = P.visible_count(f.runs, q["now"])
        f.nv.append(nv)
        f.vis[i, :nv] = True
        if nv not in f.post:
            f.post[nv] = Postings(f.tokens[:nv])
            store["bm25"][nv] = bm25.bm25_index(f.tokens[:nv], P.BM25_K1, P.BM25_B)
        qtok = P.lexical_tokens(q["text"], analyser)
        named = dialogue.actors(q["text"], dialogue.named_authors(store["author_terms"], qtok))
        for lst in (f.qtok, f.terms, f.cov_terms, f.named):
            lst.append(None)
        f.ask(i, dialogue.without_named(qtok, store["author_terms"], named), named,
              lambda lex, q=q, nv=nv: P.temporal_scores(store, nv, q["text"], q["now"], lex))
        if recency.asks_for_current(q["text"], analyser):
            f.current.append(i)
            f.exempt[i] = recency.version_exempt(q["text"], analyser)
        gold = set(q["gold"])
        f.no_answer[i] = not gold
        reps = set()
        for g in gold:
            if g in pos_of and pos_of[g] < nv:
                reps.add(max(p for p in members[f.root[pos_of[g]]] if p < nv))
        f.gold_reps.append(np.array(sorted(reps), dtype=np.int64))
    return f


def concat(parts):
    """The rows of several stores as one (without the per-store score matrices and maps)."""
    keys = [k for k in parts[0] if k not in ("scores", "member", "via")]
    return {k: np.concatenate([p[k] for p in parts]) for k in keys}
