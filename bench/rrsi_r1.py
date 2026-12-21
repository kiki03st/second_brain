"""RRSI rounds 5-7 on rule R1's line (docs/bench/rrsi_r1_criteria.md): the orchestrator's CLI.

    python -m bench.rrsi_r1 seed [--force]
    python -m bench.rrsi_r1 context --round t
    python -m bench.rrsi_r1 val --commit SHA --korquad KQ --realtimeqa KRT
    python -m bench.rrsi_r1 judge --round t --candidates runs/rrsi_r1/r5/A/eval.json ...
    python -m bench.rrsi_r1 heldout --round t --json ID.json
    python -m bench.rrsi_r1 status

Files under runs/rrsi_r1/ (as runs/rrsi/ for the original loop):

- frontier.json: delta (the original run's, from H_0's bootstrap), S*, the incumbent (commit, evolve
  S and C, V_kq and V_rt acc@1) and the trajectory. `seed` writes it from R1's replay
  (runs/rrsi_rule/R1.json), rounds 0-4: incumbent 21317b7 at t = 5.
- history.jsonl: one record per edit (rrsi_select's fields plus v_kq, v_rt and the rule). `seed`
  writes R1's rounds 0-4, with the edits of the recorded candidates (runs/rrsi/r<t>/<V>/) and
  R1's decisions. dS is evolve S minus the incumbent's (R1 judges evolve S like R0); a candidate
  that R1 found without a validation measurement (r1B, out of memory) keeps its measured evolve dS.
- val/<set>/<tree12>.json: V_kq / V_rt measurements by harness tree (bench.rrsi_ood_diag, identity
  roots, 5 GB per process); runs/rrsi_rule/val/ is read first for trees measured there.
- heldout.jsonl: ID per accepted incumbent; never read by `context` or `judge`.

Selection is brain/calc/rrsi_rules.select("R1", ...): rrsi_select's Algorithm 2 on evolve S, and a
candidate is admissible only if its V_kq and V_rt acc@1 are each >= the incumbent's - 0.005. The
component counts for novelty come from the accepted edits in history.jsonl.

`context` is rrsi_select.context plus the rule's text, the incumbent's V_kq / V_rt and, for every
past candidate on this line, its V_kq / V_rt acc@1 and verdict. It never reads heldout.jsonl or
any validation / test query.
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from brain.calc import rrsi_rules as RR
from brain.calc import rrsi_select as RS

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs" / "rrsi_r1"
RULE = ROOT / "runs" / "rrsi_rule"
REC = ROOT / "runs" / "rrsi"
START_T = 5
MEM_CAP_GB = 5

RULE_TEXT = (
    "Selection rule R1 (brain/calc/rrsi_rules.py). A candidate is judged on evolve S exactly as "
    "before (Algorithm 2: floor S' >= S* - delta, then the cost rule: if dS > delta, the relative "
    "cost change dC <= 0.15 + 20 dS; otherwise 200 dS - 2 dC + 0.5 nu > 0). In addition it is "
    "admissible only if its acc@1 on each of two validation sets is >= the incumbent's - 0.005: "
    "V_kq (Korean encyclopedia paragraphs, one memory per paragraph, every question answerable) "
    "and V_rt (Korean news articles, one memory per article, a third of the questions have no "
    "answer in the store). Among admissible candidates the highest evolve S wins (the first "
    "listed wins a tie). Validation queries and texts are never shown; only the two acc@1 numbers "
    "per candidate are.")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True,
                          text=True).stdout.strip()


def tree(commit):
    return git("rev-parse", f"{commit}:brain/calc/harness")


def rel(p):
    p = Path(p).resolve()
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)


# ---------------------------------------------------------------- seed

def recorded_edits(label):
    """The tagged edits of a replay candidate (r<t><V>, r3V0)."""
    if label == "r3V0":
        return [e for e in recorded_edits("r3A") if e.get("component") != "graph"]
    t, v = label[1], label[2]
    ev = read(REC / f"r{t}" / v / "eval.json")
    return ev.get("edits") or read(REC / f"r{t}" / v / "edits.json")


def history_records(t, cand, inc, decision, outcome, rule="R1"):
    """One record per edit of `cand` (a rules measurement dict) with R1's decision."""
    edits = cand.get("edits") or [{"component": None, "hypothesis": None}]
    dS = decision.get("delta_S")
    if dS is None and cand.get("S") is not None and inc.get("S") is not None:
        dS = cand["S"] - inc["S"]
    dC = decision.get("delta_C")
    if dC is None and cand.get("S") is not None:
        dC = RS.relative_cost_change(cand.get("C"), inc.get("C"))
    out = []
    for k, e in enumerate(edits, 1):
        out.append({
            "t": t, "variant": cand.get("label"), "edit_id": e.get("id") or f"E{k}",
            "component": e.get("component"), "hypothesis": e.get("hypothesis"),
            "delta_S": None if dS is None else round(dS, 6),
            "delta_C": None if dC is None else round(dC, 6),
            "accepted": outcome == "ACCEPTED", "outcome": outcome,
            "S": None if cand.get("S") is None else round(cand["S"], 6), "C": cand.get("C"),
            "v_kq": cand.get("v_kq"), "v_rt": cand.get("v_rt"),
            "novelty": decision.get("novelty", 0), "bundle": len(cand.get("edits") or []),
            "commit": cand.get("commit"), "diff": cand.get("diff"), "rule": rule,
            "detail": (decision.get("reason") or "")[:600]})
    return out


