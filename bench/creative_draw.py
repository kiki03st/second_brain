"""Drawings that take up given lines, the engine's beside people's: is something seen in them, and are they as original?

    python bench/creative_draw.py look built             what a picture model sees in all of people's drawings of a part
    python bench/creative_draw.py read built|once        measures, to runs/creative/draw_<part>.json

People were given a few lines and asked to make an original picture of them, and other people marked how original each picture is
(`cr_kinds`, "drawings"). The files do not hold the given lines, so they are taken from the drawings: what is dark in nearly all
drawings of one beginning is what was given.

* original: a judge that learned from the marks of the building part, by what CLIP sees in a picture. For a beginning of that part it
  learns from the others only. It pays for much ink, so every drawing of the engine is held against people's drawings with about as
  much ink. And the same strokes thrown about have to be worth less.
* recognised: SigLIP, which had no part in anything else, names what is drawn, out of all things the engine can draw. The engine says
  what it meant. How often is that among the likeliest five, against doodles that people drew without given lines? And is it less often
  so without the given lines, that is, do they belong to the thing?
* certain: how surely SigLIP sees any one of some two thousand things in a picture, for people's drawings and the engine's.

Needs numpy, pillow, onnxruntime and tokenizers. `--clip` and `--siglip` name folders with the two models, `--doodles` one with the first
lines of the Quick, Draw! files (`tools/choose_doodles.py` fetches the first and the last).
"""

import argparse
import cmath
import io
import json
import math
import random
import statistics
import sys
import zipfile
from collections.abc import Iterable, Sequence
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / "tools"), str(Path(__file__).resolve().parent)]

import choose_doodles as tool
import cr_kinds
from cr_data import SRC as TEST
from run_creative import OUT, correlation, memory, rounded, spread

from brain.calc.creative import draw
from brain.calc.creative.draw import Line
from brain.calc.creative.forms import an
from brain.calc.creative.stage import props
from brain.calc.creative.think import IDEAL

KIND = "drawings"
PICTURES = TEST / "images.zip"
SEEN = TEST / "draw"
MANY, DARK, SHARE = 90, 200, 0.8  # of so many drawings, darker than that, and in so large a share of them: that was given
SHORT = 12  # points of a line that is no speck
LOOP, BACK = 40, 3.0  # after so many steps back to where it was a line has closed a loop
EACH = 12  # drawings of the engine for every beginning
PEOPLE = 60  # of people's drawings SigLIP looks at so many
PEN = {"Incomplete": 2}  # how thick people's lines are, by how the beginning's name begins
THICK = 5
INK = 0.25  # drawings whose ink differs by less than this share are held against each other
FEWEST = 8
COST = 1.0  # of the judge's weights
SAID = ("a drawing of {}.", "a sketch of {}.", "a doodle of {}.")
FIVE = 5
ASKS = "mark, people below", "drawn", "five", "five without", "use"  # what the criteria go by
MARGIN = 0.10  # as often as people is less often by no more than this
SIDE = int(draw.SHEET)
mean = statistics.fmean


# ---- the lines that were given


def drawing(pictures: zipfile.ZipFile, names: dict[str, str], answer: str) -> Image.Image:
    return Image.open(io.BytesIO(pictures.read(names[answer.split("/")[-1]]))).convert("L")


def thin(dark: np.ndarray) -> np.ndarray:
    """One pixel wide (Zhang and Suen)."""
    m = dark.astype(np.uint8).copy()
    while True:
        gone = 0
        for step in (0, 1):
            p = np.pad(m, 1)
            around = [p[:-2, 1:-1], p[:-2, 2:], p[1:-1, 2:], p[2:, 2:], p[2:, 1:-1], p[2:, :-2], p[1:-1, :-2], p[:-2, :-2]]
            n = sum(around)
            turns = sum(((around[k] == 0) & (around[(k + 1) % 8] == 1)).astype(int) for k in range(8))
            north, east, south, west = around[::2]
            edge = (north * east * south == 0) & (east * south * west == 0) if step == 0 else (north * east * west == 0) & (north * south * west == 0)
            off = (m == 1) & (n >= 2) & (n <= 6) & (turns == 1) & edge
            gone += int(off.sum())
            m[off] = 0
        if not gone:
            return m


