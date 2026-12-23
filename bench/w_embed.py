"""Sentence vectors that could not be had when the techniques were searched (docs/bench/w5_criteria.md): their files
lie on huggingface.co, which was not reachable then.

    python -m bench.w_embed --scratch DIR --check                          # sha256, and the numbers of the model cards
    python -m bench.w_embed --scratch DIR --sets v_kq v_kl --models bekko  # write the vectors of these sets

Static models: a text is the mean of its tokens' vectors out of a table; no network is run.

    bekko     hotchpotch/bekko-static-embedding-v1, MIT, 200,000 x 1024
    blink     minishlab/blink-multilingual-64M, MIT, 250,000 x 256
    amgix     amgix/static-retrieval-multilingual-69m-v1, Apache-2.0, 179,936 x 384
    shimmer   minishlab/shimmer-multilingual, MIT: every token also speaks for its near tokens, scored like BM25

Neural models: a small encoder, run on the CPU by onnxruntime, mean of its outputs, 512 tokens at most.

    a8m       hotchpotch/bekko-embedding-v1-a8m, MIT, 4 layers, 384
    a25m      hotchpotch/bekko-embedding-v1-a25m, MIT, 384

Every file is checked against the sha256 of the official file list before it is parsed; it is read as data only and
no code of a model repository is run. Nothing is committed. Needs `tokenizers`, and `onnxruntime` for the neural ones.
"""

import argparse
import hashlib
import json
import os
import struct
import sys
import time
from pathlib import Path

import numpy as np

from bench import w_data, w_new
from brain.calc.w5 import vectors

FILES = {
    "bekko": ("dl_emb/bekko-static-embedding-v1", {
        "model.safetensors": "586e165a868f306822174e8110020fa8759577cc62a537a702941747732858f8",
        "tokenizer.json": "308823060352e35bf9fff6b42ef343f31cc68fa800e284568cc44e9cc0f70a73"}),
    "blink": ("dl_emb/blink-multilingual-64M", {
        "model.safetensors": "e5709f744dde2ccdff6799e608308765cb55f7ca9287f33f38bfe2d4a965b3d0",
        "tokenizer.json": "ef35c27d219591f17dede1e0c14f4c5b9ccf5240faad4b1bb24bcbf51470b97d"}),
    "amgix": ("dl_emb/static-retrieval-multilingual-69m-v1", {
        "model.safetensors": "793155d4a5933cfa4d05c26fd38cd844cfbeff93c65fb78cbbb31eac920229bb",
        "tokenizer.json": "33b9cb8d53183b4c33076e91d1f6578f4d9990ef6657bb68ccb3386a4aa7349f"}),
    "shimmer": ("dl_emb/shimmer-multilingual", {
        "model.safetensors": "3cc6696d071b452e0fed002bde562e1fc3b9adc6325466ea59ea078cf896845d",
        "tokenizer.json": "c1cf7e62b4f7819980260544ddf58efdde3098a57239cfd80d8aa244347c8d6f",
        "config.json": "637f9f2dee7bdc318efdfd8c7dbb69a5590da4b04d841ffc467636cc1b9f0ac3"}),
    "a8m": ("dl_emb/bekko-embedding-v1-a8m", {
        "onnx/model.onnx": "96d8cc6199e96357b21b2fb12f6d7ffd2d4abc7b182fe94b5468fbd6dc819af7",
        "tokenizer.json": "8bd47075711f75a143d1b78e01a41cc65c1c591b00d3cfeffc23db07adce1392"}),
    "a25m": ("dl_emb/bekko-embedding-v1-a25m", {
        "onnx/model.onnx": "d676a3d4f769e63de4bf6778068761eced1721f29b1b6909e94b3f9544e2edd3",
        "tokenizer.json": "8bd47075711f75a143d1b78e01a41cc65c1c591b00d3cfeffc23db07adce1392"}),
}
STATIC, NEURAL = ("bekko", "blink", "amgix"), ("a8m", "a25m")
MOST_TOKENS = 512                                # of a text, for the neural models
DTYPES = {"F16": np.float16, "F32": np.float32, "I32": np.int32, "I64": np.int64}

