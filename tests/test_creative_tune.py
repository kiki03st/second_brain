"""How a tune goes on after its first bar."""

import random
import struct
import zipfile
from fractions import Fraction

import pytest

from brain.calc.creative import tune
from brain.calc.creative.think import Mind
from tools import build_tunes

TWINKLE = tune.read("C C G G A A G2")
THINKER = Mind(reach=10**9, strict=0.5, hold=0.5)


@pytest.fixture(scope="module")
def knows():
    """Songs that go up the scale and come home again."""
    songs = ["C D E F G A G2 F F E E D D C2", "C C G G A A G2 F F E E D D C2", "E E F G G F E D C C D E E D D2", "G E G E F D C2 C E G c B d c2", "C E G E F A G2 E D C D E D C2"]
    every = [tune.read(s) for s in songs]
    return tune.Tunes({k: 5 * n for k, n in build_tunes.counts(every * 3).items()}, {"": -2.0, "expected": 6.0, "same rhythm": 2.0, "bits": 3.0})


def test_a_bar_is_read_in_letters_and_in_korean():
    assert TWINKLE == ((0, 2), (0, 2), (7, 2), (7, 2), (9, 2), (9, 2), (7, 4)) == tune.read("도 도 솔 솔 | 라 라 솔2")
    assert tune.read("^F, c' _B/ 3/".replace(" 3/", "")) == ((-6, 2), (24, 2), (10, 1)) and tune.read("파# 도'3/") == ((6, 2), (12, 3))
    with pytest.raises(ValueError, match="H"):
        tune.read("C H")


@pytest.mark.parametrize("bar", ["C C G G A A G2", "B,2 ^c/ c'3/ c4", "C16", "^F6 G/ G/ G"])
def test_what_is_written_down_is_read_back(bar):
    assert tune.written(tune.read(bar)) == bar


def test_the_names_of_the_notes_are_sung():
    assert tune.sung(TWINKLE) == "도 도 솔 솔 라 라 솔-" and tune.sung(((-1, 2), (13, 8))) == "시, 도#'---"


def test_a_note_across_the_bar_line_is_on_both_sides():
    assert tune.cut_at(((0, 10), (2, 10), (4, 12)), 16) == (((0, 10), (2, 6)), ((2, 4), (4, 12)))


def test_a_tune_is_moved_on_the_scale():
    assert [tune.moved(p, 2) for p in (0, 2, 4, 5, 7, 9, 11, 12)] == [4, 5, 7, 9, 11, 12, 14, 16]
    assert tune.moved(6, 1) == 8 and tune.moved(-1, -7) == -13  # between two notes it stays between two, and seven steps are an octave


def test_a_bar_is_turned_over_and_decorated():
    assert tune.written(tune.over(TWINKLE)) == "C C F, F, E, E, F,2"
    assert tune.written(tune.decorated(tune.read("C4 G2 E2"), above=True)) == "C2 D C G A/ G/ E F/ E/"


def test_every_second_bar_is_a_full_bar_that_can_be_played(knows):
    found = tune.seconds(knows, TWINKLE, random.Random(0))
    assert all(tune.fitting(t) and t != TWINKLE for some in found.values() for t in some)
    assert {"ended otherwise", "moved", "upside down", "backwards", "the same rhythm", "twice as fast"} <= {way for way, some in found.items() if some}
    assert all(t[:5] == TWINKLE[:5] for t in found["ended otherwise"] if len(t) > 5 and t[4][0] == 9 and tune.together(t, TWINKLE) == 1.0)
    assert all([n for _, n in t] == [n for _, n in TWINKLE] for t in found["the same rhythm"])


def test_a_step_seen_often_is_expected(knows):
    down, up = tune.read("F F E E D D C2"), tune.read("^F c' ^C ^G, B ^D ^A,2")
    assert sum(knows.bits(TWINKLE, down)) < sum(knows.bits(TWINKLE, up))
    assert knows.goes(TWINKLE, down) > knows.goes(TWINKLE, up) and knows.new(TWINKLE, down) < knows.new(TWINKLE, up)
    chances = knows.chances(7, True, None)
    assert sum(chances.values()) == pytest.approx(1.0) and chances[2] > chances[11] > 0


def test_every_clue_is_between_nothing_and_everything(knows):
    for second in ("F F E E D D C2", "C16", "c'/ G,/ c'/ G,/ c'/ G,/ c'/ G,/ ^c' ^c' ^c' ^c'"):
        assert all(0.0 <= x <= 1.0 for x in knows.clues(TWINKLE, tune.read(second)).values())


def test_answers_go_with_the_first_bar_and_do_not_repeat_each_other(knows):
    said = tune.imagine(knows, TWINKLE, THINKER, enough=8)
    assert len(said) == 8 == len({g.second for g in said}) and all(g.sure >= 0.5 for g in said)
    assert said == tune.imagine(knows, TWINKLE, THINKER, enough=8)  # the same is made up whenever the same is asked
    free = tune.imagine(knows, TWINKLE, THINKER, enough=8, cut=("judge", "value"))
    assert sum(g.worth for g in said[:3]) > 0 and [g.second for g in free] != [g.second for g in said]


