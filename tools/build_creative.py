"""Build the memory that creative thinking searches: one SQLite file from public word sources.

Reads the files `fetch_creative.py` downloads (`--src`) and writes `--out`. Nothing of either is
committed. Tables:

    word    id, text, noun, cat, freq, conc, vec      noun is the share of noun use, cat WordNet's field of the noun, freq
                                                      log10 of the count in 51 million words; Korean nouns come after the
                                                      English words and have a text only
    look    word, vec                                 what the pictures of a thing look like
    edge    kind, a, b, w                             KINDS below
    use     word, text, source                        what a thing is for, as a phrase
    ko      text, pos, level, sense, en, gloss_en, gloss_ko, english   the Korean dictionary's senses
    name    word, ko                                  the Korean noun or adjective that dictionary and ConceptNet agree on most
    thing   word, size, rare, easy, popular           what an object could be turned into; size of what one can do with it; the
                                                      fewer objects served as it the more that tells; how easily anything does
                                                      as it; in how many sentences of people anything is likened to it
    served  source, thing, use, n                     what the object, a thing or another name one can ask about, serves as or
                                                      is turned into: in n answers of people who were asked what one can use
                                                      it for, or in n texts on the web
    job     word, length                              length of the row of what the object served as in texts
    skill   action, vec, spread                       the direction of meaning in which a thing allows the action, and how
                                                      far things spread along it
    deed    kind, a, b, w                             who does what to what in texts (`count_deeds.py` names the kinds), w being
                                                      how telling it is; under `alone` the verbs that need nothing after them;
                                                      under `brings` how much of what brings b about is a, 0 to 1,
                                                      and under `brought` the same told from b
    tried   thing, use, odds                          what is known by heart: whether a common object does as a thing, on the
                                                      scale of the judge
    about   key, value                                middle: mean meaning of the things; new: how original people find an idea,
                                                      the start, the weight of every sign and the direction of meaning and of
                                                      looks behind it; works: whether an object does as a thing, the start, the
                                                      weight of every sign and which side of the thing's meaning and looks goes
                                                      with which of the object's; sense: the same, without looks, for whether it
                                                      makes sense that a thing is so and so; tried: what to add to a guess about an
                                                      object known by heart, and how much of the guess to trust
"""

import argparse
import array
import base64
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
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache, partial
from pathlib import Path

try:
    import numpy as np
except ImportError:
    np = None

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ridge
from creative_answers import KEPT, LIGHT, ratings, thing
from emit import CACHE