def seed(r1, original_frontier):
    """(frontier, history records) of R1's line at t = START_T from the replay."""
    inc_keys = ("label", "commit", "tree", "S", "C", "v_kq", "v_rt", "evolve_source")
    traj, recs = [], []
    for r in r1["rounds"][:START_T]:
        inc = r["incumbent"]
        traj.append({"t": r["t"], **{k: inc.get(k) for k in ("S", "C", "commit", "v_kq", "v_rt")},
                     "label": inc.get("label")})
        for c in r["candidates"]:
            cand = dict(c)
            cand["edits"] = recorded_edits(c["label"])
            recs += history_records(r["t"], cand, inc, c["decision"], c["outcome"])
    fin = r1["rounds"][START_T - 1]
    w = next(c for c in fin["candidates"] if c["label"] == fin["winner"])
    inc = {"t": START_T, **{k: w.get(k) for k in inc_keys}, "eval": w.get("evolve_source")}
    traj.append({"t": START_T, **{k: w.get(k) for k in ("S", "C", "commit", "v_kq", "v_rt")},
                 "label": w["label"]})
    fr = {"rule": "R1", "val_floor": RR.VAL_FLOOR, "config": original_frontier["config"],
          "delta": r1["delta"], "calibration": original_frontier.get("calibration"),
          "S_star": fin["S_star_after"], "incumbent": inc, "trajectory": traj,
          "seeded_from": "runs/rrsi_rule/R1.json rounds 0-4"}
    return fr, recs


def with_fresh_cost(fr, ev, path):
    """The frontier with the incumbent's C (and eval path) from a fresh evolve evaluation of the
    same harness: candidates are timed under the load of this run, not the replay's."""
    inc = fr["incumbent"]
    if ev.get("S") != inc["S"]:
        raise SystemExit(f"fresh evaluation S {ev.get('S')} != incumbent S {inc['S']}")
    if ev.get("commit") and git("rev-parse", ev["commit"]) != inc["commit"]:
        raise SystemExit(f"fresh evaluation commit {ev['commit']} != incumbent {inc['commit']}")
    fr = json.loads(json.dumps(fr))
    fr["incumbent"].update({"C_replay": inc["C"], "C": ev["C"], "eval": path,
                            "harness_digest": ev.get("harness_digest")})
    fr["trajectory"][-1]["C"] = ev["C"]
    return fr


# ---------------------------------------------------------------- context

def context(fr, hist, t):
    """rrsi_select's context plus the rule text and validation numbers of this line."""
    ctx = RS.context(fr, hist, t)
    ctx["rule"] = {"name": "R1", "text": RULE_TEXT, "val_floor": RR.VAL_FLOOR}
    ctx["incumbent"] = {k: fr["incumbent"].get(k) for k in
                        ("t", "label", "commit", "S", "C", "v_kq", "v_rt")}
    ctx["S_star_note"] = "S* is the best evolve S accepted so far on this line"
    keys = ("t", "variant", "edit_id", "component", "hypothesis", "S", "delta_S", "delta_C",
            "v_kq", "v_rt", "outcome", "bundle", "detail")
    ctx["history"] = [{k: r.get(k) for k in keys} for r in hist.records()]
    seen, cands = set(), []
    for r in hist.records():
        key = (r["t"], r["variant"])
        if key in seen:
            continue
        seen.add(key)
        cands.append({"t": r["t"], "candidate": r["variant"], "S": r.get("S"),
                      "v_kq": r.get("v_kq"), "v_rt": r.get("v_rt"), "verdict": r.get("outcome"),
                      "reason": r.get("detail")})
    ctx["candidates"] = cands
    return ctx


