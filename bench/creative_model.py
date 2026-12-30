"""A small open language model beside the engine: the fourteenth round of docs/bench/creativity_criteria.md.

    python bench/creative_model.py MODEL.gguf            asks it everything and measures, to runs/creative/model_<name>.json
    python bench/creative_model.py MODEL.gguf raters     some of it
    python bench/creative_model.py gemma-4-E4B           measures by the answers that are there already
    python bench/creative_model.py MODEL.gguf --check         does it go with people's marks for use? to runs/creative/raters.json
    python bench/creative_model.py MODEL.gguf --list unmet    marks a blind list of bench/blind_rating.py, as one more rater

The engine asks no language model. Here one is asked about the engine, and it stands in the engine's place:

* raters: do the ideas of the last blind list work? Two larger language models had said so (B1 of the eleventh round).
* people: do its marks for use go with people's, over all things that people named for fifteen objects?
* judge: its own marks take the place of the engine's judge, for everything that simulated people weigh for these objects. A judge
  that learns from its marks can hardly do better. Do simulated people and the thinker come closer to people?
* named: does it know what people come up with?
* taker: it takes the test itself, as two hundred people, and is held against groups of people as simulated people are.

Asking needs llama-cpp-python and numpy, measuring needs numpy. What the model said stays in .cache/creative/test/model.
"""

import argparse
import collections
import json
import random
import re
import statistics
import sys
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from itertools import accumulate, groupby, zip_longest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

import blind_rating
import cr_fresh
import creative_alike as alike
import creative_fair as fair
import creative_useful as useful
from creative_crowd import LARGE, MINUTE, Things, counted, naming, top, twice
from run_creative import CROWD, OUT, correlation, memory, rounded, spread, under_curve

import cr_data
from creative_answers import singular

from brain.calc.creative import uses
from brain.calc.creative.people import person
from brain.calc.creative.think import TASTE, Task, think

LIST = "rating_unasked_again.json"  # the last blind list
TEST = "This is about the alternative uses test: "
IDEA = 'An idea is a thing the object is used as or turned into: "table, paintbrush" means to use the table as a paintbrush. '
YES, FIVE = ("Yes", "No"), tuple("12345")
ASKED = {  # what it is asked about an object and an idea, and what it may answer
    "works": (TEST + "people are given an everyday object and name uses for it. " + IDEA + "Say Yes if the object could really be used that way (makeshift is fine, "
              "one or several of the object, cutting or tying is fine). Say No if it could not serve that way in any sensible manner or if it is not a use at all. "
              "Answer with Yes or No only.\n\nObject: {}\nIdea: {}\nCould it really be used that way?", YES),  # the words the two raters had been given
    "useful": ("People were asked for uses that an everyday object could be put to besides its own. Say how useful an idea is to somebody who has the object at hand: "
               "1 = no use at all, 2 = hardly useful, 3 = it can be used this way, 4 = useful, 5 = very useful. Answer with the number only.\n\nObject: {}\nNew use: {}\n"
               "How useful, 1 to 5?", FIVE),
    "named": (TEST + "a hundred people are given an everyday object, and each of them names a few uses for it. " + IDEA + "Say Yes if you expect that somebody among the "
              "hundred people names the idea for the object. Say No if you expect that nobody does. Answer with Yes or No only.\n\nObject: {}\nIdea: {}", YES),
}
WORKS, _ = ASKED["works"]
ASKED["works, the idea last"] = WORKS.replace("Object: {}\nIdea: {}\nCould it really be used that way?", "Object: {}\nCould it really be used this way? Idea: {}"), YES  # several times as fast
TAKES = (  # asked for "a few words" it writes "artistic sculpture base", and the bench reads a base
    "You take part in a study on creative thinking. You see the name of an everyday object. Write down different uses for it besides its usual one, as they come to "
    "your mind. Name what you would use it as, in one or two plain words. One use on each line, no numbers and nothing else.\n\nObject: {}\nHow many uses: {}\n"
    "Answer as this person would: {} years old, {}."
)
WORK = (
    "nurse,student of history,bus driver,cook,school teacher,carpenter,shop assistant,accountant,farmer,librarian,mechanic,office clerk,painter,student of biology,"
    "police officer,waiter,engineer,gardener,cleaner,musician,student of economics,plumber,retired postman,hairdresser,programmer,secretary,student of psychology,"
    "builder,journalist,parent at home,lawyer,electrician,fitness trainer,baker,photographer,truck driver,student of law,pharmacist,tailor,receptionist"
).split(",")
TAKERS, MOST = 200, 12  # people it stands for, and uses it is asked for at most
SURE = 12.0  # log odds beyond that say no more
ROOM = 1000  # tokens it reads at once
ONCE = 1024  # what a batch holds
FEW = 0.15  # a rater who says yes or no to fewer lines than that does not tell them apart by a yes
SOME = 60  # of the things people named for an object, to check a rater
OFTEN = 5  # sets of answers in which a thing has to be named to tell how useful it is whatever the object
KINDS = {  # chosen by hand, after a look at what people find least useful
    "what one puts on": frozenset("hat shoe costume dress headband necklace bracelet earring belt tie clothing jewelry glove".split()),
    "what gives light": frozenset("lamp candle lampshade light".split()),
}
COMMON = "in common with people, as a part of what half of them have"
Pair = tuple[str, str]  # an object and a thing
mean = statistics.fmean


