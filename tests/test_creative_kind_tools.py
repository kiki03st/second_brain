"""The tools of the questions answered with sentences and drawings: what they hear in a text, choose among doodles and learn from marks."""

import json
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "tools"), str(REPO / "bench")]

import build_sounds
import choose_doodles
import count_causes
import count_deeds
import learn_frames

from brain.calc.creative import phrases
from brain.calc.creative.kinds import MAKERS
from brain.calc.creative.memory import Memory
from brain.calc.creative.think import soft


# ---- who does what to what

NOUNS = {n: w for n, w in enumerate(("dog", "shoe", "cat", "piano", "cow", "milk", "ceiling", "tree", "monster", "bed", "sock", "dad", "knife", "bread", "ball", "candle"), 1)}
VERBS = {1: ("chew", "chews", "chewed", "chewing"), 2: ("sleep", "sleeps", "slept", "sleeping"), 3: ("give", "gives", "gave", "giving"), 4: ("collapse", "collapses", "collapsed", "collapsing"),
         5: ("climb", "climbs", "climbed", "climbing"), 6: ("cut", "cuts", "cut", "cutting"), 7: ("blow", "blows", "blew", "blowing")}


@pytest.fixture(scope="module")
def told(tmp_path_factory):
    """What the program counts in sentences: who, deed, small word, whom."""
    if shutil.which("cc") is None:
        pytest.skip("no C compiler")
    here = tmp_path_factory.mktemp("events")
    subprocess.run(["cc", "-O2", "-o", here / "events", REPO / "tools/events.c"], check=True)
    rows = [f"{kind}\t{n}\t{form}\n" for n, w in NOUNS.items() for kind, form in (("N", w), ("P", w + "s"))]
    rows += [f"{kind}\t{n}\t{form}\n" for n, forms in VERBS.items() for kind, form in zip("BSDI", forms)]
    (here / "words.tsv").write_text("".join(rows), encoding="utf-8")
    small = dict(enumerate(count_deeds.SMALL, 1)) | {0: "", count_deeds.FOR: "for"}

    def hear(*sentences, often=2):
        text = "".join(json.dumps({"text": s}, separators=(",", ":")) + "\n" for s in sentences for _ in range(often))
        subprocess.run([here / "events", here / "words.tsv", here / "out.bin"], input=text, text=True, check=True, capture_output=True)
        out = []
        for key, n in np.fromfile(here / "out.bin", np.uint64).reshape(-1, 2):
            whom, word, verb, who = (int(count_deeds.part(key, at, bits)) for at, bits in ((0, 16), (16, 6), (22, 14), (36, 16)))
            out.append((NOUNS.get(who, ""), VERBS[verb][0] if verb else "", small[word], NOUNS.get(whom, ""), int(n)))
        return sorted(out)

    return hear


@pytest.mark.parametrize("sentence, heard", [
    ("Then the dog chewed up my shoe.", ("dog", "chew", "up", "shoe")), ("A cat was sleeping on the piano.", ("cat", "sleep", "on", "piano")), ("Cows give milk.", ("cow", "give", "", "milk")),
    ("The ceiling collapsed.", ("ceiling", "collapse", "", "")), ("It is fun to climb a tree.", ("", "climb", "", "tree")), ("I saw the monster under my bed.", ("monster", "", "under", "bed")),
    ("Here are my dad's socks.", ("sock", "", "of", "dad")), ("Bring a knife for cutting bread.", ("knife", "cut", "for", "bread")), ("He blew the candle out.", ("", "blow", "out", "candle")),
    ("The dog chewed a red ball.", ("dog", "chew", "", "ball")),
])
def test_the_reader_hears_who_does_what_to_what(told, sentence, heard):
    assert (*heard, 2) in told(sentence)


def test_what_was_seen_once_is_not_told_and_a_comma_ends_what_belongs_together(told):
    assert told("The dog chewed my shoe.", often=1) == []
    assert all(whom != "shoe" for _, _, _, whom, _ in told("The dog slept, shoes are fun."))


