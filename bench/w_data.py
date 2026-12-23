"""Data sets of the three-stage technique search (docs/bench/w1_criteria.md).

    python -I bench/w_data.py --scratch DIR        # sha256 checks and counts

Selection sets (every choice is made on these, and only on these):

  combo2   combo2 dev, 300 Korean notes questions (committed, bench/data/combo2)
  locomo   LoCoMo dev, 987 English dialogue questions (committed, bench/data/locomo)
  v_kq     KorQuAD 1.0 train, sha256-of-title ranks 561-660 (Korean Wikipedia, all answerable)
  v_rt     Ko-RealtimeQA 2026-06..08 (Korean policy news, a third without an answer)
  v_kl     KLUE-MRC train, 600 documents at key ranks 1-600 (Korean news and Wikipedia, a third
           of the questions unanswerable by design)

Test sets, never read before the stage that names them (each used once, after that stage's
choices are committed):

  stage 1  t1_kq (KorQuAD ranks 661-720), t1_kl (KLUE train ranks 601-1600)
  stage 2  t2_kq (721-780), t2_kl (1601-2600), t2_talk (REALTALK, 5 chats)
  stage 3  t3_kq (781-840), t3_kl (2601-3600), t3_talk (REALTALK, the other 5 chats)
  vectors  t5_kq (841-900), t5_kl (3601-4600)

Seen before by earlier experiments, reported at every stage and never used to choose:

  combo2_test, locomo_test (the ID held-out set), t_rt (Ko-RealtimeQA 2026-09..11)

Outside check of the finished search (docs/bench/w4_criteria.md), never used to choose:

  lme_01 .. lme_20   LongMemEval_S, cleaned release: 500 questions, each with a chat history of its own

Nothing downloaded is committed. `scratch` holds the raw files, each in its own directory:
kq_train/KorQuAD_v1.0_train.json (CC BY-ND 2.0 KR), krt_raw/ (Ko-RealtimeQA, CC BY 4.0),
dl_klue_train/klue-mrc-v1.1_train.json (CC BY-SA 4.0), rt_raw/data/ (REALTALK, Apache-2.0),
dl_lme/longmemeval_s_cleaned.json (MIT). Every file is checked against its sha256 before it is
parsed; it is read as JSON data only.

Conversions. KorQuAD and Ko-RealtimeQA: bench/korquad.py and bench/realtimeqa.py, unchanged.

KLUE train: a document's key is sha256(title + newline + first paragraph). Documents holding a
paragraph that also occurs in KLUE-MRC dev (seen by earlier experiments) are left out first; the
rest are ordered by key and a set is a range of ranks. One store per set: every paragraph one
memory (text = the paragraph, no title, run 1); question kinds 1 lexical, 2 paraphrase, 3 noanswer
(no gold). Split: even rank dev, odd test.

LongMemEval: one store per question, one memory per turn ("user: <text>" or "assistant: <text>"), run =
day number from the first session. Gold = the turns the data marks with `has_answer`; for a
knowledge-update question only those of the newest marked session, because the older ones hold what
no longer holds. Kind = the question type, "noanswer" for ids that end in _abs. A question without
a marked turn is left out. Questions are ordered by sha256 of their id and cut into 20 parts.

REALTALK: one store per chat, one memory per message ("<speaker>: <text>"), run = day number from
the chat's first session. A third of the sessions (smallest sha256 of "<chat>:<session>", rounded
up) are left out of the store. A question whose evidence lies only in left-out sessions is kind
"noanswer"; otherwise gold = its evidence messages that are in the store. Kinds from category: 1
multihop, 2 temporal, 3 open. Chats are ordered by sha256 of their file name: ranks 1-5 stage 2,
6-10 stage 3.
"""

import argparse
import datetime
import hashlib
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

KLUE_TRAIN = ("dl_klue_train/klue-mrc-v1.1_train.json",
              "c52c7b82a6015c09ea8be1fea49c912e73012d8b44d3653256d91c65d519c3df")
KLUE_SOURCE = ("https://raw.githubusercontent.com/KLUE-benchmark/KLUE/main/klue_benchmark/"
               "klue-mrc-v1.1/klue-mrc-v1.1_train.json")
KLUE_DEV = ROOT / "bench" / "data" / "klue" / "klue-mrc-v1.1_dev.json"
KLUE_RANGES = {"v_kl": (0, 600), "t1_kl": (600, 1000), "t2_kl": (1600, 1000), "t3_kl": (2600, 1000),
               "t5_kl": (3600, 1000)}
KQ_RANGES = {"v_kq": (560, 100), "t1_kq": (660, 60), "t2_kq": (720, 60), "t3_kq": (780, 60), "t5_kq": (840, 60)}
TYPE_KIND = {1: "lexical", 2: "paraphrase", 3: "noanswer"}