from brain.calc.creative import judge, liken, uses
from brain.calc.creative.memory import INDEX, LAYOUT, PERSON, SCHEMA, SOLID, Memory, blob, numbers, unit
from brain.calc.creative.stage import ANIMAL, FOOD, PLACE, TWINS
from brain.calc.creative.think import soft
from brain.calc.creative.words import GRAMMAR, singulars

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
    "as": "number of texts on the web that say something is as a as b, or a like b",
    "sim": "number of texts on the web that liken a to b",
    "anti": "the quality a is the opposite of the quality b",
}
SUBTITLES = 51e6  # words of the corpus the frequencies come from
SERVED, TURNED, SIMILES, LIKENED, POPULAR, LOOKS, DEEDS, NEEDS, CAUSES, RATED, RATED_MORE, RATED_LIKES, TRIED = (
    Path(__file__).resolve().parents[1] / "brain/data/creative" / f"{name}.tsv"
    for name in ("served", "turned", "similes", "likened", "popular", "looks", "deeds", "needs", "causes", "rated", "rated_more", "rated_likes", "tried")
)
SMALL = 10.0  # keeps the weights of originality small
RATERS = 2  # who marked every idea
# Whether an idea works and whether a likeness makes sense: the clues to it, and what tells of its two sides, `whole` being the
# meaning and the looks.
YES = {"works": (uses.clues, "whole"), "sense": (liken.clues, "vector")}
FREELY = 1.5  # how freely the two sides tell it together, a clue being 1
LESS = 0.25  # what a mark of the smaller raters counts: more of it does nothing for raters who taught nothing and costs the two larger ones
STOCK = 2  # the third marks of what works, those of the stock
APART = 2.0  # the spread of the odds that these marks are read as
PARTS = 4  # processes that learn side by side
ANY = 100.0  # lets the start be anything
OBJECTS = 40  # of the rated ones, by which it is told how easily anything does as a thing
OWN_SORT = {word: field for words, field in (("chicken clam crab lobster octopus oyster salmon seal shrimp squid trout tuna turkey", ANIMAL), ("cherry nut walnut", FOOD), ("home", PLACE)) for word in words.split()}  # what is nearer to something else in meaning (source: design)
ALWAYS_ONE = 0.6  # a word that is a noun so often teaches what its field is like
MET = 0.3  # what it counts how often a word was met in a field
ALOUD = ("leisure", "moves")  # the deeds that are told as they stand
LITERAL = 3  # what so many tell of having done is no saying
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
        self.db.execute("insert into about values ('layout', ?)", (json.dumps(LAYOUT),))
        self.ids: dict[str, int] = {}
        self.edges: dict[tuple[str, int, int], float] = {}
        self.korean: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
        self.sayings: set[str] = set()  # "bring home bacon", "blaze trail": a dictionary lists them, for they mean something else than their words
        self.never: set[int] = set()  # words no object should be turned into: a kind of person and nothing else, or harm
        self.fields: dict[str, collections.Counter[int]] = {}  # noun -> the fields of its senses, and how often the dictionary's readers met it in each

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

    def write(self) -> None:
        """From here on a `Memory` can read it."""
        self.db.executemany("insert into edge values (?, ?, ?, ?)", ((*k, w) for k, w in self.edges.items()))
        self.db.executescript(INDEX)
        self.db.commit()

    def close(self) -> None:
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
    """What is said to be as something as what, and what is likened to what, from the tables `count_similes.py` and
    `count_likened.py` made."""
    for kind, path in (("as", SIMILES), ("sim", LIKENED)):
        for word, things in told(path, m.ids, m.ids).items():
            m.edges.update(((kind, word, thing), n) for thing, n in things.items())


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


def opposites(z: zipfile.ZipFile) -> dict[str, set[str]]:
    """The opposites of every adjective: its own, or, when it has none, those of the words that mean the same and of the word
    it is a kind of (sluggish is a kind of slow, so its opposite is fast)."""
    synsets = {}
    for line in z.read("wordnet/data.adj").decode().splitlines():
        if line.startswith("  "):
            continue
        f = line.split(" | ")[0].split(" ")
        n = int(f[3], 16)
        k = 4 + 2 * n
        links = [(f[k + 1 + 4 * i], f[k + 2 + 4 * i], f[k + 4 + 4 * i]) for i in range(int(f[k])) if f[k + 3 + 4 * i] in "as"]
        synsets[f[0]] = [plain(f[4 + 2 * i].partition("(")[0]) for i in range(n)], links
    own, kind = collections.defaultdict(set), collections.defaultdict(set)
    for names, links in synsets.values():
        for sign, target, ends in links:
            if sign == "!":
                other = synsets[target][0][int(ends[2:], 16) - 1]
                own[names[int(ends[:2], 16) - 1]].add(other)
                for name in names:
                    kind[name].add(other)
            elif sign == "&":
                far = [synsets[t][0][int(e[2:], 16) - 1] for s, t, e in synsets[target][1] if s == "!"]
                for name in names:
                    kind[name].update(far)
    return {name: own.get(name) or others for name, others in (kind | own).items() if own.get(name) or others}


def wordnet(m: Draft, src: Path) -> None:
    z = zipfile.ZipFile(src / "wordnet.zip")
    for a, others in opposites(z).items():
        for b in others:
            m.edge("anti", a, b, 1.0)
    count, met = collections.Counter(), collections.Counter()
    for line in z.read("wordnet/index.sense").decode().splitlines():
        key, sense, _, n = line.split(" ")
        count[key.split("%")[0], key.split("%")[1][0]] += int(n) + 0.01
        met[key.split("%")[0], sense] += int(n)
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
            senses = [s for s in first[w] if w not in synsets[s][4]] or first[w][:1]  # a crane is no Stephen Crane
            m.fields[w] = collections.Counter()
            for s in senses:
                m.fields[w][synsets[s][3]] += met[key, s] + 1
            m.db.execute("update word set noun = ?, cat = ? where id = ?", (share, synsets[senses[0]][3], m.ids[w]))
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
            if start.startswith("/c/en/") and start.count("_") and relation == "/r/ExternalURL" and "wiktionary.org" in end:
                m.sayings.add(plain(start.split("/")[3]))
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
                    m.db.execute("insert into use values (?, ?, 'conceptnet')", (m.ids[a], re.sub(r"\bones (?=\w)", "one's ", b)))  # its names have no apostrophes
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