# ---- asking


def shared(texts: Sequence[Sequence[int]]) -> int:
    """How many tokens all begin with, one less than the shortest has at most."""
    return next((n for n, column in enumerate(zip(*texts)) if len(set(column)) > 1), min(map(len, texts)) - 1) if len(texts) > 1 else len(texts[0]) - 1


class Model:
    """Asks many things side by side. What they all begin with is read once."""

    def __init__(self, path: Path, width: int = 16) -> None:
        import llama_cpp
        from llama_cpp.llama_chat_format import Jinja2ChatFormatter

        self.c, self.width, self.held = llama_cpp, width, []
        self.whole = llama_cpp.Llama(str(path), n_ctx=64, verbose=False)
        room = llama_cpp.llama_context_default_params()
        room.n_ctx, room.n_batch, room.n_ubatch, room.n_seq_max, room.n_threads, room.n_threads_batch = 6144, ONCE, 512, width + 1, 4, 4
        room.kv_unified = room.swa_full = True
        self.context = llama_cpp.llama_init_from_model(self.whole._model.model, room)
        self.memory, self.batch, self.words = llama_cpp.llama_get_memory(self.context), llama_cpp.llama_batch_init(ONCE, 0, 1), self.whole.n_vocab()
        spelled = lambda token: self.whole.detokenize([token], special=True).decode(errors="ignore")
        ends = {"eos_token": spelled(self.whole.token_eos()), "bos_token": spelled(self.whole.token_bos())}
        self.form = Jinja2ChatFormatter(template=self.whole.metadata["tokenizer.chat_template"], **ends)

    def tokens(self, text: str) -> list[int]:
        return self.whole.tokenize(self.form(messages=[{"role": "user", "content": text}], enable_thinking=False).prompt.encode(), add_bos=False, special=True)

    def read(self, items: Sequence[tuple[int, int, int, bool]]) -> None:
        """Every item is a token, its place, whose it is, and whether one wants to know what comes next."""
        self.batch.n_tokens = len(items)
        for i, (token, place, whose, wanted) in enumerate(items):
            self.batch.token[i], self.batch.pos[i], self.batch.n_seq_id[i], self.batch.seq_id[i][0], self.batch.logits[i] = token, place, 1, whose, wanted
        if self.c.llama_decode(self.context, self.batch):
            raise RuntimeError("the model could not read this")

    def begin(self, start: Sequence[int]) -> None:
        """What comes after begins with this."""
        same = next((n for n, (a, b) in enumerate(zip_longest(self.held, start)) if a != b), len(start))
        self.c.llama_memory_seq_rm(self.memory, 0, same, -1)
        if start[same:]:
            self.read([(t, n, 0, False) for n, t in enumerate(start[same:], same)])
        self.held = list(start)

    def after(self, item: int) -> np.ndarray:
        """How strongly it expects every token after the item."""
        return np.ctypeslib.as_array(self.c.llama_get_logits_ith(self.context, item), shape=(self.words,)).astype(float)

    def forget(self, whose: int) -> None:
        self.c.llama_memory_seq_rm(self.memory, whose, -1, -1)

    def marks(self, question: str, pairs: Sequence[Pair]) -> list[list[float]]:
        """How strongly it expects each of the possible answers."""
        text, answers = ASKED[question]
        first = [self.whole.tokenize(a.encode(), add_bos=False, special=True)[0] for a in answers]
        out: dict[Pair, list[float]] = {}
        for _, group in groupby(sorted(set(pairs)), key=lambda pair: pair[0]):
            asked = [(pair, self.tokens(text.format(*pair))) for pair in group]
            start = shared([t for _, t in asked])
            self.begin(asked[0][1][:start])
            while asked:  # as many side by side as it can read at once
                many = max(1, sum(so_far <= ROOM for so_far in accumulate(len(t) - start for _, t in asked[: self.width])))
                part, asked, items, last = asked[:many], asked[many:], [], []
                for whose, (_, tokens) in enumerate(part, 1):
                    self.c.llama_memory_seq_cp(self.memory, 0, whose, -1, -1)
                    items += [(t, place, whose, place == len(tokens) - 1) for place, t in enumerate(tokens[start:], start)]
                    last.append(len(items) - 1)
                self.read(items)
                for whose, ((pair, _), item) in enumerate(zip(part, last), 1):
                    out[pair] = [round(float(x), 3) for x in self.after(item)[first]]
                    self.forget(whose)
        return [out[pair] for pair in pairs]

    def writes(self, texts: Sequence[str], lines: Sequence[int], rng: np.random.Generator, heat: float = 1.0) -> list[str]:
        """What it writes, so many lines at most. Every word is drawn as likely as it expects it, or, with less heat, the likelier ones more often."""
        asked = [self.tokens(t) for t in texts]
        start = shared(asked)
        self.begin(asked[0][:start])
        end = {self.whole.token_eos(), *(t[0] for word in ("<turn|>", "</s>") if len(t := self.whole.tokenize(word.encode(), add_bos=False, special=True)) == 1)}
        out, waiting, free = [""] * len(texts), list(range(len(texts)))[::-1], list(range(1, self.width + 1))
        live: dict[int, tuple[int, list[int]]] = {}  # whose turn: which text, and what it wrote
        while waiting or live:
            items, last = [], {}
            for whose, (n, wrote) in live.items():
                last[whose] = len(items)
                items.append((wrote[-1], len(asked[n]) + len(wrote) - 1, whose, True))
            while waiting and free and len(items) + len(asked[waiting[-1]]) - start <= ONCE:
                n, whose = waiting.pop(), free.pop()
                self.c.llama_memory_seq_cp(self.memory, 0, whose, -1, -1)
                items += [(t, place, whose, place == len(asked[n]) - 1) for place, t in enumerate(asked[n][start:], start)]
                live[whose], last[whose] = (n, []), len(items) - 1
            self.read(items)
            for whose, item in last.items():
                (n, wrote), expects = live[whose], self.after(item)
                near = np.flatnonzero(expects > expects.max() - 20)
                chance = np.exp((expects[near] - expects.max()) / heat)
                token = int(rng.choice(near, p=chance / chance.sum()))
                text = self.whole.detokenize(wrote).decode(errors="ignore")
                if token in end or text.count("\n") >= lines[n] or len(wrote) > 14 * lines[n]:
                    out[n] = text
                    self.forget(whose)
                    del live[whose]
                    free.append(whose)
                else:
                    wrote.append(token)
        return out


