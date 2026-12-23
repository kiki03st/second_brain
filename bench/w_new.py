"""The arms and signs thought up for stage 3 (docs/bench/w3_criteria.md), wired to the frames. The formulas
are in brain/calc/w3; `NewArms` is mixed into w_arms.Arms, `question_signs` and `memory_signs` are read by
bench/w_run.py.
"""

import re

import numpy as np

from bench import w_data, w_decide, w_tables, w_view
from brain.calc.harness import dialogue, pipeline as P
from brain.calc.w1 import context
from brain.calc.w3 import blank, expect, opposite, separate, thread

SIGNS = {
    "surprise": ("surprise", "habit", "worst", "expected"),
    "blank": ("typed", "blank", "unit"),
    "opposite": ("opposite", "opposite_near"),
    "votes": ("votes", "rival"),
    "source": ("by_series", "by_nametag"),        # round 2: which rule put the first memory there
}
ECHO_BEFORE = 0.5                                # what the turn before the question adds, against the question's words
_END = re.compile(r"(?<=[.!?\uff1f\u3002\n])\s+")


def attributed(f):
    return any(a is not None for a in f.author)


def dated(f):
    """A store whose memories come from more than one day, so that a memory's own date says something."""
    return len(set(f.runs)) > 1


def kept(f, name):
    return f.__dict__.setdefault(name, {})


def sentences(f, d):
    """[(from, to, token set)] of the sentences of memory `d`."""
    cache = kept(f, "_spans")
    if d not in cache:
        text = f.texts[d]
        cuts = [0] + [m.end() for m in _END.finditer(text)] + [len(text) + 1]
        parts = [[] for _ in cuts[1:]]
        for m in f.morph[text]:
            parts[int(np.searchsorted(cuts, m[2], side="right")) - 1].append(m)
        cache[d] = [(a, b, {t for t, _ in w_view.surface_tokens(p, text)}) for a, b, p in zip(cuts, cuts[1:], parts)]
    return cache[d]


# ---------------------------------------------------------------- the blank of a question

def asked(f, i):
    """(kind, unit, words) of what question `i` asks for; kind None when it is no number and no time, or
    when it is a time and every memory carries its own date."""
    cache = kept(f, "_asked")
    if i not in cache:
        text = f.queries[i]["text"]
        m = f.morph[text]
        kind = blank.asked(text, m)
        if kind == blank.TIME and dated(f):
            kind = None
        cache[i] = kind, blank.unit(m) if kind == blank.NUMBER else None, {x[0].lower() for x in m} | set(text.lower().split())
    return cache[i]


def filled(f, i, d):
    """(best coverage of question `i` by a sentence of memory `d` that can fill the blank, best coverage by any
    sentence, whether a number stands before the word that is counted)."""
    kind, unit, words = asked(f, i)
    cache = kept(f, "_fillers")
    if (d, kind) not in cache:
        cache[d, kind] = blank.fillers(f.texts[d], f.morph[f.texts[d]], kind)
    new = [(start, u) for start, w, u in cache[d, kind] if w - words]
    terms = f.cov_terms[i]
    mass = sum(terms.values()) or 1.0
    best = holds = 0.0
    for a, b, have in sentences(f, d):
        c = sum(x for t, x in terms.items() if t in have) / mass
        best = max(best, c)
        if any(a <= s < b for s, _ in new):
            holds = max(holds, c)
    return holds, best, float(unit is None or any(u == unit for _, u in new))


# ---------------------------------------------------------------- signs for the refusal model

def question_signs(f, i):
    return {"typed": float(asked(f, i)[0] is not None)}


def memory_signs(f, arms, j, i, d):
    """The new signs that compare question `i` with memory `d`."""
    terms, have = f.cov_terms[i], set(f.tokens[d])
    rate = arms.rates()[j][i]
    names = [t for t in terms if t in rate]
    gone, habit, worst, z = expect.surprise([rate[t] for t in names], [t in have for t in names])
    holds, best, unit = filled(f, i, d) if asked(f, i)[0] else (1.0, 1.0, 1.0)
    against, near = opposed(f, arms, i, d)
    votes, rival = ballot(f, arms, j, i)(int(f.root[d]))
    return {"surprise": gone, "habit": habit, "worst": worst, "expected": z, "blank": holds / best if best > 0 else 1.0,
            "unit": unit, "opposite": against, "opposite_near": near, "votes": votes, "rival": rival}