def looks(m: Draft, src: Path) -> None:
    """What things look like, from the table `embed_looks.py` made."""
    lines = (line.partition("\t") for line in LOOKS.read_text(encoding="utf-8").splitlines())
    m.db.executemany("insert into look values (?, ?)", (
        (m.ids[name], blob(unit(array.array("b", base64.b64decode(sides))))) for name, _, sides in lines if name in m.ids
    ))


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


def sorts(m: Draft, src: Path) -> None:
    """What sort of thing a word names. The dictionary has a toaster first who proposes a toast, and a cake of soap. So the field of a word is that
    of its fields to which it stands nearest in meaning, as the words teach it that have but one, and what the dictionary's readers met it in counts
    a little. What is only said of more than one, as trousers are, is of the field of the one."""
    known = {i: (noun, v) for i, noun, v in m.db.execute("select id, noun, vec from word where vec is not null")}
    vec = {w: numbers(known[m.ids[w]][1]) for w in m.fields if m.ids[w] in known}
    teach = [w for w in vec if len(m.fields[w]) == 1 and known[m.ids[w]][0] > ALWAYS_ONE]
    names = sorted({f for w in teach for f in m.fields[w]})
    if len(names) < 2:
        return
    many = collections.Counter(next(iter(m.fields[w])) for w in teach)
    table = [[1.0 if f in m.fields[w] else -1.0 for f in names] for w in teach]
    weights = [(len(teach) / len(names) / many[next(iter(m.fields[w]))]) ** 0.5 for w in teach]
    directions, starts = ridge.fit(ridge.sums([vec[w] for w in teach], list(zip(*table)), weights), 3.0)
    speaks = {f: (d, start) for f, d, start in zip(names, directions, starts)}
    of = {}
    for w, fields in m.fields.items():
        can = [f for f in sorted(fields) if f in speaks]
        if w in OWN_SORT:
            of[w] = OWN_SORT[w]
        elif len(fields) > 1 and w in vec and can:
            of[w] = max(can, key=lambda f: math.sumprod(speaks[f][0], vec[w]) + speaks[f][1] + MET * math.log(fields[f] / fields.total()))
    m.db.executemany("update word set cat = ? where id = ?", ((f, m.ids[w]) for w, f in of.items()))
    for w in TWINS:
        if w in m.ids and w not in m.fields and (one := next((s for s in singulars(w) if s in m.fields), None)):
            m.db.execute("update word set noun = 1, cat = ? where id = ?", (of.get(one) or next(iter(m.fields[one])), m.ids[w]))


