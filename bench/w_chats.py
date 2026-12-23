"""Chats with an AI assistant: three data sets, each cut in two (docs/bench/w6_criteria.md).

    python -I bench/w_chats.py --scratch DIR        # sha256 checks and counts

  set                        chats and questions                                              licence
  lme_01 .. lme_20           LongMemEval_S, cleaned (bench/w_data.py): 500 questions,         MIT
                             a history of about 48 sessions for each
  beam_a1 ..  beam_b1 ..     BEAM 100K and 500K: 55 long chats with 20 questions each         CC BY-SA 4.0
  beam_m01 ..                BEAM 1M: 35 longer chats with 20 questions each                  CC BY-SA 4.0
  cm_a1 ..  cm_b1 ..         ConvoMem: 16 users, 30 questions each, 20 chats per question     CC BY-NC 4.0

CHOOSE names the half every choice is made on, CONFIRM the half read once at the end, LONGER the chats of a
million tokens, read at the end too. Nothing downloaded is committed. `scratch` holds the raw files:
dl_lme/, dl_beam/<size>.parquet, dl_convomem/<path below core_benchmark/>. Every file is checked against its
sha256 and read as data only.

BEAM. One store per chat, one memory per turn ("user: <text>" or "assistant: <text>"), run = day number from the
date of the first session. The writers' notes "->-> 3,7" are cut off. Gold = the turns the data gives as the source
of the answer; for a knowledge update only those of the newer value. Kind = the question type, "noanswer" for
abstention. A question with an answer but no source turn is left out. The chats of one size are ordered by sha256 of
"<size>:<id>"; the ranks take turns between the halves.

ConvoMem. One store per question: the chats that hold its evidence and other chats of the same user (the data's
"filler" chats), 20 together, in an order drawn by sha256; chats with evidence keep their own order. One memory per
message, run = number of the chat (the data has no dates). Gold = the messages the data gives as evidence; for a
changing fact only the last. Questions whose evidence is not found word for word in their chats are left out; of the
rest, the first five of every kind and user by sha256 are taken. Users who have all six kinds of questions are
ordered by sha256 of their file name; the ranks take turns between the halves.
"""

import argparse
import ast
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

BEAM_SOURCE = "https://huggingface.co/datasets/Mohammadta/BEAM"
BEAM = {"100K": (20, "c0519be25907005ba873c927c50877471d550873039d96c041554d0075a78ace"),
        "500K": (35, "af05921c979355038e1761b7cde3d2dd713200dd3071b278de0200f6c7f30122"),
        "1M": (35, "41b5acbbb55a586b1305514ef9d9fb03365d9b3331b598a1c2dd7603d93ef533")}
CM_SOURCE = "https://huggingface.co/datasets/Salesforce/ConvoMem"
CM_FILES = ROOT / "bench" / "data" / "convomem_files.json"       # {user: {kind: sha256}}, from the official file list
CM_KINDS = {"user_evidence": 1, "assistant_facts_evidence": 1, "changing_evidence": 2, "abstention_evidence": 1,
            "preference_evidence": 1, "implicit_connection_evidence": 1}
CM_CHATS, CM_POOL, CM_EACH = 20, 60, 5


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def checked(path, digest):
    b = Path(path).read_bytes()
    if hashlib.sha256(b).hexdigest() != digest:
        raise SystemExit(f"{path}: not the file of the official list")
    return b


# ---------------------------------------------------------------- the halves

def beam_order(size):
    return sorted(range(1, BEAM[size][0] + 1), key=lambda k: sha(f"{size}:{k}"))


def cut(items, n):
    return [items[k:k + n] for k in range(0, len(items), n)]


