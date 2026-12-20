"""Test-set runs of the selection-rule replay finals (docs/bench/rrsi_rule_criteria.md).

    python -m bench.rrsi_rule_test measure --korquad KQ_TRAIN --realtimeqa KRT --scratch DIR
                                           [--sets t_kq,t_rt,full,id]
    python -m bench.rrsi_rule_test analyse --scratch DIR

Reads the finals from runs/rrsi_rule/summary.json (committed before any test run). Each distinct
final (by tree of brain/calc/harness/) is measured once on T_kq, T_rt and KLUE-MRC full
(bench.rrsi_ood_diag, identity roots, per-query dumps kept in DIR/rr_dump/, ids and numbers only)
and on ID held-out (bench.rrsi_eval --set id --runs 1). `analyse` writes runs/rrsi_rule/test/
analysis.json: the test table, exact two-sided sign tests on per-query differences against R0's
final, and F2-F5.
"""

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

from bench.rrsi_rule_replay import OUT, ROOT, read, tree, write

TEST = OUT / "test"
OOD_SETS = ("t_kq", "t_rt", "full")


def finals():
    """[(name, commit, tree, evolve S)]: one per distinct final tree, named by its rules."""
    summ = read(OUT / "summary.json")
    by = {}
    for r in sorted(summ):
        f = summ[r]["final"]
        by.setdefault(f["tree"], {"rules": [], "commit": f["commit"], "S": f["S"]})["rules"].append(r)
    return [("=".join(v["rules"]), v["commit"], t, v["S"]) for t, v in by.items()]


