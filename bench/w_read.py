"""Small free models that read a question and a turn together (docs/bench/w6_criteria.md).

    python -m bench.w_read --scratch DIR --check                             # the example of each model card
    python -m bench.w_read --scratch DIR --models hs ms --sets lme_01 ...    # <scratch>/w_cache/read/<model>/<set>.npz

  hs    hindsight-ai/hs-rerank-1                    MIT          114M weights, 15M of them read; made for agent memory, Korean too
  ms    cross-encoder/ms-marco-MiniLM-L6-v2         Apache-2.0   23M weights, English
  lupe  syntriq/lupe-multilingual-reranker-small    Apache-2.0   141M weights, Korean too
  a8m   hotchpotch/bekko-embedding-v1-a8m           MIT          reads question and turn apart (bench/w_embed.py): their cosine

Official files, checked against the sha256 of the official file list, read by the `tokenizers` and `onnxruntime` libraries.
No code of a model repository is run. A question is read with its candidates: the USERS best turns of the user and the
ASSISTANTS best of the assistant by the sum of the shares of BM25 and of the static vectors "blink"; of a longer turn the
WORDS words with the most weight of the question.
"""

import argparse
import hashlib
import os
import sys
import time
from pathlib import Path

import numpy as np

from bench import w_arms, w_chat, w_chat_table, w_embed
from brain.calc.harness import dialogue
from brain.calc.w6 import tells

FILES = {
    "hs": ("dl_rerank/hs-rerank-1", {"onnx/model.onnx": "c866580692c6bf274b11ca622db4329f4cbfd6f08f96af964badc31d748ef243",
                                     "tokenizer.json": "609d8f4c067cd3950f88594c5a802616cea245823836ef5848ee4fc40aab5b6f"}),
    "ms": ("dl_rerank/ms-marco-MiniLM-L6-v2", {"onnx/model.onnx": "5d3e70fd0c9ff14b9b5169a51e957b7a9c74897afd0a35ce4bd318150c1d4d4a",
                                               "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"}),
    "lupe": ("dl_rerank/lupe-multilingual-reranker-small",
             {"onnx/model_qint8_avx512_vnni.onnx": "06bbffb1f59cb8f9be28774b55cdfba4907cf41bc2bbd0c538aa792d4f012f16",
              "tokenizer.json": "17f7d8b9518c403d7429ad9eeeabb6eed49c8d3311de8ef4ed5ad811381a2ced"})}
USERS, ASSISTANTS, WORDS, MOST = 20, 10, 150, 400
CARDS = {"hs": ("¿Qué app de presupuesto estoy creando?", ["El usuario quiere tooltips en su app de presupuesto.",
                                                           "El usuario corre los domingos por la mañana."], [0.9647, 0.0003]),
         "ms": ("How many people live in Berlin?", ["Berlin had a population of 3,520,031 registered inhabitants in an area of 891.82 square kilometers.",
                                                    "Berlin is well known for its museums."], [8.607138, -4.320078])}


class Reader:
    def __init__(self, name, scratch):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        folder, files = FILES[name]
        folder = Path(scratch) / folder
        for f, digest in files.items():
            if hashlib.sha256((folder / f).read_bytes()).hexdigest() != digest:
                raise SystemExit(f"{folder / f}: not the official file")
        self.tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tok.no_padding()
        self.tok.enable_truncation(MOST, strategy="only_second")
        o = ort.SessionOptions()
        o.intra_op_num_threads = int(os.environ.get("OMP_NUM_THREADS", "0"))
        self.net = ort.InferenceSession(str(folder / next(f for f in files if f.endswith(".onnx"))), o, providers=["CPUExecutionProvider"])
        self.inputs = [i.name for i in self.net.get_inputs()]

    def logits(self, pairs, most=8192):
        """One logit per (question, text); pairs of like length together, about `most` tokens at a time."""
        enc = self.tok.encode_batch([tuple(p) for p in pairs])
        order, out, a = sorted(range(len(enc)), key=lambda k: len(enc[k].ids)), np.zeros(len(enc)), 0
        while a < len(order):
            b = a + 1
            while b < len(order) and len(enc[order[b]].ids) * (b + 1 - a) <= most:
                b += 1
            some, n = order[a:b], len(enc[order[b - 1]].ids)
            x = {k: np.zeros((b - a, n), dtype=np.int64) for k in ("input_ids", "attention_mask", "token_type_ids")}
            for r, k in enumerate(some):
                m = len(enc[k].ids)
                x["input_ids"][r, :m], x["attention_mask"][r, :m], x["token_type_ids"][r, :m] = enc[k].ids, 1, enc[k].type_ids
            pad = self.tok.token_to_id("<pad>") or self.tok.token_to_id("[PAD]") or 0
            x["input_ids"][x["attention_mask"] == 0] = pad
            out[some] = self.net.run(None, {k: x[k] for k in self.inputs})[0].reshape(len(some), -1)[:, 0]
            a = b
        return out


