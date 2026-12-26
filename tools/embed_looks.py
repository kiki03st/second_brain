"""See how alike things look, for brain/data/creative/looks.tsv.

    python tools/embed_looks.py          needs numpy, tokenizers and the memory of `build_creative.py`

CLIP learned from two billion pictures and what stood beside them on the web, until a sentence came to lie near the pictures
it goes with. So its text half puts names near each other whose pictures look alike. By the meaning of its word a frisbee is
near croquet and badminton, by its looks near a disc, a saucer and a paper plate. Only this half is read, 494 MB of weights
trained by LAION, and only here: what thinks looks things up in the table.

Every word that can be asked about is put into three sentences, whose vectors are added up. Of these the mean is taken away and
the directions in which the words differ most are kept, `SIDES` of them.

The table is committed, so that the memory can be built without the model. After the notice one line per word: the word, a tab,
and its numbers from -127 to 127, one byte each, in base64.
"""

import argparse
import base64
import hashlib
import json
import math
import struct
import sys
import urllib.request
from collections.abc import Sequence
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from emit import CACHE

from brain.calc.creative.memory import Memory
from brain.create import subject

TABLE = Path(__file__).resolve().parents[1] / "brain/data/creative/looks.tsv"
MODEL = "https://huggingface.co/laion/CLIP-ViT-L-14-laion2B-s32B-b82K/resolve/1627032197142fbe2a7cfec626f4ced3ae60d07a/"
WEIGHTS, WEIGHTS_SHA = "model.safetensors", "2eb415845618e8d64472e6304a64f6c44b53454bf25ca19c0f75a0d1cfd9c607"  # of the part that is read
PIECES, PIECES_SHA = "tokenizer.json", "b556ac8c99757ffb677208af34bc8c6721572114111a6e0aaf5fa69ff0b8d842"
NOTICE = "# Derived from the text half of CLIP ViT-L/14 trained on LAION-2B (https://huggingface.co/laion/CLIP-ViT-L-14-laion2B-s32B-b82K), which is under the MIT license: what the pictures of a thing look like, by its name.\n"
SAID = ("a photo of a {}.", "a {} as an object.", "a close-up of a {}, its shape and material.")
SIDES = 128
LAYERS, HEADS, TOGETHER = 12, 12, 128  # sentences read at once


def fetch(name: str, first: int | None = None, last: int | None = None) -> bytes:
    header = {"User-Agent": "python"} | ({} if first is None else {"Range": f"bytes={first}-{last}"})
    with urllib.request.urlopen(urllib.request.Request(MODEL + name, headers=header), timeout=300) as r:
        return r.read()


def right(data: bytes, want: str, name: str) -> bytes:
    if (got := hashlib.sha256(data).hexdigest()) != want:
        raise SystemExit(f"{name}: expected {want}, got {got}")
    return data


def weights() -> dict[str, np.ndarray]:
    """The tensors of the text half. They stand next to each other in the file."""
    size = struct.unpack("<Q", fetch(WEIGHTS, 0, 7))[0]
    header = json.loads(fetch(WEIGHTS, 8, 7 + size))
    text = {k: v for k, v in header.items() if k.startswith("text_model.") and v["dtype"] == "F32" or k == "text_projection.weight"}
    first, last = min(v["data_offsets"][0] for v in text.values()), max(v["data_offsets"][1] for v in text.values())
    data = right(fetch(WEIGHTS, 8 + size + first, 7 + size + last), WEIGHTS_SHA, WEIGHTS)
    return {k: np.frombuffer(data[a - first : b - first], np.float32).reshape(v["shape"]) for k, v in text.items() for a, b in [v["data_offsets"]]}


def bump(x: np.ndarray) -> np.ndarray:
    """x times the normal distribution's share below x. The error function is the one of Abramowitz and Stegun, 7.1.26."""
    z = np.abs(x) / math.sqrt(2)
    t = 1 / (1 + 0.3275911 * z)
    rest = ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * np.exp(-z * z)
    return x * np.where(x < 0, rest / 2, 1 - rest / 2)