def beam_sets():
    """{set: [(size, chat number)]}. The first chat of 100K was looked at while the converter was written; it lies in
    the half for choosing, which is why 100K starts there with the second rank."""
    out = {}
    for half, start in (("a", 0), ("b", 1)):
        groups = cut([("100K", k) for k in beam_order("100K")[1 - start::2]], 10) + cut([("500K", k) for k in beam_order("500K")[start::2]], 3)
        out.update({f"beam_{half}{n}": g for n, g in enumerate(groups, 1)})
    out.update({f"beam_m{n:02d}": g for n, g in enumerate(cut([("1M", k) for k in beam_order("1M")], 2), 1)})
    return out


BEAM_SETS = beam_sets()
CM_SETS = {f"cm_{half}{n + 1}": 2 * n + start for half, start in (("a", 0), ("b", 1)) for n in range(8)}
CHOOSE = {"longmemeval": tuple(f"lme_{k:02d}" for k in range(1, 21, 2)),
          "beam": tuple(n for n in BEAM_SETS if n.startswith("beam_a")), "convomem": tuple(n for n in CM_SETS if n.startswith("cm_a"))}
CONFIRM = {"longmemeval": tuple(f"lme_{k:02d}" for k in range(2, 21, 2)),
           "beam": tuple(n for n in BEAM_SETS if n.startswith("beam_b")), "convomem": tuple(n for n in CM_SETS if n.startswith("cm_b"))}
LONGER = {"beam 1M": tuple(n for n in BEAM_SETS if n.startswith("beam_m"))}


# ---------------------------------------------------------------- BEAM

def flat(x):
    """The numbers in a nest of lists and dicts, in order."""
    if isinstance(x, dict):
        x = list(x.values())
    return [n for y in x for n in flat(y)] if isinstance(x, (list, tuple)) else [x] if isinstance(x, int) else []


def beam_day(anchor):
    """"March-15-2024"."""
    return datetime.datetime.strptime(anchor, "%B-%d-%Y").date()


def beam_convert(name, sessions, questions):
    """(episodes, queries, date of day 1) of one chat; `name` leads every id."""
    first, episodes, at, seen = beam_day(sessions[0][0]["time_anchor"]), [], {}, 0
    for k, turns in enumerate(sessions):
        seen = max(seen, (beam_day(turns[0]["time_anchor"]) - first).days + 1)      # a day never lies before the last one
        for t, m in enumerate(turns):
            text = re.sub(r"[ \t]*->->[^\n]*", "", m["content"]).strip()
            if text:
                at[m["id"]] = f"{name}:{k}:{t}"
                episodes.append({"id": at[m["id"]], "run": seen, "important": False, "text": f"{m['role']}: {text}"})
    queries = []
    for kind, qs in questions.items():
        for n, q in enumerate(qs):
            source = q.get("source_chat_ids")
            if kind == "knowledge_update" and isinstance(source, dict):
                source = source["updated_info"]
            gold = [] if kind == "abstention" else [at[i] for i in dict.fromkeys(flat(source)) if i in at]
            if gold or kind == "abstention":
                queries.append({"id": f"{name}:{kind}:{n}", "kind": "noanswer" if kind == "abstention" else kind, "split": "test",
                                "text": q["question"], "now": seen, "gold": gold})
    return episodes, queries, first.isoformat()


def beam_load(name, scratch):
    import pyarrow.parquet as pq
    out, tables = [], {}
    for size, k in BEAM_SETS[name]:
        if size not in tables:
            path = Path(scratch) / "dl_beam" / f"{size}.parquet"
            checked(path, BEAM[size][1])
            tables[size] = {int(c["conversation_id"]): c for c in
                            pq.read_table(path, columns=["conversation_id", "chat", "probing_questions"]).to_pylist()}
        c = tables[size][k]
        out.append((f"{size}-{k}", *beam_convert(f"{size}-{k}", c["chat"], ast.literal_eval(c["probing_questions"]))))
    return out


# ---------------------------------------------------------------- ConvoMem

def plain(text):
    return " ".join(text.split())


def cm_turns(chat):
    return [(m["speaker"].lower(), m["text"]) for m in chat["messages"] if m["text"].strip()]