# ---- what it is asked


def weighed(object: str) -> list[str]:
    """Everything that 300 simulated people weigh when each says four ideas, said or not."""
    m, out = memory(), set()
    o = m.find(object)
    task = Task(
        uses.fields(m, o), lambda t: uses.worth(m, o, t), lambda a, b: uses.like(m, a, b), lambda t: m.out("assoc", t), lambda t: uses.works(m, o, t),
        TASTE, uses.PULL, uses.OFTEN, dry=True,
    )
    for n in range(CROWD):
        rng = random.Random(f"crowd {object} {n}")
        out |= {m.texts[f.word] for f in think(task, person(rng), 10 * MINUTE, rng, 4)}
    return sorted(out)


def listed() -> list[list]:
    """The lines of the last blind list: object, thing, who said it, and what each of the two raters said."""
    return json.loads((OUT / LIST).read_text(encoding="utf-8"))["marks"]


def things_people_named() -> dict[useful.Cell, useful.Named]:
    """The things people named for the fifteen objects, with their marks for use."""
    return {cell: useful.by_thing(given) for cell, given in (useful.answers(False) | useful.answers(True)).items()}


def takers(object: str) -> list[tuple[int, str]]:
    """How many uses each of two hundred people is asked for, as many as somebody named, and what it is told."""
    m, rng = memory(), random.Random(f"taker {object}")
    each = collections.Counter((group, x.person) for group, x in alike.told() if cr_fresh.called(x.object, m) == object)
    many = sorted(min(MOST, n) for n in each.values())
    return [(k := rng.choice(many), TAKES.format(object, k, rng.randint(18, 70), rng.choice(WORK))) for _ in range(TAKERS)]


