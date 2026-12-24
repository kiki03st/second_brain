"""Likenesses against people: "The slow train is..." finished by a thing, and things named for a quality alone.

    python bench/creative_like.py              all of it on the choosing half, a rehearsal
    python bench/creative_like.py judge        some of it
    python bench/creative_like.py --confirm    on the confirming half, once, to runs/creative/like_confirm.json

The answers are the English metaphors and instances of the MuCE collection, each with people's mark of its originality.
The beginnings were halved by a hash of their text before any answer was read. Data only, nothing of it is committed.
"""

import argparse
import collections
import gzip
import hashlib
import json
import math
import random
import re
import statistics
import sys
import time
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

from run_creative import CACHE, CROWD, OUT, correlation, memory, rounded, slope, spread, under_curve

from brain.calc.creative import liken
from brain.calc.creative.memory import Memory
from brain.calc.creative.people import person
from brain.create import IDEAL

MINUTE = 32  # turns
SHORT = 6  # words up to which an answer says little besides the thing
TOP = 10  # ideas of the thinker
CUTS = {"nothing": (), "search": ("said", "known", "books"), "judge": ("judge",), "value": ("value",), "switch": ("switch",)}  # one way of searching is left
Start = tuple[str, str]  # a quality and what has it, or nothing
Answer = tuple[int | None, str, float]  # the thing it names, the answer, its mark
mean = statistics.fmean


# ---- reading the answers

OPENS = set("a an the my your his her its their our some any this that these those one another every no such pure very really just so is like as".split())
ENDS = set(  # words that end the name of the thing: "a snail in the snow" is a snail
    "of on in with that which who whom whose where when while to for at by from into over under up down through after before during without within until because "
    "and or but if as than is are was were be been being has have had do does did will would can could should may might must about around between against off out "
    "so not no just waiting like its it it's i you he she we they me him them us his her their our my your this these those the a an some any every one's".split()
)


@lru_cache(maxsize=2)
def said(confirm: bool) -> dict[Start, list[Answer]]:
    out = collections.defaultdict(list)
    for path in sorted((CACHE.parent / "creative" / "test").glob("muce_*.jsonl.gz")):
        for line in gzip.open(path, "rt", encoding="utf-8"):
            row = json.loads(line)
            prompt, task = row["Prompt"], row["TasksNamesFull"]
            if row["Language"].lower() != "english" or int(hashlib.sha256(prompt.encode()).hexdigest(), 16) % 2 != confirm:
                continue
            if task == "Metaphors" and (m := re.fullmatch(r"The (\w+) (\w+) (?:is|are)\.\.\.", prompt)):
                start = m[1], m[2]
            elif task.startswith("Instances"):
                start = prompt, ""
            else:
                continue
            text = row["messages"][1]["content"]
            text = text if isinstance(text, str) else "".join(part["text"] for part in text)
            out[start].append((vehicle(memory(), text, *start), text, float(row["facsco_grm_scaled"])))
    return dict(sorted(out.items()))


def vehicle(m: Memory, answer: str, quality: str, topic: str) -> int | None:
    """What the answer compares with: the noun after "like a" or "as slow as a", or else the first one, with the word before
    it when the memory knows both as one."""
    text = " ".join(re.sub(r"[^a-z' ]", " ", answer.lower().replace("’", "'")).replace("'s ", " 's ").split())
    if topic:
        text = re.sub(rf"^(the )?({quality} )?{topic}s? (is|are|was|were) ", "", text)
        if found := re.search(r"\bas \w+ as (.*)$", text) or re.search(rf"\b(?:like|as|than)\b (?!if\b|though\b|when\b)(?!{quality}\b)(.*)$", text):
            text = found[1]
    words = text.split()
    while words and words[0] in OPENS:
        words = words[1:]
    name: list[str] = []
    for word in words:
        if word == "'s":
            name = []  # the owner is not the thing
        elif word in ENDS or name and word.endswith("ing") and m.noun.get(m.ids.get(word, -1), 0.0) < 0.6:
            break
        else:
            name.append(word)
    for n in (2, 1):
        if len(name) >= n and (i := m.find(" ".join(name[-n:]))) and (n == 1 or " " in m.texts[i]):
            if m.vector(i) and m.noun[i] >= 0.4 and m.texts[i] not in (quality, topic):
                return i
    return None


def metaphors(confirm: bool) -> list[Start]:
    return [s for s in said(confirm) if s[1]]


def named(confirm: bool) -> dict[Start, collections.Counter]:
    """The things people compare with, and how many do."""
    return {s: collections.Counter(t for t, _, _ in answers if t) for s, answers in said(confirm).items()}


