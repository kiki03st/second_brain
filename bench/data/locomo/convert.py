"""Convert LoCoMo (locomo10.json) into the bench format (docs/bench/locomo_criteria.md).

    python -I bench/data/locomo/convert.py [--check]

Reads locomo10.json beside this file (checked against its sha256 first), writes episodes.json,
queries.json and meta.json beside it (--check: writes nothing, exits 1 unless the committed files equal a fresh
conversion). Deterministic; standard library only. The raw file is
untrusted data: it is parsed as JSON and its strings are copied, nothing in it is executed.

- Each conversation (sample_id) is its own memory store; `conv` on episodes and queries says which.
- Episode = one dialogue turn: id "<sample_id>:<dia_id>", text "<speaker>: <text>" (image captions
  and other turn fields are not added), important false, run = day number of the turn's session
  date counted from the conversation's first session date (session_1 = run 1).
- Query = one qa item: id "<sample_id>:q<index in qa>", text = question, now = last session's
  run + 1, gold = its evidence dia_ids that exist as turns (exact string match); a query whose
  evidence names no existing turn is dropped. Category 5 (adversarial) queries keep no gold: the
  correct behaviour is to abstain.
- Kind from category: 1 multihop, 2 temporal, 3 open, 4 single, 5 noanswer.
- Split: stratified by kind, random.Random(7); per kind (in KINDS order) the query ids in file
  order are shuffled, the first half (rounded down) is dev, the rest test.
"""

import datetime
import hashlib
import json
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = "locomo10.json"
SHA256 = "79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4"
SOURCE = ("https://raw.githubusercontent.com/snap-research/locomo/"
          "3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/data/locomo10.json")
SEED = 7
CATEGORY_KIND = {1: "multihop", 2: "temporal", 3: "open", 4: "single", 5: "noanswer"}
KINDS = ("multihop", "temporal", "open", "single", "noanswer")
DATE_FORMAT = "%I:%M %p on %d %B, %Y"
_SESSION = re.compile(r"session_(\d+)")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def session_date(text):
    return datetime.datetime.strptime(text, DATE_FORMAT).date()


def convert_sample(sample):
    """(episodes, queries, dropped) of one conversation, before the split."""
    sid = sample["sample_id"]
    conv = sample["conversation"]
    nums = sorted(int(m.group(1)) for k in conv if (m := _SESSION.fullmatch(k)))
    nums = [n for n in nums if conv[f"session_{n}"]]
    first = session_date(conv[f"session_{nums[0]}_date_time"])
    episodes, turns, last = [], set(), 0
    for n in nums:
        run = (session_date(conv[f"session_{n}_date_time"]) - first).days + 1
        last = max(last, run)
        for t in conv[f"session_{n}"]:
            episodes.append({"id": f"{sid}:{t['dia_id']}", "conv": sid, "run": run,
                             "text": f"{t['speaker']}: {t['text']}", "important": False})
            turns.add(t["dia_id"])
    queries, dropped = [], []
    for k, qa in enumerate(sample["qa"]):
        qid = f"{sid}:q{k}"
        ev = [e for e in qa.get("evidence", []) if e in turns]
        if not ev:
            dropped.append({"id": qid, "category": qa["category"], "evidence": qa.get("evidence", [])})
            continue
        kind = CATEGORY_KIND[qa["category"]]
        queries.append({"id": qid, "conv": sid, "kind": kind, "category": qa["category"],
                        "text": qa["question"], "now": last + 1,
                        "gold": [] if kind == "noanswer" else [f"{sid}:{e}" for e in dict.fromkeys(ev)]})
    return episodes, queries, dropped


def split(queries, seed=SEED):
    """{query id: 'dev' | 'test'}, stratified by kind."""
    rng = random.Random(seed)
    out = {}
    for kind in KINDS:
        ids = [q["id"] for q in queries if q["kind"] == kind]
        rng.shuffle(ids)
        half = len(ids) // 2
        out.update({i: "dev" for i in ids[:half]})
        out.update({i: "test" for i in ids[half:]})
    return out


def convert(raw):
    """(episodes, queries, meta) from the parsed raw list."""
    episodes, queries, dropped = [], [], []
    for sample in raw:
        e, q, d = convert_sample(sample)
        episodes += e
        queries += q
        dropped += d
    sp = split(queries)
    queries = [{**{k: q[k] for k in ("id", "conv", "kind", "category")}, "split": sp[q["id"]],
                **{k: q[k] for k in ("text", "now", "gold")}} for q in queries]
    counts = {}
    for q in queries:
        key = f"{q['kind']}/{q['split']}"
        counts[key] = counts.get(key, 0) + 1
    meta = {
        "source": SOURCE, "sha256": SHA256, "seed": SEED, "licence": "CC BY-NC 4.0",
        "kinds": {str(c): k for c, k in CATEGORY_KIND.items()},
        "n_conversations": len(raw), "n_episodes": len(episodes), "n_queries": len(queries),
        "n_dropped": len(dropped), "dropped": dropped,
        "counts": dict(sorted(counts.items())),
        "per_conversation": {s["sample_id"]: {
            "episodes": sum(1 for e in episodes if e["conv"] == s["sample_id"]),
            "queries": sum(1 for q in queries if q["conv"] == s["sample_id"]),
            "now": next((q["now"] for q in queries if q["conv"] == s["sample_id"]), None)}
            for s in raw},
    }
    return episodes, queries, meta


def dump(obj, path):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main(argv=None, here=HERE):
    argv = sys.argv[1:] if argv is None else argv
    raw_path = Path(here) / RAW
    got = sha256(raw_path)
    if got != SHA256:
        raise SystemExit(f"sha256 mismatch: {got} != {SHA256}")
    episodes, queries, meta = convert(json.loads(raw_path.read_text(encoding="utf-8")))
    if "--check" in argv:
        for obj, n in ((episodes, "episodes.json"), (queries, "queries.json"), (meta, "meta.json")):
            fresh = json.dumps(obj, ensure_ascii=False, indent=1) + "\n"
            if (Path(here) / n).read_text(encoding="utf-8") != fresh:
                print(f"{n} differs from a fresh conversion")
                return 1
        print("sha256 ok; committed files equal a fresh conversion")
        return 0
    dump(episodes, Path(here) / "episodes.json")
    dump(queries, Path(here) / "queries.json")
    dump(meta, Path(here) / "meta.json")
    print(f"{meta['n_episodes']} episodes, {meta['n_queries']} queries, {meta['n_dropped']} dropped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