def word_of(f, text):
    """{token: word for the table of opposites}: Korean words in their dictionary form, English ones as tokens."""
    cache = kept(f, "_word_of")
    if text not in cache:
        cache[text] = {t: t if t.isascii() else w for t, w in w_view.surface_tokens(f.morph[text], text)}
    return cache[text]


def opposed(f, arms, i, d):
    """Share of the question's weight on words that memory `d` lacks and whose opposite it holds: in the whole
    memory, and in the sentence that covers the question best."""
    terms, table = f.cov_terms[i], arms.opposites()
    mass = sum(terms.values())
    if mass <= 0:
        return 0.0, 0.0
    asked_, told = word_of(f, f.queries[i]["text"]), word_of(f, f.texts[d])
    have = set(f.tokens[d])
    gone = {asked_[t]: x for t, x in terms.items() if t not in have and t in asked_}
    if not gone:
        return 0.0, 0.0
    whole = opposite.opposed(gone, set(told.values()), table)
    if not whole:
        return 0.0, 0.0
    near = max((s for _, _, s in sentences(f, d)), key=lambda s: sum(x for t, x in terms.items() if t in s))
    close = opposite.opposed(whole, {told[t] for t in near if t in told}, table)
    return sum(gone[w] for w in whole) / mass, sum(gone[w] for w in close) / mass


def ballot(f, arms, j, i):
    """A function of a group root: (share of the arms whose best memory is in that group, the largest share of
    another group). An arm that found nothing does not vote; equal best memories split its vote."""
    cache = arms.__dict__.setdefault("_ballots", {})
    if (j, i) not in cache:
        nv, count, voters = f.nv[i], {}, 0
        for a in arms.VOTERS:
            row = f.lex[i, :nv] if a == "bm25" else arms.get(a)[j][i, :nv]
            top = row.max(initial=0.0)
            if top <= 0:
                continue
            voters += 1
            roots = {int(f.root[p]) for p in np.nonzero(row == top)[0]}
            for r in roots:
                count[r] = count.get(r, 0.0) + 1.0 / len(roots)
        cache[j, i] = {r: c / voters for r, c in count.items()}
    share = cache[j, i]
    return lambda root: (share.get(root, 0.0), max((c for r, c in share.items() if r != root), default=0.0))


# ---------------------------------------------------------------- arms

def table(f):
    """[(features, presence, token)] of the words of every question of a frame against the memory BM25 finds
    first; a question that finds nothing teaches nothing."""
    out = []
    for i, q in enumerate(f.queries):
        toks, feats = list(dict.fromkeys(f.qtok[i])), expect.features(f.morph[q["text"]])
        x = np.array([feats.get(t, np.zeros(len(expect.NAMES))) for t in toks]).reshape(len(toks), len(expect.NAMES))
        top = f.lex[i].max(initial=0.0)
        have = set(f.tokens[int(f.lex[i].argmax())]) if top > 0 else None
        out.append((toks, x, None if have is None else np.array([t in have for t in toks], dtype=bool)))
    return out


def learn(rows):
    """(model, {token: (seen, found)}) of `table` rows."""
    rows = [r for r in rows if r[2] is not None and len(r[0])]
    count = {}
    for toks, _, there in rows:
        for t, y in zip(toks, there):
            n, k = count.get(t, (0, 0))
            count[t] = n + 1, k + int(y)
    return expect.fit(np.concatenate([r[1] for r in rows]), np.concatenate([r[2] for r in rows])), count


def apply(learned, row):
    """{token: expected presence} of one question."""
    model, count = learned
    toks, x, _ = row
    if not toks:
        return {}
    seen, found = np.array([count.get(t, (0, 0)) for t in toks], dtype=float).T
    return dict(zip(toks, map(float, expect.rate(model, x, seen, found))))


