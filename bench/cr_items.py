"""The remote associates items: the choosing items and the 144 with solving rates of people."""

import csv
import io
import re
import zipfile
from pathlib import Path

SCRATCH = Path("/tmp/claude-0/s/370711979819/scratchpad")


def cues_of(r, names):
    return tuple(r[n].strip().lower() for n in names)


def people():
    """The 144 items of Bowden and Jung-Beeman: cues, answer, share of people who solved it in 2, 7, 15 and 30 s."""
    z = zipfile.ZipFile(SCRATCH / "dl_cr_cra_network_analysis/repo.zip")
    name = next(n for n in z.namelist() if n.endswith("144_cleaned.csv"))
    out = []
    for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig", errors="replace")):
        rates = {}
        for s in (2, 7, 15, 30):
            m = re.match(r"\s*([\d.]+)\s*$", r[f"{s}sec_pct_solving"] or "")
            rates[s] = float(m[1]) / 100 if m else None
        out.append((cues_of(r, ("cue1", "cue2", "cue3")), r["solution"].strip().lower(), rates))
    return out


def others():
    """The other items: none in the 144, none that shares two cues with one of them."""
    known = [frozenset(c) for c, _, _ in people()]
    out, seen = [], set()
    with open(SCRATCH / "cr/cra/items.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            cues = cues_of(r, ("prompt1", "prompt2", "prompt3"))
            if any(len(frozenset(cues) & k) >= 2 for k in known) or frozenset(cues) in seen:
                continue
            seen.add(frozenset(cues))
            out.append((cues, r["stem"].strip().lower(), str(int(float(r["item num"])))))
    return out
