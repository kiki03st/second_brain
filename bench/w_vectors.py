"""Static word vectors for the technique search (docs/bench/w1_criteria.md), read from the published
spaCy packages without running them.

    python -I bench/w_vectors.py --scratch DIR      # sha256 checks, extraction, a few neighbours

Korean: ko_core_news_lg 3.8.0 (GitHub release; model CC BY-SA 4.0, its vectors CC0): a floret table
of 200,000 x 300. A word's vector is the mean of the rows of its padded form "<word>" and of every
2- and 3-character piece of it, each hashed with MurmurHash3 x64 128 (seed 2166136261), first two
32-bit halves modulo the table size (spacy/vectors.pyx, release-v3.8.7, `_get_ngrams`,
`_get_ngram_hashes`, `get_batch`). Every word has a vector.

English: en_core_web_lg 3.8.0 (MIT, vectors CC0): 342,918 x 300 word vectors keyed by
MurmurHash64A(utf-8 word, seed 1). A word outside the table (also tried lower-cased) has none.

The wheels are zip files: only the vector tables are read, as data, with allow_pickle off. The tables
are written once to <scratch>/w_cache/*.npy and memory-mapped after that. Nothing is committed.
"""

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

import numpy as np

KO = ("dl_spacy_ko/ko_lg.whl", "f703b419511ebbbe2812728708fb2dac8a6ed767871a18e87e29ce9444ead3d3",
      "ko_core_news_lg/ko_core_news_lg-3.8.0/vocab/")
EN = ("dl_spacy_en/en_lg.whl", "293e9547a655b25499198ab15a525b05b9407a75f10255e405e8c3854329ab63",
      "en_core_web_lg/en_core_web_lg-3.8.0/vocab/")
SEED3 = 2166136261
M64 = (1 << 64) - 1


def murmur64a(data, seed=1):
    """MurmurHash64A, the 64-bit string hash spaCy keys its vector table with."""
    m, r = 0xc6a4a7935bd1e995, 47
    h = (seed ^ (len(data) * m)) & M64
    n = len(data) // 8
    for i in range(n):
        k = int.from_bytes(data[8 * i:8 * i + 8], "little")
        k = (k * m) & M64
        k ^= k >> r
        k = (k * m) & M64
        h = ((h ^ k) * m) & M64
    tail = data[8 * n:]
    if tail:
        h ^= int.from_bytes(tail, "little")
        h = (h * m) & M64
    h ^= h >> r
    h = (h * m) & M64
    return h ^ (h >> r)


def _msgpack_map(b):
    """{uint: uint} of a msgpack map holding only unsigned integers."""
    def uint(i):
        t = b[i]
        if t < 0x80:
            return t, i + 1
        n = {0xcc: 1, 0xcd: 2, 0xce: 4, 0xcf: 8}[t]
        return int.from_bytes(b[i + 1:i + 1 + n], "big"), i + 1 + n
    t = b[0]
    if t == 0xdf:
        size, i = int.from_bytes(b[1:5], "big"), 5
    elif t == 0xde:
        size, i = int.from_bytes(b[1:3], "big"), 3
    else:
        size, i = t & 0x0f, 1
    out = {}
    for _ in range(size):
        k, i = uint(i)
        v, i = uint(i)
        out[k] = v
    return out


def _extract(scratch, spec, name):
    cache = Path(scratch) / "w_cache"
    cache.mkdir(exist_ok=True)
    table, keys = cache / f"{name}_vectors.npy", cache / f"{name}_keys.npz"
    if not table.exists():
        path = Path(scratch) / spec[0]
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for block in iter(lambda: fh.read(1 << 22), b""):
                h.update(block)
        if h.hexdigest() != spec[1]:
            raise SystemExit(f"{path}: sha256 {h.hexdigest()} != {spec[1]}")
        with zipfile.ZipFile(path) as z:
            with z.open(spec[2] + "vectors") as fh:
                data = np.load(fh, allow_pickle=False)
            np.save(table, data)
            k2r = z.read(spec[2] + "key2row")
        if len(k2r) > 1:
            d = _msgpack_map(k2r)
            np.savez(keys, k=np.array(list(d), dtype=np.uint64), r=np.array(list(d.values())))
    return np.load(table, mmap_mode="r", allow_pickle=False), keys


class Korean:
    def __init__(self, scratch):
        self.table, _ = _extract(scratch, KO, "ko")
        self.cache = {}

    def vector(self, word):
        """The unit vector of `word`."""
        v = self.cache.get(word)
        if v is None:
            import mmh3
            key = f"<{word}>"
            grams = [key] + [key[s:s + n] for n in (2, 3) for s in range(len(key) - n + 1)]
            rows, size = [], len(self.table)
            for g in grams:
                h = mmh3.hash64(g.encode("utf-8"), SEED3, x64arch=True, signed=False)[0]
                rows += [(h & 0xffffffff) % size, (h >> 32) % size]
            v = np.asarray(self.table[rows], dtype=np.float64).mean(axis=0)
            n = np.linalg.norm(v)
            v = v / n if n > 0 else None
            self.cache[word] = v
        return v


class English:
    def __init__(self, scratch):
        self.table, keys = _extract(scratch, EN, "en")
        with np.load(keys, allow_pickle=False) as z:
            order = np.argsort(z["k"])
            self.k, self.r = z["k"][order], z["r"][order]
        self.cache = {}

    def _row(self, word):
        h = np.uint64(murmur64a(word.encode("utf-8")))
        i = np.searchsorted(self.k, h)
        return int(self.r[i]) if i < len(self.k) and self.k[i] == h else None

    def vector(self, word):
        """The unit vector of `word`, or None when the table has none."""
        if word not in self.cache:
            r = self._row(word)
            if r is None and word.lower() != word:
                r = self._row(word.lower())
            v = None
            if r is not None:
                v = np.asarray(self.table[r], dtype=np.float64)
                n = np.linalg.norm(v)
                v = v / n if n > 0 else None
            self.cache[word] = v
        return self.cache[word]


def cosine(space, a, b):
    x, y = space.vector(a), space.vector(b)
    return float("nan") if x is None or y is None else float(x @ y)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    a = ap.parse_args(argv)
    ko, en = Korean(a.scratch), English(a.scratch)
    print("tables", ko.table.shape, en.table.shape, "English keys", len(en.k))
    for q, words in (("병원", "의사 환자 학교 사과 병원에서 자동차"), ("급여", "월급 봉급 연봉 급식 날씨"),
                     ("이사", "이주 이전 입주 과일"), ("매출", "수익 판매 실적 구름")):
        print(q, " ".join(f"{w}:{cosine(ko, q, w):.2f}" for w in words.split()))
    for q, words in (("dog", "puppy pup cat pet car"), ("purchase", "buy bought acquire sing"),
                     ("partner", "boyfriend wife husband table"), ("job", "work career employment tree")):
        print(q, " ".join(f"{w}:{cosine(en, q, w):.2f}" for w in words.split()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
