import json
import math
import shutil
import sqlite3
import statistics

import pytest

from brain import DATA_DIR
from brain.__main__ import main
from brain.calc.creative import phrases, uses
from brain.calc.creative.memory import INDEX, LAYOUT, SCHEMA, Memory, blob, unit


@pytest.fixture(autouse=True)
def no_tastes(monkeypatch):
    """The small worlds of the tests have a few directions of meaning, and the tastes that come along are for three hundred."""
    monkeypatch.setattr(phrases, "TASTES", {})


@pytest.fixture(autouse=True)
def small_people(monkeypatch):
    """In the small worlds of the tests little speaks for any use, and no more for those that people have."""
    monkeypatch.setattr(uses, "PEOPLES", (0.0, 1.0))


@pytest.fixture
def data(tmp_path):
    """A writable copy of the packaged data directory, without the tables of creative thinking, which are read from the package only."""
    copy = tmp_path / "data"
    shutil.copytree(DATA_DIR, copy, ignore=shutil.ignore_patterns("creative"))
    return copy


@pytest.fixture
def cli(capsys):
    """Run `python -m brain ...` in-process; returns (exit code, stdout, stderr)."""

    def run(*args, data=None):
        argv = (["--data", str(data)] if data else []) + list(args)
        code = main(argv)
        captured = capsys.readouterr()
        return code, captured.out, captured.err

    return run


# ---- creative thinking

