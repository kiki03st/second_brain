"""Choose the doodles to draw with, for brain/data/creative/doodles.tsv.

    python tools/choose_doodles.py          needs numpy, tokenizers and pillow

"Quick, Draw!" asked people to draw a thing in twenty seconds. The first 400 kB of every thing's drawings are read. Of those the game
recognised, `ASKED` are looked at that have neither very few points nor very many, and the `KEPT` are taken that look most like the
thing, and like no other, to CLIP: its picture half reads the doodle, its text half the names of all things. Only here is it
needed, what draws reads the table.

After the notice one line per doodle: the thing, how surely the model takes the doodle for it, 0 to 1, and the strokes with a space
between them. A point is four hexadecimal digits, two for how far to the right and two for how far down.
"""

import argparse
import json
import math
import random
import struct
import sys
import urllib.parse
import urllib.request
from collections.abc import Sequence
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from emit import CACHE
from embed_looks import bump

from brain.calc.creative.forms import an

TABLE = Path(__file__).resolve().parents[1] / "brain/data/creative/doodles.tsv"
DOODLES = "https://storage.googleapis.com/quickdraw_dataset/full/simplified/"
MODEL = "https://huggingface.co/laion/CLIP-ViT-B-32-laion2B-s34B-b79K/resolve/1a25a446712ba5ee05982a381eed697ef9b435cf/"
NOTICE = ('# Doodles made by the players of "Quick, Draw!", chosen from The Quick, Draw! Dataset (https://github.com/googlecreativelab/quickdraw-dataset),\n'
          "# made available by Google, Inc. under the Creative Commons Attribution 4.0 International license.\n")
FIRST, ASKED, KEPT, SEED = 400_000, 60, 24, 1
FEWEST, MOST = 2, 18  # strokes
SHOWN, RIM = 224, 14  # how wide the picture is and its rim
SAID = ("a drawing of {}", "a sketch of {}", "a doodle of {}, black lines on white", "{}")
SURE = 100.0  # how much a likeness counts, as the model was trained
MEAN, SPREAD = np.array([0.48145466, 0.4578275, 0.40821073], np.float32), np.array([0.26862954, 0.26130258, 0.27577711], np.float32)
THINGS = """The Eiffel Tower|aircraft carrier|airplane|alarm clock|ambulance|angel|ant|anvil|apple|arm|asparagus|axe|backpack|banana|barn|baseball|baseball bat|basket|basketball|bat|bathtub|bear|bed|bee|belt|bench|bicycle|binoculars|bird|birthday cake|blueberry|book|boomerang|bottlecap|bowtie|bracelet|bread|bridge|broccoli|broom|bucket|bulldozer|bus|bush|butterfly|cactus|cake|calculator|calendar|camel|camera|campfire|candle|cannon|canoe|car|carrot|castle|cat|ceiling fan|cello|cell phone|chair|chandelier|church|clarinet|clock|cloud|coffee cup|compass|computer|cookie|couch|cow|crab|crayon|crocodile|crown|cruise ship|cup|diamond|dishwasher|diving board|dog|dolphin|donut|door|dragon|dresser|drill|drums|duck|dumbbell|ear|elephant|envelope|eraser|eye|eyeglasses|face|fan|feather|fence|finger|fire hydrant|fireplace|firetruck|fish|flamingo|flashlight|flip flops|floor lamp|flower|flying saucer|foot|fork|frog|frying pan|garden hose|giraffe|golf club|grapes|guitar|hamburger|hammer|hand|harp|hat|headphones|hedgehog|helicopter|helmet|hockey puck|hockey stick|horse|hospital|hot air balloon|hot dog|hot tub|hourglass|house|house plant|ice cream|jacket|jail|kangaroo|key|keyboard|knife|ladder|lantern|laptop|leaf|leg|light bulb|lighter|lighthouse|lightning|lion|lipstick|lobster|lollipop|mailbox|marker|matches|megaphone|mermaid|microphone|microwave|monkey|moon|mosquito|motorbike|mountain|mouse|mug|mushroom|nail|necklace|nose|octopus|onion|oven|owl|paintbrush|paint can|palm tree|panda|pants|paper clip|parachute|parrot|peanut|pear|peas|pencil|penguin|piano|pickup truck|picture frame|pig|pillow|pineapple|pizza|pliers|police car|popsicle|potato|power outlet|purse|rabbit|raccoon|radio|rainbow|rake|remote control|rhinoceros|roller coaster|rollerskates|sailboat|sandwich|saw|saxophone|school bus|scissors|scorpion|screwdriver|sea turtle|see saw|shark|sheep|shoe|shorts|shovel|sink|skateboard|skull|skyscraper|sleeping bag|smiley face|snail|snake|snorkel|snowflake|snowman|soccer ball|sock|speedboat|spider|spoon|squirrel|stairs|star|steak|stereo|stethoscope|stop sign|stove|strawberry|streetlight|string bean|submarine|suitcase|sun|swan|sweater|swing set|sword|syringe|table|teapot|teddy-bear|telephone|television|tennis racquet|tent|tiger|toaster|toilet|tooth|toothbrush|toothpaste|tornado|tractor|traffic light|train|tree|trombone|truck|trumpet|t-shirt|umbrella|van|vase|violin|washing machine|watermelon|waterslide|whale|wheel|windmill|wine bottle|wine glass|wristwatch|zebra""".split("|")
Strokes = list[list[tuple[int, int]]]