def followed(m: np.ndarray) -> list[list[tuple[int, int]]]:
    """The lines from end to end, straight on where they cross."""
    points = {(int(x), int(y)) for y, x in np.argwhere(m)}

    def beside(p):
        return [q for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)) if (q := (p[0] + dx, p[1] + dy)) in points]

    left, out = set(points), []
    ends = sorted(p for p in points if len(beside(p)) == 1)
    while left:
        start = next((p for p in ends if p in left), None) or min(left)
        path = [start]
        left.discard(start)
        while True:
            p, near = path[-1], [q for q in beside(path[-1]) if q in left]
            ahead = complex(p[0] - path[-6][0], p[1] - path[-6][1]) if len(path) > 5 else 0
            if not near and ahead:  # over what was walked already
                to = [(p[0] + (ahead / abs(ahead) * k).real, p[1] + (ahead / abs(ahead) * k).imag) for k in range(2, 9)]
                near = next(([q] for x, y in to for q in sorted(left) if abs(q[0] - x) <= 1.5 and abs(q[1] - y) <= 1.5), [])
            if not near:
                break
            if ahead and len(near) > 1:
                near.sort(key=lambda q: -(complex(q[0] - p[0], q[1] - p[1]) * ahead.conjugate()).real / math.dist(p, q))
            path.append(near[0])
            left.discard(near[0])
        if len(path) > 5:
            out.append(path)
    return out