def questions(pool) -> dict[str, tuple[str, list[Pair]]]:
    """By part the question and the pairs."""
    things = sorted({(object, memory().texts[t]) for (_, object), named in things_people_named().items() for t in named})
    objects = sorted({object for object, _ in things})
    minds = [(o, t) for o, ts in zip(objects, pool.map(weighed, objects)) for t in ts]
    return {
        "raters": ("works", lines := [(o, t) for o, t, *_ in listed()]), "raters, how useful": ("useful", lines),
        "people": ("useful", things), "people, in the raters' words": ("works", things),
        "judge": ("works", minds), "judge, how useful": ("useful", minds), "named": ("named", [(o, t) for o, t in minds if o in alike.FIRST]),
    }


def answers(name: str, path: Path | None, parts: Iterable[str]) -> dict[str, dict]:
    """What the model said, asked where nothing is there yet."""
    folder = cr_data.SRC / "model"
    folder.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        asks = questions(pool) | {"taker": (None, alike.FIRST)}
    model, out = None, {}
    for part, (question, about) in asks.items():
        if part.partition(",")[0] not in parts:
            continue
        file = folder / f"{name} {part}.json"
        got = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {"asked": None}
        if got["asked"] != (asked := [list(x) if question else x for x in about]):
            if path is None:
                raise SystemExit(f"nothing is there of {name} on {part}: name the model's file")
            model, began = model or Model(path), time.time()
            if question:
                said = model.marks(question, about)
            else:
                said = {o: model.writes([text for _, text in ks], [k for k, _ in ks], np.random.default_rng(n)) for n, o in enumerate(about) if (ks := takers(o))}
            file.write_text(json.dumps({"asked": asked, "said": said}, ensure_ascii=False), encoding="utf-8")
            print(f"asked {part}: {len(about)} in {time.time() - began:.0f} s", flush=True)
            got = {"said": said}
        out[part] = got["said"] if question is None else dict(zip(about, got["said"]))
    return out


def rate(model: Model, name: str, part: str) -> None:
    """Goes through a blind list as the two larger raters did. The second of its marks is how sure it is, in odds. One that says the
    same of nearly all lines tells nothing apart, so for it a line works when it is surer of it than of half of them. It may be surer
    of most of them than SURE, so here nothing is cut off."""
    place = blind_rating.folder(part)
    lines = [line.split("\t") for line in (place / "list.tsv").read_text(encoding="utf-8").splitlines()]
    said = [yes - no for yes, no in model.marks("works", [(object, text) for _, object, text in lines])]
    share = mean(y > 0 for y in said)
    least = 0.0 if FEW <= share <= 1 - FEW else statistics.median(said)
    (place / f"rater_{name}.tsv").write_text("".join(f"{n}\t{int(y > least)}\t{y:.3f}\n" for (n, *_), y in zip(lines, said)), encoding="utf-8")
    print(f"{name} says yes to {share:.2f} of {len(said)} lines" + (", so it is read at its own middle" if least else ""))