# ---------------------------------------------------------------- validation

def val_cached(s, tr):
    for base in (RUNS / "val", RULE / "val"):
        p = base / s / f"{tr[:12]}.json"
        if p.exists():
            return read(p)
    return None


def _cap_memory():
    import resource
    cap = MEM_CAP_GB * 1024 ** 3
    resource.setrlimit(resource.RLIMIT_DATA, (cap, cap))


def measure_val(commit, korquad, realtimeqa, sets=RR.VAL_SETS, jobs=1):
    """V_kq / V_rt acc@1 of a commit (cached by harness tree)."""
    tr = tree(commit)
    out = {}
    for s in sets:
        v = val_cached(s, tr)
        if v is None:
            tmp = RUNS / "val" / s / f"_{tr[:12]}.tmp.json"
            logf = RUNS / "val" / s / f"{tr[:12]}.log"
            tmp.parent.mkdir(parents=True, exist_ok=True)
            cmd = [sys.executable, "-m", "bench.rrsi_ood_diag", "--data", s, "--commits", commit,
                   "--ablations", "base", "--jobs", str(jobs), "--json", str(tmp)]
            cmd += ["--korquad", korquad] if s == "v_kq" else ["--realtimeqa", realtimeqa]
            with open(logf, "w", encoding="utf-8") as f:
                f.write(f"# {time.strftime('%Y-%m-%d %H:%M:%S')} {' '.join(cmd[1:])}\n")
                f.flush()
                r = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT,
                                   preexec_fn=_cap_memory)
                f.write(f"# {time.strftime('%Y-%m-%d %H:%M:%S')} exit {r.returncode}\n")
            if r.returncode:
                v = {"set": s, "commit": commit, "tree": tr,
                     "error": f"rrsi_ood_diag exit {r.returncode}; see {rel(logf)}"}
            else:
                res = read(tmp)
                v = res["runs"][0]
                v.update({"set": s, "tree": tr, "patch": res.get("patch", {}).get(commit)})
                tmp.unlink()
            write(RUNS / "val" / s / f"{tr[:12]}.json", v)
        out[s] = v
    return out


# ---------------------------------------------------------------- judge

def measurement(ev, path=None):
    """A rules measurement dict from a candidate's eval.json (S, C) and its validation cache."""
    m = {"label": ev.get("label"), "commit": ev.get("commit"), "edits": ev.get("edits") or [],
         "S": ev.get("S"), "C": ev.get("C"), "diff": ev.get("diff"), "eval_path": path,
         "harness_digest": ev.get("harness_digest")}
    if ev.get("gate_failure"):
        m["gate_failure"] = ev["gate_failure"]
        m["S"] = None
    if m["S"] is not None and m["commit"]:
        tr = tree(m["commit"])
        m["tree"] = tr
        for s in RR.VAL_SETS:
            v = val_cached(s, tr)
            m[s] = None if v is None or "error" in v else v.get("acc")
    return m


def judge_round(fr, hist, t, cands):
    """R1 for round t: (new frontier, decisions, winner index); appends the history."""
    if hist.has_round(t):
        raise SystemExit(f"round {t} is already in {hist.path}")
    if len(fr["trajectory"]) != t + 1:
        raise SystemExit(f"round {t} needs a trajectory up to t={t}; the frontier has "
                         f"{len(fr['trajectory'])} entries")
    inc = fr["incumbent"]
    counts = hist.incumbent_component_counts()
    win, ds = RR.select("R1", cands, inc, fr["S_star"], fr["delta"], counts)
    for i, (c, d) in enumerate(zip(cands, ds)):
        outcome = (c.get("gate_failure") or "not_evaluated") if c.get("S") is None else (
            "ACCEPTED" if i == win else ("LOST" if d.admissible else "REJECTED"))
        dd = {"delta_S": d.delta_S, "delta_C": d.delta_C, "novelty": d.novelty, "reason": d.reason}
        for rec in history_records(t, c, inc, dd, outcome):
            hist.append(rec)
    new = json.loads(json.dumps(fr))
    if win is not None:
        w = cands[win]
        new["incumbent"] = {"t": t + 1, "label": w.get("label"), "commit": w.get("commit"),
                            "tree": w.get("tree"), "S": w["S"], "C": w["C"], "v_kq": w["v_kq"],
                            "v_rt": w["v_rt"], "eval": w.get("eval_path"),
                            "harness_digest": w.get("harness_digest")}
        new["S_star"] = max(fr["S_star"], w["S"])
    i = new["incumbent"]
    new["trajectory"] = new["trajectory"][:t + 1] + [
        {"t": t + 1, **{k: i.get(k) for k in ("S", "C", "commit", "v_kq", "v_rt", "label")}}]
    return new, ds, win


