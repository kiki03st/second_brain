"""Learn the word-translation tables of brain/calc/w1/translate.py from public question-answer pairs.

    OMP_NUM_THREADS=1 python -m bench.w_model1 --scratch DIR --lang ko     # or en

Korean: KorQuAD 1.0 train without the articles at hash ranks 561-840 (every KorQuAD set of this
search), and the answerable questions of KLUE-MRC train from key rank 3601 on (its sets use ranks
1-3600). English: the answerable questions of SQuAD 2.0 train. A paragraph whose text also occurs in
a set of this search is left out. A pair is (question, the sentence in which the answer starts), in
the harness's tokens; words in fewer than MIN_PAIRS pairs are dropped.

The tables go to <scratch>/w_cache/model1_<lang>.npz and are not committed.
"""

import argparse
import collections
import json
import re
import sys
import time
from pathlib import Path

import numpy as np

from bench import korquad, w_data
from brain.calc.harness import english
from brain.calc.harness import pipeline as P
from brain.calc.w1 import translate

SQUAD = ("dl_squad2/train-v2.0.json", "68dcfbb971bd3e96d5b46c7177b16c1a4e7d4bdef19fb204502738552dede002")
SQUAD_URL = "https://raw.githubusercontent.com/rajpurkar/SQuAD-explorer/master/dataset/train-v2.0.json"
KLUE_FROM = 3600
MIN_PAIRS = 3
_END = re.compile(r"(?<=[.!?\u3002])\s+|\n+")


def sentence(text, at):
    """The sentence of `text` that holds position `at`."""
    a = 0
    for m in _END.finditer(text):
        if m.end() > at:
            return text[a:m.start()]
        a = m.end()
    return text[a:]


def korean_pairs(scratch):
    raw = w_data.read_checked(scratch / "kq_train" / korquad.TRAIN_FILE, korquad.TRAIN_SHA256)["data"]
    lo = min(a for a, _ in w_data.KQ_RANGES.values())
    hi = max(a + n for a, n in w_data.KQ_RANGES.values())
    held = korquad.sample_split([a["title"] for a in raw], hi - lo, lo)
    docs = w_data.read_checked(scratch / w_data.KLUE_TRAIN[0], w_data.KLUE_TRAIN[1])["data"]
    dev = json.loads(w_data.KLUE_DEV.read_text(encoding="utf-8"))["data"]
    order = w_data.klue_order(docs, {p["context"] for d in dev for p in d["paragraphs"]})
    used = {p["context"] for a in held for p in raw[a]["paragraphs"]}
    used |= {p["context"] for i in order[:KLUE_FROM] for p in docs[i]["paragraphs"]}
    paras = [p for k, a in enumerate(raw) if k not in held for p in a["paragraphs"]]
    paras += [p for i in order[KLUE_FROM:] for p in docs[i]["paragraphs"]]
    return _pairs(p for p in paras if p["context"] not in used)


def english_pairs(scratch):
    raw = w_data.read_checked(scratch / SQUAD[0], SQUAD[1])["data"]
    return _pairs(p for a in raw for p in a["paragraphs"])


def _pairs(paragraphs):
    """[(question, answer sentence, number of the paragraph)]."""
    return [(qa["question"], sentence(p["context"], qa["answers"][0]["answer_start"]), k)
            for k, p in enumerate(paragraphs) for qa in p["qas"]
            if qa["answers"] and not qa.get("is_impossible")]


def tokens(texts):
    """The harness's tokens of every text (Kiwi over all cores it is given)."""
    from kiwipiepy import Kiwi
    kiwi, uniq = Kiwi(num_workers=2), list(dict.fromkeys(texts))
    out = {}

    class One:
        """An analyser that hands out an analysis made in the batch."""
        def __init__(self, morphs):
            self.morphs = morphs

        def tokenize(self, _):
            return self.morphs
    for text, morphs in zip(uniq, kiwi.tokenize(uniq)):
        out[text] = P.lexical_tokens(text, One(morphs))
    return out


def load(scratch, lang, wanted, significant=True):
    """{q: {d: share}} for the question words in `wanted`."""
    with np.load(Path(scratch) / "w_cache" / f"model1_{lang}.npz", allow_pickle=False) as z:
        words, q, d, p, sig = [str(w) for w in z["words"]], z["q"], z["d"], z["p"], z["sig"]
    use = np.array([w in wanted for w in words])[q] & (sig | (not significant))
    out = {}
    for a, b, x in zip(q[use], d[use], p[use]):
        out.setdefault(words[a], {})[words[b]] = float(x)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--lang", choices=("ko", "en"), required=True)
    a = ap.parse_args(argv)
    scratch, t0 = Path(a.scratch), time.time()
    pairs = (korean_pairs if a.lang == "ko" else english_pairs)(scratch)
    toks = tokens([t for p in pairs for t in p[:2]])
    pairs = [(toks[x], toks[y], k) for x, y, k in pairs]
    own_script = (lambda t: english.is_latin(t)) if a.lang == "en" else (lambda t: not english.is_latin(t))
    seen = collections.Counter(t for x, y, _ in pairs for t in set(x) | set(y))
    keep = {t for t, n in seen.items() if n >= MIN_PAIRS and own_script(t)}
    pairs = [([t for t in x if t in keep], [t for t in y if t in keep], k) for x, y, k in pairs]
    pairs = [(x, y, k) for x, y, k in pairs if x and y]
    print(f"{a.lang}: {len(pairs)} pairs, {len(keep)} words, {time.time() - t0:.0f} s", flush=True)
    q, d, share, sig = translate.train([p[:2] for p in pairs], [p[2] for p in pairs])
    words = sorted(set(q) | set(d))
    at = {w: k for k, w in enumerate(words)}
    np.savez(scratch / "w_cache" / f"model1_{a.lang}.npz", words=np.array(words),
             q=np.array([at[w] for w in q]), d=np.array([at[w] for w in d]), p=share.astype(np.float32), sig=sig)
    print(f"{a.lang}: {len(q)} entries, {int(sig.sum())} significant, {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
