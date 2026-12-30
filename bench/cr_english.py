"""People's answers in other languages, put into English by an open language model, so that every judge reads all of them in one language.

    python bench/cr_english.py MODEL.gguf again      the answers that the lists of a part need (`creative_kinds`), into .cache/creative/test/english/answers.json

The model is none of the raters. It sees the question and one answer, and is asked to change nothing: neither to mend what is odd nor to explain
it. What it has done is kept, so that it goes on where it stopped. Nothing of it is in this repository. Needs llama-cpp-python and numpy.
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import cr_data
import cr_kinds
import creative_kinds

ASK = ("Translate what somebody wrote into English. They answered a task, and the task is given only so that you know what the answer is about. Translate the answer as it is, short if it is short, "
       "with its jokes and its mistakes in thinking, and add nothing. Write only the translation, on one line.\n\nTask: {}\nAnswer in {}: {}\nThe answer in English:")
AT_ONCE = 64  # so many are written before they are saved
LONGEST = 40  # lines of about ten words that a translation may have


def asked(kind: str, question: str, answer: str) -> str:
    return ASK.format(cr_kinds.asked(kind, question), cr_kinds.KINDS[kind][1].capitalize(), " ".join(answer.split()))


def one_line(written: str, answer: str) -> str:
    """The first line of it, without the marks around it; what came to nothing stays as it was."""
    line = next((x.strip() for x in written.splitlines() if x.strip()), "")
    return line.strip("\"“”„").strip() or answer


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model")
    parser.add_argument("part", choices=tuple(creative_kinds.PARTS))
    args = parser.parse_args()
    import numpy as np
    from creative_model import Model

    path = cr_data.SRC / "english" / "answers.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    some, start = creative_kinds.foreign(args.part), time.time()
    done, model, rng = dict(cr_kinds.translated()), Model(args.model), np.random.default_rng(17)
    for k in range(0, len(some), AT_ONCE):
        now = some[k : k + AT_ONCE]
        for (kind, _, answer), text in zip(now, model.writes([asked(*x) for x in now], [min(LONGEST, 3 + len(x[2]) // 30) for x in now], rng, heat=0.3)):
            done[f"{cr_kinds.KINDS[kind][1]} {answer}"] = one_line(text, answer)
        path.write_text(json.dumps(done, ensure_ascii=False, indent=0), encoding="utf-8")
        print(f"{k + len(now)} of {len(some)}, {(time.time() - start) / (k + len(now)):.2f} s each", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