# ---- what the crowd says


def asked(start: Start) -> tuple[int, int | None]:
    m = memory()
    return m.find(start[0]), m.find(start[1]) if start[1] else None


def crowd(job: tuple[Start, tuple[str, ...]]) -> collections.Counter:
    """The first likeness of every simulated person within a minute."""
    start, cut = job
    m, out = memory(), collections.Counter()
    for n in range(CROWD):
        rng = random.Random(f"like {start} {n}")
        out.update(m.ids[x.thing] for x in liken.imagine(m, *asked(start), person(rng), MINUTE, rng, 1, cut))
    return out


def same(a: collections.Counter, b: collections.Counter | None = None) -> float:
    """The chance that somebody out of each says the same thing, or two people out of one."""
    if b is None:
        n = sum(a.values())
        return sum(k * (k - 1) for k in a.values()) / (n * (n - 1))
    return sum(k * b[t] for t, k in a.items()) / (sum(a.values()) * sum(b.values()))


# ---- does the crowd come up with what people come up with: L1, and L4 without the books


def agreement(ours: dict[Start, collections.Counter], theirs: dict[Start, collections.Counter]) -> dict:
    rows = [(same(ours[s], theirs[s]), same(theirs[s]), mean(same(ours[s], theirs[o]) for o in ours if o != s)) for s in ours]
    part = lambda rows: sum(r[0] for r in rows) / sum(r[1] for r in rows)
    return {
        "beginnings": len(rows), "crowd says what a person says": mean(r[0] for r in rows), "two people say the same": mean(r[1] for r in rows),
        "crowd says what a person says of another beginning": mean(r[2] for r in rows), "part": part(rows), "95%": spread(rows, part),
        "beginnings where its own is above the others": sum(r[0] > r[2] for r in rows), "two of the crowd say the same": mean(map(same, ours.values())),
    }


def measure_agree(pool, confirm: bool) -> dict:
    theirs, out = named(confirm), {}
    for kind, starts in (("L1", metaphors(confirm)), ("instances", [s for s in theirs if not s[1]])):
        ours = dict(zip(starts, pool.map(crowd, [(s, ()) for s in starts])))
        out[kind] = agreement(ours, theirs)
        if kind == "L1":
            bare = dict(zip(starts, pool.map(crowd, [(s, ("books",)) for s in starts])))
            rows = [(same(ours[s], theirs[s]), same(bare[s], theirs[s]), same(theirs[s])) for s in starts]
            more = lambda rows: sum(a - b for a, b, _ in rows) / sum(c for _, _, c in rows)
            out["L4 without the books"] = agreement(bare, theirs)["part"]
            out["L4 lost"], out["L4 95%"] = more(rows), spread(rows, more)
        out[f"{kind} ideas"] = {" ".join(s).strip(): [memory().texts[t] for t, _ in c.most_common(12)] for s, c in ours.items()}
    return out


# ---- does the judge know what goes with what: L2


def measure_judge(pool, confirm: bool) -> dict:
    """Things people said of the beginning against things they said only of others."""
    m, theirs = memory(), named(confirm)
    can, rows = set(liken.nameable(m)), {}
    starts = metaphors(confirm)
    every = set().union(*(theirs[s] for s in starts)) & can
    for s in starts:
        quality = m.find(s[0])
        works = {t: liken.works(m, quality, t) for t in every}
        own = [works[t] for t in every if t in theirs[s]]
        rows[s] = under_curve(own, [works[t] for t in every if t not in theirs[s]]), mean(works.values())
    areas = [a for a, _ in rows.values()]
    return {"L2": mean(areas), "95%": spread(areas, mean), "beginnings": len(areas), "lowest": min(areas)}


# ---- do people like what is far from the topic: L3


def judged(confirm: bool) -> dict[Start, list[tuple[float, float, float]]]:
    """Per beginning the short answers that name a thing: how far it is from the topic, how well it goes with the quality, and
    the mark. All of them as differences from the beginning's mean, the mark without what the length of the answer explains."""
    m, rows = memory(), {}
    can = set(liken.nameable(m))
    for s in metaphors(confirm):
        quality, topic = asked(s)
        got = [(liken.far(m, topic, t), liken.works(m, quality, t), y, float(n)) for t, text, y in said(confirm)[s] if t in can and (n := len(text.split())) <= SHORT]
        rows[s] = [tuple(x - mean(c) for x, c in zip(r, columns)) for r in got] if (columns := list(zip(*got))) else []
    longer = slope([(r[3], r[2]) for rs in rows.values() for r in rs])
    return {s: [(far, works, y - longer * n) for far, works, y, n in rs] for s, rs in rows.items() if rs}