def extract(commit, scratch):
    root = Path(scratch) / "rr-trees" / tree(commit)[:12]
    if not (root / "brain" / "calc" / "harness" / "__init__.py").exists():
        root.mkdir(parents=True, exist_ok=True)
        tar = subprocess.run(["git", "-C", str(ROOT), "archive", commit, "brain/calc/harness"],
                             check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", str(root)], input=tar, check=True)
    return root


def measure(args):
    sets = args.sets.split(",")
    dump = Path(args.scratch) / "rr_dump"
    dump.mkdir(parents=True, exist_ok=True)
    fs = finals()
    for s in sets:
        if s == "id":
            for name, commit, tr, _ in fs:
                out = TEST / f"id_{tr[:12]}.json"
                if out.exists():
                    continue
                root = extract(commit, args.scratch)
                cmd = [sys.executable, "-m", "bench.rrsi_eval", "--set", "id", "--harness-root",
                       str(root), "--runs", "1", "--jobs", "2", "--label", name, "--commit",
                       commit, "--json", str(out)]
                _run(cmd, TEST / f"id_{tr[:12]}.log")
            continue
        todo = [(n, c, t) for n, c, t, _ in fs if not (TEST / s / f"{t[:12]}.json").exists()]
        for i in range(0, len(todo), 2):
            chunk = todo[i:i + 2]
            tmp = TEST / s / "_batch.json"
            tmp.parent.mkdir(parents=True, exist_ok=True)
            df = dump / f"{s}_{'_'.join(t[:12] for _, _, t in chunk)}.jsonl"
            if df.exists():
                df.unlink()
            cmd = [sys.executable, "-m", "bench.rrsi_ood_diag", "--data", s, "--commits",
                   ",".join(c for _, c, _ in chunk), "--ablations", "base", "--jobs", "2",
                   "--dump", str(df), "--json", str(tmp)]
            if s == "t_kq":
                cmd += ["--korquad", args.korquad]
            elif s == "t_rt":
                cmd += ["--realtimeqa", args.realtimeqa]
            _run(cmd, TEST / s / "batches.log", append=True)
            res = read(tmp)
            for run in res["runs"]:
                t = tree(run["commit"])
                run.update({"set": s, "tree": t, "patch": res["patch"].get(run["commit"]),
                            "dump": df.name})
                write(TEST / s / f"{t[:12]}.json", run)
            tmp.unlink()


def _run(cmd, log, append=False):
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a" if append else "w", encoding="utf-8") as f:
        f.write("# " + " ".join(cmd) + "\n")
        f.flush()
        r = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
        f.write(f"# exit {r.returncode}\n")
    if r.returncode:
        raise SystemExit(f"{cmd[2]} failed (exit {r.returncode}); see {log}")


def sign(x, y):
    """Exact two-sided sign test on the pairs where 0/1 outcomes differ: (x better, y better, p)."""
    b = sum(1 for i, j in zip(x, y) if i > j)
    c = sum(1 for i, j in zip(x, y) if i < j)
    n = b + c
    if n == 0:
        return b, c, 1.0
    p = 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n
    return b, c, min(1.0, p)


def log10_p(b, c):
    """log10 of the exact two-sided sign-test p (p itself underflows to 0.0 for large n)."""
    n, k = b + c, min(b, c)
    if n == 0:
        return 0.0
    return min(0.0, math.log10(2 * sum(math.comb(n, i) for i in range(k + 1))) - n * math.log10(2))


def _sign_rec(x, y):
    b, c, p = sign(x, y)
    return {"better": b, "worse": c, "p": p, "log10_p": log10_p(b, c)}


def per_query(scratch, s, tr):
    """{query id: correct} of a final on an OOD test set, from its dump."""
    run = read(TEST / s / f"{tr[:12]}.json")
    for line in (Path(scratch) / "rr_dump" / run["dump"]).read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        if d["commit"] == run["commit"]:
            pq = {p[0]: p[6] for p in d["per_query"]}
            assert sum(pq.values()) == run["hits"]
            return pq
    raise SystemExit(f"no dump for {s} {tr[:12]}")


def id_outcomes(tr):
    e = read(TEST / f"id_{tr[:12]}.json")
    return [x for k in sorted(e["outcomes"]) for x in e["outcomes"][k]], e


def analyse(args):
    fs = finals()
    r0 = next(f for f in fs if "R0" in f[0].split("="))
    table, signs = {}, {}
    for name, commit, tr, S in fs:
        row = {"commit": commit, "tree": tr, "evolve_S": S}
        for s in OOD_SETS:
            run = read(TEST / s / f"{tr[:12]}.json")
            row[s] = {"acc": run["acc"], "hits": run["hits"], "n": run["n"],
                      "per_kind": run["per_kind"], "r3": run["r3"], "mrr": run["mrr"],
                      "hit1": run["hit1_answerable"], "answered": run["answered"],
                      "params": run["params"]}
        _, e = id_outcomes(tr)
        row["id"] = {"S": e["S"], **{k: {"acc": v["acc"], "hits": v["hits"], "n": v["n"]}
                                    for k, v in e["sets"].items()}}
        row["drop"] = S - e["S"]
        table[name] = row
    for name, _, tr, _ in fs:
        if name == r0[0]:
            continue
        signs[name] = {}
        for s in OOD_SETS:
            a, b = per_query(args.scratch, s, tr), per_query(args.scratch, s, r0[2])
            assert list(a) == list(b)
            ids = list(a)
            signs[name][s] = _sign_rec([a[i] for i in ids], [b[i] for i in ids])
        x, _ = id_outcomes(tr)
        y, _ = id_outcomes(r0[2])
        signs[name]["id"] = _sign_rec(x, y)
    base = table[r0[0]]
    verdicts = {}
    for name in table:
        if name == r0[0]:
            continue
        row, sg = table[name], signs[name]
        f2 = row["t_rt"]["acc"] > base["t_rt"]["acc"] and sg["t_rt"]["p"] < 0.05
        f3 = row["t_kq"]["acc"] >= base["t_kq"]["acc"] - 0.005
        f4 = row["id"]["S"] >= base["id"]["S"] - 0.01
        f5 = row["drop"] < base["drop"]
        verdicts[name] = {"F2": f2, "F3": f3, "F4": f4, "F5": f5,
                          "mean_T": (row["t_kq"]["acc"] + row["t_rt"]["acc"]) / 2}
    passing = [n for n, v in verdicts.items() if v["F2"] and v["F3"] and v["F4"]]
    rec = max(passing, key=lambda n: verdicts[n]["mean_T"]) if passing else None
    out = {"r0_final": r0[0], "table": table, "sign_tests_vs_r0": signs, "verdicts": verdicts,
           "pass_F2_F4": passing, "recommended": rec}
    write(TEST / "analysis.json", out)
    print(json.dumps({"verdicts": verdicts, "signs": signs, "recommended": rec}, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("measure")
    p.add_argument("--korquad", required=True)
    p.add_argument("--realtimeqa", required=True)
    p.add_argument("--scratch", required=True)
    p.add_argument("--sets", default="t_kq,t_rt,full,id")
    p = sub.add_parser("analyse")
    p.add_argument("--scratch", required=True)
    args = ap.parse_args(argv)
    (measure if args.cmd == "measure" else analyse)(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
