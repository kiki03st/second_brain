"""Build the memory that creative thinking searches: one SQLite file from public word sources.

Reads the files `fetch_creative.py` downloads (`--src`) and writes `--out`. Nothing of either is
committed. Tables:

    word    id, text, noun, cat, freq, conc, vec      noun is the share of noun use, cat WordNet's field of the noun
    edge    kind, a, b, w                             KINDS below
    use     word, text, source                        what a thing is for, as a phrase
    ko      text, pos, level, sense, en, gloss_en, gloss_ko, english   the Korean dictionary's senses
    thing   word, size                                nouns an object could be turned into; size of what one can do with it
    turned  thing, object, n, rating                  people who turned one of sixteen objects into it, how original it was rated
    skill   action, vec, spread                       the direction of meaning in which a thing allows the action, and how
                                                      far things spread along it
    about   key, value                                middle: mean meaning of the things; taste: meaning of answers rated original;
                                                      body: directions of meaning for size and stuff, each with the average thing's place
"""

import argparse
import array
import collections
import csv
import gzip
import io
import json
import math
import os
import re
import sqlite3
import statistics
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ridge
from creative_answers import LIGHT, ratings, thing
from emit import CACHE

from brain.calc.creative.memory import INDEX, SCHEMA, Memory, blob, numbers, unit
from brain.calc.creative.words import GRAMMAR, tokens

KINDS = {
    "pair": "a stands before b in books more often than chance, log10 of how many times more often",
    "comp": "the two words form an entry of WordNet or ConceptNet, a before b",
    "assoc": "share of people who say b when they hear a",
    "prop": "share of people who name b when they describe a",
    "act": "share of people who name b when asked what one can do with a",
    "made": "a is made of b",
    "part": "a has b as a part",
    "isa": "a is a kind of b",
    "rel": "any relation of ConceptNet, its weight",
}
BODY = {  # physical axes, from the words at one end to the words at the other
    "large": ("small little tiny miniature", "large big huge enormous"),
    "worn": ("tool object", "wear clothing worn"),
    "metal": ("cloth fabric paper", "metal steel iron"),
    "glass": ("rubber cloth", "glass fragile"),
}
COMMON = 100  # an action needs this many normed things to get a direction
PURPOSE = re.compile(
    r"\b(?:used|serves?|designed|intended|suitable|worn|employed)\s+(?:especially |chiefly |mainly |primarily |usually |"
    r"often |typically )?(for|to|as)\s+([^;\"(),.]+)"
)
BAD = re.compile(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def rows(path: Path, **kw):
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        yield from csv.DictReader(f, **kw)


class Draft:
    def __init__(self, path: Path):
        path.unlink(missing_ok=True)
        self.path = path
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)
        self.ids: dict[str, int] = {}
        self.edges: dict[tuple[str, int, int], float] = {}

    def word(self, text: str, **values) -> None:
        if text not in self.ids:
            self.ids[text] = len(self.ids) + 1
            self.db.execute("insert into word values (?, ?, 0, 0, 0, 0, null)", (self.ids[text], text))
        for key, value in values.items():
            self.db.execute(f"update word set {key} = ? where id = ?", (value, self.ids[text]))

    def edge(self, kind: str, a: str, b: str, w: float) -> None:
        """Keep the largest weight when two sources name the same pair."""
        x, y = self.ids.get(a), self.ids.get(b)
        if x and y and (x != y or kind == "comp"):
            self.edges[kind, x, y] = max(w, self.edges.get((kind, x, y), 0.0))

    def close(self) -> None:
        self.db.executemany("insert into edge values (?, ?, ?, ?)", ((*k, w) for k, w in self.edges.items()))
        self.db.executescript(INDEX)
        self.db.commit()
        self.db.execute("vacuum")
        self.db.close()


def plain(text: str) -> str:
    return text.replace("_", " ").strip().lower()


def words(m: Draft, src: Path) -> None:
    """Words most people know, then the words of the association norms that people use."""
    freq = {r["Word"].lower(): float(r["Lg10WF"]) for r in rows(src / "subtlex.csv")}
    for r in rows(src / "concreteness.csv"):
        if float(r["Percent_known"]) >= 0.85:
            text = plain(r["Word"])
            m.word(text, conc=float(r["Conc.M"]), freq=freq.get(text, 0.0))
    named = [r["cue"] for r in rows(src / "affordances.csv")] + [r["Label"] for r in rows(src / "usf_labels.csv")]
    for text in map(plain, named):
        if text not in m.ids and (freq.get(text, 0.0) >= 1.0 or " " in text):
            m.word(text, freq=freq.get(text, 0.0))