# the examples of the model cards: a question, its texts, the cosines printed there
SUSHI = ("What are the characteristics of sushi?",
         ["A warm noodle soup served in broth with sliced toppings.", "天ぷらは魚や野菜に衣をつけて揚げた料理です。",
          "Une fine crepe garnie de sucre, de beurre ou de fruits.",
          "A Japanese dish made with vinegared rice, often shaped with seafood, vegetables, or egg."])
CARDS = {"bekko": (*SUSHI, [0.0578, 0.0743, 0.0913, 0.1738]), "a8m": (*SUSHI, [0.3085, 0.2716, 0.2750, 0.4738])}


def checked(name, scratch):
    """The folder of a model whose files are the official ones."""
    folder, files = FILES[name]
    folder = Path(scratch) / folder
    for f, digest in files.items():
        h = hashlib.sha256()
        with open(folder / f, "rb") as fh:
            for block in iter(lambda: fh.read(1 << 22), b""):
                h.update(block)
        if h.hexdigest() != digest:
            raise SystemExit(f"{folder / f}: sha256 {h.hexdigest()} != {digest}")
    return folder


def tensors(path):
    """{name: array} of a safetensors file, memory-mapped."""
    with open(path, "rb") as fh:
        n = struct.unpack("<Q", fh.read(8))[0]
        head = json.loads(fh.read(n))
    head.pop("__metadata__", None)
    raw = np.memmap(path, dtype=np.uint8, mode="r", offset=8 + n)
    return {k: raw[a["data_offsets"][0]:a["data_offsets"][1]].view(DTYPES[a["dtype"]]).reshape(a["shape"])
            for k, a in head.items()}


class Tokens:
    """The token numbers of texts, as the official tokenizer file cuts them."""

    def __init__(self, folder, most=None, marks=False):
        from tokenizers import Tokenizer
        self.tok, self.marks = Tokenizer.from_file(str(folder / "tokenizer.json")), marks
        self.tok.no_padding()
        if most:
            self.tok.enable_truncation(most)
        else:
            self.tok.no_truncation()

    def __call__(self, texts):
        return [e.ids for e in self.tok.encode_batch(list(texts), add_special_tokens=self.marks)]


class Static:
    def __init__(self, name, scratch):
        folder = checked(name, scratch)
        self.tokens, (self.table,) = Tokens(folder), tensors(folder / "model.safetensors").values()

    def encode(self, texts):
        return vectors.unit(vectors.pooled(self.table, self.tokens(texts)))


class Neural:
    def __init__(self, name, scratch):
        import onnxruntime as ort
        folder = checked(name, scratch)
        self.tokens = Tokens(folder, MOST_TOKENS, marks=True)
        o = ort.SessionOptions()
        o.intra_op_num_threads = int(os.environ.get("OMP_NUM_THREADS", "0"))
        self.run = ort.InferenceSession(str(folder / "onnx" / "model.onnx"), o, providers=["CPUExecutionProvider"]).run

    def encode(self, texts, most=8192):
        """Texts of like length together, `most` tokens at a time."""
        ids = self.tokens(texts)
        order, out, a = sorted(range(len(ids)), key=lambda k: len(ids[k])), None, 0
        while a < len(order):
            b = a + 1
            while b < len(order) and len(ids[order[b]]) * (b + 1 - a) <= most:
                b += 1
            some, n = order[a:b], len(ids[order[b - 1]])
            x, mask = np.zeros((b - a, n), dtype=np.int64), np.zeros((b - a, n), dtype=np.int64)
            for r, k in enumerate(some):
                x[r, :len(ids[k])], mask[r, :len(ids[k])] = ids[k], 1
            y = self.run(None, {"input_ids": x, "attention_mask": mask})[0]
            v = (y * mask[:, :, None]).sum(axis=1) / np.maximum(mask.sum(axis=1), 1)[:, None]
            out = np.zeros((len(ids), v.shape[1]), dtype=np.float32) if out is None else out
            out[some] = v
            a = b
        return vectors.unit(out)