# text: meaning as (building, food, cloth, tool, animal)
WORDS = {
    "cottage": (9, 1, 0, 0, 0), "swiss": (3, 5, 0, 1, 1), "cake": (0, 9, 0, 0, 0), "cheese": (1, 8, 0, 0, 2), "house": (9, 0, 0, 1, 0),
    "chocolate": (0, 9, 1, 0, 0), "army": (1, 0, 1, 3, 0), "brick": (7, 0, 0, 3, 0), "stone": (6, 0, 0, 4, 1), "doorstop": (4, 0, 0, 5, 0),
    "paperweight": (2, 0, 0, 7, 0), "hat": (0, 0, 9, 1, 0), "cap": (0, 0, 9, 1.2, 0), "wall": (9, 0, 0, 2, 0), "dog": (1, 1, 0, 0, 9),
    "bread": (0, 8, 0, 1, 0), "hammer": (1, 0, 0, 9, 0), "stop": (1, 0, 0, 2, 1), "hold": (0, 0, 2, 4, 0), "build": (8, 0, 0, 4, 0),
    "anvil": (0, 0, 0, 5, 9), "shelf": (9, 0, 7, 0, 0), "rack": (0, 5, 9, 0, 0), "block": (9, 0, 0, 0, 9), "mason": (6, 0, 0, 4, 3),
}
EDGES = [  # kind, from, to, strength
    ("comp", "cottage", "cheese", 1), ("comp", "swiss", "cheese", 1), ("comp", "cheese", "cake", 1), ("comp", "swiss", "army", 1),
    ("comp", "chocolate", "cake", 1), ("comp", "swiss", "chocolate", 1), ("assoc", "cottage", "house", 0.5), ("assoc", "cake", "chocolate", 0.3),
    ("assoc", "house", "cottage", 0.2), ("assoc", "bread", "cheese", 0.2), ("assoc", "brick", "wall", 0.6), ("assoc", "hat", "cap", 0.4),
    ("assoc", "brick", "house", 0.2), ("assoc", "hold", "hat", 0.1), ("assoc", "hold", "hammer", 0.1), ("assoc", "hold", "shelf", 0.1),
    ("assoc", "stop", "dog", 0.1), ("assoc", "stop", "anvil", 0.1), ("act", "brick", "build", 0.7), ("act", "brick", "stop", 0.1), ("made", "brick", "stone", 1), ("made", "wall", "stone", 1),
]
SERVED = [  # who says so, what served, as what, how many say so
    ("people", "stone", "doorstop", 9), ("people", "hat", "doorstop", 1), ("people", "stone", "paperweight", 5), ("people", "brick", "paperweight", 30),
    ("people", "cake", "hat", 1), ("people", "cake", "cap", 1), ("people", "stone", "wall", 3),
    ("text", "brick", "doorstop", 7), ("text", "brick", "house", 4), ("text", "stone", "doorstop", 5), ("text", "stone", "hammer", 4),
    ("text", "bread", "doorstop", 3), ("text", "bread", "dog", 2), ("text", "hat", "cap", 9),
    ("text", "brick", "shelf", 40), ("text", "stone", "shelf", 20), ("text", "brick", "rack", 40), ("text", "stone", "rack", 20),
    ("text", "brick", "block", 40), ("text", "stone", "block", 20), ("text", "brick", "anvil", 4), ("people", "stone", "anvil", 90),
]
THINGS = ("brick", "stone", "doorstop", "paperweight", "hat", "cap", "wall", "house", "hammer", "cake", "dog", "bread", "anvil", "shelf", "rack", "block", "mason")
KOREAN = {"brick": "벽돌", "stone": "돌", "hat": "모자", "wall": "벽", "house": "집", "cheese": "치즈", "bread": "빵", "shelf": "선반", "rack": "선반", "block": "벽돌", "mason": "석공"}
SENSES = [  # Korean, how hard a word (1 to 3), which sense of the entry, English, what it means
    ("벽돌", 1, 0, "brick", "집을 짓는 네모난 돌."), ("돌", 1, 0, "stone", "바위의 조각."), ("모자", 1, 0, "hat", "머리에 쓰는 것."), ("모자", 1, 0, "cap", "챙이 있는 것."),
    ("석공", 3, 0, "mason", "돌을 다루는 사람."), ("전돌", 3, 0, "brick", "바닥에 까는 벽돌."), ("힘", 1, 1, "hammer", "(비유적으로) 밀어붙이는 것."),
]
COMPOUNDS = [("김치", "찌개"), ("된장", "찌개"), ("부대", "찌개"), ("배추", "김치")]
MORE = {  # what "a slow train" needs on top. text: share as a noun, WordNet's field, meaning as above
    "slow": (0, 0, (-1, 0, 0, -2, 2)), "hard": (0, 0, (0, 0, -1, 0, 0)), "hardened": (0, 0, (0, 0, -1, 0, 0)), "train": (1, 6, (1, 0, 0, 9, 0)), "tram": (1, 6, (3, 0, 0, 6, 6)),
    "snail": (1, 5, (0, 8, 0, 0, 4)), "snail mail": (1, 10, (0, 8, 0, 0, 4)), "night train": (1, 6, (5, 0, 0, 5, 0)), "devil": (1, 18, (0, 0, 3, 0, 6)),
    "speed": (1, 7, (0, 0, 0, 9, 9)), "granny": (1, 18, (0, 0, 9, 0, 1)), "wetter": (1, 27, (0, 9, 0, 9, 0)),
}
LIKE = [  # kind, from, to, strength
    ("assoc", "slow", "tram", 0.3), ("assoc", "tram", "slow", 0.5), ("prop", "tram", "slow", 0.6), ("as", "slow", "tram", 80), ("assoc", "slow", "snail", 0.05),
    ("as", "slow", "snail", 80), ("as", "slow", "devil", 900), ("as", "hard", "stone", 80), ("as", "hard", "devil", 80), ("as", "hardened", "anvil", 9000), ("as", "hardened", "devil", 5000),
    ("sim", "train", "anvil", 200), ("sim", "train", "stone", 20), ("sim", "house", "stone", 5000), ("sim", "train", "snail", 12),  # "the train looked like an anvil", "the house looked like a stone"
    *((kind, *(pair if kind == "assoc" else pair[::-1]), 0.9) for kind in ("assoc", "prop") for pair in (("slow", w) for w in ("speed", "granny", "wetter", "night train"))),
]
QUALITIES = [  # Korean, part of speech, which sense of the entry, English, what it means
    ("느리다", "형용사", 0, "slow", "움직임이 빠르지 않다."), ("굳다", "동사", 0, "harden", "단단하게 되다."), ("기차", "명사", 0, "train", "선로 위를 달리는 차."),
    ("날", "명사", 0, "tram", "하루."), ("날다", "동사", 0, "tram", "공중에 뜨다."),
]


@pytest.fixture
def alter():
    """Change a small memory before it is read. An order goes with its values or alone."""

    def run(file, *orders):
        db = sqlite3.connect(file)
        for order in orders:
            db.execute(*([order] if isinstance(order, str) else order))
        db.commit()
        db.close()
        return file

    return run