def cm_found(item):
    """[(chat, message)] of every piece of evidence of an item, in the order of its chats; None when one is not there
    word for word."""
    where = {}
    for c, chat in enumerate(item["conversations"]):
        for t, (who, text) in enumerate(cm_turns(chat)):
            where.setdefault((who, plain(text)), (c, t))
    got = [where.get((e["speaker"].lower(), plain(e["text"]))) for e in item["message_evidences"]]
    return None if not got or None in got else sorted(got)


def cm_convert(user, kind, item, fillers):
    """(episodes, query) of one question; `fillers`: [(name, turns)], from which the other chats are drawn."""
    qid = f"{user[:8]}:{kind.removesuffix('_evidence')}:{sha(item['question'])[:8]}"
    own = [cm_turns(c) for c in item["conversations"]]
    other = sorted(fillers, key=lambda f: sha(f"{qid}|{f[0]}"))[:CM_CHATS - len(own)]
    spots = sorted(range(CM_CHATS), key=lambda k: sha(f"{qid}|spot {k}"))[:len(own)]
    chats, own_at, rest = [], sorted(spots), iter(t for _, t in other)
    for k in range(len(own) + len(other)):
        chats.append(own[own_at.index(k)] if k in own_at else next(rest))
    episodes = [{"id": f"{qid}:{k}:{t}", "run": k + 1, "important": False, "text": f"{who}: {text}"}
                for k, turns in enumerate(chats) for t, (who, text) in enumerate(turns)]
    found = cm_found(item)
    found = found[-1:] if kind == "changing_evidence" else found
    gold = [] if kind == "abstention_evidence" else [f"{qid}:{own_at[c]}:{t}" for c, t in found]
    return episodes, {"id": qid, "kind": "noanswer" if kind == "abstention_evidence" else kind.removesuffix("_evidence"), "split": "test",
                      "text": item["question"], "now": len(chats) + 1, "gold": gold}


def cm_load(name, scratch):
    files = json.loads(CM_FILES.read_text(encoding="utf-8"))
    user, base = list(files)[CM_SETS[name]], Path(scratch) / "dl_convomem"

    def items(rel, kind):
        return json.loads(checked(base / rel / user, files[user][kind]).decode("utf-8"))["evidence_items"]
    fillers = [(str(k), cm_turns(c)) for k, x in enumerate(items("filler_conversations", "filler")) for c in x["conversations"]]
    fillers = sorted(fillers, key=lambda f: sha(f"{user}|{f[0]}"))[:CM_POOL]
    out = []
    for kind, n in CM_KINDS.items():
        some = [x for x in items(f"evidence_questions/{kind}/{n}_evidence", kind) if cm_found(x)]
        some = sorted({x["question"]: x for x in some}.values(), key=lambda x: sha(f"{user}|{x['question']}"))[:CM_EACH]
        for x in some:
            eps, q = cm_convert(user, kind, x, fillers)
            out.append((user[:8], eps, [q], None))
    return out


def load(name, scratch):
    """[(group, episodes, queries, date of day 1)] of a set of BEAM or ConvoMem; a group stays in one fold."""
    return beam_load(name, scratch) if name in BEAM_SETS else cm_load(name, scratch)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--sets", nargs="*", default=[*BEAM_SETS, *CM_SETS])
    a = ap.parse_args(argv)
    for name in a.sets:
        parts, kinds = load(name, a.scratch), {}
        for _, _, qs, _ in parts:
            for q in qs:
                kinds[q["kind"]] = kinds.get(q["kind"], 0) + 1
        print(name, json.dumps({"stores": len(parts), "memories": sum(len(e) for _, e, _, _ in parts),
                                "characters": sum(len(x["text"]) for _, e, _, _ in parts for x in e),
                                "questions": sum(kinds.values()), "kinds": dict(sorted(kinds.items()))}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
