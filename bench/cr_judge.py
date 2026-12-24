"""A published judge of originality: the smallest of Ocsai 1 (Organisciak, Acar, Dumas and Berthiaume 2023), a small network that
learned from people's marks, 1 to 5, for 27,000 answers to 21 objects (massivetexts/ocsai-1-minilm-l6, Apache-2.0).

    python bench/cr_judge.py    how far it agrees with people's marks for the 3,030 answers it was not trained on

It counts for those 21 objects only. About others it agrees with people no better than our own estimate does. Needs
onnxruntime and tokenizers, the engine does not.
"""

import collections
import re
import statistics
import sys
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

from cr_data import SRC
from creative_answers import ratings, thing
from run_creative import correlation, memory, rounded

LEFT_OUT = re.compile(r"[.;:!'?,\"()\[\]]")  # its card says that these are not to be there
Row = tuple[str, str, float]  # object, answer, people's mark


@lru_cache(maxsize=1)
def network():
    import onnxruntime
    from tokenizers import Tokenizer

    words = Tokenizer.from_file(str(SRC / "ocsai_tokenizer.json"))
    words.enable_truncation(512)
    words.enable_padding()
    return words, onnxruntime.InferenceSession(str(SRC / "ocsai_judge.onnx"), providers=["CPUExecutionProvider"])


def asked(object: str, answer: str) -> str:
    plain = lambda text: LEFT_OUT.sub("", text).strip()
    question = f"What is a surprising use for {'an' if object[0] in 'aeiou' else 'a'} {object.upper()}"
    return f"autscore question: {question} </s> response: {plain(answer)} </s>"


def scores(pairs: Sequence[tuple[str, str]]) -> dict[tuple[str, str], float]:
    """How original it finds an answer to an object, 1 to 5."""
    import numpy

    words, net = network()
    order, out = sorted(set(pairs), key=lambda p: (len(p[1]), p)), {}
    for k in range(0, len(order), 64):
        part = words.encode_batch([asked(*p) for p in order[k : k + 64]])
        given = {"input_ids": [x.ids for x in part], "attention_mask": [x.attention_mask for x in part]}
        got = net.run(["score"], {name: numpy.array(rows, dtype=numpy.int64) for name, rows in given.items()})[0]
        out |= zip(order[k : k + 64], map(float, got.reshape(-1)))
    return out


def answers(*parts: str) -> list[Row]:
    """Those to all 21 objects in these parts of the study: it was trained on "train", "val" told when to stop, "test" it never saw."""
    return ratings(False, parts) + ratings(True, parts)


def agreement(rows: Sequence[Row], judged: dict[tuple[str, str], float]) -> dict:
    """With people's marks within the objects, and by how much it marks higher than people do."""
    by = collections.defaultdict(list)
    for object, answer, mark in rows:
        by[object].append((judged[object, answer], mark))
    apart = [(x - statistics.fmean(a for a, _ in v), y - statistics.fmean(b for _, b in v)) for v in by.values() for x, y in v]
    return {"answers": len(rows), "agreement within objects": correlation(apart), "marks higher by": statistics.fmean(x - y for v in by.values() for x, y in v)}


def checked() -> dict:
    """All answers it was not trained on, the ones that are the bare name of a thing, and of these the ones whose thing no answer
    it was trained on names."""
    m, rows = memory(), answers("test")
    named = lambda answer: got if (got := thing(answer, m.ids)) and got in answer.lower() and len(answer.split()) <= 3 else None
    known = {(o, w) for o, a, _ in answers("train", "val") for w in (thing(a, m.ids), *a.lower().split())}
    kinds = {"all": rows, "a bare thing": [r for r in rows if named(r[1])]}
    kinds["a bare thing that is new to it"] = [r for r in kinds["a bare thing"] if (r[0], named(r[1])) not in known]
    judged = scores([(o, a) for o, a, _ in rows])
    return {kind: agreement(theirs, judged) for kind, theirs in kinds.items()}


def main() -> int:
    for kind, got in checked().items():
        print(kind, rounded(got))
    return 0


if __name__ == "__main__":
    sys.exit(main())