def fetched(url: str, to: Path, most: int | None = None) -> Path:
    if not to.exists():
        header = {"User-Agent": "python"} | ({"Range": f"bytes=0-{most - 1}"} if most else {})
        with urllib.request.urlopen(urllib.request.Request(url, headers=header), timeout=600) as r:
            data = r.read()
        to.parent.mkdir(parents=True, exist_ok=True)
        to.with_suffix(".part").write_bytes(data)
        to.with_suffix(".part").rename(to)
    return to


def candidates(thing: str, folder: Path, rng: random.Random) -> list[Strokes]:
    path = fetched(DOODLES + urllib.parse.quote(thing) + ".ndjson", folder / f"{thing.replace(' ', '_')}.ndjson", FIRST)
    drawn = [json.loads(row) for row in path.read_text(encoding="utf-8", errors="ignore").split("\n")[:-1] if row]
    some = [[list(zip(*s)) for s in d["drawing"]] for d in drawn if d["recognized"] and FEWEST <= len(d["drawing"]) <= MOST]
    points = sorted(sum(map(len, s)) for s in some)
    low, high = points[len(points) // 2], points[int(len(points) * 0.97)]
    some = [s for s in some if low <= sum(map(len, s)) <= high]
    return rng.sample(some, min(ASKED, len(some)))


class Clip:
    """Both halves of the model. The names' vectors are of the length 1, and so are the pictures'."""

    def __init__(self, folder: Path):
        data = np.memmap(fetched(MODEL + "model.safetensors", folder / "model.safetensors"), np.uint8, "r")
        size = struct.unpack("<Q", data[:8].tobytes())[0]
        header = json.loads(data[8 : 8 + size].tobytes())
        self.t = {k: np.frombuffer(data[8 + size + v["data_offsets"][0] : 8 + size + v["data_offsets"][1]].tobytes(), np.float32).reshape(v["shape"])
                  for k, v in header.items() if k != "__metadata__" and v["dtype"] == "F32"}
        self.pieces = fetched(MODEL + "tokenizer.json", folder / "tokenizer.json")

    def even(self, x: np.ndarray, name: str) -> np.ndarray:
        x = x - x.mean(-1, keepdims=True)
        return x / np.sqrt((x**2).mean(-1, keepdims=True) + 1e-5) * self.t[name + ".weight"] + self.t[name + ".bias"]

    def layer(self, x: np.ndarray, name: str) -> np.ndarray:
        return x @ self.t[name + ".weight"].T + self.t[name + ".bias"]

    def layers(self, x: np.ndarray, half: str, heads: int, later: np.ndarray | float = 0.0, kept: list[np.ndarray] | None = None) -> np.ndarray:
        """`kept` gets the mean of what every layer gives."""
        n, long, _ = x.shape
        for k in range(12):
            at = f"{half}_model.encoder.layers.{k}."
            asks, has, gives = (self.layer(self.even(x, at + "layer_norm1"), f"{at}self_attn.{w}_proj").reshape(n, long, heads, -1).swapaxes(1, 2) for w in "qkv")
            looks = asks @ has.swapaxes(2, 3) / math.sqrt(asks.shape[-1]) + later
            looks = np.exp(looks - looks.max(-1, keepdims=True))
            x = x + self.layer((looks / looks.sum(-1, keepdims=True) @ gives).swapaxes(1, 2).reshape(n, long, -1), at + "self_attn.out_proj")
            x = x + self.layer(bump(self.layer(self.even(x, at + "layer_norm2"), at + "mlp.fc1")), at + "mlp.fc2")
            if kept is not None:
                kept.append(x.mean(1))
        return x

    def names(self, things: Sequence[str]) -> np.ndarray:
        from tokenizers import Tokenizer

        pieces, out = Tokenizer.from_file(str(self.pieces)), 0
        for said in SAID:
            ids = [pieces.encode(said.format(an(t.replace("The ", "the ").replace("-", " ")))).ids for t in things]
            long = max(map(len, ids))
            x = self.t["text_model.embeddings.token_embedding.weight"][np.array([i + [0] * (long - len(i)) for i in ids])]
            x = self.layers(x + self.t["text_model.embeddings.position_embedding.weight"][:long], "text", 8, np.triu(np.full((long, long), -1e9, np.float32), 1))
            out = out + unit(self.even(x[np.arange(len(ids)), [len(i) - 1 for i in ids]], "text_model.final_layer_norm") @ self.t["text_projection.weight"].T)
        return unit(out)

    def looked(self, some: Sequence[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
        """What it says of pictures with a side of `SHOWN`, 0 for black and 1 for white, and what it sees in them on the way there."""
        x = (np.stack(some)[..., None].astype(np.float32) - MEAN) / SPREAD
        side, n = SHOWN // 32, len(some)
        x = x.reshape(n, side, 32, side, 32, 3).transpose(0, 1, 3, 5, 2, 4).reshape(n, side * side, -1) @ self.t["vision_model.embeddings.patch_embedding.weight"].reshape(768, -1).T
        x = np.concatenate([np.broadcast_to(self.t["vision_model.embeddings.class_embedding"], (n, 1, 768)), x], 1) + self.t["vision_model.embeddings.position_embedding.weight"]
        kept: list[np.ndarray] = []
        x = self.layers(self.even(x, "vision_model.pre_layrnorm"), "vision", 12, kept=kept)
        whole = self.even(x[:, 0], "vision_model.post_layernorm")
        return unit(whole @ self.t["visual_projection.weight"].T), np.concatenate([kept[6], kept[8], kept[10], whole, x[:, 1:].mean(1)], 1)

    def pictures(self, some: Sequence[np.ndarray]) -> np.ndarray:
        return self.looked(some)[0]


def unit(x: np.ndarray) -> np.ndarray:
    return x / np.linalg.norm(x, axis=-1, keepdims=True)


def picture(strokes: Strokes) -> np.ndarray:
    from PIL import Image, ImageDraw

    much, points = 3, np.array([p for s in strokes for p in s], float)
    low = points.min(0)
    by = (SHOWN - 2 * RIM) / (points.max(0) - low).max() * much
    rim = (SHOWN * much - (points.max(0) - low) * by) / 2
    image = Image.new("L", (SHOWN * much, SHOWN * much), 255)
    pen = ImageDraw.Draw(image)
    for s in strokes:
        pen.line([tuple((np.array(p) - low) * by + rim) for p in s], fill=0, width=2 * much, joint="curve")
    return np.asarray(image.resize((SHOWN, SHOWN), Image.BICUBIC), np.float32) / 255


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--doodles", type=Path, default=CACHE.parent / "creative" / "src" / "quickdraw")
    parser.add_argument("--model", type=Path, default=CACHE.parent / "creative" / "src" / "clip-b32")
    parser.add_argument("--out", type=Path, default=TABLE)
    args = parser.parse_args()
    rng, clip, rows, found = random.Random(SEED), Clip(args.model), [], []
    names = clip.names(THINGS)
    for k, thing in enumerate(THINGS):
        some = candidates(thing, args.doodles, rng)
        seen = np.concatenate([clip.pictures([picture(s) for s in some[i : i + 32]]) for i in range(0, len(some), 32)]) @ names.T * SURE
        sure = seen[:, k] - np.log(np.exp(seen - seen.max(1, keepdims=True)).sum(1)) - seen.max(1)
        best = np.argsort(-sure)[:KEPT]
        rows += [f"{thing}\t{math.exp(sure[i]):.3f}\t" + " ".join("".join(f"{x:02x}{y:02x}" for x, y in s) for s in some[i] if len(s) > 1) for i in best]
        found.append((np.exp(sure).mean(), np.exp(sure[best]).mean()))
        if k % 20 == 0:
            print(f"{k + 1} of {len(THINGS)}  {thing}  taken for it {found[-1][0]:.2f}, the best {found[-1][1]:.2f}", flush=True)
    args.out.write_text(NOTICE + "\n".join(rows) + "\n", encoding="utf-8")
    print(f"wrote {args.out}  {len(rows)} doodles, taken for what they are {np.mean([a for a, _ in found]):.2f} on the mean, of the chosen {np.mean([b for _, b in found]):.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