def test_what_was_counted_in_several_runs_is_added(tmp_path):
    key = lambda whom, small, verb, who, many=0, several=0: whom | small << 16 | verb << 22 | who << 36 | many << 52 | several << 53
    for name, rows in (("a", [(key(2, 0, 1, 1), 4), (key(2, 0, 1, 1, many=1), 4), (key(3, 0, 2, 1), 2)]), ("b", [(key(2, 0, 1, 1), 2)])):
        np.array(rows, np.uint64).tofile(tmp_path / name)
    e = count_deeds.Events([tmp_path / "a", tmp_path / "b"])
    assert [list(x) for x in (e.who, e.verb, e.whom, e.n)] == [[1], [1], [2], [10]]  # one row, and what was seen twice is left out
    assert e.several[2] == 0.4 and e.total("whom")[2] == 10
    assert [list(x) for x in e.together(("who", "whom"), e.verb == 1, 5)] == [[1], [2], [10]]


def test_out_of_the_counts_comes_what_is_done_and_who_does_it(tmp_path, world_file):
    memory, nouns, verbs = Memory(world_file), ["cat", "shirt", "crow", "umbrella", "job", "nurse"], ["fold", "steal", "work"]
    e = count_deeds.Events.__new__(count_deeds.Events)
    small = {w: n for n, w in enumerate(count_deeds.SMALL, 1)}
    rows = [(1, 2, 0, 2, 40), (3, 2, 0, 2, 60), (0, 1, 0, 2, 90), (0, 1, 0, 4, 90), (0, 3, small["as"], 6, 30),  # who, deed, small word, whom, how often
            (2, 0, small["on"], 4, 20), (2, 0, small["in"], 4, 10), (1, 0, small["on"], 4, 8), (1, 0, small["in"], 4, 9)]
    e.who, e.verb, e.small, e.whom, e.n = (np.array(c, np.int64) for c in zip(*rows))
    e.all, e.several = 1e5, np.zeros(count_deeds.N)
    memory.ids["job"] = memory.ids["nurse"]
    out = count_deeds.deeds(memory, nouns, verbs, e, {v: count_deeds.collections.Counter({"2": 5}) for v in verbs})
    first = lambda kind, key: [x.rsplit(":", 1)[0] for x in out[kind, key]]
    assert first("done", "shirt") == ["steal", "fold"] and first("taker", "fold") == ["umbrella", "shirt"] and set(first("doer", "steal")) == {"cat", "crow"}
    assert first("deed", "crow") == ["steal shirt"] and first("with", "cat") == ["shirt"] and first("job", "") == ["nurse"]
    assert set(first("in", "umbrella")) == {"shirt", "cat"} and first("on", "umbrella") == ["shirt"]


