"""Every technique as an arm: a questions x memories array on one common scale.

An arm is a *share*: how much of the evidence the question could at most collect a memory does hold,
between 0 and 1. For BM25 the most a question can collect is A = sum of idf * (k1 + 1) over its terms.
Arms are mixed as a convex combination of shares (Bruch, Gai and Ingber, "An Analysis of Fusion
Functions for Hybrid Retrieval", TOIS 2023) and scaled back by A, so the rest of the harness still
reads a BM25-sized number:

    lex' = A * ((1 - sum of w) * lex / A + sum of w_a * share_a)

With every weight 0 this is the baseline, exactly. `Arms(name)` computes an arm on first use and
keeps it under <scratch>/w_cache/arms.
"""

import collections
import hashlib
import os
import pickle
import re
from pathlib import Path

import numpy as np

from bench import w_data, w_dense, w_frames, w_model1, w_new, w_tables, w_vectors, w_view
from brain.calc.harness import pipeline as P
from brain.calc.harness import dialogue
from brain.calc.w1 import chars, context, feedback, hub, lexical, prior, proximity, static, translate

K1 = P.BM25_K1


def frames(name, scratch):
    """The frames of a set, built once and kept in the scratch cache."""
    path = Path(scratch) / "w_cache" / f"{name}.pkl"
    if path.exists():
        with open(path, "rb") as fh:
            return pickle.load(fh)
    from bench import rrsi_eval, rrsi_ood_diag
    from brain.calc import hs_temporal
    hs_temporal.build_links = rrsi_ood_diag.lazy_build_links
    kiwi, out, known = rrsi_eval._kiwi(), [], {}
    if name.startswith("cm_"):                                      # its stores share most of their chats
        kiwi = P.Analyser(kiwi)

    def morph(f, t):
        if t not in known:
            known[t] = [(m.form, m.tag, m.start, m.len) for m in f.analyser.tokenize(t)]
        return known[t]
    for st in w_data.load(name, scratch):
        f = w_frames.build(st, name in w_data.DEDUP, kiwi)
        want = set(f.texts) | {q["text"] for q in f.queries}        # remembered, unless only the headless text was read
        f.morph = {t: morph(f, t) for t in want}
        f.analyser, f.store = None, {**f.store, "analyser": None}
        out.append(f)
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    with open(tmp, "wb") as fh:
        pickle.dump(out, fh, protocol=5)
    os.replace(tmp, path)
    return out


def attributed(f):
    """A store of dialogue turns: its memories have authors."""
    return any(a is not None for a in f.author)


def noun_tokens(f, text):
    """The distinct tokens of the nouns of a text; every Latin word counts (it has no finer tag)."""
    cache = f.__dict__.setdefault("_nouns", {})
    if text not in cache:
        keep = [m for m in f.morph[text] if m[1] in ("NNG", "NNP", "SL")]
        cache[text] = {t for t, _ in w_view.surface_tokens(keep, text)}
    return cache[text]


_AUX = re.compile(r"\b(?:did|does|do|has|have|had|is|was|are|were|will|would|can|could|should)\s+"
                  r"(?:(?:the|a|an|his|her|their|[A-Z][a-z]+(?:'s)?|and|he|she|they|it|you|we|i)\s+)*([a-z]+)")


def part_weight(f, text):
    """SmartSearch's term weights {token: weight}: proper nouns 3 (+1 as named entities), nouns 2,
    verbs 1. Korean by the analyser's tags; an English word is a proper noun when capitalised
    inside the sentence, a verb when it follows an auxiliary and its subject, else a noun."""
    out = {}
    verbs = {m.start(1) for m in _AUX.finditer(text)}
    for m in f.morph[text]:
        form, tag, start, _ = m
        for t, _ in w_view.surface_tokens([m], text):
            if tag == "NNP" or (tag == "SL" and start > 0 and text[start].isupper()):
                w = 4.0
            elif tag in w_view.VERBAL or start in verbs:
                w = 1.0
            else:
                w = 2.0
            out[t] = max(w, out.get(t, 0.0))
    return out