def norms(m: Draft, src: Path) -> None:
    for r in rows(src / "affordances.csv"):
        m.edge("act", plain(r["cue"]), plain(r["response"]), float(r["AFP"]))
    for r in rows(src / "features.csv"):
        a, b = plain(re.sub(r"_[a-z]+$", "", r["cue"]) if r["cue"].replace("_", " ") not in m.ids else r["cue"]), plain(r["feature"])
        if b not in GRAMMAR and r["normalized_feature"] not in ("", "NA"):
            m.edge("prop", a, b, float(r["normalized_feature"]) / 100)
    label = {r["Id"]: plain(r["Label"]) for r in rows(src / "usf_labels.csv")}
    said: dict[tuple[str, str], list[float]] = collections.defaultdict(list)
    for r in rows(src / "usf_edges.csv"):
        said[label[r["Source"]], label[r["Target"]]].append(float(r["Weight"]))
    usf = {a for a, _ in said}
    eat = json.loads((src / "eat.json").read_text(encoding="utf-8"))
    both = usf & {plain(a) for a in eat}
    for a, answers in eat.items():
        for answer in answers:
            for b, n in answer.items():
                said[plain(a), plain(b)].append(int(n) / 100)
    for (a, b), shares in said.items():
        m.edge("assoc", a, b, sum(shares) / (2 if a in both else 1))


def pairs(m: Draft, src: Path) -> None:
    """How much more often than chance b follows a in books. Rare pairs count less, pairs under 0.9 are left out."""
    count: collections.Counter = collections.Counter()
    for path in sorted((src / "books").glob("*.tsv")):
        with open(path, encoding="utf-8") as f:
            for line in f:
                pair, _, n = line.rstrip("\n").partition("\t")
                count[pair] += int(n)
    first, second = collections.Counter(), collections.Counter()
    for pair, n in count.items():
        a, b = pair.split(" ")
        first[a] += n
        second[b] += n
    total = sum(first.values())
    for pair, n in count.items():
        a, b = pair.split(" ")
        w = math.log10(n * total / (first[a] * second[b])) * min(1.0, math.log10(1 + n) / 2)
        if w >= 0.9 and n >= 3:
            m.edge("pair", a, b, round(w, 3))


def closed(m: Draft) -> None:
    """Words that are two known words written as one (cheesecake)."""
    single = {w for w in m.ids if " " not in w and len(w) >= 2}
    for w in single:
        for i in range(2, len(w) - 1):
            if w[:i] in single and w[i:] in single and w[:i] not in GRAMMAR and len(w[i:]) > 1:
                m.edge("comp", w[:i], w[i:], 1.0)
    for w in m.ids:
        if w.count(" ") == 1:
            m.edge("comp", *w.split(), 1.0)


def noun_senses(z: zipfile.ZipFile) -> tuple[dict[str, list[str]], dict[str, tuple]]:
    """For every noun its senses, the commonest first, and for every sense (names, links, gloss, kind)."""
    synsets = {}
    for line in z.read("wordnet/data.noun").decode().splitlines():
        if line.startswith("  "):
            continue
        head, gloss = line.split(" | ", 1)
        f = head.split(" ")
        n = int(f[3], 16)
        names = [plain(f[4 + 2 * i]) for i in range(n)]
        k = 4 + 2 * n
        links = [(f[k + 1 + 4 * i], f[k + 2 + 4 * i]) for i in range(int(f[k])) if f[k + 3 + 4 * i] == "n"]
        synsets[f[0]] = (names, links, gloss, int(f[1]))
    first = {}
    for line in z.read("wordnet/index.noun").decode().splitlines():
        if not line.startswith("  "):
            f = line.split()
            first[plain(f[0])] = f[-int(f[2]):]
    return first, synsets


def wordnet(m: Draft, src: Path) -> None:
    z = zipfile.ZipFile(src / "wordnet.zip")
    count = collections.Counter()
    for line in z.read("wordnet/index.sense").decode().splitlines():
        key, _, _, n = line.split(" ")
        count[key.split("%")[0], key.split("%")[1][0]] += int(n) + 0.01
    first, synsets = noun_senses(z)
    nouns = {w for w, p in count if p == "1"}
    for w in m.ids:
        key = w.replace(" ", "_")
        if key in nouns:
            share = count[key, "1"] / sum(count[key, p] for p in "12345")
            m.db.execute("update word set noun = ?, cat = ? where id = ?", (share, synsets[first[w][0]][3], m.ids[w]))
        for sense in first.get(w, [])[:2]:
            names, links, gloss, _ = synsets[sense]
            for p in PURPOSE.finditer(gloss):
                m.db.execute("insert into use values (?, ?, 'wordnet')", (m.ids[w], f"{p[1]} {p[2].strip()}"))
            for kind, target in links:
                name = {"@": "isa", "%s": "made", "%p": "part"}.get(kind)
                if name:
                    for b in synsets[target][0]:
                        m.edge(name, w, b, 1.0)
    for names, _, _, _ in synsets.values():
        for w in names:
            if w.count(" ") == 1:
                m.edge("comp", *w.split(), 1.0)


