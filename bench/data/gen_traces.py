"""Deterministic generator for bench/data/traces.json (nx-hopfield benchmark).

Run from the repo root: python bench/data/gen_traces.py
It reads the region ids from brain/data/regions/*.toml, draws everything else from
one seeded random.Random, and writes bench/data/traces.json. Written before any
recall code; the output is the dataset and is not edited afterwards.

Design (fixed here, before implementation):
- Fields: kind (6 Korean words), region (40 region ids sampled from brain/data),
  context (30 Korean words), run_bucket (0..19).
- 200 stored traces: 150 drawn uniformly at random (all distinct), then 50 "twins":
  each copies a distinct one of the first 150 and changes exactly one field to a
  different value (still distinct from every stored trace). Twins make the
  ambiguous cues possible and make some noisy cues hard.
- 200 partial cues: a stored trace (uniform) with one field (uniform) missing.
  A (trace, field) pair is skipped when another stored trace agrees on all three
  remaining fields: that cue has no unique answer and belongs to the ambiguous set.
- 200 noisy cues: a stored trace, one field missing, one other field replaced by a
  different value of the same vocabulary (uniform). Not filtered. Each is labelled
  with its difficulty from field counts alone: "unique" (the source trace is the only
  one with the most matching fields), "tied" (others match as many), or "lost"
  (another trace matches more fields than the source). Tied and lost cues are the
  cases where every method is expected to fail.
- 50 ambiguous cues: for each twin pair, the three shared fields with the differing
  field missing. Either trace of the pair is a correct answer.
"""

import json
import random
import tomllib
from pathlib import Path

SEED = 20261216
FIELDS = ("kind", "region", "context", "run_bucket")
KINDS = ["관찰", "결정", "실패", "성공", "질문", "기록"]
CONTEXTS = [
    "회의", "배포", "검토", "디버깅", "설계", "학습", "산책", "독서", "통화", "메일",
    "점심", "출근", "퇴근", "운동", "면담", "발표", "테스트", "장애", "계획", "회고",
    "글쓰기", "정리", "요리", "여행", "병원", "은행", "쇼핑", "청소", "수면", "명상",
]
N_RANDOM, N_TWINS = 150, 50
N_PARTIAL, N_NOISY = 200, 200

ROOT = Path(__file__).resolve().parents[2]


def region_ids():
    ids = []
    for path in sorted((ROOT / "brain" / "data" / "regions").glob("*.toml")):
        with open(path, "rb") as f:
            ids += [r["id"] for r in tomllib.load(f)["region"]]
    return sorted(set(ids))


def main():
    rng = random.Random(SEED)
    vocab = {
        "kind": KINDS,
        "region": sorted(rng.sample(region_ids(), 40)),
        "context": CONTEXTS,
        "run_bucket": list(range(20)),
    }
    assert [len(vocab[f]) for f in FIELDS] == [6, 40, 30, 20]

    stored, seen = [], set()
    while len(stored) < N_RANDOM:
        t = tuple(rng.choice(vocab[f]) for f in FIELDS)
        if t not in seen:
            seen.add(t)
            stored.append(t)
    pairs = []
    for base in rng.sample(range(N_RANDOM), N_TWINS):
        while True:
            fi = rng.randrange(4)
            value = rng.choice([v for v in vocab[FIELDS[fi]] if v != stored[base][fi]])
            t = stored[base][:fi] + (value,) + stored[base][fi + 1:]
            if t not in seen:
                break
        seen.add(t)
        pairs.append((base, len(stored), FIELDS[fi]))
        stored.append(t)

    def matches(cue, trace):
        return sum(1 for f, v in zip(FIELDS, trace) if cue.get(f) == v)

    partial = []
    while len(partial) < N_PARTIAL:
        i = rng.randrange(len(stored))
        missing = rng.choice(FIELDS)
        cue = {f: v for f, v in zip(FIELDS, stored[i]) if f != missing}
        if sum(1 for t in stored if matches(cue, t) == 3) > 1:
            continue
        partial.append({"cue": cue, "missing": missing, "answer": [i]})

    noisy = []
    while len(noisy) < N_NOISY:
        i = rng.randrange(len(stored))
        missing, wrong = rng.sample(FIELDS, 2)
        cue = {f: v for f, v in zip(FIELDS, stored[i]) if f != missing}
        cue[wrong] = rng.choice([v for v in vocab[wrong] if v != cue[wrong]])
        own = matches(cue, stored[i])
        best = max(matches(cue, t) for t in stored)
        n_best = sum(1 for t in stored if matches(cue, t) == best)
        label = "lost" if best > own else ("unique" if n_best == 1 else "tied")
        noisy.append({"cue": cue, "missing": missing, "wrong": wrong, "answer": [i],
                      "difficulty": label})

    ambiguous = []
    for a, b, differing in pairs:
        cue = {f: v for f, v in zip(FIELDS, stored[a]) if f != differing}
        ambiguous.append({"cue": cue, "missing": differing, "answer": [a, b]})

    out = {
        "seed": SEED,
        "generator": "bench/data/gen_traces.py",
        "fields": list(FIELDS),
        "vocab": vocab,
        "stored": [dict(zip(FIELDS, t)) for t in stored],
        "twin_pairs": [[a, b] for a, b, _ in pairs],
        "partial": partial,
        "noisy": noisy,
        "ambiguous": ambiguous,
    }
    path = ROOT / "bench" / "data" / "traces.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