class NewArms:
    VOTERS = ("bm25", "session:any", "turn:prev", "turn:next", "pairs:o", "pairs:u", "close", "bigram", "fact", "maxsim",
              "centroid", "bridge:syn:loose", "model1:sig")

    def rates(self):
        """Per frame and question {token: how often such a word is in the memory found first}. No label is
        read. A question's own fold teaches it nothing; a test set is read with what its selection set
        taught."""
        if "_rates" not in self.mem:
            from bench import w_arms
            own = [table(f) for f in self.frames]
            source = w_data.CALIBRATE_ON.get(self.name)
            if source:
                known = learn([r for f in w_arms.frames(source, self.scratch) for r in table(f)])
                self.mem["_rates"] = [[apply(known, r) for r in rows] for rows in own]
            else:
                folds = iter(w_decide.folds_of([g for f in self.frames for g in f.groups]))
                at = [[next(folds) for _ in rows] for rows in own]
                known = {k: learn([r for rows, ks in zip(own, at) for r, x in zip(rows, ks) if x != k])
                         for k in range(w_decide.FOLDS)}
                self.mem["_rates"] = [[apply(known[k], r) for r, k in zip(rows, ks)] for rows, ks in zip(own, at)]
        return self.mem["_rates"]

    def opposites(self):
        if "_opposites" not in self.mem:
            self.mem["_opposites"] = w_tables.opposites(self.scratch)
        return self.mem["_opposites"]

    def arm_habit(self, mode):
        """BM25 with each word weighted by how much it should be in the answer's memory, as a share. `rsj`: the
        Robertson and Sparck Jones weight with the expected presence; `times`: idf times it."""
        def one(j, f, i):
            v = w_view.view(f, i)
            if not v.terms:
                return 0.0
            r = np.array([self.rates()[j][i].get(t, 0.5) for t in v.terms])
            w = expect.relevance_weight(v.idf, r) if mode == "rsj" else v.idf * r
            return w @ (v.tf / (v.tf + f.post[f.nv[i]].norm())) / w.sum() if w.sum() > 0 else 0.0
        return self.per_question(one)

    def arm_blank(self):
        """Best coverage by a sentence that can fill the question's blank; empty when it asks for no number and
        no time."""
        def one(j, f, i):
            out = np.zeros(f.nv[i])
            if asked(f, i)[0]:
                for d in np.nonzero(f.lex[i, :f.nv[i]] > 0)[0]:
                    out[d] = filled(f, i, int(d))[0]
            return out
        return self.per_question(one)

    def _threads(self):
        """Per frame (previous turn, tokens asked per turn as {token: turns}, kinds asked per turn), None for a
        store without speakers."""
        if "_threads" not in self.mem:
            out = []
            for f in self.frames:
                if not attributed(f):
                    out.append(None)
                    continue
                prev, _ = context.neighbours(f.ids, f.runs, f.author)
                post, kinds = {}, [None] * len(f.ids)
                for d, text in enumerate(f.texts):
                    ask = [(a, b, s) for a, b, s in sentences(f, d) if dialogue.is_question(text[a:b])]
                    if ask:
                        kinds[d] = thread.kinds(" ".join(text[a:b] for a, b, _ in ask))
                        for t in set().union(*(s for _, _, s in ask)):
                            post.setdefault(t, []).append(d)
                out.append((prev, {t: np.array(p) for t, p in post.items()}, kinds))
            self.mem["_threads"] = out
        return self.mem["_threads"]

    def _asked_like(self, j, f, i):
        """(terms, idf, terms x turns asked, how well the kind of each turn's question fits): what the store's
        own questions share with question `i`."""
        prev, post, kinds = self._threads()[j]
        nv, v = f.nv[i], w_view.view(f, i)
        inside = np.zeros((len(v.terms), nv))
        for k, t in enumerate(v.terms):
            p = post.get(t)
            if p is not None:
                inside[k, p[p < nv]] = 1.0
        mine = thread.kinds(f.queries[i]["text"])
        fit = np.array([0.0 if k is None else 1.0 if k & mine else 0.5 for k in kinds[:nv]])
        return v, inside, fit

    def arm_echo(self):
        """The reply to a turn that asked the same: the share of the question's weight in that turn's question,
        and half as much in the replier's own turn before it."""
        def one(j, f, i):
            if self._threads()[j] is None:
                return 0.0
            v, inside, fit = self._asked_like(j, f, i)
            if not v.terms:
                return 0.0
            prev, nv = self._threads()[j][0], f.nv[i]
            pad = lambda a: np.concatenate([a, np.zeros((*a.shape[:-1], 1))], axis=-1)  # noqa: E731
            p = prev[:nv]
            before = np.where(p >= 0, prev[p], -1)
            other = (p >= 0) & (f._author[p] != f._author[:nv])
            mine = (before >= 0) & (f._author[before] == f._author[:nv])
            own = pad((v.tf > 0).astype(float))[:, before] * mine
            return other * pad(fit)[p] * (v.idf @ np.maximum(pad(inside)[:, p], ECHO_BEFORE * own)) / v.idf.sum()
        return self.per_question(one)

    def arm_stale(self):
        """A turn after which the other speaker still asks the question did not answer it."""
        def one(j, f, i):
            if self._threads()[j] is None:
                return 0.0
            v, inside, fit = self._asked_like(j, f, i)
            if not v.terms:
                return 0.0
            prev, nv, out = self._threads()[j][0], f.nv[i], np.zeros(f.nv[i])
            same = fit * (v.idf @ inside) / v.idf.sum()
            q = np.nonzero((same > 0) & (prev[:nv] >= 0))[0]
            q = q[f._author[prev[q]] != f._author[q]]
            out[prev[q]] = same[q]
            return out
        return self.per_question(one)

    def arm_given(self, fade="0.5"):
        """Coverage of the question by a turn and, fading, by the three turns before it, times how much the turn
        itself adds that neither the question nor the two turns before it hold."""
        new, half = {}, {}

        def one(j, f, i):
            if self._threads()[j] is None:
                return 0.0
            v, nv = w_view.view(f, i), f.nv[i]
            if not v.terms:
                return 0.0
            prev = self._threads()[j][0][:nv]
            step2 = np.where(prev >= 0, prev[prev], -1)
            step3 = np.where(step2 >= 0, prev[step2], -1)
            if (j, nv) not in new:
                post, n = f.post[nv], np.zeros(nv)
                for d in range(nv):
                    old = set().union(*(f.tokens[p] for p in (prev[d], step2[d]) if p >= 0))
                    n[d] = sum(post.idf(t) for t in set(f.tokens[d]) - old)
                new[j, nv], half[j, nv] = n, float(np.median(n))
            own = v.tf > 0
            pad = np.concatenate([own, np.zeros((len(own), 1), dtype=bool)], axis=1)
            told = v.idf @ (own & ~pad[:, prev] & ~pad[:, step2])
            cover = v.idf @ thread.carried(own, (prev, step2, step3), float(fade)) / v.idf.sum()
            return cover * thread.fresh(np.maximum(new[j, nv] - told, 0.0), half[j, nv])
        return self.per_question(one)

    def arm_among(self, k):
        """Evidence that tells the `k` best memories by BM25 apart: the idf is counted among them."""
        def one(j, f, i):
            v, lex = w_view.view(f, i), f.lex[i, :f.nv[i]]
            order = np.argsort(-lex, kind="stable")[:int(k)]
            return separate.among(v.tf / (v.tf + f.post[f.nv[i]].norm()), order[lex[order] > 0], int(k))
        return self.per_question(one)

    def arm_first(self):
        """Share of the question's weight on words the memory was the first to bring up; stores with dates only."""
        age = {}

        def one(j, f, i):
            if not dated(f):
                return 0.0
            if j not in age:
                order = sorted(range(len(f.ids)), key=lambda p: (f.runs[p], dialogue.natural_key(f.ids[p])))
                age[j] = np.argsort(order)
            v = w_view.view(f, i)
            return separate.first(v.tf > 0, v.idf, age[j][:f.nv[i]])
        return self.per_question(one)


assert P.BM25_K1 > 0                             # v.tf / (v.tf + norm) is BM25's part over its limit k1 + 1