def check(model: Model) -> dict:
    """Whether to listen to it as a rater: what it says in the raters' words of some of the things that people named for an object,
    does it go with how useful people found them?"""
    m, rng = memory(), random.Random("raters")
    where = {cell: {t: named[t] for t in rng.sample(sorted(named), min(SOME, len(named)))} for cell, named in things_people_named().items()}
    pairs = sorted({(object, m.texts[t]) for (_, object), named in where.items() for t in named})
    said = {pair: odds(mark) for pair, mark in zip(pairs, model.marks("works", pairs))}
    agrees = useful.measure_judge(where, {"it": lambda o, t, got: said[m.texts[o], m.texts[t]]})["W1 agreement with people about use"]
    return {"things": len(pairs), "says yes to": mean(y > 0 for y in said.values()), "goes with people's marks for use": agrees["it"], "the engine does": agrees["the engine"]}


# ---- what comes of it


def odds(mark: Sequence[float]) -> float:
    """For yes against no, a natural logarithm."""
    return max(-SURE, min(SURE, mark[0] - mark[1]))


def expected(mark: Sequence[float]) -> float:
    """The mark it would give on the mean."""
    chance = np.exp(np.array(mark) - max(mark))
    return float(chance @ range(1, len(mark) + 1) / chance.sum())


def measure_raters(said: Mapping[Pair, Sequence[float]], useful: Mapping[Pair, Sequence[float]]) -> dict:
    """Of every source the share of ideas it says yes to, beside what the two raters had said, and how useful it finds them."""
    lines = listed()
    yes = {pair: odds(mark) for pair, mark in said.items()}
    theirs = lambda k: [line[k][0] for line in lines]
    ours = [yes[o, t] for o, t, *_ in lines]
    both = {word: [y for y, a, b in zip(ours, theirs(3), theirs(4)) if a == b == wanted] for word, wanted in (("yes", 1), ("no", 0))}
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for (o, t, sources, a, b), y in zip(lines, ours):
        for source in dict.fromkeys(source for source, _ in sources):
            by[source][o].append((float(y > 0), (a[0] + b[0]) / 2, expected(useful[o, t])))
    share = lambda k: lambda groups: mean(x[k] for g in groups for x in g)
    interval = lambda rows, f: [f(rows), *spread(rows, f)]
    both_have = lambda source: [(ours_too, theirs_too) for o, theirs_too in by[source].items() if (ours_too := by["thinker"].get(o))]
    apart = lambda source, k: interval(both_have(source), lambda rows: share(k)([a for a, _ in rows]) - share(k)([b for _, b in rows]))
    return {
        "lines, says yes to": [len(lines), mean(float(y > 0) for y in ours)],
        "goes with the one rater, the other, the two with each other": [correlation(list(zip(ours, theirs(3)))), correlation(list(zip(ours, theirs(4)))), correlation(list(zip(theirs(3), theirs(4))))],
        "tells what both take from what both turn down": under_curve(both["yes"], both["no"]),
        **{name: {k: interval(list(rows.values()), share(n)) for k, rows in by.items()} for n, name in enumerate(("works, it says", "the two raters", "how useful, it says, 1 to 5"))},
        "the thinker minus": {k: {"it says": apart(k, 0), "the two raters": apart(k, 1)} for k in by if k != "thinker"},
    }


def standard(values: Sequence[float]) -> list[float]:
    middle, wide = mean(values), statistics.pstdev(values)
    return [(v - middle) / wide for v in values]


