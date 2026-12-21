"""Test-set analysis of the R1 live rounds' final (docs/bench/rrsi_r1_criteria.md, docs/bench/rrsi_r1.md).

    python -m bench.rrsi_r1_test analyse --dump DIR

Arms: R1F (the round-7 final, b4fa5df = r7A, harness tree identical to the branch head's),
21317b7 (round-4 R1), d716534 (R0 final), H_0 (44eb003). Each was measured on T_kq2, T_kq, T_rt
and KLUE full with bench.rrsi_ood_diag (identity roots, --jobs 1, 5 GB RLIMIT_DATA), results in
runs/rrsi_r1/test/<set>/<arm>.json and per-query dumps DIR/<set>_<arm>.jsonl (not committed).
ID comes from the existing runs (same commit, same set): R1F runs/rrsi_r1/r8_id.json, the other
three runs/rrsi_rule/test/id_<tree12>.json. `analyse` writes runs/rrsi_r1/test/analysis.json:
the test table, exact two-sided sign tests of every arm against R1F on every set, and H1-H6.
"""

import argparse
import json
import sys
from pathlib import Path

from bench.rrsi_rule_test import _sign_rec

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs" / "rrsi_r1"
TEST = RUNS / "test"
SETS = ("t_kq2", "t_kq", "t_rt", "full")
FINAL = "R1F"
# arm: (commit, evolve S, ID file)
ARMS = {
    "R1F": ("b4fa5df4c0e39ec86a4621b799c873dc26943cbb", None, RUNS / "r8_id.json"),
    "21317b7": ("21317b7fdd4847d012136c2867d6ab806c24eb73", 0.5946960486322188,
                ROOT / "runs" / "rrsi_rule" / "test" / "id_6970171ac6c0.json"),
    "d716534": ("d7165341cb89aa0725b85d842f52a961442218f2", 0.6389614994934144,
                ROOT / "runs" / "rrsi_rule" / "test" / "id_bf9382224672.json"),
    "H_0": ("44eb0032e74c66c2faac2ffe8e83ef2e9b3f3ef3", 0.47860688956433634,
            ROOT / "runs" / "rrsi_rule" / "test" / "id_f7b09bfd7497.json"),
}
# the criteria's fixed bars
H1_BAR = 0.6159   # R0 final ID 0.6259 - 0.01
H4_BAR = 0.0131   # R0 final's evolve-to-ID drop
H5_BAR = 0.584


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def final_evolve_S():
    """The final's evolve S: the accepted r7A record in history.jsonl."""
    for line in (RUNS / "history.jsonl").read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        if d["t"] == 7 and d["variant"] == "r7A" and d["accepted"]:
            return d["S"]
    raise SystemExit("no accepted r7A in history.jsonl")


def run_of(s, arm):
    d = read(TEST / s / f"{arm}.json")
    (r,) = d["runs"]
    assert r["commit"] == ARMS[arm][0] and r["ablation"] == "base", (s, arm)
    return r


def per_query(dump, s, arm, hits):
    """{query id: correct} of an arm on a set, from its dump (checked against the run's hits)."""
    lines = (Path(dump) / f"{s}_{arm}.jsonl").read_text(encoding="utf-8").splitlines()
    (d,) = [json.loads(x) for x in lines]
    assert d["commit"] == ARMS[arm][0]
    pq = {p[0]: p[6] for p in d["per_query"]}
    assert len(pq) == len(d["per_query"]) and sum(pq.values()) == hits
    return pq


def id_outcomes(arm):
    e = read(ARMS[arm][2])
    return [x for k in sorted(e["outcomes"]) for x in e["outcomes"][k]], e


def verdicts(table, signs):
    f, h0, r0, r4 = table[FINAL], table["H_0"], table["d716534"], table["21317b7"]
    sg = signs["d716534"]["t_kq2"]
    above_r0 = f["t_kq2"]["acc"] > r0["t_kq2"]["acc"] and sg["p"] < 0.05
    return {
        "H1": {"holds": f["id"]["S"] >= H1_BAR, "final_id_S": f["id"]["S"], "bar": H1_BAR},
        "H2": {"holds": f["t_kq2"]["acc"] >= h0["t_kq2"]["acc"] - 0.01 and above_r0,
               "final": f["t_kq2"]["acc"], "H_0_minus_0.01": h0["t_kq2"]["acc"] - 0.01,
               "d716534": r0["t_kq2"]["acc"], "above_d716534_significant": above_r0},
        "H3": {"holds": f["t_rt"]["acc"] >= r4["t_rt"]["acc"] - 0.005, "final": f["t_rt"]["acc"],
               "21317b7_minus_0.005": r4["t_rt"]["acc"] - 0.005},
        "H4": {"holds": f["drop"] <= H4_BAR, "final_drop": f["drop"], "bar": H4_BAR},
        "H5": {"holds": f["full"]["acc"] >= H5_BAR, "final": f["full"]["acc"], "bar": H5_BAR},
    }


def accepted_rounds():
    out = []
    for line in (RUNS / "history.jsonl").read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        if d["t"] >= 5 and d["accepted"] and d["variant"] not in out:
            out.append(d["variant"])
    return out


def analyse(args):
    table, signs = {}, {}
    pq = {}
    for arm, (commit, S, _) in ARMS.items():
        S = final_evolve_S() if arm == FINAL else S
        row = {"commit": commit, "evolve_S": S}
        for s in SETS:
            r = run_of(s, arm)
            row[s] = {"acc": r["acc"], "hits": r["hits"], "n": r["n"], "per_kind": r["per_kind"],
                      "r3": r["r3"], "mrr": r["mrr"], "hit1": r["hit1_answerable"],
                      "answered": r["answered"], "params": r["params"]}
            pq[arm, s] = per_query(args.dump, s, arm, r["hits"])
        _, e = id_outcomes(arm)
        row["id"] = {"S": e["S"], "file": str(Path(ARMS[arm][2]).relative_to(ROOT)),
                     **{k: {"acc": v["acc"], "hits": v["hits"], "n": v["n"]}
                        for k, v in e["sets"].items()}}
        row["drop"] = S - e["S"]
        table[arm] = row
    for arm in ARMS:
        if arm == FINAL:
            continue
        signs[arm] = {}
        for s in SETS:
            a, b = pq[FINAL, s], pq[arm, s]
            assert list(a) == list(b), (arm, s)
            signs[arm][s] = _sign_rec([a[i] for i in a], [b[i] for i in a])
        x, _ = id_outcomes(FINAL)
        y, _ = id_outcomes(arm)
        assert len(x) == len(y)
        signs[arm]["id"] = _sign_rec(x, y)
    v = verdicts(table, signs)
    acc = accepted_rounds()
    v["H6"] = {"holds": bool(acc), "accepted": acc}
    out = {"final": FINAL, "table": table,
           "sign_tests_vs_final": signs,
           "sign_note": "better = queries the final gets right and the arm wrong; worse = reverse",
           "verdicts": v}
    TEST.mkdir(parents=True, exist_ok=True)
    (TEST / "analysis.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"verdicts": v, "signs": signs}, indent=1))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("analyse")
    p.add_argument("--dump", required=True, help="directory of the per-query dumps")
    args = ap.parse_args(argv)
    return analyse(args)


if __name__ == "__main__":
    sys.exit(main())