JUDGES = {  # what they go by here, whatever they last learned from people
    "new": {"start": -1.0, "signs": {"goes": -0.1, "common": -0.1, "solid": 0.1, "near": -0.6, "looks": -0.3, "known": -1.2, "fits": -0.7, "much": 0.8}, "meaning": [0.0] * 5},
    "works": {"start": 3.6, "signs": {"told": 0.3, "own": 2.0, "served": 0.6, "alike": 0.3, "turned": 0.4, "fits": 1.0, "looks": 0.5, "common": -0.8}, "pairs": [[0.0] * 5] * 5},
    "sense": {"start": 1.0, "signs": {"known": 0.3, "said": 0.3, "rather": 0.3, "nearer": 2.5, "close": -7.5}, "pairs": [[0.0] * 5] * 5},
}
EASY = {"anvil": 2.0, "doorstop": 1.0}  # what anything does as here, standard deviations above the average thing
COMMON = [-6.0, 1.0]  # the odds that an object does as the average thing, and what a standard deviation adds


@pytest.fixture
def memory_file(tmp_path):
    """A memory for creative thinking that is small enough to check by hand."""
    path = tmp_path / "memory.sqlite"
    db = sqlite3.connect(path)
    db.executescript(SCHEMA + INDEX)
    ids = {w: n for n, w in enumerate(WORDS, 1)}
    vectors = {w: unit(list(map(float, v))) for w, v in WORDS.items()}
    db.executemany("insert into word values (?, ?, 1, ?, 3, 4.5, ?)", [(ids[w], w, 18 if w == "mason" else 6, blob(v)) for w, v in vectors.items()])
    db.executemany("insert into edge values (?, ?, ?, ?)", [(k, ids[a], ids[b], w) for k, a, b, w in EDGES])
    db.executemany("insert into use values (?, ?, 'test')", [(ids["brick"], "build a wall")])
    middle = [statistics.fmean(c) for c in zip(*vectors.values())]
    skills = {"build": [1.0, 0, 0, 0.5, 0], "hold": [0, 0, 1.0, 1.0, 0], "eat": [0, 1.0, 0, 0, 0]}
    profile = lambda v: [math.sumprod(s, [a - b for a, b in zip(v, middle)]) for s in skills.values()]
    db.executemany("insert into skill values (?, ?, 1.0)", [(a, blob(v)) for a, v in skills.items()])
    db.executemany("insert into served values (?, ?, ?, ?)", [(who, ids[a], ids[b], n) for who, a, b, n in SERVED])
    told = [(a, b, n) for who, a, b, n in SERVED if who == "text"]
    rare = lambda t: math.log(40 / (1 + sum(b == t for _, b, _ in told)))  # as if forty things had served as something
    db.executemany("insert into thing values (?, ?, ?, ?, 0)", [(ids[t], math.hypot(*profile(vectors[t])), rare(t), EASY.get(t, 0.0)) for t in THINGS])
    db.executemany("insert into job values (?, ?)", [(ids[x], math.hypot(*(math.log1p(n) * rare(b) for a, b, n in told if a == x))) for x in {a for a, _, _ in told}])
    db.executemany("insert into about values (?, ?)", [(k, json.dumps(v)) for k, v in {"layout": LAYOUT, "middle": middle, "easy": COMMON, **JUDGES}.items()])
    db.executemany("insert into name values (?, ?)", [(ids[en], ko) for en, ko in KOREAN.items()])
    db.executemany("insert into ko values (?, '명사', ?, ?, ?, '', ?, ?)", [(ko, level, sense, en, gloss, en) for ko, level, sense, en, gloss in SENSES])
    nouns = {ko: n for n, ko in enumerate(("김치", "된장", "배추", "부대", "찌개"), len(ids) + 1)}
    db.executemany("insert into word values (?, ?, 0, 0, 0, 0, null)", [(n, ko) for ko, n in nouns.items()])
    db.executemany("insert into edge values ('comp', ?, ?, 1)", [(nouns[a], nouns[b]) for a, b in COMPOUNDS])
    db.commit()
    db.close()
    return path