class Apart:
    """The encoder "a8m" in the place of a reader: one cosine per (question, text)."""

    def __init__(self, scratch):
        self.net = w_embed.model("a8m", scratch)

    def logits(self, pairs):
        texts = list(dict.fromkeys(x for p in pairs for x in p))
        v, row = self.net.encode(texts), {x: k for k, x in enumerate(texts)}
        return np.array([float(v[row[a]] @ v[row[b]]) for a, b in pairs])


def candidates(q):
    """Positions of the turns worth reading, in store order."""
    s = q.row("lex") / float(q.ask("A")) + q.row("arm")[:, w_chat.ARM["vec:blink:near"]]
    out = []
    for r, most in ((False, USERS), (True, ASSISTANTS)):
        at = np.nonzero(q.reply == r)[0]
        out += at[np.argsort(-s[at], kind="stable")[:most]].tolist()
    return np.array(sorted(out), dtype=np.int64)


def best_words(f, d, weight, most=WORDS):
    """The run of sentences of memory `d` with up to `most` words that holds the most of the question's `weight` {word: weight}."""
    text = dialogue.body(f.texts[d])
    if len(text.split()) <= most:
        return text
    c = w_chat_table.cut(f, d, weight)
    where = tells.sentences(text)
    best = max(w_chat_table.windows([x[0] for x in c], most),
               key=lambda r: (sum(weight[t] for t in set().union(*(x[2] for x in c[r[0]:r[1]]))), -r[0]))
    return " ".join(text[where[best[0]][0]:where[best[1] - 1][1]].split()[:most])


def pairs(name, scratch):
    """([(question, text)], positions, where the candidates of each question begin) of a set."""
    s = w_chat.Set(name, scratch)
    out, at, begin, k = [], [], [0], 0
    for f in w_arms.frames(name, scratch):
        for i, q in enumerate(f.queries):
            row = s.qs[k]
            assert str(row.ask("id")) == q["id"]
            k += 1
            some = candidates(row)
            out += [(q["text"], best_words(f, int(d), f.terms[i])) for d in some]
            at += some.tolist()
            begin.append(len(at))
    return out, np.array(at), np.array(begin)


def folder(scratch, model):
    d = Path(scratch) / "w_cache" / "read" / model
    d.mkdir(parents=True, exist_ok=True)
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--models", nargs="*", default=list(FILES))
    ap.add_argument("--sets", nargs="*", default=[])
    a = ap.parse_args(argv)
    models = {m: Apart(a.scratch) if m == "a8m" else Reader(m, a.scratch) for m in a.models}
    if a.check:
        for m, (q, texts, told) in CARDS.items():
            if m in models:
                x = models[m].logits([(q, t) for t in texts])
                print(m, "card", told, "here", [round(float(v), 4) for v in (1 / (1 + np.exp(-x)) if m == "hs" else x)])
    for name in a.sets:
        p, at, begin = pairs(name, a.scratch)
        for m, r in models.items():
            path = folder(a.scratch, m) / f"{name}.npz"
            if path.exists():
                continue
            t0, known = time.time(), {}
            unique = list(dict.fromkeys(p))
            known = dict(zip(unique, r.logits(unique)))
            tmp = path.with_suffix(f".{os.getpid()}.tmp.npz")
            np.savez(tmp, at=at, begin=begin, logit=np.array([known[x] for x in p]))
            os.replace(tmp, path)
            print(f"{name} {m}: {len(p)} pairs, {time.time() - t0:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