def test_two_bars_are_alike_in_their_notes_or_in_how_they_go():
    higher = tune.read("D D A A B B A2")
    assert tune.alike(TWINKLE, TWINKLE) == 1.0 and tune.alike(TWINKLE, higher) > 0.9 > 0.3 > tune.alike(TWINKLE, tune.read("G4 C4"))


def test_a_tune_can_be_heard():
    sound = tune.sounds([tune.read("A8")])
    samples = struct.unpack(f"<{len(sound) // 2}h", sound)
    assert len(samples) == int(tune.RATE * tune.BEAT * 5)  # four beats and a pause
    crossings = sum(a < 0 <= b for a, b in zip(samples, samples[1:])) / (2 * tune.BEAT * 2)
    assert crossings == pytest.approx(440, rel=0.05) and not any(samples[-1000:])


# old tune books ------------------------------------------------------------------------------------------------------------------------------------


def abc(body, key="C", metre="4/4", unit="1/8"):
    return f"%%cataloging\nT:\nL:{unit}\nM:{metre}\nK:{key}\n{body}\n"


def test_a_song_is_moved_to_c_in_pairs_of_bars():
    g, = build_tunes.phrases(abc("GG dd ee d2 | cc BB AA G2 |", key="G"))
    assert tune.written(tune.cut_at(g, 16)[0]) == "C C G G A A G2" and tune.written(tune.cut_at(g, 16)[1]) == "F F E E D D C2"  # the f of G major is sharp, the fourth is not


def test_lengths_accidentals_and_ornaments_of_a_song_are_read():
    t, = build_tunes.phrases(abc('"C"C>D ^F/F/=F .G2 {ab}c2- | c8 |'))
    first, second = tune.cut_at(t, 16)
    assert first == ((0, 3), (2, 1), (6, 1), (6, 1), (5, 2), (7, 4), (12, 4)) and second == ((12, 16),)
    assert build_tunes.length("3/2") == Fraction(3, 2) and build_tunes.length("//") == Fraction(1, 4) and build_tunes.length("") == 1


def test_an_upbeat_a_minor_key_three_beats_and_rests_are_left_out():
    assert len(build_tunes.phrases(abc("G2 | C8 | D8 | E8 | F8 |"))) == 2  # what comes before the first bar is no bar
    assert build_tunes.phrases(abc("C8 | D8 |", key="Amin")) == [] == build_tunes.phrases(abc("C6 | D6 |", metre="3/4"))
    assert build_tunes.phrases(abc("C8 | D8 |", metre="C|")) == build_tunes.phrases(abc("C8 | D8 |")) == [((12, 16), (14, 16))]  # near the middle of the keyboard
    assert len(build_tunes.phrases(abc("C8 | z8 | E8 | F8 |"))) == 1 and build_tunes.phrases(abc("(3CDE C6 | D8 |")) == []
    two, = build_tunes.phrases(abc("CDEF | G4 | FEDC | C4 |", metre="2/4"))
    assert tune.written(two) == "C D E F G4 F E D C C4"  # four bars of two beats are two of four


def test_only_the_three_old_books_are_read_out_of_the_package(tmp_path):
    with zipfile.ZipFile(tmp_path / "package.whl", "w") as z:
        z.writestr("music21/corpus/airdsAirs/book1.abc", "% a remark\nX:1\nK:C\nC8 |\n\nX:2\nK:G\nG8 |\n")
        z.writestr("music21/corpus/essenFolksong/han1.abc", "X:3\nK:C\nD8 |\n")
        z.writestr("music21/corpus/ryansMammoth/A.py", "X:4\n")
    assert [t.split("\n")[0] for t in build_tunes.books(tmp_path / "package.whl")] == ["X:1", "X:2"]


def test_a_spoilt_second_bar_is_as_long_as_a_bar(knows):
    rng, whole = random.Random(3), tune.read("C C G G A A G2 F F E E D D C2")
    first, second = tune.cut_at(whole, 16)
    bad = {build_tunes.spoilt(knows, first, second, [whole[::-1]], rng) for _ in range(30)}
    assert len(bad) > 10 and all(tune.lasts(t) == 16 for t in bad)


def test_the_tunes_that_come_along_are_known():
    folk = tune.folk()
    assert sum(folk.divided.values()) > 4000 and folk.ends[0] == max(folk.ends.values())  # more phrases end on the tonic than on any other note
    assert folk.goes(TWINKLE, tune.read("F F E E D D C2")) > 0.6 > 0.4 > folk.goes(TWINKLE, tune.read("^F c' ^C ^G, B ^D ^A,2"))