def conceptnet(m: Draft, src: Path) -> None:
    kind = {"UsedFor": "use", "MadeOf": "made", "HasA": "part", "IsA": "isa", "HasProperty": "prop"}
    skip = {"FormOf", "EtymologicallyRelatedTo", "EtymologicallyDerivedFrom", "ExternalURL", "HasContext", "DerivedFrom"}
    with gzip.open(src / "conceptnet.csv.gz", "rt", encoding="utf-8") as f:
        for line in f:
            _, relation, start, end, meta = line.rstrip("\n").split("\t")
            if not (start.startswith("/c/en/") and end.startswith("/c/en/")):
                continue
            a, b = plain(start.split("/")[3]), plain(end.split("/")[3])
            for w in (a, b):
                if w.count(" ") == 1:
                    m.edge("comp", *w.split(), 1.0)
            relation = relation[3:]
            if relation in skip or relation.startswith("dbpedia"):
                continue
            w = float(json.loads(meta).get("weight", 1.0))
            if relation == "UsedFor":
                if a in m.ids:
                    m.db.execute("insert into use values (?, ?, 'conceptnet')", (m.ids[a], b))
            elif relation == "PartOf":
                m.edge("part", b, a, 1.0)
            elif relation in kind and relation != "HasProperty":
                m.edge(kind[relation], a, b, 1.0)
            m.edge("rel", a, b, w)


def korean(m: Draft, src: Path) -> None:
    level = {"초급": 1, "중급": 2, "고급": 3}
    out = []
    for path in sorted(src.glob("krdict_*.xml")):
        for _, entry in ET.iterparse(io.BytesIO(BAD.sub(b"", path.read_bytes()))):
            if entry.tag != "LexicalEntry":
                continue
            f = {x.get("att"): x.get("val") for x in entry.findall("feat")}
            text = entry.find("Lemma/feat").get("val")
            for i, sense in enumerate(entry.findall("Sense")):
                gloss = next((x.get("val") for x in sense.findall("feat") if x.get("att") == "definition"), "")
                for same in sense.findall("Equivalent"):
                    q = {x.get("att"): x.get("val") for x in same.findall("feat")}
                    if q.get("language") != "영어" or not q.get("lemma"):
                        continue
                    names = [re.sub(r"^(?:a|an|the|to|be) ", "", n.strip().lower()) for n in re.split(r"[;,]", q["lemma"])]
                    names = [n for n in names if n]
                    for n in names:
                        out.append((text, f.get("partOfSpeech"), level.get(f.get("vocabularyLevel"), 4), i, n,
                                    (q.get("definition") or "").strip(), gloss, "; ".join(names)))
                    for p in PURPOSE.finditer((q.get("definition") or "").lower()):
                        if f.get("partOfSpeech") == "명사" and names and names[0] in m.ids:
                            m.db.execute("insert into use values (?, ?, 'krdict')", (m.ids[names[0]], f"{p[1]} {p[2].strip()}"))
            entry.clear()
    m.db.executemany("insert into ko values (?, ?, ?, ?, ?, ?, ?, ?)", out)


def vectors(m: Draft, src: Path) -> None:
    """Unit vectors of the words, from the part of GloVe 840B the fetch tool kept."""
    want = {p for w in m.ids for p in (w, *w.split())} | {w.capitalize() for w in m.ids}
    got: dict[str, array.array] = {}
    with open(src / "glove.words", encoding="utf-8") as names, open(src / "glove.f32", "rb") as numbers:
        for line in names:
            v = numbers.read(1200)
            if (w := line.rstrip("\n")) in want:
                got[w] = array.array("f", v)
    store(m, got)


def store(m: Draft, got) -> None:
    for w, i in m.ids.items():
        parts = [got[w]] if w in got else [got[p] for p in w.split() if p in got] or [got[p] for p in [w.capitalize()] if p in got]
        if parts and (v := unit([math.fsum(x) for x in zip(*parts)])):
            m.db.execute("update word set vec = ? where id = ?", (blob(v), i))


