"""Arms and signs read off sentence vectors (docs/bench/w5_criteria.md). The formulas are in brain/calc/w5, the models
in bench/w_embed.py. `DenseArms` is mixed into w_arms.Arms, `signs` is read by bench/w_run.py.

    vec:<model>:whole   how much nearer to the question a memory is than the average memory
    vec:<model>:near    the same with the best sentence of a memory where that is nearer than the whole text
    vec:shimmer         the score of the neighbour codes over the most a memory could score
    rest:<model>        own idea: the part of the question a memory lacks, times how well the memory's other words
                        stand in for it (static models only, their tokens' vectors are needed)
    apart:<model>       own idea: cosines counted from the middle of the ten best candidates
    talk:<model>        a turn read with half of the turn before and after it (stores with speakers)
"""

import numpy as np

from bench import w_embed, w_new
from brain.calc.w1 import context
from brain.calc.w5 import vectors

MODELS = (*w_embed.STATIC, "shimmer", *w_embed.NEURAL)
SIGNS = {f"vec_{m}": tuple(f"{m}_{s}" for s in ("first", "best", "share", "rank")) for m in MODELS}
POOL = 10                                        # candidates `apart` tells apart
BESIDE = 0.5                                     # weight of the neighbours in `talk`


def asked_for(groups):
    """The models whose signs a refusal model reads."""
    return tuple(m for m in MODELS if f"vec_{m}" in (groups or ()))


def signs(arms, j, i, d, models):
    """What the models say about question `i` and memory `d`: the cosine, the best cosine of any memory, the share and
    one over the rank of `d`."""
    out, nv = {}, arms.frames[j].nv[i]
    for m in models:
        near = arms.get(f"cos:{m}:near" if m != "shimmer" else "vec:shimmer")[j][i, :nv]
        share = arms.get(f"vec:{m}:near" if m != "shimmer" else "vec:shimmer")[j][i, d]
        out.update({f"{m}_first": near[d], f"{m}_best": near.max(), f"{m}_share": share,
                    f"{m}_rank": 1.0 / (1 + int((near > near[d]).sum()))})
    return out


class DenseArms:
    def vectors(self, m):
        """The vectors of this set's texts under a model; the last model's stay in memory."""
        last = self.__dict__.get("_vectors")
        if last is None or last[0] != m:
            last = self._vectors = m, w_embed.Vectors(self.name, m, self.frames, self.scratch)
        return last[1]

    def shares(self, cosines):
        """questions x memories of cosines as shares, every question among the memories it may see."""
        return self.per_question(lambda j, f, i: vectors.share(cosines[j][i, :f.nv[i]]))

    def arm_cos(self, m, part):
        """Cosine of question and memory; `near`: of the memory's nearest sentence where that is larger."""
        v, out = self.vectors(m), []
        for f in self.frames:
            q = v([x["text"] for x in f.queries]).astype(np.float64)
            a = q @ v(f.texts).T
            if part == "near":
                cut = [w_embed.parts(f, d) for d in range(len(f.texts))]
                starts = np.cumsum([0, *map(len, cut)])[:-1]
                a = np.maximum(a, np.maximum.reduceat(q @ v([t for c in cut for t in c]).T, starts, axis=1))
            out.append(np.where(f.vis, a, 0.0))
        return out

    def arm_vec(self, m, part="near"):
        if m == "shimmer":
            return self._codes()
        return self.shares(self.get(f"cos:{m}:{part}"))

    def _codes(self):
        c, out = w_embed.Codes(self.scratch), []
        for f in self.frames:
            q = c.asked([x["text"] for x in f.queries])
            top = np.asarray(q.sum(axis=1)).ravel() * (c.config["k1"] + 1.0)
            a = (q @ c.told(f.texts).T).toarray() / np.where(top > 0, top, 1.0)[:, None]
            out.append(np.where(f.vis, a, 0.0))
        return out

    def arm_rest(self, m):
        from scipy.sparse import csc_matrix
        s, out = w_embed.model(m, self.scratch), []
        for f in self.frames:
            told, asked = s.tokens(f.texts), [list(dict.fromkeys(i)) for i in s.tokens([q["text"] for q in f.queries])]
            vocab = {t: k for k, t in enumerate(sorted({t for i in (*told, *asked) for t in i}))}
            table = np.asarray(s.table[np.array(list(vocab))], dtype=np.float64)
            rows = np.repeat(np.arange(len(told)), [len(i) for i in told])
            c = csc_matrix((np.ones(len(rows)), (rows, [vocab[t] for i in told for t in i])), shape=(len(told), len(vocab)))
            total, a = c @ table, np.zeros(f.lex.shape)
            for i, words in enumerate(asked):
                nv, at = f.nv[i], [vocab[t] for t in words]
                if at:
                    shared = c[:, at].toarray()[:nv]
                    a[i, :nv] = np.maximum(1.0 - f.cov[i, :nv], 0.0) * vectors.rest(table[at], shared > 0, total[:nv], shared)
            out.append(a)
        return out

    def arm_apart(self, m):
        v, near, top = self.vectors(m), self.get(f"vec:{m}:near"), self.attainable()
        told = [v(f.texts).astype(np.float64) for f in self.frames]
        asked = [v([q["text"] for q in f.queries]).astype(np.float64) for f in self.frames]

        def one(j, f, i):
            s = f.lex[i, :f.nv[i]] / top[j][i, 0] + near[j][i, :f.nv[i]]
            pool = np.argsort(-s, kind="stable")[:POOL]
            return vectors.apart(asked[j][i], told[j][:f.nv[i]], pool[s[pool] > 0])
        return self.per_question(one)

    def arm_talk(self, m):
        v, known, sides = self.vectors(m), {}, {}

        def one(j, f, i):
            if not w_new.attributed(f):
                return 0.0
            nv = f.nv[i]
            if (j, nv) not in known:
                if j not in sides:
                    sides[j] = context.neighbours(f.ids, f.runs, f.author)
                prev, nxt = (x[:nv] for x in sides[j])
                told = v(f.texts)[:nv].astype(np.float64)
                known[j, nv] = vectors.with_neighbours(told, prev, np.where(nxt < nv, nxt, -1), BESIDE)
            return vectors.share(known[j, nv] @ v([f.queries[i]["text"]])[0].astype(np.float64))
        return self.per_question(one)