class Arms(w_new.NewArms, w_dense.DenseArms):
    def __init__(self, name, scratch):
        self.name, self.scratch = name, Path(scratch)
        self.frames = frames(name, scratch)
        self.dir = self.scratch / "w_cache" / "arms" / name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.mem, self._words, self._pos, self._near = {}, None, None, {}

    def over(self, new_frames, name):
        """The same set asked through other frames (forks of these), with a cache of its own."""
        b = Arms.__new__(Arms)
        b.name, b.scratch, b.frames = self.name, self.scratch, new_frames
        b.dir = self.dir.parent / name
        b.dir.mkdir(exist_ok=True)
        b.mem, b._words, b._pos, b._near = {}, None, None, {}
        return b

    # ------------------------------------------------ helpers

    def words(self):
        if self._words is None:
            ko, en = w_vectors.Korean(self.scratch), w_vectors.English(self.scratch)
            self._words = [w_view.Words(f, ko, en) for f in self.frames]
        return self._words

    def near(self, table, level):
        """The translated counts of every frame under a word table (bench/w_tables.py)."""
        if (table, level) not in self._near:
            t = w_tables.table(table, self.scratch)
            keep = w_tables.LEVELS[table, level]
            self._near[table, level] = [w_tables.Near(f, t, keep) for f in self.frames]
        return self._near[table, level]

    def positions(self):
        """Per frame {token: {memory: array of its positions}}."""
        if self._pos is None:
            self._pos = []
            for f in self.frames:
                want = {t for q in f.qtok for t in q}
                out = {}
                for d, toks in enumerate(f.tokens):
                    for k, t in enumerate(toks):
                        if t in want:
                            out.setdefault(t, {}).setdefault(d, []).append(k)
                self._pos.append({t: {d: np.array(p) for d, p in m.items()} for t, m in out.items()})
        return self._pos

    def get(self, arm):
        """The arm's arrays, one per frame."""
        if arm not in self.mem:
            path = self.dir / (hashlib.sha256(arm.encode()).hexdigest()[:16] + ".npz")
            if path.exists():
                with np.load(path, allow_pickle=False) as z:
                    self.mem[arm] = [z[f"a{k}"].astype(np.float64) for k in range(len(self.frames))]
            else:
                kind, *args = arm.split(":")
                vals = getattr(self, "arm_" + kind)(*args)
                tmp = path.with_suffix(f".{os.getpid()}.tmp.npz")
                np.savez(tmp, **{f"a{k}": v for k, v in enumerate(vals)})
                os.replace(tmp, path)
                self.mem[arm] = vals
        return self.mem[arm]

    def per_question(self, fn):
        out = []
        for j, f in enumerate(self.frames):
            a = np.zeros(f.lex.shape)
            for i in range(len(f.queries)):
                a[i, :f.nv[i]] = fn(j, f, i)
            out.append(a)
        return out

    # ------------------------------------------------ arms (shares in [0, 1])

    def attainable(self):
        """A of every question, per frame (questions x 1); 1 for a question without terms."""
        if "_A" not in self.mem:
            self.mem["_A"] = [np.array([[sum(t.values()) * (K1 + 1) or 1.0] for t in f.terms])
                              for f in self.frames]
        return self.mem["_A"]

    def arm_bigram(self):
        """BM25 over Hangul character bigrams, as a share of its own attainable maximum."""
        out = []
        for f in self.frames:
            docs = [chars.bigrams(t) for t in f.texts]
            posts, a = {}, np.zeros(f.lex.shape)
            for i, q in enumerate(f.queries):
                nv = f.nv[i]
                if nv not in posts:
                    posts[nv] = w_frames.Postings(docs[:nv])
                p = posts[nv]
                g = list(dict.fromkeys(chars.bigrams(q["text"])))
                top = sum(p.idf(t) for t in g) * (K1 + 1)
                if top > 0:
                    a[i, :nv] = p.bm25(g) / top
            out.append(a)
        return out

    def arm_maxsim(self):
        w = self.words()

        def one(j, f, i):
            v = w_view.view(f, i)
            return static.maxsim(w[j].term_matrix(f, i), v.idf) if v.terms else 0.0
        return self.per_question(one)

    def arm_bridge(self, table, level):
        """MGMem's vocabulary bridge without its neural encoder: only question terms a memory lacks may be
        stood in for by a near word, and when the question names a speaker only that speaker's turns
        may use it. The share of the question's weight that is bridged."""
        near = self.near(table, level)

        def one(j, f, i):
            v = w_view.view(f, i)
            if not v.terms:
                return 0.0
            s = (np.where(v.tf > 0, 0.0, np.minimum(near[j].tf(i, v.terms, v.n), 1.0)) * v.idf[:, None]).sum(axis=0)
            return np.where(f.other[i, :v.n], 0.0, s) / v.idf.sum()
        return self.per_question(one)

    def arm_cover(self, table, level):
        """The harness's coverage with a missing term counted by its translated count, at most 1."""
        near = self.near(table, level)

        def one(j, f, i):
            ct = f.cov_terms[i]
            total = sum(ct.values())
            if total <= 0:
                return 1.0
            nv, terms = f.nv[i], list(ct)
            have = np.zeros((len(terms), nv))
            for k, t in enumerate(terms):
                p = f.post[nv].post.get(t)
                if p is not None:
                    have[k, p[0]] = 1.0
            soft = np.maximum(have, np.minimum(near[j].tf(i, terms, nv), 1.0))
            return np.maximum((soft * np.array(list(ct.values()))[:, None]).sum(axis=0) / total, f.cov[i, :nv])
        return self.per_question(one)

    def arm_model1(self, which="sig", lam=0.3):
        """Boytsov and Kolter's IBM Model 1 score over the most a memory could score. The background
        P(term | store) counts an unseen term half a time (the toolkit's 1e-9 suits a corpus of
        millions, not a store of hundreds)."""
        want = {t for f in self.frames for q in f.qtok for t in q}
        table = {}
        for lang in ("ko", "en"):
            table.update(w_model1.load(self.scratch, lang, want, which == "sig"))

        def one(j, f, i):
            v = w_view.view(f, i)
            if not v.terms:
                return 0.0
            post = f.post[f.nv[i]].post
            parts = np.array([translate.explain(table.get(t, {}), t, w_tables.OWN, post, v.dl) for t in v.terms])
            s, top = translate.score(parts, np.maximum(v.cf, 0.5) / v.tokens_total, float(lam))
            return s / top
        return self.per_question(one)

    def arm_centroid(self):
        """SIF: cosine of the frequency-weighted mean vectors, common direction removed, from -1..1
        cut at 0."""
        out = []
        for f, w in zip(self.frames, self.words()):
            count = {}
            for d in w.docs:
                for x in d:
                    count[x] = count.get(x, 0) + 1
            total = sum(count.values())

            def mean(ws, count=count, total=total, w=w):
                v = np.zeros(300)
                n = 0
                for x in ws:
                    u = w.space(x)
                    if u is not None:
                        v += u * (1e-3 / (1e-3 + count.get(x, 0) / total))
                        n += 1
                return v / n if n else v
            m = np.array([mean(d) for d in w.docs])
            u = static.first_direction(m)
            m = static.without(m, u)
            q = static.without(np.array([mean(list(p.values())) for p in w.q_words]), u)
            a = np.maximum(q @ m.T, 0.0)
            out.append(np.where(f.vis, a, 0.0))
        return out

    def arm_pairs(self, kind):
        """Adjacent question-term pairs as terms of their own: `o` b right after a, `u` a and b within 8
        tokens (the two window features of the sequential dependence model), BM25-weighted."""
        out = []
        count = proximity.ordered_count if kind == "o" else proximity.unordered_count
        for f, pos in zip(self.frames, self.positions()):
            a, cache = np.zeros(f.lex.shape), {}
            for i in range(len(f.queries)):
                nv, post = f.nv[i], f.post[f.nv[i]]
                terms = list(dict.fromkeys(f.qtok[i]))
                norm, top, s = post.norm(), 0.0, np.zeros(nv)
                for x, y in zip(terms, terms[1:]):
                    if (x, y) not in cache:
                        px, py = pos.get(x, {}), pos.get(y, {})
                        both = sorted(set(px) & set(py))
                        c = np.array([count(px[d], py[d]) for d in both], dtype=float)
                        cache[x, y] = (np.array(both, dtype=np.int64)[c > 0], c[c > 0])
                    d, c = cache[x, y]
                    keep = d < nv
                    d, c = d[keep], c[keep]
                    idf = np.log((nv - len(d) + 0.5) / (len(d) + 0.5) + 1.0)
                    top += idf * (K1 + 1)
                    if len(d):
                        s[d] += idf * c * (K1 + 1) / (c + norm[d])
                if top > 0:
                    a[i, :nv] = s / top
            out.append(a)
        return out

    def arm_close(self):
        """Tao and Zhai's proximity bonus of the smallest distance between two matched terms, mapped from
        [ln 0.3, ln 1.3] to [0, 1]."""
        lo, hi = np.log(0.3), np.log(1.3)
        out = []
        for f, pos in zip(self.frames, self.positions()):
            a = np.zeros(f.lex.shape)
            for i in range(len(f.queries)):
                terms = [pos.get(t, {}) for t in dict.fromkeys(f.qtok[i])]
                hits = {}
                for m in terms:
                    for d in m:
                        hits[d] = hits.get(d, 0) + 1
                for d, c in hits.items():
                    if c > 1 and d < f.nv[i]:
                        dist = proximity.min_distance([m[d] for m in terms if d in m])
                        a[i, d] = (proximity.tao_zhai(dist - 1) - lo) / (hi - lo)
            out.append(a)
        return out

    def arm_turn(self, side):
        """The BM25 share of the turn before (`prev`) or after (`next`) a memory in its session."""
        out = []
        for f, top in zip(self.frames, self.attainable()):
            prev, nxt = context.neighbours(f.ids, f.runs, f.author)
            pad = np.concatenate([f.lex / top, np.zeros((f.lex.shape[0], 1))], axis=1)
            out.append(np.where(f.vis, pad[:, prev if side == "prev" else nxt], 0.0))
        return out

    # ------------------------------------------------ lexical replacements (rescaled to BM25's top)

    def arm_session(self, which="own"):
        """BM25 of the whole session (every turn of the memory's day as one text) over the best session's
        score, scaled by the question's best turn score; dialogue stores only. `own`: only memories
        that match the question themselves (agent-memory's s = B / max B + w * S / max S, k1 1.2, b
        0.75; the convex weight v gives w = v / (1 - v)). `any`: every turn of the session (EdgeMem's
        rho = lam * B / max B + (1 - lam) * S / max S, v = 1 - lam)."""
        out = []
        for f, A in zip(self.frames, self.attainable()):
            a = np.zeros(f.lex.shape)
            if attributed(f):
                runs = sorted(set(f.runs))
                at = np.array([runs.index(r) for r in f.runs])
                posts = {}
                for i in range(len(f.queries)):
                    nv = f.nv[i]
                    if nv not in posts:
                        docs = [[] for _ in runs]
                        for d in range(nv):
                            docs[at[d]].extend(f.tokens[d])
                        posts[nv] = w_frames.Postings(docs)
                    s = posts[nv].bm25(list(dict.fromkeys(f.qtok[i])), k1=1.2, b=0.75)
                    if s.max() > 0:
                        a[i, :nv] = (s / s.max())[at[:nv]] * f.lex[i].max() / A[i, 0]
            out.append(np.where(f.lex > 0, a, 0.0) if which == "own" else a)
        return out

    def arm_fact(self):
        """The query-blind prior that a turn states something a question may need, for memories that match
        the question; dialogue stores only, scaled like the session arm. Every store is judged by a
        model fitted on the other stores; a test set by the model of its calibration set."""
        def table(f):
            place, lateness = np.zeros(len(f.ids)), np.zeros(len(f.ids))
            by_run = {}
            for p, r in enumerate(f.runs):
                by_run.setdefault(r, []).append(p)
            runs = sorted(by_run)
            for k, r in enumerate(runs):
                seq = sorted(by_run[r], key=lambda p: dialogue.natural_key(f.ids[p]))
                for j, p in enumerate(seq):
                    place[p] = j / max(len(seq) - 1, 1)
                    lateness[p] = k / max(len(runs) - 1, 1)
            x = [prior.shape(dialogue.body(t), place[p], lateness[p]) for p, t in enumerate(f.texts)]
            gold = {g for q in f.queries for g in q["gold"]}
            return np.array(x), np.array([i in gold for i in f.ids])
        own = [table(f) if attributed(f) else None for f in self.frames]
        source = w_data.calibrate_on(self.name)
        train = [table(f) for f in frames(source, self.scratch) if attributed(f)] if source else own
        out = []
        for j, (f, A) in enumerate(zip(self.frames, self.attainable())):
            if own[j] is None:
                out.append(np.zeros(f.lex.shape))
                continue
            rest = [t for k, t in enumerate(train) if t is not None and (source or k != j)]
            model = prior.fit(np.concatenate([t[0] for t in rest]), np.concatenate([t[1] for t in rest]))
            p = prior.probability(model, own[j][0])
            out.append(np.where(f.lex > 0, p * f.lex.max(axis=1, keepdims=True) / A, 0.0))
        return out

    def arm_hub(self):
        """How well a memory matches in general: the mean of its 10 best BM25 shares when every other
        visible memory is the question. Meant to be subtracted (a negative weight under `add`)."""
        out = []
        for f in self.frames:
            a, known = np.zeros(f.lex.shape), {}
            for i in range(len(f.queries)):
                nv = f.nv[i]
                if nv not in known:
                    post, s = f.post[nv], np.zeros((nv, nv))
                    for e in range(nv):
                        terms = list(dict.fromkeys(f.tokens[e]))
                        top = sum(post.idf(t) for t in terms) * (K1 + 1)
                        if top > 0:
                            s[e] = post.bm25(terms) / top
                    known[nv] = hub.radius(s)
                a[i, :nv] = known[nv]
            out.append(a)
        return out

    def arm_listener(self):
        """1 for a turn that only addresses the other speaker (not a share: a mark)."""
        out = []
        for f in self.frames:
            told = attributed(f)
            mark = np.array([told and context.listener_only(t) for t in f.texts], dtype=float)
            out.append(np.where(f.vis, mark, 0.0))
        return out

    def _feedback(self, f, i, v, kind):
        """BM25 of the question widened by its own first results: `rm3` (10 memories, 10 terms, half the
        weight on the question), `prf` (SmartSearch: nouns in at least 2 of the first 10, at half
        weight; the 10 most frequent)."""
        nv, post = f.nv[i], f.post[f.nv[i]]
        first = [int(d) for d in np.argsort(-f.lex[i, :nv], kind="stable")[:10] if f.lex[i, d] > 0]
        if not first:
            return np.zeros(nv)
        if kind == "rm3":
            tfs = [collections.Counter(f.tokens[d]) for d in first]
            q = feedback.rm3(tfs, [len(f.tokens[d]) for d in first], [f.lex[i, d] for d in first], v.terms)
            return post.bm25(list(q), q)
        seen = collections.Counter(t for d in first for t in noun_tokens(f, f.texts[d]))
        more = [t for t, c in sorted(seen.items(), key=lambda x: (-x[1], x[0])) if c > 1 and t not in v.terms]
        return post.bm25(v.terms) + 0.5 * post.bm25(more[:10])

    def arm_lexical(self, kind, *args):
        """Another lexical scorer, scaled per question so that its best memory scores BM25's best."""
        if kind == "bm25":
            k1, b = map(float, args)
            out = []
            for f in self.frames:
                a = np.zeros(f.lex.shape)
                for i in range(len(f.queries)):
                    a[i, :f.nv[i]] = f.post[f.nv[i]].bm25(list(dict.fromkeys(f.qtok[i])), k1=k1, b=b)
                top = a.max(axis=1, keepdims=True)
                a *= np.divide(f.lex.max(axis=1, keepdims=True), top, out=np.zeros_like(top), where=top > 0)
                out.append(a)
            return out

        if kind in ("gt", "et"):
            # extended translation (Rekabsaz et al. 2016): near words count into tf; `et` also into df.
            # Already on BM25's scale: a memory without near words keeps its BM25 score.
            near = self.near(*args)

            def soft(j, f, i):
                v = w_view.view(f, i)
                if not v.terms:
                    return 0.0
                tf, idf = v.tf + near[j].tf(i, v.terms, v.n), v.idf
                if kind == "et":
                    df = (tf > 0).sum(axis=1)
                    idf = np.log((v.n - df + 0.5) / (df + 0.5) + 1.0)
                return lexical.bm25_part(tf, idf, v.dl, v.avgdl, P.BM25_K1, P.BM25_B).sum(axis=0)
            return self.per_question(soft)

        def raw(j, f, i):
            v = w_view.view(f, i)
            if not v.terms:
                return 0.0
            if kind in ("rm3", "prf"):
                return self._feedback(f, i, v, kind)
            if kind in ("pos", "posidf"):
                w = np.array([part_weight(f, f.queries[i]["text"]).get(t, 2.0) for t in v.terms])
                if kind == "pos":
                    return (w[:, None] * (v.tf > 0)).sum(axis=0)
                return f.post[f.nv[i]].bm25(v.terms, dict(zip(v.terms, w)))
            if kind == "bm25plus":
                return lexical.bm25_plus(v.tf, v.idf, v.dl, v.avgdl, P.BM25_K1, P.BM25_B)
            if kind == "tfldp":
                return lexical.tf_ldp(v.tf, v.df, v.dl, v.avgdl, v.n)
            if kind == "dph":
                return lexical.dph(v.tf, v.cf, v.dl, v.avgdl, v.n)
            if kind == "klim":
                return lexical.dfree_klim(v.tf, v.cf, v.dl, v.tokens_total)
            if kind == "dirichlet":
                return lexical.dirichlet(v.tf, v.cf, v.dl, v.tokens_total, float(args[0]) if args else 2500.0)
            if kind == "bmx":
                return lexical.bmx(v.tf, v.df, v.dl, v.avgdl, v.n)
            raise ValueError(kind)
        out = self.per_question(raw)
        for f, a in zip(self.frames, out):
            low = np.where(f.lex > 0, a, np.inf).min(axis=1, keepdims=True)
            shift = np.where(np.isfinite(low) & (low <= 0), 1e-9 - low, 0.0)
            a[:] = np.where(f.lex > 0, a + shift, 0.0)
            top = a.max(axis=1, keepdims=True)
            a *= np.divide(f.lex.max(axis=1, keepdims=True), top, out=np.zeros_like(top), where=top > 0)
        return out