def whatever_the_object(judges: Mapping[str, Callable[[int, int], float]]) -> dict:
    """What was named for many sets of answers: is it more useful to people than what else was named there, and do the judges say so?"""
    m, place = memory(), collections.defaultdict(list)
    for (_, object), named in things_people_named().items():
        o = m.find(object)
        columns = [[mean(x.useful for x in got) for got in named.values()], *([judge(o, t) for t in named] for judge in judges.values())]
        for t, *row in zip(named, *map(standard, columns)):
            place[m.texts[t]].append(row)
    often = {t: [mean(column) for column in zip(*rows)] for t, rows in place.items() if len(rows) >= OFTEN}
    by = {"people": 0} | {name: n for n, name in enumerate(judges, 1)}
    return {
        "things": len(often), "agreement with people": {name: correlation([(row[0], row[n]) for row in often.values()]) for name, n in by.items() if n},
        **{kind: {name: mean(often[t][n] for t in which if t in often) for name, n in by.items()} for kind, which in KINDS.items() if often.keys() & which},
    }


def measure_people(marks: Mapping[Pair, Sequence[float]], words: Mapping[Pair, Sequence[float]]) -> dict:
    """As in W1 of the twelfth reading, over all fifteen objects."""
    m = memory()
    asked = {
        "the model, how useful": lambda o, t: expected(marks[m.texts[o], m.texts[t]]),
        "the model, in the raters' words": lambda o, t: odds(words[m.texts[o], m.texts[t]]),
    }
    within = useful.measure_judge(things_people_named(), {name: lambda o, t, got, judge=judge: judge(o, t) for name, judge in asked.items()})
    return within["W1 agreement with people about use"] | {"whatever the object": whatever_the_object({"the engine": lambda o, t: uses.odds(m, o, t), **asked})}


def weights(rows: np.ndarray, share: np.ndarray) -> np.ndarray:
    """Logistic regression: how much each column says for a yes, and last what is added."""
    x = np.c_[rows, np.ones(len(rows))]
    w = np.zeros(x.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-x @ w))
        w += np.linalg.solve(x.T @ (x * (p * (1 - p) + 1e-6)[:, None]) + 1e-3 * np.eye(len(w)), x.T @ (share - p) - 1e-3 * w)
    return w


def in_common(lists: Mapping[str, Sequence[int]]) -> list:
    """How much of what people say for an object, and not for others, is in a list for it, as a part of what half of the people cover of
    the other half: the measure of U2, over all answers there are to these objects."""
    pairs = []
    for part in ("eleventh", "tenth", "left", "unread", "fresh", "confirming"):
        named = naming(part)
        cells = [c for c in counted(part) if c[1] in lists and len(named[c]) >= LARGE and fair.beside(c, named)]
        pairs += fair.halves({c: lists[c[1]] for c in cells}, named, cells) if cells else []
    return [fair.reached(pairs), len(pairs)]


def closer(pool) -> dict:
    """What simulated people and the thinker have in common with people, for the fifteen objects."""
    given = useful.answers(False) | useful.answers(True)
    where = {cell: useful.by_thing(theirs) for cell, theirs in given.items()}
    objects = sorted({o for _, o in where})
    groups = alike.measure(pool, alike.READ + alike.UNREAD)
    picks, own = useful.measure_picks(pool, where, given), useful.measure_own(pool, where, given)
    return {
        COMMON: in_common(dict(zip(objects, map(top, pool.map(fair.crowd, objects))))),
        "simulated people, off the mean of groups of people": {k: groups[k]["beside people"]["simulated people"] for k in alike.MEASURES},
        "one more group of people": {k: groups[k]["one more group of people"][1] for k in alike.MEASURES},
        "of what people named the thinker's picks are good": picks["good"]["the thinker"],
        "its own ideas are good more often than what people named": own["W3 good more often than what people named"],
    }