TALK_DIR = "rt_raw/data"
TALK_SOURCE = "https://github.com/danny911kr/REALTALK at 48b3ab884a34baf659243d3188df478dd401a70a"
TALK_SHA256 = {
    "Chat_10_Fahim_Muhhamed.json":
        "26135a9e3482f40bea4c71de570a2d994a361848111067e60587be1dd82a0127",
    "Chat_1_Emi_Elise.json":
        "4e947998a751a1ba2c3710fc873b90fbcbc234fda7a5e4e75db2b762e0f25a36",
    "Chat_2_Kevin_Elise.json":
        "4ac6e319c206731aa9a025c93325eb1edb43686cf39473f058c87ae7deb2d62a",
    "Chat_3_Kevin_Paola.json":
        "10c9208016538cbe7a28aafa6cfd72587b072677964c36ec242159fdf58961f2",
    "Chat_4_Emi_Paola.json":
        "80aa012ed6a918f5b317bd942b4d4811a158d27a6e07b7a5c6182994107a9367",
    "Chat_5_Nicolas_Nebraas.json":
        "32dd7c45786b1a26861dc1574a1bb698a855196fd2ae3fc0c091f3c9ab2d6d06",
    "Chat_6_Vanessa_Nicolas.json":
        "9d5ee072ab5a0667ef71d5644d7cd3a4c6777a1e6e2252bf306f310d982e40ac",
    "Chat_7_Nebraas_Vanessa.json":
        "b5716bb093217980e747dec0d98996829b569febc09587a025efc6b79806e9ce",
    "Chat_8_Akib_Muhhamed.json":
        "814f64ad7e8a46f0398f550fe84184e2ba495a292290b9ff96ffc95448280800",
    "Chat_9_Fahim_Akib.json":
        "05b9b4331bf0e25a2a64dc89c404622c83a61ab5e7c935fb7d844449caf6dd39",
}
TALK_KIND = {1: "multihop", 2: "temporal", 3: "open"}
TALK_RANGES = {"t2_talk": (0, 5), "t3_talk": (5, 5)}

LME = "dl_lme/longmemeval_s_cleaned.json"
LME_SOURCE = "https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned"
LME_SHA256 = "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442"     # from the official file list
LME_SETS = tuple(f"lme_{k:02d}" for k in range(1, 21))

SELECTION = ("combo2", "locomo", "v_kq", "v_rt", "v_kl")
SEEN = ("combo2_test", "locomo_test", "t_rt")
FRESH = {1: ("t1_kq", "t1_kl"), 2: ("t2_kq", "t2_kl", "t2_talk"), 3: ("t3_kq", "t3_kl", "t3_talk"),
         5: ("t5_kq", "t5_kl")}
# the selection set whose questions calibrate the answer decision of each test set
CALIBRATE_ON = {"combo2_test": "combo2", "locomo_test": "locomo", "t_rt": "v_rt",
                **{s: "v_kq" for s in ("t1_kq", "t2_kq", "t3_kq", "t5_kq")},
                **{s: "v_kl" for s in ("t1_kl", "t2_kl", "t3_kl", "t5_kl")},
                **{s: "locomo" for s in ("t2_talk", "t3_talk", *LME_SETS)}}
CHATS = ("beam_", "cm_")                            # the names of the sets of bench/w_chats.py begin so


def calibrate_on(name):
    """The selection set whose questions calibrate `name`; None for a selection set, which is cross-fitted."""
    return "locomo" if name.startswith(CHATS) else CALIBRATE_ON.get(name)


# sets whose stores the harness deduplicates; the others use identity roots, as every earlier run
DEDUP = {"combo2", "combo2_test", "locomo", "locomo_test"}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read_checked(path, digest):
    b = Path(path).read_bytes()
    if digest is not None and sha(b) != digest:
        raise SystemExit(f"{path}: sha256 {sha(b)} != {digest}")
    return json.loads(b.decode("utf-8"))


# ---------------------------------------------------------------- KLUE-MRC train

def klue_order(docs, seen_contexts):
    """Indices of the documents without a paragraph in `seen_contexts`, ordered by key."""
    keep = [i for i, d in enumerate(docs)
            if d["paragraphs"] and not any(p["context"] in seen_contexts for p in d["paragraphs"])]
    key = {i: sha((docs[i]["title"] + "\n" + docs[i]["paragraphs"][0]["context"]).encode("utf-8"))
           for i in keep}
    return sorted(keep, key=lambda i: (key[i], i))


