"""What a scoring technique may read about one question and one store, as arrays.

A `View` holds the question's distinct lexical terms (the harness's tokens, in question order) against
the `n` memories visible at the question's time: `tf` (terms x memories), `df`, `cf`, `idf` (BM25's),
`dl`, `avgdl`, `tokens_total`. Techniques in brain/calc take these arrays, never the frame.

`matrix(frame, score)` runs a scorer over every question and returns questions x memories, 0 for
memories not yet visible. `Words` gives each token of a store and each query term a static vector and
the best cosine of every query term in every memory.
"""

from dataclasses import dataclass

import numpy as np

from brain.calc import bm25
from brain.calc.harness import english

VERBAL = ("VV", "VA")


@dataclass
class View:
    terms: list
    tf: np.ndarray
    df: np.ndarray
    cf: np.ndarray
    idf: np.ndarray
    dl: np.ndarray
    avgdl: float
    n: int
    tokens_total: float


def view(f, i):
    """The View of question `i` of frame `f`."""
    post = f.post[f.nv[i]]
    terms = list(dict.fromkeys(f.qtok[i]))
    tf = np.zeros((len(terms), post.n))
    for k, t in enumerate(terms):
        p = post.post.get(t)
        if p is not None:
            tf[k, p[0]] = p[1]
    df = (tf > 0).sum(axis=1).astype(float)
    return View(terms, tf, df, tf.sum(axis=1), np.array([post.idf(t) for t in terms]),
                post.len, post.avgdl, post.n, float(post.len.sum()))


def matrix(f, score, *args, **kw):
    """questions x memories of `score(view, *args, **kw)`."""
    out = np.zeros(f.lex.shape)
    for i in range(len(f.queries)):
        out[i, :f.nv[i]] = score(view(f, i), *args, **kw)
    return out


# ---------------------------------------------------------------- surface words behind the tokens

def surface_tokens(morphs, text):
    """[(token, word for the vector table)] of an analysed text: the harness's content tokens with the
    word each came from. A Korean verb or adjective stem takes its dictionary form (stem + 다), an
    English token its unstemmed lower-case form. `morphs`: (form, tag, start, length)."""
    out = []
    for form, tag, _, _ in morphs:
        if tag not in bm25.CONTENT_TAGS or (tag == "VV" and form in bm25.LIGHT_VERBS):
            continue
        low = form.lower()
        tok = english.normalise([low])
        if not tok:
            continue
        word = low + "다" if tag in VERBAL else (english.surface(low) if english.is_latin(low) else low)
        out.append((tok[0], word))
    return out


class Words:
    """Static vectors for one frame. `sim[t]` is a float32 array: the best cosine of query term `t`
    over the words of each memory (0 where the memory has no vector-bearing word)."""

    def __init__(self, f, korean, english_space):
        self.space = lambda w: (english_space if english.is_latin(w) else korean).vector(w)
        word_of = {}
        docs = []
        for text in f.texts:
            pairs = surface_tokens(f.morph[text], text)
            for tok, w in pairs:
                word_of.setdefault(tok, w)
            docs.append([w for _, w in pairs])
        self.q_words = []
        for q in f.queries:
            pairs = dict(reversed(surface_tokens(f.morph[q["text"]], q["text"])))
            self.q_words.append(pairs)
        self.docs = docs
        vocab = sorted({w for d in docs for w in d})
        vecs, keep = [], {}
        for w in vocab:
            v = self.space(w)
            if v is not None:
                keep[w] = len(vecs)
                vecs.append(v)
        self.vocab = keep
        self.vecs = np.array(vecs, dtype=np.float32) if vecs else np.zeros((0, 300), np.float32)
        self.flat, starts = [], []
        for d in docs:
            ids = sorted({keep[w] for w in d if w in keep})
            starts.append(len(self.flat))
            self.flat.extend(ids)
        self.flat = np.array(self.flat, dtype=np.int64)
        self.starts = np.array(starts, dtype=np.int64)
        self.size = np.diff(np.append(self.starts, len(self.flat)))
        self.cache = {}

    def best(self, word):
        """Best cosine of `word` over each memory's words."""
        s = self.cache.get(word)
        if s is None:
            v = self.space(word)
            s = np.zeros(len(self.docs), dtype=np.float32)
            if v is not None and len(self.flat):
                c = (self.vecs @ v.astype(np.float32))[self.flat]
                some = self.size > 0
                s[some] = np.maximum.reduceat(c, self.starts[some])
            self.cache[word] = s
        return s

    def term_matrix(self, f, i):
        """terms x visible memories: each query term's best cosine."""
        terms = list(dict.fromkeys(f.qtok[i]))
        words = self.q_words[i]
        return np.array([self.best(words.get(t, t))[:f.nv[i]] for t in terms]).reshape(len(terms), f.nv[i])