def test_who_does_a_deed_to_what_is_told_together_where_it_is_typical(world_file):
    """Everybody does all three deeds to something, but only four do each most of the time, and each of them to one thing."""
    memory = Memory(world_file)
    nouns, verbs = [w for w, i in memory.ids.items() if (memory.conc[i] or 0) >= 4 and (memory.noun[i] or 0) >= 0.5 and " " not in w][:24], ["fold", "steal", "clean", "work"]
    e = count_deeds.Events.__new__(count_deeds.Events)
    rows = [(k + 1, k // 4 + 1, 0, k + 13, 400) for k in range(12)] + [(k + 1, (k // 4 + 1) % 3 + 1, 0, 13, 9) for k in range(12)] + [(1, 1, 0, 1, 90)]
    e.who, e.verb, e.small, e.whom, e.n = (np.array(c, np.int64) for c in zip(*rows))
    e.all, e.several = 1e5, np.zeros(count_deeds.N)
    out = count_deeds.deeds(memory, nouns, verbs, e, {v: count_deeds.collections.Counter({"3" if v == "clean" else "2": 5}) for v in verbs})
    told = {act: {x.rsplit(":", 1)[0] for x in out["how", act]} for act in verbs[:3]}
    assert told["steal"] == {f"{nouns[k]} {nouns[k + 12]}" for k in range(4, 8)}  # not what everybody does now and then, and nobody does it to themselves
    assert len(told["clean"]) == 4 and ("done", nouns[20]) not in out  # "clean" is more often no verb, but in such a sentence it is one


# ---- what brings about what

def sentence(cause, effect, sources):
    return json.dumps({"causal_relation": {"cause": {"concept": cause}, "effect": {"concept": effect}}, "sources": [{}] * sources})


def test_an_effect_belongs_to_what_brings_it_about_more_often_than_anything_else(world_file):
    """A tear comes of nearly anything, a nightmare of honey only."""
    m = Memory(world_file)
    told = [sentence("honey", "nightmare", 12), sentence("honey", "tears", 12), sentence("moon", "tear", 40), sentence("sky", "tear", 40), sentence("moon", "sleep", 1), sentence("moon", "moon", 9), sentence("unknown_thing", "tear", 9)]
    counts = count_causes.counted(m, told)
    assert counts["", m.ids["honey"]] == {m.ids["nightmare"]: 12, m.ids["tear"]: 12} and m.ids["moon"] not in counts["", m.ids["moon"]]
    out = {less + m.texts[c]: {m.texts[e]: w for w, e in effects} for (less, c), effects in count_causes.shares(m, counts).items()}
    assert list(out["honey"]) == ["nightmare", "tear"] and out["honey"]["nightmare"] == pytest.approx(12 / 15)
    assert "sleep" not in out["moon"]  # one sentence tells nothing


@pytest.mark.parametrize("cause", ["lack_of_sleep", "no_sleep", "not_enough_sleep", "loss_of_sleep", "chronic_lack_of_good_sleep", "insufficient_sleep"])
def test_a_lack_is_no_cause_but_tells_what_comes_where_there_is_none(world_file, cause):
    m = Memory(world_file)
    counts = count_causes.counted(m, [sentence(cause, "nightmare", 12), sentence("honey", "nightmare", 40)])
    assert counts["no ", m.ids["sleep"]] == {m.ids["nightmare"]: 12} and ("", m.ids["sleep"]) not in counts
    out = count_causes.shares(m, counts)
    assert out["no ", m.ids["sleep"]] == [(pytest.approx(12 / 15), m.ids["nightmare"])]  # what honey brings about does not count here


def test_no_people_brings_about_anything(world_file, monkeypatch):
    monkeypatch.setattr(count_causes, "PEOPLES", frozenset(("moths",)))
    assert not count_causes.counted(Memory(world_file), [sentence("moths", "nightmare", 12)])


def test_the_table_of_causes_says_whose_they_are_and_reads_as_shares():
    text = (REPO / "brain/data/creative/causes.tsv").read_text(encoding="utf-8")
    assert "Heindorf" in text and "CC BY 4.0" in text
    rows = {cause: dict(e.rsplit(":", 1) for e in effects) for cause, *effects in (line.split("\t") for line in text.splitlines() if not line.startswith("#"))}
    assert "cavity" in rows["sugar"] and "thirst" in rows["no water"] and all(0 < int(w) <= 100 for effects in rows.values() for w in effects.values())


# ---- how words sound


@pytest.mark.parametrize("sounds, end", [("F L OW1", "OW"), ("M EH1 M ER0 IY0", "EH M ER IY"), ("AH0 M AH0 N", "AH N"), ("B EH1 D R UW2 M", "EH D R UW M")])
def test_a_rhyme_is_what_is_said_from_the_loudest_vowel_on(sounds, end):
    assert build_sounds.rhyme(sounds.split()) == end


def test_the_table_of_sounds_has_the_words_of_the_memory_and_the_notice(tmp_path, world_file, monkeypatch):
    (tmp_path / "dict").write_text("glow G L OW1\nglow(2) G L AO1\nnightmare N AY1 T M EH2 R # said so\nxylem Z AY1 L AH0 M\nhuge HH Y UW1 JH\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["build_sounds.py", str(tmp_path / "dict"), str(world_file), str(tmp_path / "out")])
    build_sounds.main()
    text = (tmp_path / "out").read_text(encoding="utf-8")
    assert "Carnegie Mellon University" in text and [r for r in text.splitlines() if not r.startswith("#")] == ["glow\t1\tOW", "huge\t1\tUW JH", "nightmare\t2\tAY T M EH R"]


# ---- which doodles


def test_only_recognised_doodles_that_are_neither_bare_nor_scribbled_are_looked_at(tmp_path):
    def doodle(recognized, *points):
        return json.dumps({"recognized": recognized, "drawing": [[list(range(n)), list(range(n))] for n in points]})

    rows = [*(doodle(True, n, n) for n in range(3, 43)), doodle(True, 200, 200), doodle(False, 25, 25), doodle(True, 50), doodle(True, *[2] * 25)]
    (tmp_path / "hot_dog.ndjson").write_text("\n".join([*rows, "{cut off"]), encoding="utf-8")
    some = choose_doodles.candidates("hot dog", tmp_path, random.Random(0))
    assert sorted(sum(map(len, d)) for d in some) == list(range(46, 85, 2)) and some[0][0][:2] == [(0, 0), (1, 1)]


def test_a_doodle_is_shown_as_large_as_the_picture_allows():
    pytest.importorskip("PIL")
    image = choose_doodles.picture([[(100, 100), (120, 100), (120, 110)]])
    dark = np.argwhere(image < 0.5)
    assert image.shape == (choose_doodles.SHOWN,) * 2 and dark[:, 1].min() <= choose_doodles.RIM + 1 and dark[:, 1].max() >= choose_doodles.SHOWN - choose_doodles.RIM - 2
    assert abs(dark[:, 0].mean() + dark[:, 0].min() - choose_doodles.SHOWN) > 1 and dark[:, 0].max() - dark[:, 0].min() < 0.6 * choose_doodles.SHOWN


def test_the_table_of_doodles_has_so_many_of_every_thing_and_says_whose_they_are():
    path, count = REPO / "brain/data/creative/doodles.tsv", {}
    text = path.read_text(encoding="utf-8")
    assert "Creative Commons Attribution 4.0" in text and "Google" in text
    for row in text.splitlines():
        if not row.startswith("#"):
            count[row.split("\t")[0]] = count.get(row.split("\t")[0], 0) + 1
    assert list(count) == list(choose_doodles.THINGS) and set(count.values()) == {choose_doodles.KEPT}


# ---- what speaks for sense and worth


@pytest.fixture
def folder(tmp_path, world_file, monkeypatch):
    """Phrases of the small memory about its own cues, and the lists for the raters."""
    cues = {"so": "huge", "next": "When I opened my closet...;When the cat slept...", "whatif": "sleep;beds", "ask": "umbrella;teapot", "why": "The bed is wet.;The moon looks bigger.",
            "improve": "umbrella;bicycle;Develop ideas to reduce litter in parks.", "poem": "love", "story": "cat-honey-steal bed-moon-open"}
    monkeypatch.setattr(learn_frames, "CUES", cues)
    monkeypatch.setattr(learn_frames, "MORE", cues)
    learn_frames.ask_all(Memory(world_file), tmp_path / "frames", 200)
    learn_frames.lists(tmp_path / "frames", 40)
    return tmp_path / "frames"


def test_every_kind_has_cues_of_its_own_that_no_test_asks_about():
    import cr_kinds

    assert set(learn_frames.CUES) == set(learn_frames.MORE) == set(MAKERS) and all(len(learn_frames.cues(kind)) >= 12 for kind in MAKERS)
    assert all(set(learn_frames.cues(kind)).isdisjoint(learn_frames.cues(kind, learn_frames.MORE)) for kind in MAKERS)
    if not (cr_kinds.cr_data.SRC / "muce_test.jsonl.gz").exists():
        pytest.skip("needs the people's answers")
    asked = {q.lower().strip(" .?") for kind in ("things that are so", "how it goes on", "what if", "questions", "why", "designs", "stories", "poems") for part in (False, True) for q in cr_kinds.questions(kind, part)}
    assert not {c.lower().strip(" .?") for kind in MAKERS for of in (learn_frames.CUES, learn_frames.MORE) for c in learn_frames.cues(kind, of)} & asked


def test_a_cue_that_was_taken_out_counts_no_more(folder, monkeypatch):
    path = folder / "sense.one.json"
    path.write_text(json.dumps([[*a, 1.0] for a in json.loads((folder / "sense.json").read_text())]))
    before = {r["cue"] for r, _, _ in learn_frames.rows("why", folder, "sense")}
    for name in ("CUES", "MORE"):
        monkeypatch.setitem(getattr(learn_frames, name), "why", "The bed is wet.;The bed sings.")
    assert before == {"The bed is wet.", "The moon looks bigger."} and {r["cue"] for r, _, _ in learn_frames.rows("why", folder, "sense")} == {"The bed is wet."}


def test_the_questions_the_engine_was_built_by_are_practiced_on_and_no_others(tmp_path, world_file, monkeypatch):
    def questions(name, confirm):
        assert not confirm, "the other part is read once"
        return {"why": ["The bed is wet at night."], "poems": ["choice", "love"]}.get(name, [])

    monkeypatch.setattr(learn_frames.cr_kinds, "questions", questions)
    learn_frames.ask_all(Memory(world_file), tmp_path / "built", 40, {"why": ()}, test=True)
    learn_frames.lists(tmp_path / "built", 40)
    assert {r["cue"] for r in json.loads((tmp_path / "built" / "why.json").read_text())} == {"The bed is wet at night."} and learn_frames.built("poem") == ["love"]
    (tmp_path / "built" / "sense.one.json").write_text(json.dumps([[*a, 1.0] for a in json.loads((tmp_path / "built" / "sense.json").read_text())]))
    assert learn_frames.rows("why", tmp_path / "built", "sense")


def test_without_the_data_of_the_test_there_is_nothing_to_practice_on(monkeypatch):
    def questions(name, confirm):
        raise FileNotFoundError

    monkeypatch.setattr(learn_frames.cr_kinds, "questions", questions)
    assert learn_frames.built("whatif") == []


def test_a_yes_begins_where_a_model_tells_good_from_spoilt_and_who_cannot_tell_does_not_teach(folder, monkeypatch):
    monkeypatch.setattr(learn_frames, "CUT", {"mild": {"why": 2.0}, "blind": {"why": None}})
    for judge in ("mild", "blind", "fair"):
        (folder / f"sense.{judge}.json").write_text(json.dumps([[*a, 2.0] for a in json.loads((folder / "sense.json").read_text())]))
    said = {kind: {judge: y for _, y, judge in learn_frames.rows(kind, folder, "sense")} for kind in ("why", "poem")}
    assert said["why"] == {"mild": 0.5, "fair": pytest.approx(soft(2.0))} and said["poem"] == dict.fromkeys(("mild", "blind", "fair"), pytest.approx(soft(2.0)))


def test_what_the_engine_says_itself_is_asked_about_too(tmp_path, world_file, monkeypatch):
    """With weights that let everything pass, up to so many answers to every one of the other cues."""
    from brain.calc.creative import phrases

    monkeypatch.setattr(phrases, "WEIGHTS", {(kind, what): {"": 2.0} for kind in MAKERS for what in ("sense", "worth")})
    monkeypatch.setattr(learn_frames, "MORE", {**learn_frames.MORE, "whatif": "sleep;beds"})
    learn_frames.ask_all(Memory(world_file), tmp_path / "said", 12, {"whatif": ()}, itself=True)
    rows = json.loads((tmp_path / "said" / "whatif.json").read_text())
    assert {r["cue"] for r in rows} == {"sleep", "beds"} and 6 <= len(rows) <= 12 and all(set(r) == {"cue", "text", "way", "strong", "clues"} for r in rows)


def test_a_frame_that_names_nothing_of_the_question_would_be_said_to_every_other(world_file, monkeypatch):
    """Of what the question speaks of the words do not count: "wash the bed" and "wash the kite" are the same said twice, and what goes with one thing only is not."""
    from brain.calc.creative.phrases import Made

    says = lambda memory, cue, rng: [Made("nobody would mind", "any", (), 1.0), Made(f"wash the {cue}", "of it", (), 1.0), Made({"bed": "sleep", "kite": "fly", "tent": "camp"}[cue], "its own", (), 1.0)]
    for name, cues in (("CUES", "bed;kite"), ("MORE", "tent")):
        monkeypatch.setitem(getattr(learn_frames, name), "ask", cues)
    monkeypatch.setitem(learn_frames.MAKERS, "ask", says)
    monkeypatch.setattr(learn_frames, "question", lambda kind, cue, way: ("questions", cue))
    assert learn_frames.anywhere(Memory(world_file), "ask") == {"any": 1.0, "its own": 0.0, "of it": 1.0}


def test_new_frames_can_be_asked_about_alone(tmp_path, world_file):
    learn_frames.ask_all(Memory(world_file), tmp_path / "new", 40, {"next": ("voice", "swapped")})
    learn_frames.lists(tmp_path / "new", 40)
    assert {r["way"] for r in json.loads((tmp_path / "new" / "next.json").read_text())} == {"voice", "swapped"}
    assert {a[0] for a in json.loads((tmp_path / "new" / "sense.json").read_text())} == {"how it goes on"}


def test_the_phrases_for_the_raters_come_with_their_frame_and_clues(folder):
    asked = [tuple(a) for a in json.loads((folder / "sense.json").read_text())]
    assert ("what if", "What would be the result if there were no more sleep?") in {a[:2] for a in asked}
    assert {a[0] for a in asked} >= {"questions", "designs", "things made better", "stories"}
    rows = json.loads((folder / "ask.json").read_text())
    assert rows and all(r["way"] and r["strong"] > 0 for r in rows) and any(r["clues"] for r in rows)
    original = json.loads((folder / "original.json").read_text())
    better = [q for kind, q, _ in original if kind == "things made better"]
    assert better and all("change a" in q for q in better)


def test_where_purposes_lie_is_learned_from_those_that_were_practiced_on(world_file):
    memory, purposes = Memory(world_file), ["Reduce litter in parks.", "Protect elephants.", "Clean the closet.", "Help the king."]
    lies = learn_frames.directions(memory, purposes)
    assert ("purposes", "middle") in lies and 1 <= len(lies) - 1 <= 3 and learn_frames.directions(memory, []) == {}
    at = np.array([[v for c, v in learn_frames.placed(memory, p, lies).items() if c != "help"] for p in purposes])
    assert abs(at.sum(axis=0)).max() < 1e-6 and (np.ptp(at, axis=0) > 0).all()  # they lie around their middle
    rows = [({"way": way, "cue": purposes[3], "clues": {"fit": 0.5, "lies 1": 9.0, "lies 77": 9.0}}, 0.7, "one") for way in ("goal robot", "with")]
    told, thing = (r for r, _, _ in learn_frames.told_apart(memory, rows, lies))
    assert told["clues"] == {"fit": 0.5} | learn_frames.placed(memory, purposes[3], lies) and told["clues"]["help"] == 1.0 and thing is rows[1][0]


def test_a_frame_that_makes_no_sense_is_learned_as_that(folder, world_file, capsys):
    asked, rng = json.loads((folder / "sense.json").read_text()), random.Random(0)
    way = {(r["cue"], r["text"]): r["way"] for r in json.loads((folder / "ask.json").read_text())}
    bad = max(set(way.values()), key=list(way.values()).count)
    told = [[k, q, a, -3.0 if k == "questions" and way[q, a] == bad else 3.0 + rng.random()] for k, q, a in asked]
    (folder / "sense.small.json").write_text(json.dumps(told))
    (folder / "original.published.json").write_text(json.dumps([[*a, 1 + 4 * (len(a[2]) > 40)] for a in json.loads((folder / "original.json").read_text())]))
    learned = {(kind, what, clue): w for kind, what, clue, w in learn_frames.learn(Memory(world_file), folder)[0]}
    others = [w for (kind, what, clue), w in learned.items() if (kind, what) == ("ask", "sense") and clue.startswith("=") and clue != f"={bad}"]
    assert learned["ask", "sense", f"={bad}"] < min(others) and "ask     sense" in capsys.readouterr().out


def test_a_meaning_that_makes_no_sense_wherever_it_comes_up_is_learned_as_a_taste(folder, world_file):
    """What is said of animals makes no sense, and whatever else is said does."""
    memory = Memory(world_file)
    likes = lambda taste, word: sum(x * y for x, y in zip(taste, memory.vector(memory.ids[word])))
    beastly = lambda q, a: any(v[4] > 0.9 for v in phrases.meanings(memory, a, phrases.words_of(q)))
    asked = json.loads((folder / "sense.json").read_text())
    (folder / "sense.homely.json").write_text(json.dumps([[k, q, a, -3.0 if beastly(q, a) else 3.0] for k, q, a in asked]))
    (folder / "original.published.json").write_text(json.dumps([[*a, 1 + len(a[2]) % 4] for a in json.loads((folder / "original.json").read_text())]))
    tastes = {(kind, what): of for kind, what, of in learn_frames.learn(memory, folder)[1]}
    assert {(kind, what) for kind, what in tastes if kind != "purposes"} == {(kind, what) for kind in learn_frames.CUES for what in ("sense", "worth")} and {len(of) for of in tastes.values()} == {5}
    assert [what for kind, what in tastes if kind == "purposes"] == ["middle"]  # with a single purpose there is nothing to tell apart
    for kind in ("so", "next", "whatif", "why"):
        assert max(likes(tastes[kind, "sense"], w) for w in ("cat", "elephant", "whale")) < min(likes(tastes[kind, "sense"], w) for w in ("umbrella", "bicycle", "bed", "teapot")) - 1


def test_every_judge_of_originality_counts_alike_whatever_its_scale(folder):
    asked = json.loads((folder / "original.json").read_text())
    wide = [[*a, float(len(a[2]) % 5 + 1)] for a in asked]
    (folder / "original.wide.json").write_text(json.dumps(wide))
    one = learn_frames.rows("ask", folder, "worth")
    (folder / "original.narrow.json").write_text(json.dumps([[*a, 2.5 + x / 100] for *a, x in wide]))
    both = {judge: [y for _, y, j in learn_frames.rows("ask", folder, "worth") if j == judge] for judge in ("wide", "narrow")}
    assert one and both["narrow"] == pytest.approx(both["wide"]) and both["wide"] == [y for _, y, _ in one]
    assert min(both["wide"]) < 0.5 < max(both["wide"])


def test_a_phrase_is_original_that_is_more_so_than_what_people_say_on_the_mean(folder, monkeypatch):
    """Where people's own answers were marked by the same judge. Without that a phrase is held against the others."""
    asked = json.loads((folder / "original.json").read_text())
    (folder / "original.wide.json").write_text(json.dumps([[*a, 3.0 + len(a[2]) % 3] for a in asked]))
    share = lambda: {round(y, 6) for _, y, _ in learn_frames.rows("ask", folder, "worth")}
    assert min(share()) < 0.5 < max(share())
    monkeypatch.setitem(learn_frames.PEOPLE, "wide", {"ask": 3.0})
    assert min(share()) == 0.5
    monkeypatch.setitem(learn_frames.PEOPLE, "wide", {"so": 3.0})
    assert min(share()) < 0.5


def test_a_strict_judge_that_marks_only_some_frames_does_not_make_these_look_bad(folder):
    asked = [a for a in json.loads((folder / "sense.json").read_text()) if a[0] == "questions"]
    way = {(r["cue"], r["text"]): r["way"] for r in json.loads((folder / "ask.json").read_text())}
    ways = sorted(set(way.values()))
    (folder / "sense.mild.json").write_text(json.dumps([[*a, 2.0] for a in asked]))
    (folder / "sense.strict.json").write_text(json.dumps([[*a, -2.0] for a in asked if way[a[1], a[2]] in ways[:2]]))
    some = learn_frames.rows("ask", folder, "sense")
    names = learn_frames.columns(some)
    learned = dict(zip(names, learn_frames.fit(learn_frames.table(some, list(names)), np.array([y for _, y, _ in some]), np.array(list(names.values())))))
    assert learned["@mild"] == pytest.approx(-learned["@strict"], rel=1e-3) and learned["@mild"] > 1.5
    assert abs(learned[f"={ways[0]}"] - learned[f"={ways[-1]}"]) < 0.5


def test_weights_come_nearest_to_the_marks_and_cost_what_they_cost():
    x = np.array([[1.0, 0], [1, 1]] * 50)
    free, dear = (learn_frames.fit(x, np.array([0.2, 0.8] * 50), np.array([1e-6, cost])) for cost in (1e-6, 100.0))
    soft = lambda z: 1 / (1 + math.exp(-z))
    assert soft(free[0]) == pytest.approx(0.2, abs=1e-3) and soft(free.sum()) == pytest.approx(0.8, abs=1e-3) and 0 < dear[1] < 0.5 * free[1]


def test_what_was_learned_is_read_again(tmp_path):
    (tmp_path / "frames.tsv").write_text("# a note\nask\tsense\t\t0.500\nask\tsense\t=why\t-2.000\nask\tworth\tnear\t1.500\n", encoding="utf-8")
    assert phrases.learned(tmp_path / "frames.tsv") == {("ask", "sense"): {"": 0.5, "=why": -2.0}, ("ask", "worth"): {"near": 1.5}} and phrases.learned(tmp_path / "none.tsv") == {}