def read(t: dict[str, np.ndarray], sentences: Sequence[Sequence[int]]) -> np.ndarray:
    """The unit vector of every sentence, given as the numbers of its pieces."""
    long, n = max(map(len, sentences)), len(sentences)
    pieces = np.zeros((n, long), int)
    for row, s in zip(pieces, sentences):
        row[: len(s)] = s
    even = lambda x, name: (x - (m := x.mean(-1, keepdims=True))) / np.sqrt(((x - m) ** 2).mean(-1, keepdims=True) + 1e-5) * t[name + ".weight"] + t[name + ".bias"]
    layer = lambda x, name: x @ t[name + ".weight"].T + t[name + ".bias"]
    later = np.triu(np.full((long, long), -np.inf, np.float32), 1)  # a piece knows only what stands before it
    x = t["text_model.embeddings.token_embedding.weight"][pieces] + t["text_model.embeddings.position_embedding.weight"][:long]
    for k in range(LAYERS):
        at = f"text_model.encoder.layers.{k}."
        asks, has, gives = (layer(even(x, at + "layer_norm1"), f"{at}self_attn.{w}_proj").reshape(n, long, HEADS, -1).swapaxes(1, 2) for w in "qkv")
        looks = asks @ has.swapaxes(2, 3) / math.sqrt(asks.shape[-1]) + later
        looks = np.exp(looks - looks.max(-1, keepdims=True))
        x = x + layer((looks / looks.sum(-1, keepdims=True) @ gives).swapaxes(1, 2).reshape(n, long, -1), at + "self_attn.out_proj")
        x = x + layer(bump(layer(even(x, at + "layer_norm2"), at + "mlp.fc1")), at + "mlp.fc2")
    ends = even(x[np.arange(n), [len(s) - 1 for s in sentences]], "text_model.final_layer_norm")
    return unit(ends @ t["text_projection.weight"].T)


def unit(x: np.ndarray) -> np.ndarray:
    return x / np.linalg.norm(x, axis=-1, keepdims=True)


def looks(names: Sequence[str]) -> np.ndarray:
    """For every name the sum of what its sentences say."""
    from tokenizers import Tokenizer

    pieces = Tokenizer.from_str(right(fetch(PIECES), PIECES_SHA, PIECES).decode())
    pieces.no_padding()
    pieces.no_truncation()
    t = weights()
    out = np.zeros((len(names), t["text_projection.weight"].shape[0]))
    for k, said in enumerate(SAID, 1):
        sentences = [pieces.encode(said.format(name)).ids for name in names]
        order = sorted(range(len(names)), key=lambda i: len(sentences[i]))  # those of one length together
        for a in range(0, len(order), TOGETHER):
            some = order[a : a + TOGETHER]
            out[some] += read(t, [sentences[i] for i in some])
        print(f"{k} of {len(SAID)} sentences", flush=True)
    return unit(out)


def shorter(v: np.ndarray, sides: int = SIDES) -> np.ndarray:
    """Along the directions in which they differ most, each scaled so that its greatest number is 127."""
    v = unit(v - v.mean(0))
    _, directions = np.linalg.eigh(v.T @ v)
    v = v @ directions[:, ::-1][:, :sides]
    return np.rint(v / np.abs(v).max(1, keepdims=True) * 127).astype(np.int8)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--memory", type=Path, default=CACHE.parent / "creative" / "memory.sqlite")
    parser.add_argument("--out", type=Path, default=TABLE)
    args = parser.parse_args()
    memory = Memory(args.memory)
    known = subject(memory, "uses")
    names = sorted(w for w, i in memory.ids.items() if known(i) is not None)
    table = shorter(looks(names))
    args.out.write_text(NOTICE + "".join(f"{name}\t{base64.b64encode(row.tobytes()).decode()}\n" for name, row in zip(names, table)), encoding="utf-8")
    print(f"wrote {args.out}  {len(names)} words")
    return 0


if __name__ == "__main__":
    sys.exit(main())