def klue_convert(docs, order, offset, n):
    """(episodes, queries) of the documents at ranks offset .. offset + n - 1."""
    episodes, queries = [], []
    for k, i in enumerate(order[offset:offset + n]):
        for p, para in enumerate(docs[i]["paragraphs"]):
            eid = f"{i}:{p}"
            episodes.append({"id": eid, "run": 1, "text": para["context"], "important": False})
            for qa in para["qas"]:
                kind = TYPE_KIND[qa["question_type"]]
                if (kind == "noanswer") != bool(qa["is_impossible"]):
                    raise ValueError(f"{qa['guid']}: question_type and is_impossible disagree")
                queries.append({"id": qa["guid"], "kind": kind, "split": "test" if k % 2 else "dev",
                                "text": qa["question"], "now": 2, "doc": i,
                                "gold": [] if kind == "noanswer" else [eid]})
    return episodes, queries


# ---------------------------------------------------------------- REALTALK

_SESSION = re.compile(r"session_(\d+)")


def talk_sessions(chat):
    """[(session number, [messages])], in order, sessions without messages dropped."""
    nums = sorted(int(m.group(1)) for k in chat if (m := _SESSION.fullmatch(k)))
    return [(n, chat[f"session_{n}"]) for n in nums if chat[f"session_{n}"]]


def talk_day(message):
    return datetime.datetime.strptime(message["date_time"].split(",")[0].strip(), "%d.%m.%Y").date()


def talk_convert(name, chat):
    """(episodes, queries, counts) of one chat."""
    sessions = talk_sessions(chat)
    order = sorted((sha(f"{name}:{n}".encode("utf-8")), n) for n, _ in sessions)
    held = {n for _, n in order[:math.ceil(len(order) / 3)]}
    first = talk_day(sessions[0][1][0])
    episodes, turn_session, last = [], {}, 0
    for n, msgs in sessions:
        run = (talk_day(msgs[0]) - first).days + 1
        last = max(last, run)
        for t in msgs:
            turn_session[t["dia_id"]] = n
            if n not in held:
                episodes.append({"id": f"{name}:{t['dia_id']}", "run": run, "important": False,
                                 "text": f"{t['speaker']}: {t['clean_text']}"})
    queries, dropped = [], 0
    for k, qa in enumerate(chat["qa"]):
        ev = [e for e in dict.fromkeys(qa.get("evidence") or []) if e in turn_session]
        if not ev:
            dropped += 1
            continue
        gold = [f"{name}:{e}" for e in ev if turn_session[e] not in held]
        queries.append({"id": f"{name}:q{k}", "kind": TALK_KIND[qa["category"]] if gold else "noanswer",
                        "split": "dev" if k % 2 == 0 else "test", "text": qa["question"],
                        "now": last + 1, "gold": gold})
    return episodes, queries, {"held_out_sessions": len(held), "sessions": len(sessions),
                               "dropped_questions": dropped}


def talk_order():
    return sorted(TALK_SHA256, key=lambda n: sha(n.encode("utf-8")))


# ---------------------------------------------------------------- LongMemEval

def lme_time(text):
    """"2023/05/20 (Sat) 02:21"."""
    return datetime.datetime.strptime(re.sub(r"\s*\([^)]*\)", "", text).strip(), "%Y/%m/%d %H:%M")


def lme_convert(item):
    """(episodes, query, date of day 1) of one question and its chat history; query None without a marked turn."""
    qid, told, episodes = item["question_id"], [], []
    sessions = sorted(zip(map(lme_time, item["haystack_dates"]), item["haystack_sessions"]), key=lambda s: s[0])
    first = sessions[0][0].date()
    for k, (when, turns) in enumerate(sessions):
        for t, turn in enumerate(turns):
            if not turn["content"].strip():
                continue
            episodes.append({"id": f"{qid}:{k}:{t}", "run": (when.date() - first).days + 1, "important": False,
                             "text": f"{turn['role']}: {turn['content']}"})
            if turn.get("has_answer"):
                told.append((k, episodes[-1]["id"]))
    kind = "noanswer" if qid.endswith("_abs") else item["question_type"]
    if kind == "knowledge-update":
        told = [(k, e) for k, e in told if k == max(told)[0]]
    now = max(episodes[-1]["run"], (lme_time(item["question_date"]).date() - first).days + 1)
    query = {"id": qid, "kind": kind, "split": "test", "text": item["question"], "now": now,
             "gold": [] if kind == "noanswer" else [e for _, e in told]}
    return episodes, query if query["gold"] or kind == "noanswer" else None, first.isoformat()


def lme_parts(scratch):
    """Cut the file into one file per set, once: every process then reads only its own part."""
    out = scratch / "w_cache" / "lme"
    if not (out / f"{LME_SETS[-1]}.json").exists():
        out.mkdir(parents=True, exist_ok=True)
        items = sorted(read_checked(scratch / LME, LME_SHA256), key=lambda x: sha(x["question_id"].encode("utf-8")))
        for k, name in enumerate(LME_SETS):
            (out / f"{name}.json").write_text(json.dumps(items[k::len(LME_SETS)], ensure_ascii=False), encoding="utf-8")
    return out


