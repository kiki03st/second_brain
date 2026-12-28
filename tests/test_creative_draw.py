"""Drawing what one sees in given lines, with five kinds of doodles made by hand."""

import math
import random
from itertools import pairwise
from xml.etree import ElementTree

import pytest

from brain.calc.creative import draw
from brain.calc.creative.draw import Doodle, Drawing
from brain.calc.creative.memory import Memory
from brain.calc.creative.think import Mind

IDEAL = Mind(reach=10**9, strict=0.2, hold=0.5)


def ring(middle, wide, start=0, end=360, n=40):
    return tuple(middle + wide * complex(math.cos(math.radians(a)), math.sin(math.radians(a))) for a in (start + (end - start) * k / n for k in range(n + 1)))


def straight(*corners):
    return tuple(complex(*c) for c in corners)


BIN = straight((60, 40), (80, 220), (180, 220), (200, 40), (60, 40))
TABLE = {  # thing -> doodles: a wheel is a circle with a hub, a moon only sometimes runs through a circle
    "wheel": tuple(Doodle("wheel", (ring(128 + 128j, 100 - k), ring(128 + 128j, 20)), 0.9) for k in range(4)),
    "moon": (Doodle("moon", (ring(128 + 128j, 90),), 0.8), Doodle("moon", (straight((40, 40), (90, 120), (40, 210)),), 0.8), Doodle("moon", (straight((30, 200), (90, 120), (180, 30)),), 0.8)),
    "bin": tuple(Doodle("bin", (BIN,), 0.7) for _ in range(2)),
    "kite": (Doodle("kite", (straight((128, 10), (210, 110), (128, 250), (46, 110), (128, 10)),), 0.9),),
    "cat": (Doodle("cat", (ring(128 + 150j, 70), straight((80, 100), (85, 40), (115, 85)), straight((140, 85), (170, 40), (176, 100))), 0.9),),
}
CIRCLE = [list(ring(192 + 192j, 58))]


@pytest.fixture
def world(world_file):
    return Memory(world_file)


@pytest.mark.parametrize("text, reason", [("", "a line of 20"), ("1,1 2,2", "a line of 20"), ("10,10 a,b", "line 1: points"), ("10,10", "line 1: a line has two"), ("# only a remark\n10,10 500,10", "line 2: a line has two"), ("10,10 nan,40", "line 1: a line has two")])
def test_lines_that_are_no_lines_say_what_is_wrong(text, reason):
    with pytest.raises(ValueError, match=reason):
        draw.read(text)


def test_lines_are_read_row_by_row():
    assert draw.read("# a corner\n10,10 60,10 60,80\n\n5,5 5.5,90\n") == [[10 + 10j, 60 + 10j, 60 + 80j], [5 + 5j, 5.5 + 90j]]


def test_points_are_spread_evenly_along_a_line():
    points = draw.even([0j, 10 + 0j, 10 + 30j], 5)
    assert points == pytest.approx([0j, 10 + 0j, 10 + 10j, 10 + 20j, 10 + 30j])


def test_every_beginning_that_comes_along_lies_on_the_sheet():
    for name, lines in draw.beginnings().items():
        assert max(map(draw.length, lines)) >= draw.SHORT and all(0 <= p.real < draw.SHEET and 0 <= p.imag < draw.SHEET for line in lines for p in line), name


@pytest.fixture
def close(monkeypatch):
    """Nothing is looked at less closely because so few things are seen."""
    monkeypatch.setattr(draw, "FEWEST", 1)


def test_what_runs_through_the_lines_is_seen_in_them_and_nothing_else(close):
    found = draw.seen(CIRCLE, TABLE)
    assert found["wheel"][0] == 1.0 and found["moon"][0] == pytest.approx(1 / 3) and "bin" not in found and "kite" not in found
    best = found["wheel"][1][0]
    assert best.miss < 1 and abs(abs(best.turn) * 98 - 58) < 3  # the rim, not the hub, lies on the circle


def test_where_little_is_seen_one_looks_less_closely(monkeypatch):
    loosely = draw.seen(CIRCLE, TABLE)
    monkeypatch.setattr(draw, "FEWEST", 1)
    closely = draw.seen(CIRCLE, TABLE)
    assert set(closely) < set(loosely) and all(loosely[thing][0] >= share for thing, (share, _) in closely.items())