@pytest.fixture
def seen(memory_file, alter):
    """The same memory when it knows what these look like. Its judges have not learned what a look tells yet."""
    look, learned = "insert into look values ((select id from word where text = ?), ?)", "update about set value = ? where key = ?"

    def run(**looks):
        sides = len(next(iter(WORDS.values()))) + len(next(iter(looks.values()), ()))
        wider = {"new": {"meaning": [0.0] * sides}, "works": {"pairs": [[0.0] * sides] * sides}}
        return Memory(alter(
            memory_file, *((look, (word, blob(unit(v)))) for word, v in looks.items()),
            *((learned, (json.dumps(JUDGES[key] | more), key)) for key, more in wider.items()),
        ))

    return run


@pytest.fixture
def likeness_file(memory_file):
    """The small memory with what it takes to say what a slow train is like."""
    db = sqlite3.connect(memory_file)
    first, = db.execute("select max(id) + 1 from word").fetchone()
    db.executemany("insert into word values (?, ?, ?, ?, 3, 4.5, ?)", [
        (n, w, noun, cat, blob(unit(list(map(float, v))))) for n, (w, (noun, cat, v)) in enumerate(MORE.items(), first)
    ])
    ids = dict(db.execute("select text, id from word"))
    db.executemany("insert into thing values (?, 1, 0, 0, 0)", [(ids[w],) for w, (noun, _, _) in MORE.items() if noun])
    db.executemany("insert into edge values (?, ?, ?, ?)", [(kind, ids[a], ids[b], w) for kind, a, b, w in LIKE])
    db.execute("insert into name values (?, '기차')", (ids["train"],))
    db.executemany("insert into ko values (?, ?, 1, ?, ?, '', ?, ?)", [(ko, pos, sense, en, gloss, en) for ko, pos, sense, en, gloss in QUALITIES])
    db.commit()
    db.close()
    return memory_file


# ---- sentences: who does what to what, on another small memory

