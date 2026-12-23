"""Techniques for chats with an assistant, on the tables of bench/w_chat_table.py (docs/bench/w6_criteria.md).

`Set(name, scratch)` holds a set, `Set.q(i)` one question as a `Q`. `score(q, cfg)` gives one number per memory; the first memory
is the one with the largest, the newest among equals. An empty `cfg` is the harness's baseline, exactly
(tests/test_w_chat.py and docs/bench/w6.md). A technique is an entry of `cfg`:

    hand: 0            no score from a question to the reply after it
    ask: 0             no discount for words only asked about
    who: f             turns of the one who is not asked for count f; who-weights by brain/calc/w6/whose.py
    role: f            the assistant's turns count f, whatever is asked
    frame: 1           words that stand only in the frame of the question are left out
    words: 1           every word weighs as much as such words are found in right memories (`learned`, fitted per fold)
    b: x               BM25's length normalisation
    own: 1             average length and document frequency per role
    pair: 1            a user's turn and its reply as one text
    lend: w            words of the reply count w each for the user's turn before it
    mix: {arm: w}      shares mixed into BM25's, w against 1 - w: an arm of the table, "pass50", "said", "segment", "session",
                       "fact", "when" ... Of several every one keeps its odds against BM25
    newest: 1          the newest memory with the words of the first one goes first, for every question
    back: k            the echo hands its score back (brain/calc/w6/turns.py)
    ack: w             the reply's first two sentences count w each for the user's turn before it
    carry: w           words of the user's turn before it in the session count w each for a turn
    echoed: d          words of the user's turn that the reply takes up count 1 + d
    wish: w            for a request turns that state no wish count 1 - w (brain/calc/w6/asks.py, wishes.py)
    change: w          for a question about the state of things turns that tell of no change count 1 - w
    askfor: 1          the discount for words only asked about holds for requests only
    twin: f            a turn outdone by a later one of the same speaker counts f
    fresh: t           for a question about something that holds now the newest within the share t of the best goes first
    read: {model: w}   the 30 candidates of bench/w_read.py are ordered anew by the shares of the score and of the readers, w
                       against 1 - w each (`reads` hands the readings to the questions first)
"""

import functools
import json
from pathlib import Path

import numpy as np

from bench import w_chat_table as T, w_chats, w_decide
from brain.calc.harness import pipeline as P
from brain.calc.w6 import ago, asks, turns, whose

K1, B = P.BM25_K1, P.BM25_B
SOURCES = tuple(w_chats.CHOOSE)
ARM = {a: k for k, a in enumerate(T.ARMS)}
SHORT = {"blink": "vec:blink:near", "bekko": "vec:bekko:near", "amgix": "vec:amgix:near", "shimmer": "vec:shimmer"}


class Q:
    """One question: scalars from `q_`, words from `t_`, rows from `r_`, words x turns from `w_`."""

    def __init__(self, z, i, lo, tlo, wlo):
        self.i, self.n, self.t = i, int(z["q_n"][i]), int(z["q_t"][i])
        self.z, self.rows, self.at = z, slice(lo, lo + self.n), slice(tlo, tlo + self.t)
        self.cells = slice(wlo, wlo + self.n * self.t)
        self.more = {}                               # what a fitted model says of this question (learned per fold)

    def ask(self, name):
        return self.z["q_" + name][self.i]

    def row(self, name):
        return self.z["r_" + name][self.rows]

    def word(self, name):
        return self.z["t_" + name][self.at]

    def count(self, name):
        return self.z["w_" + name][self.cells].reshape(self.t, self.n).astype(np.float64)

    @functools.cached_property
    def tf(self):
        return self.count("tf")

    @functools.cached_property
    def idf(self):
        df = (self.tf > 0).sum(axis=1)
        return np.log((self.n - df + 0.5) / (df + 0.5) + 1.0)

    @functools.cached_property
    def reply(self):
        return self.row("role") == 1

    @functools.cached_property
    def whose(self):
        return whose.whose(str(self.ask("text")))

    @functools.cached_property
    def kind(self):
        return asks.kind(str(self.ask("text")))

    @functools.cached_property
    def lasting(self):
        return asks.lasting(str(self.ask("text")))

    def shifted(self, x, where):
        """Columns (or entries) of `x` taken from the position `where`, 0 where that is -1."""
        pad = np.concatenate([x, np.zeros((*x.shape[:-1], 1))], axis=-1)
        return pad[..., where]

    @functools.cached_property
    def answer(self):
        """Per user's turn the position of the assistant's reply to it in the same session, else -1."""
        nxt = self.row("next")
        ok = (nxt >= 0) & ~self.reply
        ok[ok] = self.reply[nxt[ok]]
        return np.where(ok, nxt, -1)

    @functools.cached_property
    def prompt(self):
        """Per assistant's turn the position of the user's turn before it, else -1."""
        prev = self.row("prev")
        ok = (prev >= 0) & self.reply
        ok[ok] = ~self.reply[prev[ok]]
        return np.where(ok, prev, -1)


    @functools.cached_property
    def before(self):
        """Per turn the position of the user's turn before it in the session, else -1."""
        out, last, sess = np.full(self.n, -1), -1, self.row("session")
        for d in range(self.n):
            if d and sess[d] != sess[d - 1]:
                last = -1
            out[d] = last
            last = last if self.reply[d] else d
        return out