class Codes:
    """Neighbour codes: `told(texts)` and `asked(texts)` as CSR matrices over the vocabulary."""

    def __init__(self, scratch):
        from scipy.sparse import csr_matrix
        folder = checked("shimmer", scratch)
        t, c = tensors(folder / "model.safetensors"), json.loads((folder / "config.json").read_text(encoding="utf-8"))
        n = len(t["embeddings.indptr"]) - 1
        self.codes = csr_matrix((t["embeddings.data"].astype(np.float64), t["embeddings.indices"], t["embeddings.indptr"]),
                                shape=(n, n))
        self.config, self.tokens = c, Tokens(folder, c["max_length"])

    def counts(self, texts):
        from scipy.sparse import csr_matrix
        ids = self.tokens(texts)
        ends = np.cumsum([0, *map(len, ids)])
        x = csr_matrix((np.ones(ends[-1]), np.concatenate([np.asarray(i, dtype=np.int64) for i in ids]), ends),
                       shape=(len(ids), self.codes.shape[0]))
        x.sum_duplicates()
        return x

    def told(self, texts):
        c = self.config
        return vectors.told(self.counts(texts), self.codes, c["k1"], c["length_exponent"], c["pool_exponent"])

    def asked(self, texts):
        return vectors.asked(self.counts(texts), self.codes, self.config["norm_coefficient"])


def model(name, scratch):
    return (Neural if name in NEURAL else Static)(name, scratch)


# ---------------------------------------------------------------- the vectors of a set

def parts(f, d):
    """The sentences of memory `d`; the whole text when it is one."""
    return [t for a, b, _ in w_new.sentences(f, d) if (t := f.texts[d][a:b].strip())] or [f.texts[d]]


def strings(frames):
    """Every text of a set whose vector is needed, once, in a fixed order: memories, their sentences, questions."""
    out = {}
    for f in frames:
        for d, t in enumerate(f.texts):
            out.setdefault(t, len(out))
            for p in parts(f, d):
                out.setdefault(p, len(out))
        for q in f.queries:
            out.setdefault(q["text"], len(out))
    return out


class Vectors:
    """{text: unit vector} of one set under one model, computed once and kept in <scratch>/w_cache/vec; those of
    LongMemEval only in memory, their sentences would take some 12 GB."""

    def __init__(self, name, model_name, frames, scratch):
        self.row = strings(frames)
        if name in w_data.LME_SETS:
            self.x = model(model_name, scratch).encode(list(self.row))
            return
        key = hashlib.sha256("\0".join(self.row).encode("utf-8")).hexdigest()
        path = Path(scratch) / "w_cache" / "vec" / model_name / f"{name}.npz"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(f".{os.getpid()}.tmp.npz")
            np.savez(tmp, key=key, x=model(model_name, scratch).encode(list(self.row)))
            os.replace(tmp, path)
        with np.load(path, allow_pickle=False) as z:
            if str(z["key"]) != key:
                raise SystemExit(f"{path} was made from other texts")
            self.x = z["x"]

    def __call__(self, texts):
        return self.x[[self.row[t] for t in texts]]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--sets", nargs="*", default=[])
    ap.add_argument("--models", nargs="*", default=[*STATIC, *NEURAL])
    a = ap.parse_args(argv)
    if a.check:
        for name, (q, texts, told) in CARDS.items():
            m = model(name, a.scratch)
            got = m.encode(texts) @ m.encode([q])[0]
            print(name, "card", told, "here", [round(float(x), 4) for x in got])
    for name in a.sets:
        from bench import w_arms                 # it reads this module
        frames = w_arms.frames(name, a.scratch)
        for m in a.models:
            t0 = time.time()
            v = Vectors(name, m, frames, a.scratch)
            print(f"{name} {m}: {v.x.shape[0]} texts x {v.x.shape[1]}, {time.time() - t0:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