WORLD = {  # text: share as a noun, WordNet's field, how often, how concrete, meaning as (building, food, cloth, tool, animal)
    "umbrella": (1, 6, 3.0, 4.9, (1, 0, 6, 5, 0)), "tent": (1, 6, 3.0, 4.8, (7, 0, 5, 0, 0)), "bed": (1, 6, 4.0, 5.0, (6, 0, 5, 0, 0)), "pillow": (1, 6, 3.0, 5.0, (1, 0, 9, 0, 1)),
    "closet": (1, 6, 3.0, 4.9, (9, 0, 3, 0, 0)), "shirt": (1, 6, 3.2, 4.9, (0, 0, 9, 1, 0)), "raft": (1, 6, 2.5, 4.8, (2, 0, 0, 7, 1)), "boat": (1, 6, 3.3, 4.9, (3, 0, 0, 8, 0)),
    "parachute": (1, 6, 2.5, 4.9, (0, 0, 6, 4, 1)), "trampoline": (1, 6, 2.2, 4.9, (4, 0, 3, 4, 0)), "wheel": (1, 6, 3.2, 4.8, (1, 0, 0, 9, 0)), "bicycle": (1, 6, 3.0, 4.9, (0, 0, 0, 9, 1)),
    "bin": (1, 6, 2.6, 4.8, (5, 0, 0, 5, 0)), "honey": (1, 13, 3.0, 4.9, (0, 9, 0, 0, 1)), "chocolate": (1, 13, 3.1, 4.9, (0, 9, 1, 0, 0)), "litter": (1, 27, 2.4, 4.3, (1, 3, 2, 3, 1)),
    "cat": (1, 5, 3.6, 4.9, (0, 0, 0, 0, 9)), "crow": (1, 5, 2.5, 4.9, (0, 0, 1, 0, 9)), "moth": (1, 5, 2.2, 4.8, (0, 0, 3, 0, 8)), "whale": (1, 5, 2.6, 4.9, (1, 1, 0, 0, 9)),
    "butler": (1, 18, 2.3, 4.6, (5, 0, 3, 0, 1)), "alien": (1, 18, 2.6, 4.2, (0, 0, 0, 5, 5)), "king": (1, 18, 3.4, 4.6, (6, 0, 3, 0, 2)), "nurse": (1, 18, 3.0, 4.8, (3, 0, 3, 1, 2)),
    "sleep": (0.5, 26, 4.0, 3.6, (5, 0, 5, 0, 1)), "nightmare": (1, 9, 2.8, 3.0, (4, 0, 4, 0, 3)), "sunset": (1, 28, 2.6, 4.6, (1, 1, 1, 0, 0)), "teapot": (1, 6, 2.2, 5.0, (1, 6, 0, 4, 0)),
    "moon": (1, 17, 3.3, 4.9, (5, 1, 0, 0, 2)), "desert": (1, 15, 3.0, 4.6, (6, 0, 0, 0, 3)), "castle": (1, 6, 3.0, 4.9, (9, 0, 0, 1, 0)), "hotel": (1, 6, 3.4, 4.8, (9, 1, 1, 0, 0)),
    "huge": (0, 0, 3.5, 2.9, (4, 0, 0, 1, 4)), "fold": (0.2, 0, 2.5, 3.6, (0, 0, 5, 2, 0)), "pick up": (0, 0, 2.5, 3.6, (0, 1, 1, 5, 1)), "pick": (0.2, 0, 3.2, 3.5, (0, 1, 1, 5, 1)),
    "steal": (0.1, 0, 3.0, 3.5, (2, 0, 0, 3, 2)), "ride": (0.4, 0, 3.2, 4.0, (0, 0, 0, 6, 3)), "open": (0.1, 0, 3.8, 3.4, (5, 0, 0, 3, 0)), "whisper": (0.4, 10, 2.7, 3.8, (0, 0, 2, 0, 4)),
    "howl": (0.4, 11, 2.2, 3.9, (0, 0, 0, 0, 7)), "glow": (0.4, 7, 2.4, 3.7, (3, 0, 0, 3, 0)), "flow": (0.4, 11, 2.8, 3.4, (0, 4, 0, 2, 0)), "river": (1, 17, 3.3, 4.9, (4, 4, 0, 1, 2)),
    "candle": (1, 6, 2.8, 4.9, (4, 2, 0, 4, 0)), "sky": (1, 17, 3.4, 4.5, (5, 0, 0, 0, 3)), "kite": (1, 6, 2.4, 4.9, (0, 0, 5, 4, 3)), "eye": (1, 8, 3.7, 4.9, (0, 1, 0, 1, 7)),
    "tear": (0.8, 8, 2.9, 4.5, (0, 3, 1, 0, 5)), "love": (0.6, 12, 4.4, 2.1, (2, -2, 1, 1, 1)), "bathtub": (1, 6, 2.6, 5.0, (6, 1, 1, 2, 0)), "elephant": (1, 5, 2.9, 5.0, (2, 0, 0, 0, 9)),
}
TOLD = [  # kind, from, to, strength
    ("assoc", "closet", "shirt", 0.2), ("rel", "closet", "umbrella", 4), ("assoc", "bed", "sleep", 0.3), ("assoc", "nightmare", "sleep", 0.4), ("assoc", "pillow", "sleep", 0.2), ("assoc", "sleep", "bed", 0.3),
    ("assoc", "tent", "umbrella", 0.1), ("assoc", "umbrella", "tent", 0.1), ("assoc", "honey", "teapot", 0.1), ("assoc", "bicycle", "wheel", 0.2), ("part", "bicycle", "wheel", 1), ("as", "huge", "elephant", 90),
    ("prop", "castle", "huge", 0.4), ("assoc", "litter", "bin", 0.2), ("rel", "litter", "bin", 5), ("assoc", "elephant", "bathtub", 0.05), ("assoc", "moth", "shirt", 0.1), ("made", "bin", "chocolate", 1),
    ("sim", "love", "candle", 9), ("sim", "love", "river", 9), ("sim", "love", "kite", 7), ("sim", "love", "tear", 7), ("assoc", "shirt", "closet", 0.1), ("assoc", "teapot", "honey", 0.1), ("assoc", "whisper", "nightmare", 0.05),
]
DEEDS = [  # as tools/count_deeds.py counts them
    ("done", "shirt", "fold", 5), ("done", "umbrella", "open", 5), ("done", "bed", "sleep in", 5), ("done", "litter", "pick up", 5), ("done", "bicycle", "ride", 5), ("done", "bicycle", "steal", 5),
    ("taker", "fold", "shirt", 5), ("taker", "open", "umbrella", 5), ("taker", "steal", "bicycle", 5), ("taker", "ride", "bicycle", 5), ("taker", "pick", "litter", 5), ("doer", "steal", "crow", 3),
    ("doer", "howl", "cat", 4), ("doer", "sleep", "nurse", 5), ("doer", "sleep", "cat", 5), ("doer", "pick", "crow", 4), ("does", "candle", "glow", 5), ("does", "river", "flow", 5),
    ("in", "sky", "kite", 6), ("in", "eye", "tear", 6), ("in", "closet", "shirt", 6), ("alone", "", "glow", 2), ("alone", "", "flow", 2), ("alone", "", "whisper", 2), ("alone", "", "howl", 2),
    ("job", "", "nurse", 3), ("job", "", "butler", 3), ("several", "", "shirt", 0.6), ("with", "moth", "shirt", 3), ("deed", "cat", "chase moth", 4),
]