def skills(m: Draft, src: Path) -> None:
    """What one can do with a thing, carried from the 2,800 things of the norms to every noun.

    Each action gets a direction of meaning by ridge regression from the vectors of the normed things to the
    (square root of the) share of people who named the action, telling actions weighted up.
    """
    vec = {i: numbers(v) for i, v in m.db.execute("select id, vec from word where vec is not null")}
    can: dict[int, dict[int, float]] = collections.defaultdict(dict)
    for (kind, a, b), w in m.edges.items():
        if kind == "act":
            can[a][b] = w
    can = {a: d for a, d in can.items() if a in vec and len(d) >= 3}
    seen = collections.Counter(b for d in can.values() for b in d)
    text = {i: t for t, i in m.ids.items()}
    actions = sorted((b for b, n in seen.items() if n >= COMMON), key=text.get)
    table = []
    for d in can.values():
        row = [d.get(b, 0.0) ** 0.5 * math.log(len(can) / seen[b]) for b in actions]
        table.append(unit(row) or row)
    directions, _ = ridge.fit(ridge.sums([vec[a] for a in can], list(zip(*table)), [1.0] * len(can)), 5.0)
    named = [i for i, w, noun, conc in m.db.execute("select id, text, noun, conc from word")
             if noun >= 0.03 and conc >= 3.5 and w not in LIGHT and i in vec]
    middle = [math.fsum(x) / len(named) for x in zip(*(vec[i] for i in named))]
    m.db.execute("insert into about values ('middle', ?)", (json.dumps([round(x, 6) for x in middle]),))
    squares = [0.0] * len(directions)
    for i in named:
        shifted = [a - b for a, b in zip(vec[i], middle)]
        profile = [math.sumprod(w, shifted) for w in directions]
        squares = [s + x * x for s, x in zip(squares, profile)]
        m.db.execute("insert into thing values (?, ?)", (i, math.hypot(*profile)))
    m.db.executemany("insert into skill values (?, ?, ?)", (
        (text[b], blob(w), math.sqrt(s / len(named))) for b, w, s in zip(actions, directions, squares)
    ))


def body(m: Draft, src: Path) -> None:
    """How large, worn, metal or glass a thing is, read off its meaning (semantic projection, Grand et al. 2022).
    Scaled so that the average thing is at 0 and the spread of the things is 1."""
    vec = {w: numbers(v) for w, v in m.db.execute("select text, vec from word where vec is not null")}
    things = [vec[w] for w, in m.db.execute("select text from thing join word on word.id = thing.word")]

    def middle(names: str) -> list[float]:
        return [math.fsum(x) / len(x) for x in zip(*(vec[w] for w in names.split()))]

    axes = {}
    for name, (low, high) in BODY.items():
        axis = [b - a for a, b in zip(middle(low), middle(high))]
        places = [math.sumprod(axis, v) for v in things]
        spread = statistics.pstdev(places)
        axes[name] = [round(x / spread, 6) for x in axis], round(statistics.fmean(places) / spread, 6)
    m.db.execute("insert into about values ('body', ?)", (json.dumps(axes),))


def turned(m: Draft, src: Path) -> None:
    """What people turned the sixteen choosing objects into. The five unseen objects are never read here."""
    told: dict[tuple[int, str], list[float]] = collections.defaultdict(list)
    for object, answer, score in ratings():
        if (name := thing(answer, m.ids)) and name != object:
            told[m.ids[name], object].append(score)
    m.db.executemany("insert into turned values (?, ?, ?, ?)", ((i, o, len(s), sum(s) / len(s)) for (i, o), s in told.items()))


def taste(m: Draft, src: Path) -> None:
    """The direction of meaning of answers that people rate as original, learned within each choosing object."""
    m.db.commit()
    weights, _ = ridge.fit(ridge.total(taste_sums(Memory(m.path)).values()), 10.0)
    m.db.execute("insert into about values ('taste', ?)", (json.dumps([round(x, 6) for x in weights[0]]),))


def taste_sums(memory: Memory) -> dict[str, tuple]:
    """Per choosing object the sums `ridge.fit` needs, so that one object can be left out."""
    told = collections.defaultdict(list)
    for object, answer, score in ratings():
        if v := memory.phrase(tokens(answer), {object}):
            told[object].append((v, score))
    out = {}
    for object, answers in told.items():
        scores = [s for _, s in answers]
        mean, spread = statistics.fmean(scores), statistics.pstdev(scores)
        goal = [(s - mean) / spread for s in scores]
        out[object] = ridge.sums([v for v, _ in answers], [goal], [len(goal) ** -0.5 * 30] * len(goal))
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--src", type=Path, default=CACHE.parent / "creative" / "src")
    parser.add_argument("--out", type=Path, default=CACHE.parent / "creative" / "memory.sqlite")
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    partial = args.out.with_name(args.out.name + ".part")
    m = Draft(partial)
    for step in (words, norms, pairs, wordnet, conceptnet, korean, vectors, skills, body, turned, taste):
        step(m, args.src)
        print(f"{step.__name__:<12}{len(m.ids):>8} words {len(m.edges):>9} edges", flush=True)
    closed(m)
    m.close()
    os.replace(partial, args.out)
    print(f"wrote {args.out}  {args.out.stat().st_size / 1e6:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
