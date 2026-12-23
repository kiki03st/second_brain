"""Word tables that say which words may stand in for one another. Nothing is committed; every source file
is checked against its sha256 and read as data.

  "spacy"   ko_core_news_lg floret and en_core_web_lg vectors (bench/w_vectors.py)
  "syn"     Korean: ConceptNet Numberbatch 19.08 (CC BY-SA 4.0), the /c/ko/ rows of the official file, plus
            the synonym, short-form and full-form pairs of the NIKL learner's dictionary (CC BY-SA 2.0
            KR) at weight DICT; a pair the dictionary calls opposite is removed. English: the
            counter-fitted vectors of Mrksic et al., NAACL 2016 (Apache-2.0).
  "em"      the significant translations of IBM Model 1 (bench/w_model1.py), relative to the weight of
            the word itself

LEVELS: the weight from which a word counts as near. For the vector tables strict is the cosine at
which a word has 1.6 neighbours in the whole table (the rule of Rekabsaz et al., ECIR 2017; measured
in the survey on dictionary words) and loose the survey's estimate of the same rate inside one store.
"""

import os
import zipfile
from pathlib import Path

import numpy as np
import scipy.sparse as sp

from bench import w_data, w_model1, w_vectors, w_view
from brain.calc.harness import english
from brain.calc.w3 import opposite

NUMBERBATCH = ("dl_numberbatch/ko.txt", "9ac7ea36f6f17d229f12ac6fb612be508dae0fd016b4d97b97b3986ef98a3b5a")
NUMBERBATCH_URL = "https://conceptnet.s3.amazonaws.com/downloads/2019/numberbatch/numberbatch-19.08.txt.gz"
COUNTERFIT = ("dl_counterfit/cf.zip", "6f67f40c9b2e757695b3af2209bcd4393377962ca440dd4fad542937d01e7d56")
COUNTERFIT_URL = ("https://raw.githubusercontent.com/nmrksic/counter-fitting/master/word_vectors/"
                  "counter-fitted-vectors.txt.zip")
ANTONYMS = (("dl_antonyms/wordnet_antonyms.txt", "3cfa6341d8de0f3bd06c84d0a283888fe307cbc6ebda6ec0b1bcbfe6b463c2c1"),
            ("dl_antonyms/ppdb_antonyms.txt", "da985c7cd92237a9a906cde1dc8f13e928d159c62d0b8059dfa04e2b45e6485a"))
ANTONYMS_URL = "https://raw.githubusercontent.com/nmrksic/counter-fitting/master/linguistic_constraints/"
NIKL_PAIRS = "w_notes_src/meaning/scripts/nikl_pairs.tsv"
NIKL_URL = "https://github.com/spellcheck-ko/korean-dict-nikl"
LEVELS = {("spacy", "strict"): (0.68, 0.69), ("spacy", "loose"): (0.60, 0.60),      # (Korean, English)
          ("syn", "strict"): (0.76, 0.83), ("syn", "loose"): (0.60, 0.60),
          ("em", "strict"): (0.10, 0.10), ("em", "loose"): (0.02, 0.02)}
DICT = 0.7
OWN = 0.35                                      # T(t | t) of Model 1 (FlexNeuART, Natural Questions)
SAME = ("유의어", "준말", "본말")                  # synonym, short form, full form
OPPOSITE = "반대말"


class Rows:
    """word -> unit vector."""

    def __init__(self, words, vecs):
        self.at = {w: k for k, w in enumerate(words)}
        self.vecs = vecs

    def vector(self, w):
        k = self.at.get(w)
        return None if k is None else self.vecs[k]


def _table(scratch, name, lines):
    """Rows of a text table, parsed once from `lines()` (an iterator of str) and cached."""
    cache = Path(scratch) / "w_cache" / f"{name}.npz"
    if not cache.exists():
        words, vecs = [], []
        for line in lines():
            p = line.rstrip().split(" ")
            words.append(p[0].removeprefix("/c/ko/"))
            vecs.append(np.array(p[1:], dtype=np.float32))
        m = np.stack(vecs)
        n = np.linalg.norm(m, axis=1, keepdims=True)
        tmp = cache.with_suffix(f".{os.getpid()}.tmp.npz")
        np.savez(tmp, words=np.array(words), vecs=(m / np.where(n > 0, n, 1.0)).astype(np.float32))
        os.replace(tmp, cache)
    with np.load(cache, allow_pickle=False) as z:
        return Rows([str(w) for w in z["words"]], z["vecs"])


def _checked(scratch, spec):
    path = Path(scratch) / spec[0]
    if w_data.sha(path.read_bytes()) != spec[1]:
        raise SystemExit(f"{path}: unexpected content")
    return path


def numberbatch(scratch):
    return _table(scratch, "nb_ko", lambda: open(_checked(scratch, NUMBERBATCH), encoding="utf-8"))


def counterfitted(scratch):
    def lines():
        with zipfile.ZipFile(_checked(scratch, COUNTERFIT)) as z, z.open("counter-fitted-vectors.txt") as fh:
            for line in fh:
                yield line.decode("utf-8")
    return _table(scratch, "cf_en", lines)


def dictionary(scratch):
    """({word: words that mean the same}, {word: opposite words}) of the NIKL learner's dictionary."""
    same, opposite = {}, {}
    with open(Path(scratch) / NIKL_PAIRS, encoding="utf-8") as fh:
        for line in fh:
            rel, _, a, b = line.rstrip("\n").split("\t")
            into = opposite if rel == OPPOSITE else same if rel in SAME else None
            if into is not None:
                into.setdefault(a, set()).add(b)
                into.setdefault(b, set()).add(a)
    return same, opposite