class Set:
    def __init__(self, name, scratch):
        self.name = name
        with np.load(T.folder(scratch) / f"{name}.npz", allow_pickle=False) as z:
            self.z = {k: z[k] for k in z.files}
        n, t = self.z["q_n"], self.z["q_t"]
        lo, tlo, wlo = (np.r_[0, np.cumsum(x)] for x in (n, t, n * t))
        self.qs = [Q(self.z, i, lo[i], tlo[i], wlo[i]) for i in range(len(n))]
        for q in self.qs:
            q.set = name


# ---------------------------------------------------------------- shares that are computed here

def bm25(q, tf, size, weight, b=B, mean=None):
    norm = np.maximum(K1 * (1 - b + b * size / (size.mean() if mean is None else mean)), 1e-9)       # b = 1 and an empty turn
    return (weight[:, None] * tf * (K1 + 1) / (tf + norm)).sum(axis=0) if q.t else np.zeros(q.n)


def lexical(q, cfg):
    """The lexical score of every memory, on BM25's scale, and the most it can reach."""
    keys = [k for k in ("frame", "words", "own", "pair", "lend", "ack", "echoed", "carry", "b") if cfg.get(k)]
    if not keys:
        return q.row("lex").astype(np.float64), float(q.ask("A"))
    tf, size, weight, b = q.tf, q.row("size"), q.idf, cfg.get("b", B)
    if cfg.get("echoed"):
        tf = tf * (1 + cfg["echoed"] * (q.shifted(q.tf, q.answer) > 0))
    if cfg.get("lend"):
        tf, size = tf + cfg["lend"] * q.shifted(q.tf, q.answer), size + cfg["lend"] * q.shifted(size, q.answer)
    if cfg.get("ack"):
        tf, size = tf + cfg["ack"] * q.shifted(q.count("opening"), q.answer), size + cfg["ack"] * q.shifted(q.row("opening_size"), q.answer)
    if cfg.get("carry"):
        tf, size = tf + cfg["carry"] * q.shifted(q.tf, q.before), size + cfg["carry"] * q.shifted(q.row("size"), q.before)
    if cfg.get("words"):
        weight = q.more["words"]
    if cfg.get("frame"):
        weight = np.where(q.word("kept"), weight, 0.0)
    if cfg.get("pair"):
        both = np.where(q.reply, q.prompt, q.answer)
        s = bm25(q, tf + q.shifted(q.tf, both), size + q.shifted(size, both), weight, b)
        own = bm25(q, tf, size, weight, b)
        return s + 1e-3 * own, float(weight.sum() * (K1 + 1) or 1.0)
    if cfg.get("own"):
        s = np.zeros(q.n)
        for r in (False, True):
            some = q.reply == r
            if some.any():
                df = (q.tf[:, some] > 0).sum(axis=1)
                w = np.log((some.sum() - df + 0.5) / (df + 0.5) + 1.0) if cfg["own"] == 1 else weight
                s[some] = bm25(q, tf, size, w, b, size[some].mean())[some]
        return s, float(weight.sum() * (K1 + 1) or 1.0)
    return bm25(q, tf, size, weight, b), float(weight.sum() * (K1 + 1) or 1.0)


