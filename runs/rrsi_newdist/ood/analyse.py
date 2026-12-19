"""E1-E6 of docs/bench/rrsi_newdist_criteria.md from the run summaries and per-query dumps.

    python runs/rrsi_newdist/ood/analyse.py PER_QUERY_DIR [OUT.json]

PER_QUERY_DIR holds the --dump files of bench.rrsi_ood_diag (realtimeqa_<chunk>.jsonl: ids and
numbers only, kept outside the repository). Run from the repository root."""
import json
import math
import sys
from pathlib import Path

ND = Path(".")
PQ = Path(sys.argv[1])
ARMS = ["H_0", "F_old", "F_fix", "N", "K1", "K3", "K4"]

runs, per = {}, {}
for f in sorted((ND / "runs/rrsi_newdist/ood").glob("realtimeqa_*.json")):
    for r in json.loads(f.read_text())["runs"]:
        runs[r["label"]] = r
for f in sorted(PQ.glob("realtimeqa_*.jsonl")):
    for line in f.read_text().splitlines():
        d = json.loads(line)
        per[d["label"]] = {p[0]: p for p in d["per_query"]}

ids = list(per["H_0"])
for a in ARMS:
    assert list(per[a]) == ids, a
# per-query check against the summary
for a in ARMS:
    assert sum(p[6] for p in per[a].values()) == runs[a]["hits"], a


def sign(x, y):
    """exact two-sided sign test on pairs where 0/1 outcomes differ: (x better, y better, p)"""
    b = sum(1 for i, j in zip(x, y) if i > j)
    c = sum(1 for i, j in zip(x, y) if i < j)
    n = b + c
    if n == 0:
        return b, c, 1.0
    k = min(b, c)
    p = 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return b, c, min(1.0, p)


def col(a, idx, kind=None):
    return [per[a][i][idx] for i in ids if kind is None or per[a][i][2] == kind]


def summary(a):
    r = runs[a]
    na = r["per_kind"]["noanswer"]
    an = r["per_kind"]["answerable"]
    return {"acc": r["acc"], "hits": r["hits"], "ans_acc": an["acc"], "ans_hits": an["hits"],
            "na_acc": na["acc"], "na_hits": na["hits"], "hit1": r["hit1_answerable"],
            "hit1_n": sum(col(a, 4, "answerable")), "r3": r["r3"], "mrr": r["mrr"],
            "answered": r["answered"], "dev_acc": r["dev_acc"], "params": r["params"]}


S = {a: summary(a) for a in ARMS}
for a in ARMS:
    print(a, json.dumps(S[a]))

tests = {
    "E1 F_old vs H_0 acc@1": ("F_old", "H_0", 6, None),
    "E2 N vs H_0 acc@1": ("N", "H_0", 6, None),
    "E3 K4 vs N noanswer": ("K4", "N", 6, "noanswer"),
    "E4 K1 vs N hit@1 (answerable)": ("K1", "N", 4, "answerable"),
    "E5 K4 vs N acc@1": ("K4", "N", 6, None),
    "E5 K4 vs K1 acc@1": ("K4", "K1", 6, None),
    "E5 K4 vs K3 acc@1": ("K4", "K3", 6, None),
    "F_fix vs F_old acc@1": ("F_fix", "F_old", 6, None),
    "F_fix vs H_0 acc@1": ("F_fix", "H_0", 6, None),
    "N vs F_old acc@1": ("N", "F_old", 6, None),
    "K1 vs N acc@1": ("K1", "N", 6, None),
    "K4 vs N answerable": ("K4", "N", 6, "answerable"),
}
sig = {}
for name, (a, b, idx, kind) in tests.items():
    sig[name] = sign(col(a, idx, kind), col(b, idx, kind))
    print(f"{name}: {a} better {sig[name][0]}, {b} better {sig[name][1]}, p = {sig[name][2]:.3g}")

# E6: evolve S (sources in the doc)
evS = {"H_0": 0.47860688956433634,   # runs/rrsi_coord/frontier.json trajectory t=0 (44eb003)
       "F_old": 0.6389614994934144,  # runs/rrsi/r7/A/eval.json (d716534)
       "F_fix": 0.6389614994934144,  # runs/rrsi_hopfix/r7/eval.json (ac58822)
       "N": json.loads((ND / "runs/rrsi_coord/N/eval.json").read_text())["S"],
       "K1": json.loads((ND / "runs/rrsi_coord/K1/eval.json").read_text())["S"],
       "K3": json.loads((ND / "runs/rrsi_coord/K3/eval.json").read_text())["S"],
       "K4": json.loads((ND / "runs/rrsi_coord/K4/eval.json").read_text())["S"]}
fr = json.loads((ND / "runs/rrsi_coord/frontier.json").read_text())
assert fr["trajectory"][0]["commit"].startswith("44eb003")
assert fr["trajectory"][0]["S"] == evS["H_0"]
assert json.loads((ND / "runs/rrsi/r7/A/eval.json").read_text())["S"] == evS["F_old"]
assert json.loads((ND / "runs/rrsi/r7/A/eval.json").read_text())["commit"].startswith("d716534")
assert json.loads((ND / "runs/rrsi_hopfix/r7/eval.json").read_text())["S"] == evS["F_fix"]


def ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def pearson(x, y):
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy)


xs = [evS[a] for a in ARMS]
ys = [S[a]["acc"] for a in ARMS]
rho = pearson(ranks(xs), ranks(ys))
print("evolve S", {a: round(evS[a], 4) for a in ARMS})
print("acc", {a: round(S[a]["acc"], 4) for a in ARMS})
print("spearman", rho, ranks(xs), ranks(ys))

out = {"summary": S, "sign_tests": {k: {"a_better": v[0], "b_better": v[1], "p": v[2]}
                                   for k, v in sig.items()},
       "evolve_S": evS, "spearman": rho}
if len(sys.argv) > 2:
    Path(sys.argv[2]).write_text(json.dumps(out, indent=1) + "\n")
