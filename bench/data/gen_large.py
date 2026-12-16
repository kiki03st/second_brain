"""Deterministic generator of the large episode set for calc-minhash.

Each generated episode is a shared episode (bench/data/episodes.json) with 0 to 6 random edits:
replace a word with one from the pool, insert a pool word, delete a word, or change each digit.
The pool is every word of the shared episodes plus the extra words below. Same seed, same output.

    python bench/data/gen_large.py    # prints the count and a sha256 of the generated texts
"""

import hashlib
import json
import os
import random

EXTRA_WORDS = ["오늘", "어제", "다시", "급히", "확인", "재시도", "보류", "완료", "요청", "알림",
               "서버", "파일", "작업", "결과", "로그", "메일", "회의", "배포", "테스트", "문서"]


def generate(texts, n=20000, seed=20261216):
    """`n` texts, each a randomly edited copy of one of `texts`."""
    rng = random.Random(seed)
    pool = sorted({w for t in texts for w in t.split()} | set(EXTRA_WORDS))
    out = []
    for _ in range(n):
        words = rng.choice(texts).split()
        for _ in range(rng.randint(0, 6)):
            op = rng.choice(["replace", "insert", "delete", "digits"])
            if op == "replace" and words:
                words[rng.randrange(len(words))] = rng.choice(pool)
            elif op == "insert":
                words.insert(rng.randrange(len(words) + 1), rng.choice(pool))
            elif op == "delete" and len(words) > 1:
                del words[rng.randrange(len(words))]
            elif op == "digits":
                words = ["".join(str(rng.randrange(10)) if c.isdigit() else c for c in w) for w in words]
        out.append(" ".join(words))
    return out


def probes(n_items, k=100, seed=7):
    """`k` distinct indices into the generated set, the probe items."""
    return sorted(random.Random(seed).sample(range(n_items), k))


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "episodes.json"), encoding="utf-8") as f:
        texts = [e["text"] for e in json.load(f)["episodes"]]
    items = generate(texts)
    digest = hashlib.sha256("\n".join(items).encode("utf-8")).hexdigest()
    print(len(items), digest)