def session_share(q):
    """BM25 of the whole session over the best session's, at the height of the question's best turn (EdgeMem)."""
    return q.row("arm")[:, ARM["session:any"]].astype(np.float64)


def share(q, name, lex, top):
    """A share of evidence per memory, about 0 to 1."""
    if name in ("pass50", "pass100", "said"):
        return q.row(name).astype(np.float64)
    if name == "session":
        return session_share(q)
    if name == "segment":
        s = turns.segments(lex, q.row("session"))
        return s / s.max() * lex.max() / top if s.max() > 0 else s
    if name == "when":
        w = ago.window(str(q.ask("text")), int(q.ask("now")), int(q.ask("weekday"))) if q.ask("weekday") >= 0 else None
        return np.where(lex > 0, ago.nearness(q.row("run"), w), 0.0) * lex.max() / top if w else np.zeros(q.n)
    if name == "fact":
        return np.where(lex > 0, q.more["fact"] * lex.max() / top, 0.0)
    return q.row("arm")[:, ARM[SHORT.get(name, name)]].astype(np.float64)


# ---------------------------------------------------------------- from evidence to an order

def curve(q, lex):
    s, m = float(q.ask("s")), float(q.ask("m"))
    return np.where(lex > 0, 1.0 / (1.0 + np.exp(-s * (lex - m))), 0.0)


def discount(q, cfg):
    return P.Q_DISCOUNT if cfg.get("ask", 1) and not (cfg.get("askfor") and q.kind != asks.REQUEST) else 0.0


def wanted(q, cfg):
    """What every turn counts by the kind of the question."""
    out = np.ones(q.n)
    if cfg.get("wish") and q.kind == asks.REQUEST:
        out = np.where(q.row("wish"), out, 1 - cfg["wish"])
    if cfg.get("change") and q.kind == asks.STATE:
        out = np.where(q.row("change"), out, 1 - cfg["change"])
    return out


def score(q, cfg):
    lex, top = lexical(q, cfg)
    mix = cfg.get("mix")
    if mix:
        odds = {a: w / (1 - w) for a, w in mix.items()}
        lex = top * (lex / top + sum(o * share(q, a, lex, top) for a, o in odds.items())) / (1 + sum(odds.values()))
    fused, arm = curve(q, lex), q.row("temporal")
    if arm.max() > 0:
        fused = (fused + np.where(arm > 0, arm / arm.max(), 0.0)) / 2
    asked = q.row("share")
    s = np.where(asked > 0, fused * (1 - discount(q, cfg) * asked), fused)
    s = np.where(q.row("other") & (s > 0), s * P.ATTR_WEIGHT, s)
    if cfg.get("hand", 1):
        to = q.row("answers")
        a = np.nonzero((to >= 0) & (fused > 0))[0]
        if len(a):
            named = q.row("other").any()             # a named speaker: only that speaker's replies are lifted
            lift = P.HANDOFF * fused[a] * asked[a]
            ok = (lift > s[to[a]]) & (~q.row("other")[to[a]] if named else True)
            s = s.copy()
            s[to[a][ok]] = lift[ok]
    if cfg.get("back"):
        rep = turns.repeated(q.tf > 0, q.idf, q.prompt)
        s = turns.hand_back(s, rep, q.prompt, q.reply, cfg["back"])
    if cfg.get("wish") or cfg.get("change"):
        s = s * wanted(q, cfg)
    if cfg.get("role") is not None:
        s = np.where(q.reply, s * cfg["role"], s)
    if cfg.get("who") is not None:
        s = np.where(wrong(q), s * cfg["who"], s)
    if cfg.get("twin") is not None:
        s = np.where(turns.outdone(q.tf > 0, q.reply), s * cfg["twin"], s)
    return reread(q, s, cfg) if cfg.get("read") else s


def wrong(q):
    """Turns of the one who is not asked for."""
    return q.reply != (q.whose == whose.ASSISTANT) if q.whose != whose.BOTH else np.zeros(q.n, dtype=bool)


