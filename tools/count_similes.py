"""Count in books what is said to be as something as what, for brain/data/creative/similes.tsv.

    python tools/count_similes.py

Streams the 2.5 GB of five-word sequences that Google Books holds from "as" on ("as slow as a snail", "as black as coal .")
and keeps those of a comparison, from 1950 on. Nothing else of it is stored. Google lists a sequence when it occurs forty
times or more, so rare comparisons are missing, and it cuts "as big as a football field" after "football".

"As long as the", "as far as" and the like are no comparisons. For such words only "as long as a" counts. Nor does "as good
as mine" compare with a mine: words that stand for something said before, and "as soon as possible", are left out. So is what
is never said (brain/data/creative/unsaid.txt and peoples.txt).

The table is committed, because it takes minutes to stream. After the notice one line per quality: the quality, a tab, and
what is compared with it, each with the number of times, the most first.
"""

import argparse
import collections
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from brain.calc.creative.words import GRAMMAR, UNSAID

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "brain/data/creative/similes.tsv"
BOOKS = "https://storage.googleapis.com/books/ngrams/books/googlebooks-eng-all-5gram-20120701-as.gz"
NOTICE = "# Derived from the Google Books Ngram data (https://storage.googleapis.com/books/ngrams/books/datasetsv3.html), Creative Commons Attribution 3.0 Unported License.\n"
SAID = re.compile(r"as ([a-z]+) as (?:(a|an|the) ([a-z]+)|([a-z]+) [.,;!?])")
JOINS = frozenset("long far soon well much many good often little".split())  # "as long as the war lasts" compares nothing
NOTHING = GRAMMAR | frozenset(  # words that stand for something said before or for nothing in particular
    "mine yours hers ours theirs myself yourself himself herself itself ourselves yourselves themselves one ones two others other another "
    "someone somebody something anyone anybody anything everyone everybody everything none nobody nothing any some every each all both "
    "former latter first last next previous preceding same rest whole most more ever before formerly earlier usual possible practicable".split()
)


def pairs(lines) -> collections.Counter:
    """(quality, thing) with the number of times, from lines of sequence, year, times, books."""
    out: collections.Counter = collections.Counter()
    for line in lines:
        words, year, times, _ = line.split("\t")
        if year >= "1950" and (m := SAID.fullmatch(words)) and (m[1] not in JOINS or m[2] in ("a", "an")):
            out[m[1], m[3] or m[4]] += int(times)
    return collections.Counter({(quality, thing): n for (quality, thing), n in out.items()
                                if quality not in GRAMMAR and thing not in NOTHING and not UNSAID & {quality, thing}})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--books", default=BOOKS, help="where the sequences are")
    parser.add_argument("--least", type=int, default=5, help="times a comparison must be made")
    parser.add_argument("--out", type=Path, default=TABLE)
    args = parser.parse_args()
    # grep first: only one line in thousands is a comparison
    command = f"set -o pipefail; curl -sSfL --retry 3 '{args.books}' | zcat | LC_ALL=C grep -E '^as [a-z]+ as ((a|an|the) [a-z]+|[a-z]+ [.,;!?])\t'"
    with subprocess.Popen(["bash", "-c", command], stdout=subprocess.PIPE, text=True, encoding="utf-8") as found:
        counts = pairs(found.stdout)
    if found.returncode:
        raise SystemExit("the books could not be read to the end")
    rows: dict[str, list[str]] = collections.defaultdict(list)
    for (quality, thing), n in sorted(counts.items(), key=lambda x: (x[0][0], -x[1], x[0][1])):
        if n >= args.least:
            rows[quality].append(f"{thing} {n}")
    args.out.write_text(NOTICE + "".join(f"{quality}\t{', '.join(things)}\n" for quality, things in rows.items()), encoding="utf-8")
    print(f"wrote {args.out}  {args.out.stat().st_size / 1e6:.1f} MB, {sum(map(len, rows.values()))} pairs of {len(rows)} qualities")
    return 0


if __name__ == "__main__":
    sys.exit(main())
