"""How well the phrases of the engine make sense and how original they are, learned from marks: `brain/data/creative/frames.tsv`.

    python tools/learn_frames.py ask .cache/creative/frames [N]     N phrases of every kind about the cues below, for marking
    python tools/learn_frames.py learn .cache/creative/frames       the weights of the clues and of the frames

The engine makes its phrases about cues of its own, which no test asks about. Small open language models say of each whether it makes sense
(`bench/cr_sense.py`), a published judge of originality how original it is (`bench/cr_ocsai.py`). What is learned is how much each clue of
a phrase and its frame speak for that, and nothing of any phrase. People's answers have no part in it.
"""

import argparse
import json
import random
import sys
from pathlib import Path


sys.path[:0] = [str(Path(__file__).resolve().parents[1])]

from brain.calc.creative import ask, improve, onward, poem, so, story, whatif, why
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import Made
from brain.calc.creative.words import LISTS

ROOT = Path(__file__).resolve().parents[1]
MEMORY = ROOT / ".cache" / "creative" / "memory.sqlite"
OUT = LISTS / "frames.tsv"
MAKERS = {"so": so.made, "next": onward.made, "whatif": whatif.made, "ask": ask.made, "why": why.made, "improve": improve.made, "poem": poem.made,
          "story": lambda memory, text, rng: story.made(memory, text.split("-"), rng)}
CUES = {
    "so": "heavy loud sharp slow sticky cold round bright tiny old rough quiet sour fast hairy shiny dark hot flat noisy bitter light deep empty strong clean dirty long straight hollow",
    "next": """At the circus we...; When the lights went out...; My neighbor knocked on the door and...; When we were in the elevator...; On my way to the bakery...; When I looked under my bed...; The train stopped and...;
        When the farmer fed the cows...; In the middle of the night...; When the dentist opened my mouth...; My sister wrote me a letter to tell me...; When we got to the beach...; At the zoo we...; When the snow melted...;
        When I put on my shoes...; The king sat down and...; When the orchestra began to play...; When I opened the fridge...; On the first day of the vacation we...; The waiter came to tell us...; When the plane landed...;
        When my grandfather was fishing...; At the hospital they...; When the wind blew...; When I was in the bathtub...""",
    "whatif": "rain;music;electricity;hair;snow;glass;doors;paper;birds;wheels;salt;shoes;night;sugar;trees;telephones;plastic;color;wind;beds;fire;cars;cats;windows;the ability to sing;the ability to laugh;school;milk;iron;clothes",
    "ask": "umbrella;ladder;spoon;candle;chair;balloon;bicycle;mirror;hammer;glasses;honey;hat;piano;bridge;broom;button;rope;bucket;key;egg;tent;scarf;bell;map;bottle;drum;kite;fork;suitcase;lamp",
    "why": """The river has turned red.; Every clock in the town stops at noon.; The bread in the shop is always cold.; A baby that never cries.; All the shoes in the house have disappeared.; The piano plays at night.;
        The snow in the garden is blue.; The cows in the field are singing.; The bridge shakes every evening.; The lake is boiling.; The teacher never speaks.; The trees in the park are getting smaller.; The moon looks bigger every night.;
        The letters in the box are wet.; The dog sleeps on the roof.; The castle smells of soap.; The windows of the church are broken.; The bus is always empty.; The sand on the beach is hot at night.; Birds follow the postman.;
        The fountain is full of coins.; The statue has moved.; The candles never go out.; The boats on the lake are stuck.; The children in the village are silent.""",
    "improve": """umbrella;chair;backpack;bicycle;teddy bear;bathtub;fork;tent;alarm clock;shoe;suitcase;lamp;desk;hat;bucket;Develop ideas to make school lunches healthier.;Develop ideas to save water at home.;
        Develop ideas to help old people carry their shopping.;Develop ideas to make waiting at the airport less boring.;Develop ideas to protect birds from windows.;Develop ideas to keep a kitchen clean.;Develop ideas to make children read books.;
        Develop ideas to reduce the noise of trains.;Develop ideas to help blind people cook.;Develop ideas to make hospitals friendlier.;Develop ideas to stop thieves from stealing bicycles.;Develop ideas to help farmers when there is no rain.""",
    "poem": "winter friendship hope anger music rain silence fear home love freedom time sleep summer war patience luck truth hunger night".split(),
    "story": """ladder-honey-sleep key-ocean-laugh violin-snow-hide clock-soup-dance shoe-moon-steal bridge-secret-whisper king-potato-fly candle-map-run hat-thunder-swim mirror-bread-forget bell-shadow-climb egg-train-cry
        umbrella-desert-wait button-star-paint letter-goat-drive tower-milk-jump doctor-kite-dig garden-robot-sing boat-pillow-argue wind-spoon-win""".split(),
}


def cues(kind: str) -> list[str]:
    given = CUES[kind]
    if isinstance(given, str):
        given = given.split(";") if ";" in given else given.split()
    return [" ".join(c.split()) for c in given]


def sampled(memory: Memory, kind: str, many: int) -> list[tuple[str, Made]]:
    """Phrases of all frames alike, the easy ones and the far ones."""
    rng, each = random.Random(f"frames {kind}"), {}
    for cue in cues(kind):
        for m in {m.text: m for m in MAKERS[kind](memory, cue, rng)}.values():
            each.setdefault(m.way, {}).setdefault(cue, []).append(m)
    out = []
    for way, by_cue in sorted(each.items()):
        lists = []
        for cue, made in by_cue.items():  # half by how easily they come to mind, half by chance
            made.sort(key=lambda m: (-m.strong, m.text))
            half = made[: max(1, len(made) // 4)]
            lists.append([(cue, m) for pair in zip(rng.sample(half, len(half)), rng.sample(made, len(half))) for m in pair])
        rng.shuffle(lists)
        turn = [x for k in range(max(map(len, lists))) for l in lists if k < len(l) for x in [l[k]]]
        out += list({(cue, m.text): (cue, m) for cue, m in turn}.values())[: many // len(each)]
    return out


def ask_all(memory: Memory, folder: Path, many: int) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for kind in MAKERS:
        rows = [{"cue": cue, "text": m.text, "way": m.way, "strong": round(m.strong, 4), "clues": {c: round(x, 4) for c, x in m.clues.items()}} for cue, m in sampled(memory, kind, many)]
        (folder / f"{kind}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
        print(kind, len(rows), "phrases,", len({r["way"] for r in rows}), "frames")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("ask", "learn"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("many", type=int, nargs="?", default=1000)
    parser.add_argument("--memory", type=Path, default=MEMORY)
    args = parser.parse_args()
    if args.what == "ask":
        ask_all(Memory(args.memory), args.folder, args.many)
    return 0


if __name__ == "__main__":
    sys.exit(main())