def reading(q, model, who=None):
    """Per candidate what the reader `model` makes of it, the best one 1; turns of the one not asked for count `who`."""
    x = q.read[model]
    p = (x - x.min(initial=0.0)) / max(np.ptp(x), 1e-9) if model == "a8m" and len(x) else 1.0 / (1.0 + np.exp(-x))
    if who is not None:
        p = np.where(wrong(q)[q.read_at], p * who, p)
    return p / p.max() if p.max(initial=0.0) > 0 else p


def reread(q, s, cfg):
    """The candidates by the shares of the score `s` and of what the readers make of them; with "best" only the best so many by
    `s` are read, the readers' marks are then shares of the best mark among these."""
    if cfg.get("best"):
        some = np.sort(np.argsort(-s[q.read_at], kind="stable")[:cfg["best"]])
        q = Few(q, some)
    out, c, odds = np.zeros(q.n), s[q.read_at], {m: w / (1 - w) for m, w in cfg["read"].items()}
    c = c / c.max() if c.max(initial=0.0) > 0 else c
    out[q.read_at] = (c + sum(o * reading(q, m, cfg.get("who")) for m, o in odds.items())) / (1 + sum(odds.values()))
    return out


class Few:
    """A question with some of its candidates only."""

    def __init__(self, q, some):
        self.q, self.read_at, self.read = q, q.read_at[some], {m: x[some] for m, x in q.read.items()}

    def __getattr__(self, name):
        return getattr(self.q, name)


def reads(half, models):
    """Hands every question of `half` its candidates and what the readers `models` make of them (bench/w_read.py)."""
    at = {}
    for k, q in enumerate(half.qs):
        q.read, i = {}, at.get(half.sets[k], -1) + 1
        at[half.sets[k]] = i
        for m in models:
            z = readings(half.scratch, m, half.sets[k])
            a, b = z["begin"][i], z["begin"][i + 1]
            assert not q.read or np.array_equal(q.read_at, z["at"][a:b]), f"{half.sets[k]}: {m} read other candidates"
            q.read_at, q.read[m] = z["at"][a:b], z["logit"][a:b]


@functools.lru_cache(maxsize=None)
def readings(scratch, model, name):
    with np.load(Path(scratch) / "w_cache" / "read" / model / f"{name}.npz") as z:
        return {k: z[k] for k in z.files}


def first(q, s, cfg):
    """(position of the first memory or -1, score) after the rule for the newest among equal evidence."""
    if not q.n or s.max() <= 0:
        return -1, 0.0
    p = q.n - 1 - int(np.argmax(s[::-1]))
    if cfg.get("fresh") and q.lasting:
        p = int(np.nonzero(s >= cfg["fresh"] * s[p])[0][-1])
    if q.ask("current") or cfg.get("newest"):
        need = (q.tf[:, p] > 0) & ~q.word("exempt")
        if need.any():
            same = np.nonzero((s > 0) & (q.tf[need] > 0).all(axis=0))[0]
            return int(same[-1]), float(s[p])
    return p, float(s[p])


def rank(q, s, p):
    """1-based rank of the best right memory when `p` stands first, 0 when none scores."""
    gold = np.nonzero(q.row("gold") & (s > 0))[0]
    if not len(gold):
        return 0
    if q.row("gold")[p]:
        return 1
    g = max(gold, key=lambda k: (s[k], k))
    above = int((s > s[g]).sum() + ((s == s[g]) & (np.arange(q.n) > g)).sum())
    return above + 1 + int(not (s[p] > s[g] or s[p] == s[g] and p > g))


# ---------------------------------------------------------------- the halves

class Half:
    """The questions of a half, all three data sets, with folds by group."""

    def __init__(self, scratch, half=w_chats.CHOOSE):
        self.scratch, self.half = scratch, half
        self.qs, self.source, self.sets = [], [], []
        for source, names in half.items():
            for name in names:
                s = Set(name, scratch)
                self.qs += s.qs
                self.source += [source] * len(s.qs)
                self.sets += [name] * len(s.qs)
        self.source, self.sets = np.array(self.source), np.array(self.sets)
        self.no = np.array([bool(q.ask("no")) for q in self.qs])
        self.kind = np.array([str(q.ask("kind")) for q in self.qs])
        self.group = np.array([f"{a}:{q.ask('group')}" for a, q in zip(self.source, self.qs)])
        self.fold = w_decide.folds_of(self.group)

    def firsts(self, cfg):
        """(positions of the first memories, their scores)."""
        got = [first(q, score(q, cfg), cfg) for q in self.qs]
        return np.array([p for p, _ in got]), np.array([s for _, s in got])

    def hits(self, pos):
        return np.array([p >= 0 and bool(q.row("gold")[p]) for q, p in zip(self.qs, pos)])

    def by_source(self, ok, use=None):
        """{data set: share of True}, over the questions with an answer."""
        use = ~self.no if use is None else use
        return {s: float(ok[use & (self.source == s)].mean()) for s in self.half}

    def c3(self, ok, use=None):
        return float(np.mean(list(self.by_source(ok, use).values())))