# ---------------------------------------------------------------- CLI

def main(argv=None):
    from dataclasses import asdict
    ap = argparse.ArgumentParser(prog="python -m bench.rrsi_r1")
    ap.add_argument("--runs-dir", default=str(RUNS))
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("seed")
    p.add_argument("--force", action="store_true")
    p.add_argument("--r1", default=str(RULE / "R1.json"))
    p.add_argument("--incumbent-eval", help="a fresh evolve evaluation of the incumbent: its C "
                   "replaces the replay's (same S and outcomes required; C moves with load)")
    p = sub.add_parser("context")
    p.add_argument("--round", type=int, required=True)
    p = sub.add_parser("val")
    p.add_argument("--commit", required=True)
    p.add_argument("--korquad", required=True)
    p.add_argument("--realtimeqa", required=True)
    p.add_argument("--jobs", type=int, default=1)
    p = sub.add_parser("judge")
    p.add_argument("--round", type=int, required=True)
    p.add_argument("--candidates", nargs="+", required=True)
    p = sub.add_parser("heldout")
    p.add_argument("--round", type=int, required=True)
    p.add_argument("--json", required=True)
    sub.add_parser("status")
    args = ap.parse_args(argv)
    runs = Path(args.runs_dir)
    fpath, hist = runs / "frontier.json", RS.History(runs / "history.jsonl")
    pr = lambda o: print(json.dumps(o, ensure_ascii=False, indent=1))  # noqa: E731

    if args.cmd == "seed":
        if (fpath.exists() or hist.path.exists()) and not args.force:
            raise SystemExit(f"{fpath} or {hist.path} exists (use --force)")
        fr, recs = seed(read(args.r1), read(REC / "frontier.json"))
        if args.incumbent_eval:
            fr = with_fresh_cost(fr, read(args.incumbent_eval), rel(args.incumbent_eval))
        write(fpath, fr)
        hist.path.unlink(missing_ok=True)
        for r in recs:
            r["ts"] = "seed"
            hist.append(r)
        pr({k: fr[k] for k in ("delta", "S_star", "incumbent")} | {"edits": len(recs)})
    elif args.cmd == "context":
        pr(context(read(fpath), hist, args.round))
    elif args.cmd == "val":
        res = measure_val(args.commit, args.korquad, args.realtimeqa, jobs=args.jobs)
        pr({s: {k: v.get(k) for k in ("acc", "tree", "error") if k in v} for s, v in res.items()})
        return 1 if any("error" in v for v in res.values()) else 0
    elif args.cmd == "judge":
        cands = [measurement(read(c), rel(c)) for c in args.candidates]
        new, ds, win = judge_round(read(fpath), hist, args.round, cands)
        write(fpath, new)
        out = {"round": args.round, "rule": "R1",
               "winner": None if win is None else ds[win].variant,
               "S_star": new["S_star"], "incumbent": new["incumbent"],
               "candidates": [{k: c.get(k) for k in ("label", "commit", "S", "C", "v_kq", "v_rt",
                                                     "gate_failure")} for c in cands],
               "decisions": [asdict(d) for d in ds]}
        write(runs / f"r{args.round}" / "judge.json", out)
        pr(out)
    elif args.cmd == "heldout":
        ev = read(args.json)
        rec = {"t": args.round, "set": ev.get("set"), "S": ev["S"], "C": ev.get("C"),
               "harness_digest": ev.get("harness_digest"), "label": ev.get("label"),
               "commit": ev.get("commit"),
               "sets": {k: {"acc": m["acc"], "hits": m["hits"], "n": m["n"]}
                        for k, m in ev["sets"].items()}}
        RS.History(runs / "heldout.jsonl").append(rec)
        pr(rec)
    elif args.cmd == "status":
        fr = read(fpath)
        pr({"delta": fr["delta"], "S_star": fr["S_star"], "incumbent": fr["incumbent"],
            "trajectory": fr["trajectory"], "edits": len(hist.records())})
    return 0


if __name__ == "__main__":
    sys.exit(main())