def told(path: Path, names: dict[str, int], things: dict[str, int]) -> dict[int, dict[int, int]]:
    """A table of the repository: what each object serves as or is turned into, or what each quality is said of, and how many say so."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        name, _, uses = line.partition("\t")
        if name in names:  # the notice at the top is no name
            counts = (u.rpartition(" ") for u in uses.split(", "))
            out[names[name]] = {things[use]: int(n) for use, _, n in counts if use in things}
    return out


def served(m: Draft, src: Path) -> None:
    """What people would turn objects into and what served as what in web text, from the tables `count_turned.py` and
    `count_served.py` made. No object stands in for a person, and nobody should be told to make a bomb, a noose or a drug."""
    m.db.executemany("delete from thing where word = ?", ((i,) for i in m.never))
    names = {name: i for name, i in m.ids.items() if i not in m.never}
    things = {name: i for i, name in m.db.execute("select word, text from thing join word on word.id = thing.word")}
    people, text = (told(table, names, things) for table in (TURNED, SERVED))
    for source, rows in (("people", people), ("text", text)):
        m.db.executemany("insert into served values (?, ?, ?, ?)", ((source, x, y, n) for x, row in rows.items() for y, n in row.items()))
    rare = {y: math.log(len(text) / (1 + n)) for y, n in collections.Counter(y for row in text.values() for y in row).items()}
    m.db.executemany("update thing set rare = ? where word = ?", ((r, y) for y, r in rare.items()))
    m.db.executemany("insert into job values (?, ?)", ((x, math.hypot(*(math.log1p(n) * rare[y] for y, n in row.items()))) for x, row in text.items()))


def popular(m: Draft, src: Path) -> None:
    """What people liken anything to, from the table `count_popular.py` made."""
    lines = (line.partition("\t") for line in POPULAR.read_text(encoding="utf-8").splitlines())
    m.db.executemany("update thing set popular = ? where word = ?", ((int(n), m.ids[name]) for name, _, n in lines if name in m.ids))


def deeds(m: Draft, src: Path) -> None:
    """Who does what to what, from the table `count_deeds.py` made, what one needs for a deed, does it for and does after it, from that of
    `count_needs.py`, and what brings about what, or comes where there is none of it, from that of `count_causes.py`."""
    for line in DEEDS.read_text(encoding="utf-8").splitlines():
        if not line.startswith("#"):
            kind, of, *told = line.split("\t")
            m.db.executemany("insert into deed values (?, ?, ?, ?)", ((kind, of, b, int(w) / 10) for b, _, w in (x.rpartition(":") for x in told)))
    for line in NEEDS.read_text(encoding="utf-8").splitlines():
        if not line.startswith("#"):
            kind, of, *told = line.split("\t")
            m.db.executemany("insert into deed values (?, ?, ?, ?)", ((kind, of, b, int(n)) for b, _, n in (x.rpartition(":") for x in told) if kind not in ALOUD or not saying(b, int(n), m.sayings)))
    for line in CAUSES.read_text(encoding="utf-8").splitlines():
        if not line.startswith("#"):
            of, *told = line.split("\t")
            effects = [(b, int(w) / 100) for b, _, w in (x.rpartition(":") for x in told)]
            rows = [("lack", of[3:], b, w) for b, w in effects] if of.startswith("no ") else [("brings", of, b, w) for b, w in effects] + [("brought", b, of, w) for b, w in effects]
            m.db.executemany("insert into deed values (?, ?, ?, ?)", rows)
    m.db.executemany("insert into deed values ('alone', '', ?, 1)", ((v,) for v in sorted(alone(zipfile.ZipFile(src / "wordnet.zip")))))


def saying(act: str, told: int, sayings: set[str]) -> bool:
    """Is the deed a saying, as "bring home the bacon"? What many tell of is meant as it is said: a dog is walked."""
    words = [w for w in act.split() if w not in ("a", "an", "the")]
    whose = [{"somebody's": "someone's", "their": "one's", "somebody": "someone"}.get(w, w) for w in words]
    return told < LITERAL and len(words) > 1 and not {" ".join(words), " ".join(whose), " ".join(w for w in whose if w != "one's")}.isdisjoint(sayings)


def alone(z: zipfile.ZipFile) -> set[str]:
    """The verbs that need nothing after them: WordNet says of what they mean first of all "Something ----s" or "Somebody ----s"."""
    fits: dict[str, set[str]] = {}  # by sense the verbs that go into either sentence
    for line in z.read("wordnet/data.verb").decode().splitlines():
        if not line.startswith(" "):
            sense, _, _, many, *rest = line.split(" | ")[0].split()
            names, rest = [w.lower() for w in rest[: 2 * int(many, 16) : 2]], rest[2 * int(many, 16) :]
            rest = rest[1 + 4 * int(rest[0]) :]  # after the links to other senses
            whom = {int(rest[k + 2], 16) for k in range(1, len(rest), 3) if int(rest[k + 1]) in (1, 2)}  # which of the verbs, 0 being all
            fits[sense] = set(names) if 0 in whom else {names[k - 1] for k in whom}
    out = set()
    for line in z.read("wordnet/index.verb").decode().splitlines():
        if not line.startswith(" "):
            verb, *rest = line.split()
            if "_" not in verb and verb in fits[next(x for x in rest if len(x) == 8 and x.isdigit())]:
                out.add(verb)
    return out


def newness(m: Draft) -> None:
    """How original people find an idea, learned from their marks for the answers to nine objects and from blind raters' marks."""
    m.db.execute("insert into about values ('new', ?)", (json.dumps(original(Memory(m.path))),))
    m.db.commit()