@pytest.fixture
def world_file(tmp_path):
    """A memory with what it takes to say a sentence."""
    path = tmp_path / "world.sqlite"
    db = sqlite3.connect(path)
    db.executescript(SCHEMA + INDEX)
    ids, vectors = {w: n for n, w in enumerate(WORLD, 1)}, {w: unit(list(map(float, known[4]))) for w, known in WORLD.items()}
    db.executemany("insert into word values (?, ?, ?, ?, ?, ?, ?)", [(ids[w], w, *known[:4], blob(vectors[w])) for w, known in WORLD.items()])
    db.executemany("insert into look values (?, ?)", [(ids[w], blob(unit([v[1] + 0.2, v[0] + 0.1, v[4] + 0.1]))) for w, v in ((w, known[4]) for w, known in WORLD.items())])
    db.executemany("insert into edge values (?, ?, ?, ?)", [(kind, ids[a], ids[b], w) for kind, a, b, w in TOLD])
    db.executemany("insert into deed values (?, ?, ?, ?)", DEEDS)
    db.executemany("insert into thing values (?, 1, 1, 0, 0)", [(ids[w],) for w, known in WORLD.items() if known[0] == 1 and known[1] in (6, 13)])
    served = [("text", "umbrella", "parachute", 5), ("text", "umbrella", "boat", 3), ("text", "bed", "trampoline", 9), ("text", "litter", "raft", 6), ("people", "umbrella", "parachute", 9), ("text", "tent", "umbrella", 4)]
    db.executemany("insert into served values (?, ?, ?, ?)", [(who, ids[a], ids[b], n) for who, a, b, n in served])
    db.executemany("insert into job values (?, 1)", [(ids[x],) for x in {a for who, a, _, _ in served if who == "text"}])
    wider = {"new": {"meaning": [0.0] * 8}, "works": {"pairs": [[0.0] * 8] * 8}}
    about = {"layout": LAYOUT, "middle": [0.0] * 5, "easy": COMMON, **{key: JUDGES[key] | wider.get(key, {}) for key in JUDGES}}
    db.executemany("insert into about values (?, ?)", [(k, json.dumps(v)) for k, v in about.items()])
    names = {"umbrella": "우산", "cat": "고양이", "butler": "집사", "huge": "거대한", "love": "사랑", "nurse": "간호사", "sleep": "잠", "honey": "꿀", "moth": "나방", "shirt": "셔츠"}
    db.executemany("insert into name values (?, ?)", [(ids[en], ko) for en, ko in names.items()])
    entries = [("우산", "명사", 1, 0, "umbrella", "비를 막는 것."), ("거대하다", "형용사", 1, 0, "huge", "엄청나게 크다."), ("사랑", "명사", 1, 0, "love", "아끼는 마음."), ("간호사", "명사", 1, 0, "nurse", "환자를 돌보는 사람."),
               ("잠", "명사", 1, 0, "sleep", "자는 것."), ("고양이", "명사", 1, 0, "cat", "야옹 하는 동물."), ("꿀", "명사", 1, 0, "honey", "벌이 모은 단것.")]
    db.executemany("insert into ko values (?, ?, ?, ?, ?, '', ?, ?)", [(ko, pos, level, sense, en, gloss, en) for ko, pos, level, sense, en, gloss in entries])
    db.commit()
    db.close()
    return path