def boot(half, a, b, use=None, draws=2000, seed=0):
    """95% interval of the difference in the mean over the data sets, groups drawn with replacement."""
    use = ~half.no if use is None else use
    rng, total = np.random.default_rng(seed), np.zeros(draws)
    d = a.astype(float) - b.astype(float)
    for s in half.half:
        at = use & (half.source == s)
        g, inv = np.unique(half.group[at], return_inverse=True)
        n, x = np.bincount(inv).astype(float), np.bincount(inv, weights=d[at])
        w = rng.multinomial(len(g), np.full(len(g), 1 / len(g)), size=draws)
        total += (w @ x) / (w @ n) / len(half.half)
    return [float(v) for v in np.quantile(total, (0.025, 0.975))]


def verdict(delta, by, low):
    """The bars of the criteria file for a technique alone."""
    if min(by.values()) < -0.01:
        return "fail"
    return "pass" if low > 0 else "candidate" if delta >= 0.005 else "fail"


def compare(half, ok, base, use=None):
    """{c3, delta, by (per data set), interval, up, down, p, verdict} of `ok` against `base`."""
    use = ~half.no if use is None else use
    now, was = half.by_source(ok, use), half.by_source(base, use)
    by = {s: now[s] - was[s] for s in now}
    delta, interval = float(np.mean(list(by.values()))), boot(half, ok, base, use)
    up, down, p = w_decide.sign_test(ok[use], base[use])
    return {"c3": half.c3(ok, use), "delta": delta, "by": by, "interval": interval, "up": up, "down": down, "p": p,
            "verdict": verdict(delta, by, interval[0])}


def line(label, r):
    return (f"{r['verdict']:9s} {label:44s} {r['c3']:.4f} {r['delta']:+.4f} [{r['interval'][0]:+.4f} {r['interval'][1]:+.4f}] "
            f"+{r['up']} -{r['down']} | " + " ".join(f"{s[:4]} {d:+.4f}" for s, d in r["by"].items()))


def known(half, which):
    """`first`, `right` and the position of the first memory of a configuration measured by bench/w_outside.py; `which`: its number
    in the measurements of LongMemEval and in those of the chats."""
    out = {"first": [], "right": [], "pos": []}
    for source, names in half.half.items():
        kept, k = ("outside", which[0]) if source == "longmemeval" else ("chats", which[1])
        for name in names:
            with np.load(Path(half.scratch) / "w_cache" / kept / f"{name}.npz", allow_pickle=False) as z:
                for w in out:
                    out[w].append(z[f"{w}{k}"])
    return {w: np.concatenate(v) for w, v in out.items()}


KNOWN = {"baseline": (0, 0), "stage 2 winner": (7, 1), "final harness": (4, 2)}