def usefulness(m: Draft) -> Memory:
    """Whether an object would do as a thing and whether a likeness makes sense, learned from the marks of blind raters, and how
    easily anything does as a thing. The memory that was taught is given back, for it has gone through all clues."""
    memory = Memory(m.path)
    marks = teaching(memory)
    for key, theirs in marks.items():
        memory.about[key] = yes(memory, theirs, key)
    asked = sorted({object for object, *_ in marks["works"][0]})
    asked = asked[:: max(1, len(asked) // OBJECTS)]
    mean = {t: math.fsum(uses.odds(memory, object, t) for object in asked) / len(asked) for t in memory.things}
    middle, wide = statistics.fmean(mean.values()), statistics.pstdev(mean.values())
    m.db.executemany("insert into about values (?, ?)", ((key, json.dumps(memory.about[key])) for key in marks))  # only now: what is written may lock the reader out
    m.db.execute("insert into about values ('easy', ?)", (json.dumps([middle, wide]),))
    m.db.executemany("update thing set easy = ? where word = ?", ((round((x - middle) / wide, 4), t) for t, x in mean.items()))
    m.db.commit()
    return memory


def spelt(memory: Memory) -> dict[int, int]:
    """Words that are written as one or as two, "lightbulb" and "light bulb": either, and the other one."""
    twice = {i: memory.ids[one] for text, i in memory.ids.items() if (one := text.replace(" ", "")) != text and one in memory.ids}
    return twice | {one: i for i, one in twice.items()}


def said_of(memory: Memory) -> dict[tuple[int, int], list[float]]:
    """What the models said of common objects doing as things, from the table that `creative_stock.py` made."""
    marks = {}
    for line in TRIED.read_text(encoding="utf-8").splitlines():
        object, *told = line.split("\t")
        if not line.startswith("#") and (o := memory.find(object)) is not None:
            for name, _, said in (x.rpartition(":") for x in told):
                if memory.ids.get(name) in memory.things:
                    marks[o, memory.ids[name]] = [float(y) for y in said.split("/")]
    return marks


def stock(memory: Memory) -> dict[tuple[int, int], float]:
    """Whether a common object does as a thing, by the marks of three models for just that: 0 is the middle of all, 1 their spread."""
    marks = said_of(memory)
    return dict(zip(marks, map(together(list(marks.values())), marks.values()))) if marks else {}


def tried(m: Draft, memory: Memory) -> None:
    """The marks of the stock are kept, so that they are known by heart, in the odds of the judge: a thing with marks is as sure as a guess
    has to be for things to get such marks on the mean. What a guess is good for is told by every second object and a judge who was not
    taught by these. However the object is spelt, the same is known of it. The scale is kept beside it, for whoever has more such marks."""
    if heard := stock(memory):
        other, all_ = spelt(memory), sorted({o for o, _ in heard})
        kept = frozenset(all_[::2])
        memory.about["works"] = yes(memory, [{pair: y for pair, y in marks.items() if n < STOCK or pair[0] not in kept} for n, marks in enumerate(teaching(memory)["works"])], "works")
        judge.mark.cache_clear()
        steep, start = statistics.linear_regression(*zip(*((uses.guessed(memory, o, t), x) for (o, t), x in heard.items() if o in kept)))
        rows = [(o, t, round((x - start) / steep, 3)) for (o, t), x in heard.items()]
        m.db.executemany("insert into tried values (?, ?, ?)", rows + [(other[o], t, y) for o, t, y in rows if other.get(o, o) not in all_])
        m.db.execute("insert into about values ('tried', ?)", (json.dumps([start, steep]),))
        m.db.commit()


def together(marks: Sequence[Sequence[float]]) -> Callable[[Sequence[float]], float]:
    """What several raters say on the mean, each on a scale of its own, 0 being the middle and 1 the spread of all these marks. All but the
    first were only asked about what the first approves of. What they would have said of the rest is told by the first."""
    tells = []
    for k in range(max(map(len, marks))):
        slope, start = statistics.linear_regression(*zip(*((m[0], m[k]) for m in marks if len(m) > k))) if k else (1.0, 0.0)
        column = [m[k] if len(m) > k else start + slope * m[0] for m in marks]
        tells.append((slope, start, statistics.fmean(column), statistics.pstdev(column) or 1.0))
    mean = lambda mark: statistics.fmean(((mark[k] if len(mark) > k else start + slope * mark[0]) - middle) / wide for k, (slope, start, middle, wide) in enumerate(tells))
    spread = statistics.pstdev(map(mean, marks)) or 1.0
    return lambda mark: mean(mark) / spread


Marks = Mapping[tuple[int, int, str], float]  # what was asked about, a thing, and the whole question: a mark


def teaching(memory: Memory) -> dict[str, list[Marks]]:
    """The marks that tell what works and what makes sense, those of the two larger raters first and those of the stock, `STOCK`, last."""
    known = {(o, t, memory.texts[o]): soft(APART * y) for (o, t), y in stock(memory).items()}
    return {"works": [rated(memory, RATED), rated(memory, RATED_MORE), known], "sense": [rated(memory, RATED_LIKES)]}


def rated(memory: Memory, path: Path, mark: int = 0) -> Marks:
    """What was asked about, a thing, and the whole question, with the marks of the raters, from a table of the repository: the
    share of them who said yes, or mark 1, how original they found it where they were asked, 1 to 5. A question is an object,
    or a quality and what has it ("slow train")."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        question, _, ideas = line.partition("\t")
        if ideas and (about := memory.find(question if path != RATED_LIKES else question.partition(" ")[0])):
            for idea in ideas.split(", "):
                word, _, marks = idea.rpartition(" ")
                if memory.ids.get(word) in memory.things and len(said := marks.split("/")) > mark:
                    out[about, memory.ids[word], question] = float(said[mark])
    return out


class Shared:
    """What every two marks have in common: whether raters of one kind gave them, their clues, and which side of what was asked about
    goes with which side of the thing. The marks for one thing asked about lie side by side, so all can be gone through without a
    table of every two of them."""

    def __init__(self, kinds: Sequence[int], rows: Sequence[Sequence[float]], asked: Sequence[int], things: Sequence[int], sides: Mapping[int, Sequence[float]]):
        self.kinds, self.rows, self.signs = kinds, rows, list(zip(*rows))
        ends = [*(n for n, a in enumerate(asked) if not n or a != asked[n - 1]), len(asked)]
        self.runs = [slice(*run) for run in zip(ends, ends[1:])]
        self.own = [ANY + math.sumprod(row, row) + FREELY**2 * math.sumprod(sides[a], sides[a]) * math.sumprod(sides[t], sides[t]) for row, a, t in zip(rows, asked, things)]
        self.lay([sides[asked[run.start]] for run in self.runs], [sides[t] for t in things])

    def lay(self, about: Sequence[Sequence[float]], things: Sequence[Sequence[float]]) -> None:
        self.near = [[FREELY**2 * math.sumprod(a, b) for b in about] for a in about]
        self.things = [[[side[n::PARTS] for side in things[run]] for run in self.runs] for n in range(PARTS)]
        self.columns = [[list(zip(*theirs)) for theirs in part] for part in self.things]

    def across(self, part: int, counts: Sequence[float]) -> list[float]:
        """For every mark what its sides have in common with those of all, each as often as it counts, on a part of the sides."""
        towards = list(zip(*([math.sumprod(counts[run], column) for column in columns] for run, columns in zip(self.runs, self.columns[part]))))
        out = []
        for near, theirs in zip(self.near, self.things[part]):
            mixed = [math.sumprod(near, side) for side in towards]
            out += [math.sumprod(mixed, thing) for thing in theirs]
        return out

    def times(self, pool: ProcessPoolExecutor, counts: Sequence[float]) -> list[float]:
        start = collections.Counter()
        for kind, n in zip(self.kinds, counts):
            start[kind] += ANY * n
        signs = [math.sumprod(counts, column) for column in self.signs]
        parts = pool.map(held, range(PARTS), [counts] * PARTS)
        return [start[kind] + math.sumprod(signs, row) + math.fsum(sides) for kind, row, *sides in zip(self.kinds, self.rows, *parts)]


class Quick(Shared):
    """The same gone through by numpy, if there is one. That takes minutes for what takes hours without."""

    def lay(self, about: Sequence[Sequence[float]], things: Sequence[Sequence[float]]) -> None:
        self.kind, self.row, self.side, about = np.array(self.kinds), np.array(self.rows), np.array(things), np.array(about)
        self.near = FREELY**2 * about @ about.T
        self.begins, self.which = [run.start for run in self.runs], np.repeat(np.arange(len(self.runs)), [run.stop - run.start for run in self.runs])

    def times(self, pool: ProcessPoolExecutor, counts: Sequence[float]) -> list[float]:
        counts = np.array(counts)
        mixed = self.near @ np.add.reduceat(self.side * counts[:, None], self.begins)
        return (ANY * np.bincount(self.kind, counts)[self.kind] + self.row @ (self.row.T @ counts) + np.einsum("ij,ij->i", self.side, mixed[self.which])).tolist()


def hold(table: Shared) -> None:
    """Every process that helps has the table for itself."""
    global TABLE
    TABLE = table


def held(part: int, counts: Sequence[float]) -> list[float]:
    return TABLE.across(part, counts)


def yes(memory: Memory, marks: Sequence[Marks], key: str, table: type[Shared] = Quick if np else Shared) -> dict:
    """What tells best how many raters say yes to a thing for what was asked about: the clues, and which side of the one goes with
    which side of the other. That is more numbers than marks, so it is learned by what the marks have in common. The first marks
    set how often it says yes. Those of further raters count less, and how often they say yes is their own."""
    clues, told = YES[key]
    given = sorted(((a, t, share, kind) for kind, theirs in enumerate(marks) for (a, t, _), share in theirs.items()), key=lambda x: x[0])
    asked, things, shares, kinds = zip(*given)
    none = [0.0] * len(memory.about["middle"])
    sides = {i: getattr(memory, told)(i) or none for i in {*asked, *things}}
    found = [clues(memory, a, t) for a, t in zip(asked, things)]
    names, columns = list(found[0]), list(zip(*(c.values() for c in found)))
    middle, wide = [statistics.fmean(c) for c in columns], [statistics.pstdev(c) or 1.0 for c in columns]
    rows = [[(x - a) / s for x, a, s in zip(c.values(), middle, wide)] for c in found]
    shared = table(kinds, rows, asked, things, sides)
    with ProcessPoolExecutor(PARTS, initializer=hold, initargs=(shared,)) as pool:
        counts = ridge.odds(partial(shared.times, pool), shared.own, shares, [LESS if kind else 1.0 for kind in kinds])
    signs = {k: math.sumprod(counts, column) / s for k, column, s in zip(names, shared.signs, wide)}
    goes = [[math.sumprod(counts[run], column) for column in zip(*(sides[t] for t in things[run]))] for run in shared.runs]  # for each that was asked about: the things, by how much their marks speak for it
    across = list(zip(*(sides[asked[run.start]] for run in shared.runs)))
    pairs = [[round(FREELY**2 * math.sumprod(side, column), 5) for column in across] for side in zip(*goes)]
    return {"start": ANY * math.fsum(n for n, kind in zip(counts, kinds) if not kind) - math.sumprod(signs.values(), middle), "signs": signs, "pairs": pairs}


Answer = tuple[dict[str, float], list[float], float, str | None]  # its signs, what it means and looks like, its mark, the thing it names


@lru_cache(maxsize=1)
def marked(memory: Memory) -> dict[str, list[Answer]]:
    """The answers to every rated object. Its marks are on one scale: 0 is their mean, 1 a standard deviation."""
    answers = collections.defaultdict(list)
    for object, answer, mark in ratings() + ratings(unseen=True):
        answers[object].append((answer, mark))
    out = {}
    for object, theirs in answers.items():
        middle, wide = statistics.fmean(mark for _, mark in theirs), statistics.pstdev(mark for _, mark in theirs)
        i = memory.find(object)
        name = lambda answer: got if (got := thing(answer, memory.ids)) and got != object and memory.ids[got] in memory.things else None
        out[object] = [(*judge.signs(memory, i, answer), (mark - middle) / wide, name(answer)) for answer, mark in theirs]
    return out


Named = tuple[list[list[float]], list[float], list[float]]  # for every thing its signs, its meaning and its looks in one row, its mark, what it weighs


def named(memory: Memory, object: int, marks: Mapping[str, tuple[float, int]]) -> Named:
    """From the mark of every thing and how many gave it. It weighs the more the more of them there are."""
    found = [judge.signs(memory, object, name) for name in marks]
    rows = [[x for k, x in signs.items() if k != "much"] + v for signs, v in found]
    return rows, [mark for mark, _ in marks.values()], [n / (n + 2) for _, n in marks.values()]


def by_people(memory: Memory, object: str) -> Named:
    """Every thing people named, with the mean mark of the answers that name it."""
    marks = collections.defaultdict(list)
    for _, _, mark, name in marked(memory)[object]:
        if name:
            marks[name].append(mark)
    return named(memory, memory.find(object), {name: (statistics.fmean(x), len(x)) for name, x in marks.items()})


def by_raters(memory: Memory) -> dict[str, Named]:
    """Every idea the blind raters were shown, by its object."""
    marks = collections.defaultdict(dict)
    for (_, t, object), mark in rated(memory, RATED, 1).items():
        marks[object][memory.texts[t]] = mark, RATERS
    return {object: named(memory, memory.find(object), theirs) for object, theirs in marks.items()}


def original(memory: Memory, left: str | None = None) -> dict:
    """What tells the marks best, from all rated objects but those that are kept to check it, or from all but one more.

    What the signs weigh and the direction of meaning and looks come from the things people named, with people's marks, and from the
    ideas blind raters were shown, with theirs, by one ridge regression within the objects. People marked few objects, raters many.
    Things do not differ in how much is said, whole answers do: its weight and the start come from those.
    """
    objects = [o for o in marked(memory) if o != left and o not in KEPT]
    signs = [k for k in marked(memory)[objects[0]][0][0] if k != "much"]
    tables = [by_people(memory, o) for o in objects] + [found for o, found in by_raters(memory).items() if o != left]
    spread = [statistics.pstdev(column) or 1.0 for column in zip(*(row[: len(signs)] for rows, _, _ in tables for row in rows))]
    sums = []
    for rows, marks, weights in tables:
        whole = math.fsum(weights)
        middle = [math.sumprod(column, weights) / whole for column in zip(*rows)]
        mean = math.sumprod(marks, weights) / whole
        apart = [[(x - a) / (spread[n] if n < len(signs) else 1.0) for n, (x, a) in enumerate(zip(row, middle))] for row in rows]
        sums.append(ridge.sums(apart, [[x - mean for x in marks]], weights))
    (learned,), _ = ridge.fit(ridge.total(sums), SMALL)
    weight = {k: w / s for k, w, s in zip(signs, learned, spread)}
    meaning = learned[len(signs):]
    over = across = 0.0
    middles = []  # per object: how much is said, and what the rest foretells
    for o in objects:
        much = [found["much"] for found, _, _, _ in marked(memory)[o]]
        rest = [math.fsum(w * found[k] for k, w in weight.items()) + math.sumprod(meaning, v) for found, v, _, _ in marked(memory)[o]]
        middles.append((statistics.fmean(much), statistics.fmean(rest)))
        over += math.fsum((x - middles[-1][0]) * (mark - r + middles[-1][1]) for x, r, (_, _, mark, _) in zip(much, rest, marked(memory)[o]))
        across += math.fsum((x - middles[-1][0]) ** 2 for x in much)
    weight["much"] = over / across
    start = -statistics.fmean(rest + weight["much"] * much for much, rest in middles)
    return {"start": start, "signs": weight, "meaning": [round(x, 6) for x in meaning]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--src", type=Path, default=CACHE.parent / "creative" / "src")
    parser.add_argument("--out", type=Path, default=CACHE.parent / "creative" / "memory.sqlite")
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    partial = args.out.with_name(args.out.name + ".part")
    m = Draft(partial)
    for step in (words, norms, pairs, similes, wordnet, conceptnet, korean, vectors, looks, skills, sorts, served, popular, deeds):
        step(m, args.src)
        print(f"{step.__name__:<12}{len(m.ids):>8} words {len(m.edges):>9} edges", flush=True)
    closed(m)
    m.write()
    newness(m)
    tried(m, usefulness(m))
    m.close()
    os.replace(partial, args.out)
    print(f"wrote {args.out}  {args.out.stat().st_size / 1e6:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