def test_given_lines_may_be_all_of_the_thing_already():
    kite = TABLE["kite"][0]
    given = [0.8 * p + 40 + 60j for p in kite.lines[0]]
    (turn, shift, flipped), (_, there, mirrored) = draw.whole(kite, given)
    assert [turn * p + shift for p in kite.lines[0]] == pytest.approx(given) and (flipped, mirrored) == (False, True)
    assert sorted((-(turn * p + there).conjugate()).real for p in kite.lines[0]) == pytest.approx(sorted(p.real for p in given))
    assert draw.whole(kite, [complex(3 * p.real, p.imag) for p in given]) == []  # that is much wider than a kite


def test_a_short_line_is_a_detail_that_nothing_has_to_run_through():
    with_dot = [*CIRCLE, [300 + 60j, 320 + 60j]]
    assert set(draw.seen(with_dot, TABLE)) == set(draw.seen(CIRCLE, TABLE))


def test_what_would_lie_on_the_given_lines_is_not_drawn_again():
    best = draw.seen(CIRCLE, TABLE)["wheel"][1][0]
    lines = draw.pulled(best, CIRCLE)
    assert lines and all(draw.nearest(CIRCLE[0], p) > draw.NEAR - 1 for line in lines for p in line)  # only the hub is left


def test_the_thing_that_fewer_would_see_is_drawn_first(world, monkeypatch):
    monkeypatch.setattr(draw, "SURE", (3.0, 0.0, 0.0, 0.0))
    first, *rest = draw.imagine(world, CIRCLE, IDEAL, beside=0, table=TABLE)
    assert rest[-1].thing == "wheel" and first.thing in ("moon", "cat")


def test_what_nobody_would_recognise_is_not_drawn(world, close, monkeypatch):
    monkeypatch.setattr(draw, "SURE", (-5.0, 0.0, 0.0, 0.0))
    assert draw.imagine(world, CIRCLE, IDEAL, table=TABLE) == [] and len(draw.imagine(world, CIRCLE, IDEAL, table=TABLE, cut={"judge"})) == 3


def test_what_goes_with_the_thing_is_drawn_where_there_is_room(world, monkeypatch):
    monkeypatch.setattr(draw, "SURE", (3.0, 0.0, 0.0, 0.0))
    assert set(draw.goes(world, "cat", TABLE)) <= set(TABLE) - {"cat"}
    pictures = draw.imagine(world, CIRCLE, IDEAL, beside=1, table=TABLE)
    beside = [p for p in pictures if p.beside]
    assert beside
    for p in beside:
        assert p.thing not in p.beside and p.title == f"a {p.thing} with a {p.beside[0]}"
        new = p.lines[-1]
        assert min(draw.nearest(CIRCLE[0], q) for q in new) > draw.EDGE / 2


def test_no_place_is_found_on_a_full_sheet():
    full = [complex(x, y) for x in range(0, 384, 12) for y in range(0, 384, 12)]
    assert draw.placed(full, TABLE["bin"][0], random.Random(0), above=False) is None


def test_the_sheet_is_a_picture_any_browser_opens():
    drawings = [Drawing("moon", (), (tuple(ring(100 + 100j, 30)),)), Drawing("umbrella", ("cat", "bread", "scissors", "The Eiffel Tower"), ())]
    root = ElementTree.fromstring(draw.sheet(CIRCLE, drawings, across=2))
    texts = [e.text for e in root.iter("{http://www.w3.org/2000/svg}text")]
    assert texts == ["a moon", "an umbrella with a cat, bread, scissors and the Eiffel Tower"] and root.get("width") == str(2 * 384)


def test_doodles_are_read_from_their_table(tmp_path):
    path = tmp_path / "doodles.tsv"
    path.write_text("# from somewhere\nmoon\t0.75\t00ff10ef 01020304\n", encoding="utf-8")
    (moon,) = draw.doodles(path)["moon"]
    assert moon.sure == 0.75 and moon.lines == ((0 + 255j, 16 + 239j), (1 + 2j, 3 + 4j))


def test_a_stroke_is_compared_by_pieces_of_several_sizes():
    wanted = draw.forms(CIRCLE)
    sizes = {round(size) for _, _, size, _ in draw.pieces(ring(100 + 100j, 80), wanted)}
    assert len(sizes) > 3 and all(b > 0 for b in sizes)
    assert all(abs(sum(abs(p) ** 2 for p in form) - 1) < 1e-9 for form, *_ in draw.pieces(ring(100 + 100j, 80), wanted))


def test_the_pull_moves_lines_no_farther_than_the_given_ones_reach():
    best = draw.seen(CIRCLE, TABLE)["cat"][1][0]
    lines = draw.pulled(best, CIRCLE)
    assert all(abs(b - a) < 25 for line in lines for a, b in pairwise(line))