# ---------------------------------------------------------------- loading

def _store(episodes, queries, group, epoch=None):
    """`group(query)` labels what must stay in one fold (article, document, conversation); `epoch` is
    the calendar date of run 1 (ISO) where the data gives one."""
    return {"episodes": [{k: e[k] for k in ("id", "run", "text", "important")} for e in episodes],
            "queries": [{**{k: q[k] for k in ("text", "now", "gold", "kind", "split", "id")},
                         "group": str(group(q))} for q in queries], "epoch": epoch}


def locomo_epochs():
    """{conversation: calendar date of its first session}, from the committed raw file."""
    from bench.data.locomo import convert as C
    out = {}
    for s in json.loads((ROOT / "bench" / "data" / "locomo" / C.RAW).read_text(encoding="utf-8")):
        conv = s["conversation"]
        nums = sorted(int(m.group(1)) for k in conv if (m := C._SESSION.fullmatch(k)) and conv[k])
        out[s["sample_id"]] = C.session_date(conv[f"session_{nums[0]}_date_time"]).isoformat()
    return out


def load(name, scratch):
    """A set as a list of stores {episodes, queries}. For combo2 / locomo only the questions of the
    named half are kept (the stores are the same)."""
    scratch = Path(scratch)
    if name in ("combo2", "locomo", "combo2_test", "locomo_test"):
        sys.path.insert(0, str(ROOT))
        from bench import rrsi_eval as E
        half = "test" if name.endswith("_test") else "dev"
        dialogue = name.startswith("locomo")
        epochs = locomo_epochs() if dialogue else {}
        out = []
        for st in E.load_data(name.removesuffix("_test")):
            qs = [q for q in st["queries"] if q["split"] == half]
            if qs:
                conv = qs[0]["id"].split(":")[0]
                out.append(_store(st["episodes"], qs,
                                  (lambda q: q["id"].split(":")[0]) if dialogue else (lambda q: q["id"]),
                                  epochs.get(conv)))
        return out
    if name in KQ_RANGES:
        sys.path.insert(0, str(ROOT))
        from bench import korquad as K
        off, n = KQ_RANGES[name]
        eps, qs, _ = K.load(scratch / "kq_train", which="train", offset=off, n=n)
        return [_store(eps, qs, lambda q: q["gold"][0].split(":")[0])]
    if name in ("v_rt", "t_rt"):
        sys.path.insert(0, str(ROOT))
        from bench import realtimeqa as R
        eps, qs, _ = R.load(scratch / "krt_raw", months=R.MONTHS_V if name == "v_rt" else R.MONTHS_T)
        return [_store(eps, qs, lambda q: q["id"])]
    if name in KLUE_RANGES:
        docs = read_checked(scratch / KLUE_TRAIN[0], KLUE_TRAIN[1])["data"]
        dev = json.loads(KLUE_DEV.read_text(encoding="utf-8"))["data"]
        seen = {p["context"] for d in dev for p in d["paragraphs"]}
        off, n = KLUE_RANGES[name]
        eps, qs = klue_convert(docs, klue_order(docs, seen), off, n)
        return [_store(eps, qs, lambda q: q["doc"])]
    if name in TALK_RANGES:
        off, n = TALK_RANGES[name]
        out = []
        for f in talk_order()[off:off + n]:
            chat = read_checked(scratch / TALK_DIR / f, TALK_SHA256[f])
            conv = f.removesuffix(".json")
            eps, qs, _ = talk_convert(conv, chat)
            out.append(_store(eps, qs, lambda q, conv=conv: conv,
                              talk_day(talk_sessions(chat)[0][1][0]).isoformat()))
        return out
    if name.startswith(CHATS):
        sys.path.insert(0, str(ROOT))
        from bench import w_chats
        return [_store(eps, qs, lambda q, group=group: group, first) for group, eps, qs, first in w_chats.load(name, scratch)]
    if name in LME_SETS:
        items = json.loads((lme_parts(scratch) / f"{name}.json").read_text(encoding="utf-8"))
        parts = [lme_convert(x) for x in items]
        return [_store(eps, [q], lambda q: q["id"].removesuffix("_abs"), first) for eps, q, first in parts if q]
    raise ValueError(name)


def counts(stores):
    kinds = {}
    for st in stores:
        for q in st["queries"]:
            kinds[q["kind"]] = kinds.get(q["kind"], 0) + 1
    return {"stores": len(stores), "episodes": sum(len(s["episodes"]) for s in stores),
            "queries": sum(kinds.values()), "kinds": dict(sorted(kinds.items()))}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--sets", nargs="*", default=list(SELECTION))
    a = ap.parse_args(argv)
    for name in a.sets:
        print(name, json.dumps(counts(load(name, a.scratch)), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