def dump(path, x):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(x, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- learned from the other folds

def necessity(half, without=()):
    """{number of a question: weight per word}: the Robertson and Sparck Jones weight idf + ln(r / (1 - r)), at least 0, with
    r = how often such a word is in a right memory, from its place in the question and from the same word in the
    questions outside the folds `without` (brain/calc/w3/expect.py)."""
    from brain.calc.w3 import expect
    train = [k for k, q in enumerate(half.qs) if half.fold[k] not in without and not half.no[k] and q.t]
    x, y, w, seen, found = [], [], [], {}, {}
    n = {s: sum(half.source[k] == s for k in train) for s in half.half}
    for k in train:
        q = half.qs[k]
        there = (q.tf[:, q.row("gold")] > 0).mean(axis=1)
        x.append(q.word("shape"))
        y.append(there)
        w.append(np.full(q.t, 1.0 / n[half.source[k]]))
        for t, p in zip(q.word("term"), there):
            seen[t], found[t] = seen.get(t, 0) + 1, found.get(t, 0.0) + float(p)
    model = soft_logistic(np.concatenate(x), np.concatenate(y), np.concatenate(w))
    out = {}
    for k, q in enumerate(half.qs):
        terms = q.word("term")
        s, f = np.array([seen.get(t, 0) for t in terms], dtype=float), np.array([found.get(t, 0.0) for t in terms], dtype=float)
        if half.fold[k] not in without and not half.no[k] and q.t:       # a question is not its own witness
            s, f = s - 1, f - (q.tf[:, q.row("gold")] > 0).mean(axis=1)
        r = expect.rate(model, q.word("shape"), s, np.maximum(f, 0.0)) if q.t else np.zeros(0)
        out[k] = expect.relevance_weight(q.idf, r) if q.t else np.zeros(0)
    return out


def soft_logistic(x, y, w, l2=1.0, steps=50):
    """brain/calc/w1/decision.fit_logistic for targets between 0 and 1 with weights (their mean is made 1)."""
    x, w = np.asarray(x, dtype=float), w / w.mean()
    mean, scale = x.mean(axis=0), x.std(axis=0)
    scale = np.where(scale > 1e-12, scale, 1.0)
    z, pen, b = np.column_stack([(x - mean) / scale, np.ones(len(x))]), np.diag([l2] * x.shape[1] + [1e-9]), np.zeros(x.shape[1] + 1)
    for _ in range(steps):
        p = 1.0 / (1.0 + np.exp(-np.clip(z @ b, -35, 35)))
        step = np.linalg.solve((z * (w * p * (1 - p))[:, None]).T @ z + pen, z.T @ (w * (p - y)) + pen @ b)
        b -= step
        if np.abs(step).max() < 1e-9:
            break
    return b[:-1], float(b[-1]), mean, scale


def turn_signs(q):
    """The signs of a turn read without the question, and who speaks."""
    x = q.row("look").astype(np.float64)
    r = q.reply[:, None].astype(float)
    return np.hstack([x, r, x[:, 2:] * r])


def telling_model(half, without=(), others=30):
    """How likely a turn is to answer anything: fitted on the right turns of the questions outside the folds `without` against
    `others` turns of the same store drawn at random."""
    rng, x, y, w = np.random.default_rng(0), [], [], []
    train = [k for k, q in enumerate(half.qs) if half.fold[k] not in without and not half.no[k]]
    n = {s: sum(half.source[k] == s for k in train) for s in half.half}
    for k in train:
        q = half.qs[k]
        gold, rest = np.nonzero(q.row("gold"))[0], np.nonzero(~q.row("gold"))[0]
        some = np.r_[gold, rng.choice(rest, min(others, len(rest)), replace=False)]
        x.append(turn_signs(q)[some])
        y.append(np.r_[np.ones(len(gold)), np.zeros(len(some) - len(gold))])
        w.append(np.r_[np.full(len(gold), 0.5 / len(gold)), np.full(len(some) - len(gold), 0.5 / (len(some) - len(gold)))] / n[half.source[k]])
    return soft_logistic(np.concatenate(x), np.concatenate(y), np.concatenate(w))


def telling_of(model, q):
    from brain.calc.w1 import decision
    return 1.0 / (1.0 + np.exp(-np.clip(decision.log_odds(model, turn_signs(q)), -35, 35)))


def telling(half, without=()):
    model = telling_model(half, without)
    return {k: telling_of(model, q) for k, q in enumerate(half.qs)}


LEARNED = {"words": necessity, "fact": telling}


def teach(half, names, without=None):
    """Give every question what the models `names` say of it. `without`: the folds no model may have seen; None: every question
    gets the model fitted without its own fold."""
    for name in names:
        if without is not None:
            got = LEARNED[name](half, without)
            for k, q in enumerate(half.qs):
                q.more[name] = got[k]
            continue
        for f in range(w_decide.FOLDS):
            got = LEARNED[name](half, (f,))
            for k in np.nonzero(half.fold == f)[0]:
                half.qs[k].more[name] = got[k]
