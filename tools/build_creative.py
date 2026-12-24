"""Build the memory that creative thinking searches: one SQLite file from public word sources.

Reads the files `fetch_creative.py` downloads (`--src`) and writes `--out`. Nothing of either is
committed. Tables:

    word    id, text, noun, cat, freq, conc, vec      noun is the share of noun use, cat WordNet's field of the noun, freq
                                                      log10 of the count in 51 million words; Korean nouns come after the
                                                      English words and have a text only
    edge    kind, a, b, w                             KINDS below
    use     word, text, source                        what a thing is for, as a phrase
    ko      text, pos, level, sense, en, gloss_en, gloss_ko, english   the Korean dictionary's senses
    name    word, ko                                  the Korean noun or adjective that dictionary and ConceptNet agree on most
    thing   word, size, usual, rare, jobs             what an object could be turned into; size of what one can do with it; texts
                                                      in which anything served as it; the fewer things did the more it tells;
                                                      length of the row of what it served as itself
    served  source, thing, use, n                     what the thing was used as or made into: by n people asked for unusual uses
                                                      of it, or in n texts on the web
    takes   use, start, vec                           what it takes to serve as a thing: start + vec times a meaning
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

from brain.calc.creative.memory import INDEX, PERSON, SCHEMA, SOLID, Memory, blob, numbers, unit
from brain.calc.creative.words import GRAMMAR, singulars, tokens

KINDS = {
    "pair": "a stands before b in books more often than chance, log10 of how many times more often",
    "comp": "the two words form an entry of WordNet, ConceptNet or the Korean dictionary, a before b",
    "assoc": "share of people who say b when they hear a",
    "prop": "share of people who name b when they describe a",
    "act": "share of people who name b when asked what one can do with a",
    "made": "a is made of b",
    "part": "a has b as a part",
    "isa": "a is a kind of b",
    "rel": "any relation of ConceptNet, its weight",
    "as": "number of times books say that something is as a as b",
}
BODY = {  # physical axes, from the words at one end to the words at the other
    "large": ("small little tiny miniature", "large big huge enormous"),
    "worn": ("tool object", "wear clothing worn"),
    "metal": ("cloth fabric paper", "metal steel iron"),
    "glass": ("rubber cloth", "glass fragile"),
}
LOOSE = 20.0  # keeps the direction of a job short when few things did it
SUBTITLES = 51e6  # words of the corpus the frequencies come from
SERVED, SIMILES = (Path(__file__).resolve().parents[1] / "brain/data/creative" / name for name in ("served.tsv", "similes.tsv"))
COMMON = 100  # an action needs this many normed things to get a direction
PURPOSE = re.compile(
    r"\b(?:used|serves?|designed|intended|suitable|worn|employed)\s+(?:especially |chiefly |mainly |primarily |usually |"
    r"often |typically )?(for|to|as)\s+([^;\"(),.]+)"
)
HANGUL = re.compile("[가-힣][가-힣 ]*")
# Kinds of thing, and words, that no object should be turned into.
HARM = ("explosive device", "explosive", "instrument of execution"), ("noose", "strangulation", "cocaine", "heroin", "meth", "methamphetamine")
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
        self.korean: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
        self.never: set[int] = set()  # words no object should be turned into: a kind of person and nothing else, or harm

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
    """How much more often than chance b follows a in books. Rare pairs count less, pairs under 0.9 are left out. Names of
    two words get their frequency here, as if books were as long as the subtitles the other frequencies come from."""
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
    for name in [w for w in m.ids if w in count]:
        m.word(name, freq=math.log10(1 + count[name] * SUBTITLES / total))
    for pair, n in count.items():
        a, b = pair.split(" ")
        w = math.log10(n * total / (first[a] * second[b])) * min(1.0, math.log10(1 + n) / 2)
        if w >= 0.9 and n >= 3:
            m.edge("pair", a, b, round(w, 3))


def similes(m: Draft, src: Path) -> None:
    """What books compare with what: the table `count_similes.py` made and the repository holds."""
    for line in SIMILES.read_text(encoding="utf-8").splitlines():
        quality, _, things = line.partition("\t")
        if quality in m.ids:  # the notice at the top is none
            for name, _, n in (t.rpartition(" ") for t in things.split(", ")):
                thing = next((m.ids[w] for w in (name, *singulars(name)) if w in m.ids), None)
                if thing and thing != m.ids[quality]:
                    pair = "as", m.ids[quality], thing
                    m.edges[pair] = m.edges.get(pair, 0.0) + int(n)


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
    """For every noun its senses, the commonest first, and for every sense (names, links, gloss, kind, the names that are written
    with a capital)."""
    synsets = {}
    for line in z.read("wordnet/data.noun").decode().splitlines():
        if line.startswith("  "):
            continue
        head, gloss = line.split(" | ", 1)
        f = head.split(" ")
        n = int(f[3], 16)
        names = [f[4 + 2 * i] for i in range(n)]
        k = 4 + 2 * n
        links = [(f[k + 1 + 4 * i], f[k + 2 + 4 * i]) for i in range(int(f[k])) if f[k + 3 + 4 * i] == "n"]
        synsets[f[0]] = ([plain(name) for name in names], links, gloss, int(f[1]), {plain(name) for name in names if name[0].isupper()})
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
    kinds = collections.defaultdict(list)
    for sense, (_, links, *_) in synsets.items():
        for kind, target in links:
            if kind == "@":
                kinds[target].append(sense)
    harm, todo = set(), [sense for name in HARM[0] for sense in first[name]]
    while todo:
        if (sense := todo.pop()) not in harm:
            harm.add(sense)
            todo += kinds[sense]
    m.never.update(m.ids[w] for w in HARM[1] if w in m.ids)
    nouns = {w for w, p in count if p == "1"}
    for w in m.ids:
        key = w.replace(" ", "_")
        if key in nouns:
            share = count[key, "1"] / sum(count[key, p] for p in "12345")
            sense = next((s for s in first[w] if w not in synsets[s][4]), first[w][0])  # a crane is no Stephen Crane
            m.db.execute("update word set noun = ?, cat = ? where id = ?", (share, synsets[sense][3], m.ids[w]))
            if first[w][0] in harm or all(synsets[sense][3] == PERSON for sense in first[w]):
                m.never.add(m.ids[w])
        for sense in first.get(w, [])[:2]:
            names, links, gloss, *_ = synsets[sense]
            for p in PURPOSE.finditer(gloss):
                m.db.execute("insert into use values (?, ?, 'wordnet')", (m.ids[w], f"{p[1]} {p[2].strip()}"))
            for kind, target in links:
                name = {"@": "isa", "%s": "made", "%p": "part"}.get(kind)
                if name:
                    for b in synsets[target][0]:
                        m.edge(name, w, b, 1.0)
    for names, *_ in synsets.values():
        for w in names:
            if w.count(" ") == 1:
                m.edge("comp", *w.split(), 1.0)


def conceptnet(m: Draft, src: Path) -> None:
    kind = {"UsedFor": "use", "MadeOf": "made", "HasA": "part", "IsA": "isa", "HasProperty": "prop"}
    skip = {"FormOf", "EtymologicallyRelatedTo", "EtymologicallyDerivedFrom", "ExternalURL", "HasContext", "DerivedFrom"}
    with gzip.open(src / "conceptnet.csv.gz", "rt", encoding="utf-8") as f:
        for line in f:
            _, relation, start, end, meta = line.rstrip("\n").split("\t")
            if "/c/ko/" in line and relation in ("/r/Synonym", "/r/RelatedTo"):
                ko, en = (start, end) if start.startswith("/c/ko/") else (end, start)
                name = plain(ko.split("/")[3])
                if en.startswith("/c/en/") and HANGUL.fullmatch(name) and ko.split("/")[4:5] not in (["v"], ["r"]):
                    m.korean[plain(en.split("/")[3])][name] += 3 if relation == "/r/Synonym" else 1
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
            text = " ".join(entry.find("Lemma/feat").get("val").split())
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
    name(m, out)
    compounds(m, out)


def compounds(m: Draft, senses) -> None:
    """The Korean nouns, the easiest first, and which of them are two others written as one ("김치찌개"). Every syllable is
    a noun of its own somewhere, so a part of one syllable ties the two less."""
    level: dict[str, int] = {}
    for text, pos, rank, *_ in senses:
        if pos == "명사":
            level[text] = min(rank, level.get(text, rank))
    for text in sorted(level, key=lambda t: (level[t], t)):
        m.word(text)
    for text in level:
        whole = text.replace(" ", "")
        for i in range(1, len(whole)):
            a, b = whole[:i], whole[i:]
            if a in level and b in level:
                m.edge("comp", a, b, (1.0, 0.8, 0.5)[(len(a) == 1) + (len(b) == 1)])


def name(m: Draft, senses) -> None:
    """One Korean name for every English word that has one. The dictionary counts more the earlier its sense, the earlier
    the English word stands among the sense's translations and the easier the Korean word; every link of ConceptNet adds."""
    points: dict[tuple[str, str], float] = {}
    for text, pos, level, sense, en, _, _, english in senses:
        if pos in ("명사", "형용사") and en in m.ids:
            place = english.split("; ").index(en)
            worth = 3.0 - 0.8 * min(sense, 3) - 0.6 * min(place, 3) - 0.25 * (level - 1)
            points[en, text] = max(worth, points.get((en, text), 0.0))
    for en, names in m.korean.items():
        if en in m.ids:
            for text, n in names.items():
                points[en, text] = points.get((en, text), 0.6) + 0.25 * min(n, 6)
    best: dict[str, tuple] = {}
    for (en, text), worth in points.items():
        best[en] = min(best.get(en, (0.0, 0, "")), (-worth, len(text), text))
    m.db.executemany("insert into name values (?, ?)", ((m.ids[en], text) for en, (_, _, text) in best.items()))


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