def measure_marks(pool, confirm: bool) -> dict:
    rows = list(judged(confirm).values())
    of = lambda k: lambda groups: correlation([(r[k], r[2]) for g in groups for r in g])
    return {
        "answers, beginnings": [sum(map(len, rows)), len(rows)],
        "L3 far from the topic": of(0)(rows), "L3 95%": spread(rows, of(0)), "goes with the quality": of(1)(rows), "its 95%": spread(rows, of(1)),
    }


# ---- what does every stage give: as I3


def minutes(job: tuple[Start, tuple[str, ...]]) -> collections.Counter:
    """All that a hundred simulated people say in two minutes."""
    start, cut = job
    m, out = memory(), collections.Counter()
    for n in range(100):
        rng = random.Random(f"long {start} {n}")
        out.update(m.ids[x.thing] for x in liken.imagine(m, *asked(start), person(rng), 2 * MINUTE, rng, cut=cut))
    return out


def gifts(count: collections.Counter, answers: Sequence[Answer]) -> dict[str, float]:
    """The share of the crowd's ideas that people had, too, and their marks of these."""
    naming, n = [(t, y) for t, _, y in answers if t], max(1, sum(count.values()))
    middle, wide = mean(y for _, _, y in answers), statistics.stdev(y for _, _, y in answers)
    marks = collections.defaultdict(list)
    for t, y in naming:
        marks[t].append((y - middle) / wide)
    had = {t: k for t, k in count.items() if t in marks}
    return {"had": sum(had.values()) / n, "mark": sum(k * mean(marks[t]) for t, k in had.items()) / max(1, sum(had.values()))}


def measure_stages(pool, confirm: bool) -> dict:
    starts = metaphors(confirm)
    jobs = [(s, cut) for cut in CUTS.values() for s in starts]
    counts = dict(zip(jobs, pool.map(minutes, jobs)))
    table = {name: [gifts(counts[s, cut], said(confirm)[s]) for s in starts] for name, cut in CUTS.items()}
    out = {"table": {name: {k: mean(r[k] for r in rows) for k in ("had", "mark")} for name, rows in table.items()}}
    for name in list(CUTS)[1:]:
        for k in ("had", "mark"):
            lost = [a[k] - b[k] for a, b in zip(table["nothing"], table[name])]
            out[f"{k} lost without {name}"] = [mean(lost), *spread(lost, mean), sum(x > 0 for x in lost)]
    return out


# ---- the thinker's own likenesses


def best(start: Start) -> list[int]:
    m = memory()
    return [m.ids[x.thing] for x in liken.imagine(m, *asked(start), IDEAL["like"], enough=TOP)]


def measure_thinker(pool, confirm: bool) -> dict:
    """How many people had, too, and what these got more than the short answers with a thing, in points of the marks."""
    starts = list(said(confirm))
    out, more = {}, []
    for s, ideas in zip(starts, pool.map(best, starts)):
        marks = collections.defaultdict(list)
        for t, text, y in said(confirm)[s]:
            if t and len(text.split()) <= SHORT:
                marks[t].append(y)
        middle = mean(y for ys in marks.values() for y in ys)
        out[" ".join(s).strip()] = [memory().texts[t] for t in ideas]
        more += [(mean(marks[t]) - middle, bool(s[1])) for t in ideas if t in marks]
    of = [x for x, metaphor in more if metaphor]
    return {"ideas": out, "metaphors, had too, more than a short answer": [sum(len(v) for k, v in out.items() if " " in k), len(of), mean(of), statistics.stdev(of) / math.sqrt(len(of))]}


MEASURES = {"agree": measure_agree, "judge": measure_judge, "marks": measure_marks, "stages": measure_stages, "thinker": measure_thinker}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("measures", nargs="*", choices=[*MEASURES, []], help="all when none is named")
    parser.add_argument("--confirm", action="store_true", help="read the confirming half")
    args = parser.parse_args()
    path = OUT / ("like_confirm.json" if args.confirm else "like_rehearsal.json")
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    wanted = args.measures or list(MEASURES)
    if args.confirm and (done := [w for w in wanted if w in out]):
        print(f"already read once: {', '.join(done)}", file=sys.stderr)
        return 1
    with ProcessPoolExecutor(4) as pool:
        for name in wanted:
            start = time.time()
            out[name] = rounded(MEASURES[name](pool, args.confirm))
            path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"== {name}, {time.time() - start:.0f} s")
            for k, v in out[name].items():
                if "ideas" not in k:
                    print(f"   {k}: {json.dumps(v, ensure_ascii=False)}")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