def opposites(scratch):
    """{word: opposite words}: Korean words in their dictionary form from the NIKL learner's dictionary and the
    everyday pairs of brain/calc/w3/opposite.py, English ones as the harness's tokens from the antonym
    lists of Mrksic et al., NAACL 2016 (WordNet and PPDB)."""
    out = opposite.widened(dictionary(scratch)[1])
    for spec in ANTONYMS:
        for line in _checked(scratch, spec).read_text(encoding="utf-8").splitlines():
            a, b = (english.normalise([w.lower()]) for w in line.split())
            if a and b and a != b:
                out.setdefault(a[0], set()).add(b[0])
                out.setdefault(b[0], set()).add(a[0])
    return out


class Vectors:
    """Words are near by the cosine of two (Korean, English) vector spaces and by dictionary pairs."""

    def __init__(self, spaces, same=None, opposite=None):
        self.spaces, self.same, self.opposite = spaces, same or {}, opposite or {}

    def matrix(self, asked, vocab, keep):
        """asked x vocab, both lists of (token, word), sparse: the cosine of every pair in one script where
        it is at least `keep` (Korean, English); dictionary pairs weigh DICT or their cosine."""
        r, c, v = [], [], []
        for lang in (0, 1):
            have = lambda ps: [(k, x) for k, (_, w) in enumerate(ps)                      # noqa: E731
                               if english.is_latin(w) == bool(lang)
                               and (x := self.spaces[lang].vector(w)) is not None]
            a, b = have(asked), have(vocab)
            if not a or not b:
                continue
            table, cols = np.stack([x for _, x in b]).astype(np.float32).T, np.array([k for k, _ in b])
            for s in range(0, len(a), 512):
                cos = np.stack([x for _, x in a[s:s + 512]]).astype(np.float32) @ table
                x, y = np.nonzero(cos >= keep[lang])
                r.extend(a[s + k][0] for k in x)
                c.extend(cols[y])
                v.extend(cos[x, y])
        out = {(i, j): float(x) for i, j, x in zip(r, c, v)}
        at = {}
        for j, (_, w) in enumerate(vocab):
            at.setdefault(w, []).append(j)
        for i, (_, w) in enumerate(asked):
            for u in self.same.get(w, ()):
                for j in at.get(u, ()):
                    out[i, j] = max(out.get((i, j), 0.0), DICT)
            for u in self.opposite.get(w, ()):
                for j in at.get(u, ()):
                    out.pop((i, j), None)
        return out


class Translations:
    """Words are near by T(asked | word) of Model 1 over the word's own weight."""

    def __init__(self, scratch):
        self.scratch = scratch

    def matrix(self, asked, vocab, keep):
        want = {t for t, _ in asked}
        rows = {**w_model1.load(self.scratch, "ko", want), **w_model1.load(self.scratch, "en", want)}
        at = {}
        for j, (t, _) in enumerate(vocab):
            at.setdefault(t, []).append(j)
        out = {}
        for i, (t, _) in enumerate(asked):
            for d, share in rows.get(t, {}).items():
                x = min(share * (1 - OWN) / OWN, 1.0)
                if x >= keep[int(english.is_latin(t))]:
                    for j in at.get(d, ()):
                        out[i, j] = x
        return out


def table(name, scratch):
    if name == "spacy":
        return Vectors((w_vectors.Korean(scratch), w_vectors.English(scratch)))
    if name == "syn":
        return Vectors((numberbatch(scratch), counterfitted(scratch)), *dictionary(scratch))
    if name == "em":
        return Translations(scratch)
    raise ValueError(name)


class Near:
    """How often each question token is present in each memory through *other* words of a table: the
    translated count, sum over the near words of weight * count ("extended translation", Rekabsaz et
    al., CIKM 2016)."""

    def __init__(self, f, table, keep):
        rows = [w_view.surface_tokens(f.morph[t], t) for t in f.texts]
        if any(a is not None for a in f.author):                 # the speaker header is not content
            from brain.calc.harness import dialogue
            for d, t in enumerate(f.texts):
                cut = len(t) - len(dialogue.body(t))
                rows[d] = w_view.surface_tokens([m for m in f.morph[t] if m[2] >= cut], t)
        vocab = sorted({p for r in rows for p in r})
        at = {p: k for k, p in enumerate(vocab)}
        r = np.repeat(np.arange(len(rows)), [len(ps) for ps in rows])
        c = np.array([at[p] for ps in rows for p in ps], dtype=np.int64)
        count = sp.csr_matrix((np.ones(len(r)), (r, c)), shape=(len(rows), len(vocab)))
        self.words = [dict(reversed(w_view.surface_tokens(f.morph[q["text"]], q["text"]))) for q in f.queries]
        asked = sorted({p for ws in self.words for p in ws.items()})
        near = {(i, j): x for (i, j), x in table.matrix(asked, vocab, keep).items() if asked[i][0] != vocab[j][0]}
        ij = np.array(list(near), dtype=np.int64).reshape(-1, 2)
        sim = sp.csr_matrix((np.array(list(near.values()), dtype=float), (ij[:, 0], ij[:, 1])),
                            shape=(len(asked), len(vocab)))
        self.row = {p: k for k, p in enumerate(asked)}
        self.pairs = near
        self.asked, self.vocab = asked, vocab
        self._tf = (sim @ count.T).tocsr()

    def tf(self, i, terms, nv):
        """terms x the first `nv` memories: the translated counts of question `i`'s terms."""
        out = np.zeros((len(terms), nv))
        for k, t in enumerate(terms):
            row = self.row.get((t, self.words[i].get(t)))
            if row is not None:
                a, b = self._tf.indptr[row], self._tf.indptr[row + 1]
                j = self._tf.indices[a:b]
                keep = j < nv
                out[k, j[keep]] = self._tf.data[a:b][keep]
        return out