def nameable(db: sqlite3.Connection) -> list[int]:
    """Nouns for what one can see or touch."""
    return [i for i, w, noun, conc in db.execute("select id, text, noun, conc from word where vec is not null order by id")
            if noun >= 0.03 and conc >= SOLID and w not in LIGHT]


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
    named = nameable(m.db)
    middle = [math.fsum(x) / len(named) for x in zip(*(vec[i] for i in named))]
    m.db.execute("insert into about values ('middle', ?)", (json.dumps([round(x, 6) for x in middle]),))
    squares = [0.0] * len(directions)
    for i in named:
        shifted = [a - b for a, b in zip(vec[i], middle)]
        profile = [math.sumprod(w, shifted) for w in directions]
        squares = [s + x * x for s, x in zip(squares, profile)]
        m.db.execute("insert into thing values (?, ?, 0, 0, 0)", (i, math.hypot(*profile)))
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


def people(m: Draft, src: Path) -> None:
    """What people turned twenty-one objects into when they were asked for unusual uses. No object stands in for a person,
    and nobody should be told to make a bomb, a noose or a drug."""
    m.db.executemany("delete from thing where word = ?", ((i,) for i in m.never))
    things = {i for i, in m.db.execute("select word from thing")}
    told = collections.Counter(
        (m.ids[object], m.ids[name]) for object, answer, _ in ratings() + ratings(unseen=True)
        if (name := thing(answer, m.ids)) and name != object and m.ids[name] in things
    )
    m.db.executemany("insert into served values ('people', ?, ?, ?)", ((o, t, n) for (o, t), n in told.items()))