def loops(path: list[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """A line that comes back to itself has closed a loop, and what follows is another line."""
    for k in range(LOOP, len(path)):
        back = next((j for j in range(k - LOOP + 1) if math.dist(path[j], path[k]) <= BACK), None)
        if back is not None and k < len(path) - SHORT:
            return [part for part in (path[: back + 1], path[back : k + 1]) if len(part) >= SHORT] + loops(path[k:])
    return [path]


def joined(lines: list[list[tuple[int, int]]], gap: float = 5) -> list[list[tuple[int, int]]]:
    """Ends that nearly touch and go on the same way are one line."""
    lines = [list(l) for l in lines if len(l) > 5]
    for i, a in enumerate(lines):
        for j, b in enumerate(lines):
            for one in (a, a[::-1]) if i != j else ():
                for other in (b, b[::-1]):
                    u, v = (complex(q[0] - p[0], q[1] - p[1]) for p, q in ((one[-6], one[-1]), (other[0], other[5])))
                    if math.dist(one[-1], other[0]) <= gap and (u * v.conjugate()).real > 0.7 * abs(u) * abs(v):
                        return joined([l for k, l in enumerate(lines) if k not in (i, j)] + [one + other], gap)
    return lines


def simple(path: Sequence[tuple[int, int]], off: float = 1.2) -> list[tuple[int, int]]:
    """With fewer points (Douglas and Peucker)."""
    if len(path) < 3:
        return list(path)
    a, b = (complex(*path[k]) for k in (0, -1))
    far = [abs(((complex(*p) - a) * (b - a).conjugate()).imag) / abs(b - a) if abs(b - a) > 1 else abs(complex(*p) - a) for p in path]
    k = max(range(len(path)), key=far.__getitem__)
    return [path[0], path[-1]] if far[k] <= off else simple(path[: k + 1], off)[:-1] + simple(path[k:], off)


def traced(dark: np.ndarray) -> list[Line]:
    return [[complex(*p) for p in simple(l)] for path in joined(followed(thin(dark))) for l in loops(path) if len(l) >= SHORT]


def given(pictures: zipfile.ZipFile, names: dict[str, str], answers: Sequence[str]) -> list[Line]:
    some = random.Random(2).sample(list(answers), min(MANY, len(answers)))
    return traced(np.mean([np.asarray(drawing(pictures, names, a)) < DARK for a in some], 0) > SHARE)


# ---- pictures of drawings, and what is seen in them


def pen(question: str) -> int:
    return next((w for begin, w in PEN.items() if question.startswith(begin)), THICK)


def pictured(start: Sequence[Line], lines: Sequence[Line], width: int) -> Image.Image:
    """As people's drawings look: black on white, the given lines thin."""
    k = 2
    image = Image.new("L", (SIDE * k, SIDE * k), 255)
    on = ImageDraw.Draw(image)
    for some, w in ((lines, width * k), (start, 2 * k)):
        for line in some:
            p = [(q.real * k, q.imag * k) for q in line]
            if len(p) > 1:
                on.line(p, fill=0, width=w, joint="curve")
            if w > 4:
                for x, y in (p[0], p[-1]):
                    on.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=0)
    return image.resize((SIDE, SIDE), Image.LANCZOS)


def thrown(lines: Sequence[Line], rng: random.Random) -> list[Line]:
    """The same strokes, each turned and laid somewhere else."""
    out = []
    for line in lines:
        middle = sum(line) / len(line)
        wide = min(170.0, max(abs(p - middle) for p in line))
        to = complex(*(rng.uniform(draw.RIM + wide, SIDE - draw.RIM - wide) for _ in range(2)))
        turn = cmath.rect(1, rng.uniform(0, 2 * math.pi))
        out.append([to + turn * (p - middle) for p in line])
    return out


def ink(image: Image.Image) -> int:
    return int((np.asarray(image) < DARK).sum())


def small(images: Sequence[Image.Image]) -> list[np.ndarray]:
    return [np.asarray(i.resize((tool.SHOWN, tool.SHOWN), Image.BICUBIC), np.float32) / 255 for i in images]


class Judge:
    """How original people would find a drawing: a ridge on what CLIP sees in it."""

    def __init__(self, seen: np.ndarray, marks: np.ndarray):
        self.middle, self.wide, self.start = seen.mean(0), seen.std(0) + 1e-6, marks.mean()
        z = (seen - self.middle) / self.wide
        self.weights = z.T @ np.linalg.solve(z @ z.T + COST * z.shape[1] * np.eye(len(z)), marks - self.start)

    def __call__(self, seen: np.ndarray) -> np.ndarray:
        return (seen - self.middle) / self.wide @ self.weights + self.start


class Siglip:
    """Names what is in a picture. The vectors are of the length 1."""

    def __init__(self, folder: Path):
        import onnxruntime
        from tokenizers import Tokenizer

        self.halves = {half: onnxruntime.InferenceSession(str(folder / f"{half}_model.onnx"), providers=["CPUExecutionProvider"]) for half in ("text", "vision")}
        self.pieces = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.pieces.enable_padding(length=64, pad_id=1)
        self.pieces.enable_truncation(64)

    def names(self, things: Sequence[str]) -> np.ndarray:
        out = 0
        for said in SAID:
            ids = np.array([self.pieces.encode(said.format(an(t.replace("The ", "the ").replace("-", " ")))).ids for t in things], np.int64)
            out = out + tool.unit(np.concatenate([self.halves["text"].run(["pooler_output"], {"input_ids": ids[k : k + 64]})[0] for k in range(0, len(ids), 64)]))
        return tool.unit(out)

    def pictures(self, images: Sequence[Image.Image]) -> np.ndarray:
        x = np.stack(small(images)) * 2 - 1
        x = np.repeat(x[:, None], 3, 1).astype(np.float32)
        return tool.unit(np.concatenate([self.halves["vision"].run(["pooler_output"], {"pixel_values": x[k : k + 16]})[0] for k in range(0, len(x), 16)]))


def alone(lines: Sequence[Line]) -> list[Line]:
    """A doodle by itself, large in the middle."""
    left, top, right, bottom = draw.corners([p for l in lines for p in l])
    by = 260 / max(right - left, bottom - top, 1)
    return [[(p - complex(left, top)) * by + complex(62, 62) for p in l] for l in lines]


# ---- what is measured


def people(part: str) -> dict[str, list[cr_kinds.Said]]:
    out: dict[str, list[cr_kinds.Said]] = {}
    for s in cr_kinds.said(KIND, part == "once"):
        out.setdefault(s.question, []).append(s)
    return out


def look(part: str, clip: tool.Clip) -> None:
    """What CLIP sees in all drawings of a part, and how much ink they have."""
    SEEN.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(PICTURES) as pictures:
        names, rows, seen, inks = {n.split("/")[-1]: n for n in pictures.namelist()}, [s for some in people(part).values() for s in some], [], []
        for k in range(0, len(rows), 32):
            images = [drawing(pictures, names, s.answer) for s in rows[k : k + 32]]
            seen.append(clip.looked(small(images))[1].astype(np.float32))
            inks += map(ink, images)
            if k % 640 == 0:
                print(f"{k + len(images)} of {len(rows)}", flush=True)
    np.savez(SEEN / f"{part}.npz", seen=np.concatenate(seen), ink=np.array(inks), mark=np.array([s.mark for s in rows]), question=np.array([s.question for s in rows]), name=np.array([s.answer for s in rows]))


def like_ink(mark: float, much: int, marks: np.ndarray, inks: np.ndarray) -> float:
    """Share of people's drawings with about as much ink that the judge puts below."""
    near = np.abs(inks - much) <= INK * much
    if near.sum() < FEWEST:
        near = np.argsort(np.abs(inks - much))[:FEWEST]
    return float((marks[near] < mark).mean() + (marks[near] == mark).mean() / 2)


def place(seen: np.ndarray, names: np.ndarray, meant: Sequence[int]) -> list[int]:
    """How many names fit better than the one that is meant."""
    likeness = seen @ names.T
    return [int((l > l[k]).sum()) for l, k in zip(likeness, meant)]


def certainty(seen: np.ndarray, names: np.ndarray) -> list[float]:
    """How far the best name is above the mean of all, in standard deviations."""
    likeness = seen @ names.T
    return [float(x) for x in (likeness.max(1) - likeness.mean(1)) / likeness.std(1)]


def drawn(m, lines: Sequence[Line], beside: int | None = None) -> list[draw.Drawing]:
    more = {} if beside is None else {"beside": beside}
    return draw.imagine(m, lines, IDEAL["draw"], enough=EACH, **more)


def by_question(rows: list[dict], key: str) -> list[list[float]]:
    out: dict[str, list[float]] = {}
    for r in rows:
        if r.get(key) is not None:
            out.setdefault(r["question"], []).append(r[key])
    return list(out.values())


def empty(rows: list[dict], questions: Iterable[str]) -> list[dict]:
    """For every beginning without a drawing one that is worth nothing."""
    return [{"question": q} | dict.fromkeys(ASKS, 0.0) for q in questions if all(r["question"] != q for r in rows)]


def over(rows: list[dict], key: str) -> list[float]:
    """The mean over beginnings with its interval."""
    groups = by_question(rows, key)
    return [mean(map(mean, groups)), *spread(groups, lambda some: mean(map(mean, some)))]


def measure(part: str, clip: tool.Clip, siglip: Siglip, doodles: Path, beside: int | None = None) -> dict:
    m, rng = memory(), random.Random(f"draw {part}")
    taught, theirs = np.load(SEEN / "built.npz"), np.load(SEEN / f"{part}.npz")
    things, valid, rows, sheets = list(draw.doodles()), {}, [], {}
    with zipfile.ZipFile(PICTURES) as pictures:
        names = {n.split("/")[-1]: n for n in pictures.namelist()}
        for question, some in people(part).items():
            of = theirs["question"] == question
            learn = taught["question"] != question
            judge = Judge(taught["seen"][learn], taught["mark"][learn].astype(float))
            marks = judge(theirs["seen"][of])
            valid[question] = correlation(list(zip(map(float, marks), map(float, theirs["mark"][of]))))
            lines = given(pictures, names, [s.answer for s in some])
            made, width = drawn(m, lines, beside), pen(question)
            sheets[question] = draw.sheet(lines, made)
            kinds = {"mark": [pictured(lines, d.lines, width) for d in made], "thrown": [pictured(lines, thrown(d.lines, rng), width) for d in made],
                     "without": [pictured([], d.lines, width) for d in made]}
            for n, d in enumerate(made):
                rows.append({"question": question, "thing": d.thing, "beside": d.beside, "sure": d.sure})
            for key, images in kinds.items():
                if not images:
                    continue
                if key != "without":
                    judged = judge(clip.looked(small(images))[1])
                    for r, x, i in zip(rows[-len(made):], judged, images):
                        r[key], r[f"{key}, people below"] = float(x), like_ink(float(x), ink(i), marks, theirs["ink"][of])
                if key != "thrown":
                    for r, z in zip(rows[-len(made):], siglip.pictures(images)):
                        r[f"seen {key}"] = z
            theirs_ = [drawing(pictures, names, s.answer) for s in rng.sample(some, min(PEOPLE, len(some)))]
            for z in siglip.pictures(theirs_):
                rows.append({"question": question, "theirs": z})
            print(f"{question}: {len(lines)} lines, {len(made)} drawings, the judge goes with people by {valid[question]:.2f}", flush=True)
    said, every = siglip.names(things), siglip.names([m.texts[i] for i in props(m)])
    for r in rows:
        if "thing" in r:
            r["five"], r["five without"] = (float(place(r[f"seen {key}"][None], said, [things.index(r["thing"])])[0] < FIVE) for key in ("mark", "without"))
            r["certain"], r["use"], r["drawn"] = certainty(r["seen mark"][None], every)[0], r["five"] - r["five without"], r["mark"] - r["thrown"]
        else:
            r["certain people"] = certainty(r["theirs"][None], every)[0]
    alike = []
    for k, thing in enumerate(things):  # as people drew it without given lines, whether it was chosen or not
        one = rng.choice(tool.candidates(thing, doodles, rng))
        alike += [float(p < FIVE) for p in place(siglip.pictures([pictured([], alone([[complex(*p) for p in s] for s in one]), 2)]), said, [k])]
    ours = [r for r in rows if "thing" in r]
    counted = ours + empty(ours, valid)
    both = [[(r["certain"], None) if "thing" in r else (None, r["certain people"]) for r in rows if r["question"] == q] for q in valid]
    (SEEN / f"{part}_sheets.json").write_text(json.dumps(sheets), encoding="utf-8")

    def more(some) -> float:
        return mean(mean(a for a, _ in g if a is not None) - mean(b for _, b in g if b is not None) for g in some)

    return {
        "beginnings": len(valid), "drawings": len(ours), "judge": {"r with people's marks": valid, "mean": [mean(valid.values()), *spread(list(valid.values()), mean)]},
        "original": {"people's drawings with as much ink below": over(counted, "mark, people below"), "of the same strokes thrown about": over(ours, "thrown, people below"),
                     "better than thrown about, in marks": over(counted, "drawn")},
        "recognised": {"among five": over(counted, "five"), "without the given lines": over(counted, "five without"), "what the given lines add": over(counted, "use"), "doodles of people": mean(alike)},
        "certain": {"more than people's drawings, in standard deviations": [more(both), *spread(both, more)]},
        "drawn": {q: [f"{r['thing']} with {', '.join(r['beside'])}" if r["beside"] else r["thing"] for r in ours if r["question"] == q] for q in valid},
    }


def criteria(found: dict) -> dict[str, bool | None]:
    """What the sixteenth round of docs/bench/creativity_criteria.md asks of the drawings: met or not. What hangs on the judge of originality is
    None, open, unless its marks go with people's."""
    knows, new, seen = found["judge"]["mean"][1] > 0, found["original"], found["recognised"]
    return {
        "one can tell what is drawn as often as in people's doodles": seen["among five"][1] > seen["doodles of people"] - MARGIN,
        "the given lines help to tell it": seen["what the given lines add"][1] > 0,
        "more original than people's drawings with as much ink": new["people's drawings with as much ink below"][1] > 0.5 if knows else None,
        "more original than the same strokes thrown about": new["better than thrown about, in marks"][1] > 0 if knows else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("look", "read"))
    parser.add_argument("part", choices=("built", "once"))
    parser.add_argument("--clip", type=Path, default=TEST.parent / "src" / "clip-b32")
    parser.add_argument("--siglip", type=Path, default=TEST.parent / "src" / "siglip")
    parser.add_argument("--doodles", type=Path, default=TEST.parent / "src" / "quickdraw")
    parser.add_argument("--beside", type=int, help="how many things are drawn beside the one that is seen")
    args = parser.parse_args()
    clip = tool.Clip(args.clip)
    if args.what == "look":
        look(args.part, clip)
        return 0
    found = rounded(measure(args.part, clip, Siglip(args.siglip), args.doodles, args.beside))
    found["criteria"] = criteria(found)
    print(json.dumps({k: v for k, v in found.items() if k != "drawn"}, indent=1))
    if args.beside is None:
        (OUT / f"draw_{args.part}.json").write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