def measure_judge(said: Mapping[str, Mapping[Pair, Sequence[float]]]) -> dict:
    """The engine as it is, and with what the model says in its judge's place: by each of the two questions the model alone and both
    together, weighed as the two raters' marks of the blind list want it."""
    m, engine = memory(), uses.guessed
    at = lambda pair: (m.find(pair[0]), m.ids[pair[1]])
    theirs = np.array([(a[0] + b[0]) / 2 for *_, a, b in listed()])
    ways, out = {"the engine": ((1.0, 0.0, 0.0), {})}, {}
    for question, number in {"": odds, ", how useful": lambda mark: expected(mark) - 3}.items():
        rows = np.array([(engine(m, *at((o, t))), number(said["raters" + question][o, t])) for o, t, *_ in listed()])
        direct = {at(pair): number(mark) for pair, mark in said["judge" + question].items()}
        ways["both" + question], ways["the model alone" + question] = (weights(rows, theirs), direct), ((0.0, *weights(rows[:, 1:], theirs)), direct)
    for name, ((a, b, c), direct) in ways.items():
        uses.guessed = lambda memory, o, t: a * engine(memory, o, t) + b * direct[o, t] + c if (o, t) in direct else engine(memory, o, t)
        uses.works.cache_clear()
        with ProcessPoolExecutor(4) as pool:
            out[name] = {"weights": [float(a), float(b), float(c)], **closer(pool)}
    uses.guessed = engine
    uses.works.cache_clear()
    return out


def measure_named(said: Mapping[Pair, Sequence[float]]) -> dict:
    """Over what simulated people weigh for the first four objects: is what people named told from the rest?"""
    m, out = memory(), collections.defaultdict(dict)
    for object in alike.FIRST:
        told = collections.Counter(things[0] for by in alike.groups()[object].values() for theirs in by.values() for things in theirs)
        crowd, whole = fair.crowd(object), sum(told.values())
        things = [m.ids[t] for o, t in said if o == object]
        for name, how in {"the model": lambda t: odds(said[object, m.texts[t]]), "the engine, how many simulated people say it": lambda t: crowd[t]}.items():
            for least, word in ((0.0, "named at all"), (0.005, "named in one of 200 answers")):
                yes = [told[t] > 0 and told[t] >= least * whole for t in things]
                out[f"{name}: {word}"][object] = under_curve([how(t) for t, y in zip(things, yes) if y], [how(t) for t, y in zip(things, yes) if not y])
    return {k: {"mean": mean(v.values()), **v} for k, v in out.items()}


def every_thing(answer: str, object: str) -> Things:
    """Whatever a word of the answer names, or two words beside each other, besides the object itself."""
    m, words = memory(), re.findall("[a-z]+", answer.lower())
    named = (m.ids.get(" ".join([*first, singular(last)])) for *first, last in (*((w,) for w in words), *zip(words, words[1:])))
    return tuple(t for t in dict.fromkeys(named) if t in m.things and not uses.itself(m, m.find(object), t))


def written(text: str) -> list[str]:
    """The uses somebody wrote down, one on each line, without numbers and bullets."""
    return [line for x in text.split("\n") if (line := x.strip().lstrip("-•*0123456789.) ").strip())]


