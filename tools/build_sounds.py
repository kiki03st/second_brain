"""How words end when they are said: `brain/data/creative/sounds.tsv` from the CMU Pronouncing Dictionary.

    python tools/build_sounds.py cmudict.dict .cache/creative/memory.sqlite brain/data/creative/sounds.tsv

For every noun and verb of the memory that people use: how many syllables it has and its rhyme, which is all that is said from the
vowel said loudest to the end. The dictionary is https://github.com/cmusphinx/cmudict and keeps its notice.
"""

import argparse
import sqlite3
from pathlib import Path

NOTICE = """# how many syllables a word has and how it ends when it is said: word, syllables, rhyme. Made by tools/build_sounds.py from the
# CMU Pronouncing Dictionary, https://github.com/cmusphinx/cmudict
# Copyright (C) 1993-2015 Carnegie Mellon University. All rights reserved.
# Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following
# conditions are met: 1. Redistributions of source code must retain the above copyright notice, this list of conditions and the
# following disclaimer. The contents of this file are deemed to be source code. 2. Redistributions in binary form must reproduce the
# above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided
# with the distribution.
# THIS SOFTWARE IS PROVIDED BY CARNEGIE MELLON UNIVERSITY ``AS IS'' AND ANY EXPRESSED OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
# LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL
# CARNEGIE MELLON UNIVERSITY NOR ITS EMPLOYEES BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
# INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE
# OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
"""


def rhyme(sounds: list[str]) -> str:
    """From the loudest vowel on, or from the last vowel that is not said weakly."""
    loud = [k for k, s in enumerate(sounds) if s[-1] == "1"] or [k for k, s in enumerate(sounds) if s[-1] == "2"] or [k for k, s in enumerate(sounds) if s[-1].isdigit()]
    return " ".join(s.rstrip("012") for s in sounds[loud[-1]:])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("dictionary", type=Path)
    parser.add_argument("memory", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    known = {text for text, in sqlite3.connect(args.memory).execute("select text from word where freq >= 1.2 and conc >= 2")}
    rows = {}
    for line in args.dictionary.read_text(encoding="utf-8").splitlines():
        word, *sounds = line.split("#")[0].split()
        if word in known and word not in rows and any(s[-1].isdigit() for s in sounds):
            rows[word] = f"{word}\t{sum(s[-1].isdigit() for s in sounds)}\t{rhyme(sounds)}\n"
    args.out.write_text(NOTICE + "".join(rows[w] for w in sorted(rows)), encoding="utf-8")
    print(len(rows), "words")


if __name__ == "__main__":
    main()