def text(m: Draft, src: Path) -> None:
    """What served as what in web text: the table `count_served.py` made and the repository holds."""
    known = {name: i for i, name in m.db.execute("select word, text from thing join word on word.id = thing.word")}
    told: dict[int, dict[int, int]] = {}
    for line in SERVED.read_text(encoding="utf-8").splitlines():
        name, _, uses = line.partition("\t")
        if name in known:  # the notice at the top is no name
            counts = (u.rpartition(" ") for u in uses.split(", "))
            told[known[name]] = {known[use]: int(n) for use, _, n in counts if use in known}
    m.db.executemany("insert into served values ('text', ?, ?, ?)", ((x, y, n) for x, row in told.items() for y, n in row.items()))
    usual, things = collections.Counter(), collections.Counter()
    for row in told.values():
        usual.update(row)
        things.update(row.keys())
    rare = {y: math.log(len(told) / (1 + n)) for y, n in things.items()}
    for x in m.db.execute("select word from thing").fetchall():
        length = math.hypot(*(math.log1p(n) * rare[y] for y, n in told.get(x[0], {}).items()))
        m.db.execute("update thing set usual = ?, rare = ?, jobs = ? where word = ?", (usual[x[0]], rare.get(x[0], 0.0), length, x[0]))


def takes(m: Draft, src: Path) -> None:
    """What it takes to serve as a thing: the direction of meaning that tells the things that did from those that did not,
    by ridge regression over everything text knows a use of. The average thing is at 0, the spread of the things is 1."""
    vec = {i: numbers(v) for i, v in m.db.execute("select id, vec from word where vec is not null")}
    served: dict[int, list[int]] = collections.defaultdict(list)
    known = set()
    for x, y in m.db.execute("select thing, use from served where source = 'text'"):
        if x in vec:
            served[y].append(x)
            known.add(x)
    rows = [vec[x] for x in sorted(known)]
    columns = list(zip(*rows))
    middle = [math.fsum(c) / len(rows) for c in columns]
    gram = [
        [math.sumprod(a, columns[j]) - len(rows) * middle[i] * middle[j] + (LOOSE if i == j else 0.0) for j in range(i + 1)]
        for i, a in enumerate(columns)
    ]
    low = ridge.factor(gram)
    inverse = [ridge.solve(low, [float(i == j) for j in range(len(low))]) for i in range(len(low))]
    for y, xs in served.items():
        apart = [sum(c) - len(xs) * a for c, a in zip(zip(*(vec[x] for x in xs)), middle)]
        w = [math.sumprod(line, apart) for line in inverse]
        spread = math.sqrt((math.sumprod(w, apart) - LOOSE * math.sumprod(w, w)) / len(rows))
        w = [x / spread for x in w]
        m.db.execute("insert into takes values (?, ?, ?)", (y, -math.sumprod(w, middle), blob(w)))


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
    for step in (words, norms, pairs, similes, wordnet, conceptnet, korean, vectors, skills, body, people, text, takes, taste):
        step(m, args.src)
        print(f"{step.__name__:<12}{len(m.ids):>8} words {len(m.edges):>9} edges", flush=True)
    closed(m)
    m.close()
    os.replace(partial, args.out)
    print(f"wrote {args.out}  {args.out.stat().st_size / 1e6:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
