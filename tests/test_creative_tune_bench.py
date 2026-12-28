"""The bench that reads people's tunes."""

import gzip
import json
import random
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "bench")]

import cr_songs
import creative_tunes

from brain.calc.creative import tune

UP, DOWN = tune.read("C D E F G A B c"), tune.read("c B A G F E D C")


def row(who, bars, took=20000, key="", start=0):
    notes, now = [], start
    for p, n in tune.read(bars):
        notes.append({"pitch": 60 + p, "quantizedStartStep": str(now), "quantizedEndStep": str(now + n)})
        now += n
    return {"session_id": who, "input_sequence": [{"notes": notes}], "composition_time": [took], "key_sig": [key]}


@pytest.fixture
def shard(tmp_path, monkeypatch):
    def write(name, rows):
        source = tmp_path / f"bach-doodle.jsonl-{name}-of-00192.gz"
        with gzip.open(source, "wt", encoding="utf-8") as f:
            f.writelines(json.dumps(r) + "\n" for r in rows)
        creative_tunes.take(source)

    monkeypatch.setattr(creative_tunes, "FOLDER", tmp_path / "tunes")
    return write


def test_only_whole_tunes_in_c_that_somebody_worked_on_are_read(shard):
    good = "C D E F G A B c c B A G F E D C"
    shard("00001", [row("a", good), row("b", good, took=500), row("c", good, key="2"), row("d", "C C C C C C C C C16"), row("e", "C D E F G A B c"), row("f", good, start=2), row("g", "C D E F G A B c c B A G F E D")])
    assert [who for who, _ in creative_tunes.tunes(["00001"])] == ["a", "g"]
    whole, short = (t for _, t in creative_tunes.tunes(["00001"]))
    assert tune.cut_at(whole, 16) == (UP, DOWN) and tune.lasts(short) == 32 and short[-1] == (2, 4)  # a pause at the end counts to the last note


def test_the_last_tune_of_everybody_is_kept_once(shard):
    a, b = "C D E F G A B c c B A G F E D C", "C D E F G A B c G E C E G2 C2"
    shard("00001", [row("a", a), row("a", b), row("b", b)])
    assert [tune.written(t) for t in creative_tunes.last(creative_tunes.tunes(["00001"]))] == [b]


def test_a_first_bar_is_asked_about_where_many_went_on_in_their_own_ways(shard, monkeypatch):
    monkeypatch.setattr(creative_tunes, "MANY", 4)
    monkeypatch.setitem(creative_tunes.PARTS, "built", ("00005",))
    ways = ["c B A G F E D C", "G E C E G2 C2", "c c c c G2 C2", "E E F F G4", "D C D C D4"]
    same = [row(f"s{k}", "C C G G A A G2 F F E E D D C2") for k in range(6)]
    shard("00005", same + [row(f"p{k}", f"C D E F G A B c {b}") for k, b in enumerate(ways)] + [row("again", "C D E F G A B c C D E F G A B c")])
    asked = creative_tunes.questions("built")
    assert list(asked) == [UP] and sorted(map(tune.written, asked[UP])) == sorted(ways)  # all six said the same after the other, and to repeat the bar is no answer


def test_the_judge_learns_what_belongs_together():
    rng = random.Random(0)
    first = [tuple((rng.choice(tune.SCALE), 2) for _ in range(8)) for _ in range(300)]
    after = [tuple((tune.moved(p, -1) if tune.moved(p, -1) >= tune.LOW else p, n) for p, n in a) for a in first]  # here every second bar is the first one step lower
    weights = creative_tunes.fitted(creative_tunes.table(list(zip(first, after))), creative_tunes.table(list(zip(first, after[1:] + after[:1]))))
    new = [tuple((rng.choice(tune.SCALE[3:]), 2) for _ in range(8)) for _ in range(100)]
    lower = [tuple((tune.moved(p, -1), n) for p, n in a) for a in new]
    told = lambda some: weights[creative_tunes.table(list(zip(new, some)))].sum(1)
    assert (told(lower) > told(lower[1:] + lower[:1])).mean() > 0.9


def test_both_judges_have_to_say_so():
    says = lambda belongs, good, first: {"belongs": {"difference": [0.0, belongs, 0.2]}, "good": {"difference": [0.0, good, 0.2]}, "good, beside the first to mind": {"difference": [0.1, first, 0.2]}}
    assert list(creative_tunes.criteria({"public": says(-0.09, -0.09, 0.01), "songs": says(-0.09, -0.11, 0.01)}).values()) == [True, False, True]
    assert list(creative_tunes.criteria({"public": says(-0.11, -0.09, 0.01), "songs": says(0.05, -0.09, -0.01)}).values()) == [False, True, False]


def test_a_judge_says_yes_to_what_belongs_and_counts_what_is_less_expected_than_people(monkeypatch):
    """Nine and ten notes belong; how little a bar is expected is its first note."""
    judge = type("Judge", (), {"belongs": lambda self, a, some: [len(b) - 8.5 for b in some], "bits": lambda self, a, b: b[0][0]})()
    bar = lambda first, notes: tuple((first, 1) for _ in range(notes))
    lists = {"people": [bar(2, 9), bar(4, 8)], "thinker": [bar(4, 9), bar(3, 10), bar(5, 8), bar(1, 9)], "first": [bar(0, 9)], "moved": [bar(9, 3)]}
    got = creative_tunes.judged(judge, [{"first bar": UP, "ways": ["moved", "moved", "backwards", "upside down"], "lists": lists}])
    assert got["belongs"]["thinker"] == 0.75 and got["belongs"]["people"] == 0.5
    assert got["good"]["thinker"] == 0.25 and got["good"]["people"] == 0.0  # above people's mean of 3 and it belongs
    assert got["bits a note"] == {"people": 3.0, "thinker": 3.25, "first": 0.0, "moved": 9.0} and got["by way"] == {"moved": [2, 1.0], "backwards": [1, 0.0], "upside down": [1, 1.0]}


def test_a_bar_nobody_goes_on_from_counts_as_one_without_a_good_answer():
    judge = type("Judge", (), {"belongs": lambda self, a, some: [1.0 for _ in some], "bits": lambda self, a, b: b[0][0]})()
    lists = lambda *mine: {"people": [((2, 1),), ((4, 1),)], "thinker": list(mine), "first": [((3, 1),)], "moved": [((9, 1),)]}
    got = creative_tunes.judged(judge, [{"first bar": UP, "ways": ["moved"], "lists": lists(((5, 1),))}, {"first bar": DOWN, "ways": [], "lists": lists()}])
    assert got["belongs"]["thinker"] == 0.5 and got["belongs"]["people"] == 1.0 and got["good"]["thinker"] == 0.5
    assert got["bits a note"]["thinker"] == 5.0 and creative_tunes.averaged([], 2) is None


def test_songs_are_read_without_the_collections_that_do_not_want_to_be(tmp_path):
    song = lambda task, dataset, body: json.dumps({"task": task, "dataset": dataset, "input": f"L:1/8\nM:4/4\nK:C\n{body}\n"})
    rows = [song("cataloging", "KernScores", "CDEF GABc | cBAG FEDC |"), song("cataloging", "The Session", "CCGG AAG2 | FFEE DDC2 |"), song("cataloging", "Meertens Tune Collections", "EEFG GFED | CCDE EDD2 |"), song("variation", "KernScores", "GABc cBAG | FEDC DEC2 |")]
    (tmp_path / "songs.jsonl").write_text("\n".join(rows) + '\n{"task": "catalog', encoding="utf-8")
    assert cr_songs.read(tmp_path / "songs.jsonl") == [UP + DOWN]