def measure_taker(pool, wrote: Mapping[str, Sequence[str]]) -> dict:
    """The model's two hundred people among groups of people, by the measures of the thirteenth reading. It likes to write two words,
    "garden border" or "zipper pull", of which the reading of all rounds takes the last. So once more with every word."""
    m, cells = memory(), alike.marked(alike.READ + alike.UNREAD).items()
    said = {o: [line for text in texts for line in written(text)] for o, texts in wrote.items()}
    ours: dict[str, list[Things]] = {
        o: [named for line in lines if (named := tuple(t for t in cr_fresh.names(line, o, m) if not uses.itself(m, m.find(o), t)))] for o, lines in said.items()
    }
    where = {cell: useful.by_thing(theirs) for cell, theirs in cells}
    lengths = {(name, object): tuple(map(len, alike.groups()[object][name].values())) for name, object in where}
    people = {cell: {g: alike.by_marks(things, where[cell]) for g, things in alike.others(*cell).items()} for cell in where}
    crowds = dict(zip(where, pool.map(alike.simulated, [(object, lengths[name, object], "nothing") for name, object in where])))
    beside = {c: {"simulated people": alike.by_marks(crowds[c], where[c]), "the model": alike.by_marks(ours[c[1]], where[c])} for c in where}
    first = {o: collections.Counter(t[0] for t in things) for o, things in ours.items()}
    again = lambda things: twice(collections.Counter(t[0] for t in things))
    read = lambda answers, object: [named for x in answers if (named := every_thing(x, object))]
    answered: dict[str, dict[str, list[str]]] = {o: collections.defaultdict(list) for o in said}
    for group, x in alike.told():
        if (object := cr_fresh.called(x.object, m)) in answered:
            answered[object][group].append(x.answer)
    every = {o: {g: things for g, theirs in by.items() if len(things := read(theirs, o)) >= alike.LEAST} for o, by in answered.items()}
    wide = alike.held(
        {c: {g: alike.by_marks(things, where[c]) for g, things in every[c[1]].items() if g != c[0]} for c in where},
        {c: {"simulated people": alike.by_marks(read((m.texts[t] for t, in crowds[c]), c[1]), where[c]), "the model": alike.by_marks(read(said[c[1]], c[1]), where[c])} for c in where},
    )
    crowd = dict(zip(ours, pool.map(fair.crowd, ours)))
    share = lambda count: {t: n / count.total() for t, n in count.items()}
    lists = {
        "simulated people": crowd, "the model": first, "the model, by every word": {o: collections.Counter(t for things in read(lines, o) for t in things) for o, lines in said.items()},
        "both, half and half": {o: collections.Counter(share(crowd[o])) + collections.Counter(share(first[o])) for o in ours},
    }
    return {
        "uses, those that name a thing": {o: [len(lines), len(ours[o])] for o, lines in said.items()},
        "two ideas are the same": {o: {
            "groups of people": sorted(again(named) for by in alike.groups()[o].values() if len(named := [t for theirs in by.values() for t in theirs]) >= alike.LEAST),
            "simulated people": again(next(crowds[c] for c in crowds if c[1] == o)), "the model": again(ours[o]),
        } for o in ours},
        **{k: {a: b for a, b in v.items() if a != "groups"} for k, v in alike.held(people, beside).items()},
        "known, when every word of an answer may name the thing": {a: b for a, b in wide["known"].items() if a != "groups"},
        COMMON: {name: in_common({o: top(count) for o, count in by.items()}) for name, by in lists.items()},
    }


PARTS = ("raters", "people", "judge", "named", "taker")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="its file, or the name under which its answers lie there")
    parser.add_argument("parts", nargs="*", choices=[*PARTS, []], help="some of it")
    parser.add_argument("--check", action="store_true", help="see whether it goes with people as a rater, and nothing else")
    parser.add_argument("--list", metavar="PART", help="mark this blind list and nothing else")
    args = parser.parse_args()
    path = Path(args.model)
    if args.check or args.list:
        model, checked = Model(path), OUT / "raters.json"
        if args.check:
            known = json.loads(checked.read_text(encoding="utf-8")) if checked.exists() else {}
            known[path.stem] = rounded(check(model))
            checked.write_text(json.dumps(known, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            print(json.dumps(known[path.stem]))
        if args.list:
            rate(model, path.stem, args.list)
        return 0
    name, parts = path.stem if path.suffix == ".gguf" else args.model, args.parts or PARTS
    said = answers(name, path if path.suffix == ".gguf" else None, {*parts} | ({"raters"} if "judge" in parts else set()))
    with ProcessPoolExecutor(4) as pool:
        measures: dict[str, Callable[[], dict]] = {
            "raters": lambda: measure_raters(said["raters"], said["raters, how useful"]), "people": lambda: measure_people(said["people"], said["people, in the raters' words"]),
            "judge": lambda: measure_judge(said), "named": lambda: measure_named(said["named"]), "taker": lambda: measure_taker(pool, said["taker"]),
        }
        out = {part: rounded(measures[part]()) for part in PARTS if part in parts}
    if len(out) == len(PARTS):
        (OUT / f"model_{name}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for part, found in out.items():
        print(f"== {part}")
        for k, v in found.items():
            print(f"   {k}: {json.dumps(v, ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
