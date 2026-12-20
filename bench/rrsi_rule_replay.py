"""Replay the RRSI rounds under the selection-rule variants R0-R3 (docs/bench/rrsi_rule_criteria.md).

    python -m bench.rrsi_rule_replay run --korquad KQ_TRAIN --realtimeqa KRT --scratch DIR
                                         [--rules R0,R1,R2,R3] [--rounds 8] [--dry]

For each rule, rounds 0..7 are walked over the candidate pool (POOL: the recorded A and B of
runs/rrsi/r<t>/, round 3's accepted bundle without the second hop, round 6's accepted bundle split
into coord-only and Q_DISCOUNT-only). A candidate whose recorded base harness is not the rule's
incumbent is rebuilt: its diff (recorded base -> candidate, brain/calc/harness/ only) is applied
to the incumbent with `git apply --3way` in a scratch worktree and committed (local branch
rule/build/...); one that does not apply is dropped and logged. Measurements are keyed by the git
tree hash of brain/calc/harness/:

- evolve S and C: a committed evaluation of the same tree (RECORDED, the original run first), or
  else `bench.rrsi_eval --set evolve --runs 3 --jobs 2` on the tree extracted with git archive;
- V_kq and V_rt acc@1: `bench.rrsi_ood_diag --data v_kq|v_rt` (identity roots), for every state.

Every measurement is cached under runs/rrsi_rule/ (evolve/<tree12>.json, val/<set>/<tree12>.json,
builds.json and builds/*.patch), so a restart loses at most the measurement in progress. The
rules are brain/calc/rrsi_rules.py (pure); trajectories go to runs/rrsi_rule/<rule>.json and
runs/rrsi_rule/summary.json. --dry decides with what is cached and lists what is missing.
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from brain.calc import rrsi_rules as RR

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "runs" / "rrsi_rule"
REC = ROOT / "runs" / "rrsi"
H0 = "44eb0032e74c66c2faac2ffe8e83ef2e9b3f3ef3"
DELTA_FROM = REC / "frontier.json"
TRAILER = ("\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n"
           "Claude-Session: https://claude.ai/code/session_01PZqDBnHHb8HjQ8guH2xEkf")

# committed evolve evaluations, in priority order (the original run first, so that R0 sees the
# recorded C); h0_evolve.json has no commit field
RECORDED = ([("runs/rrsi/h0_evolve.json", H0)]
            + [(f"runs/rrsi/r{t}/{v}/eval.json", None) for t in range(8) for v in "AB"]
            + [(f"runs/rrsi_hopfix/variants/{v}/eval.json", None) for v in ("V0", "V1", "V2", "V3")]
            + [(f"runs/rrsi_hopfix/r{t}/eval.json", None) for t in range(3, 8)]
            + [(f"runs/rrsi_nohop/r{t}/eval.json", None) for t in range(3, 8)]
            + [(f"runs/rrsi_coord/{a}/eval.json", None) for a in ("N", "K1", "K2", "K3", "K4")])

# the extensions of the pool (docs/bench/rrsi_rule_criteria.md, "Candidate pool")
V0 = "899cd6f6e7eebc7df554a3893a49dcd3e0553440"       # ce7feee with second_hop returning []
X6_COORD = "41b497fd920b116603393f259bb2d11de64b3e48"  # 41a0f83 with Q_DISCOUNT 0.5
X6_QDISC = "3927904a5447a98e94187fd6dab48f04225dea9a"  # 41a0f83 without the coord factor


def git(*args, cwd=ROOT, check=True, input=None):
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, input=input,
                       text=input is None or isinstance(input, str))
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr}")
    return r


def tree(commit):
    return git("rev-parse", f"{commit}:brain/calc/harness").stdout.strip()


def full(commit):
    return git("rev-parse", commit).stdout.strip()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- pool

def pool():
    """{t: [candidate]}: label, commit, base (the recorded incumbent it was made on), edits."""
    traj = read(DELTA_FROM)["trajectory"]
    out = {}
    for t in range(8):
        base = full(traj[t]["commit"])
        cands = []
        for v in "AB":
            e = read(REC / f"r{t}" / v / "eval.json")
            cands.append({"label": f"r{t}{v}", "commit": full(e["commit"]), "base": base,
                          "edits": e.get("edits") or read(REC / f"r{t}" / v / "edits.json"),
                          "source": f"runs/rrsi/r{t}/{v}"})
        if t == 3:
            edits = [x for x in cands[0]["edits"] if x["component"] != "graph"]
            cands.append({"label": "r3V0", "commit": V0, "base": base, "edits": edits,
                          "source": "runs/rrsi_hopfix/variants/V0 (round 3 bundle, hop removed)"})
        if t == 6:
            e = cands[1]["edits"]
            cands.append({"label": "r6Bc", "commit": X6_COORD, "base": base, "edits": [e[0]],
                          "source": "41a0f83 split: coord factor only (Q_DISCOUNT 0.5)"})
            cands.append({"label": "r6Bq", "commit": X6_QDISC, "base": base, "edits": [e[1]],
                          "source": "41a0f83 split: Q_DISCOUNT 1.0 only (no coord factor)"})
        out[t] = cands
    return out


# ---------------------------------------------------------------- builds

class Builder:
    """Rebuilds a candidate onto another incumbent in a scratch worktree; cached in builds.json."""

    def __init__(self, scratch):
        self.wt = Path(scratch) / "rr-build"
        self.path = OUT / "builds.json"
        self.db = read(self.path) if self.path.exists() else {}

    def _worktree(self):
        if not (self.wt / ".git").exists():
            git("worktree", "add", "-q", "--detach", str(self.wt), H0)

    def get(self, inc, cand, dry=False):
        """The candidate on incumbent commit `inc`: {"commit", "status", ...}."""
        if tree(cand["base"]) == tree(inc):
            return {"commit": cand["commit"], "status": "recorded"}
        key = f"{inc[:12]}:{cand['label']}"
        if key in self.db:
            return self.db[key]
        if dry:
            return {"commit": None, "status": "not built"}
        self._worktree()
        wt = self.wt
        git("reset", "-q", "--hard", cwd=wt)
        git("checkout", "-q", "-f", "--detach", inc, cwd=wt)
        patch = git("diff", "--binary", cand["base"], cand["commit"], "--",
                    "brain/calc/harness").stdout
        r = git("apply", "--3way", "--index", "-", cwd=wt, check=False, input=patch)
        if r.returncode:
            rec = {"commit": None, "status": "does_not_apply", "inc": inc,
                   "apply_log": r.stderr.strip().splitlines()[-8:]}
            git("reset", "-q", "--hard", cwd=wt)
        else:
            msg = (f"rrsi rule replay: {cand['label']} ({cand['commit'][:7]}, made on "
                   f"{cand['base'][:7]}) rebuilt on {inc[:7]}" + TRAILER)
            if git("diff", "--cached", "--quiet", cwd=wt, check=False).returncode == 0:
                rec = {"commit": inc, "status": "no_change", "inc": inc}
            else:
                git("commit", "-q", "-m", msg, cwd=wt)
                sha = git("rev-parse", "HEAD", cwd=wt).stdout.strip()
                git("branch", "-f", f"rule/build/{cand['label']}-on-{inc[:8]}", sha)
                p = OUT / "builds" / f"{cand['label']}_on_{inc[:12]}.patch"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(git("diff", inc, sha, "--", "brain/calc/harness").stdout,
                             encoding="utf-8")
                rec = {"commit": sha, "status": "rebuilt", "inc": inc,
                       "patch": str(p.relative_to(ROOT)),
                       "apply_log": r.stderr.strip().splitlines()[-8:]}
        rec["key"] = key
        self.db[key] = rec
        write(self.path, self.db)
        return rec


# ---------------------------------------------------------------- measurements

class Meter:
    """evolve S/C and V_kq/V_rt acc@1 per harness tree, cached."""

    def __init__(self, scratch, korquad, realtimeqa, log):
        self.scratch = Path(scratch)
        self.korquad, self.realtimeqa, self.log = korquad, realtimeqa, log
        self.recorded = {}
        for path, commit in RECORDED:
            p = ROOT / path
            if not p.exists():
                continue
            e = read(p)
            c = commit or e.get("commit")
            if not c:
                continue
            self.recorded.setdefault(tree(c), (path, e))

    # evolve
    def evolve(self, tr):
        if tr in self.recorded:
            path, e = self.recorded[tr]
            return {"S": e["S"], "C": e["C"], "source": path}
        p = OUT / "evolve" / f"{tr[:12]}.json"
        if p.exists():
            e = read(p)
            if "error" in e:
                return {"error": e["error"], "source": str(p.relative_to(ROOT))}
            return {"S": e["S"], "C": e["C"], "source": str(p.relative_to(ROOT))}
        return None

    def measure_evolve(self, commit, label):
        tr = tree(commit)
        root = self.scratch / "rr-trees" / tr[:12]
        if not (root / "brain" / "calc" / "harness" / "__init__.py").exists():
            root.mkdir(parents=True, exist_ok=True)
            tar = subprocess.run(["git", "-C", str(ROOT), "archive", commit, "brain/calc/harness"],
                                 check=True, capture_output=True).stdout
            subprocess.run(["tar", "-x", "-C", str(root)], input=tar, check=True)
        p = OUT / "evolve" / f"{tr[:12]}.json"
        logf = OUT / "evolve" / f"{tr[:12]}.log"
        p.parent.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, "-m", "bench.rrsi_eval", "--set", "evolve", "--harness-root",
               str(root), "--runs", "3", "--jobs", "2", "--label", label, "--commit", commit,
               "--json", str(p)]
        self.log(f"evolve {label} {commit[:8]} tree {tr[:12]}")
        with open(logf, "w", encoding="utf-8") as f:
            f.write(f"# {time.strftime('%Y-%m-%d %H:%M:%S')} load {_load()}\n# {' '.join(cmd)}\n")
            f.flush()
            r = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT,
                               preexec_fn=_cap_memory)
            f.write(f"# {time.strftime('%Y-%m-%d %H:%M:%S')} load {_load()} exit {r.returncode}\n")
        if r.returncode or not p.exists():
            write(p, {"error": f"rrsi_eval exit {r.returncode}", "commit": commit, "tree": tr})
        else:
            e = read(p)
            e["tree"] = tr
            write(p, e)

    # validation
    def val(self, s, tr):
        p = OUT / "val" / s / f"{tr[:12]}.json"
        return read(p) if p.exists() else None

    def measure_val(self, s, commits, jobs=2):
        """bench.rrsi_ood_diag --data s over `commits` (jobs 2), split per tree. A failed batch is
        retried one commit at a time with --jobs 1; a commit that fails alone gets an error
        record (no acc), which R1-R3 read as "no validation measurement" (not admissible)."""
        tmp = OUT / "val" / s / "_batch.json"
        logf = OUT / "val" / s / "batches.log"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, "-m", "bench.rrsi_ood_diag", "--data", s, "--commits",
               ",".join(commits), "--ablations", "base", "--jobs", str(jobs), "--json", str(tmp)]
        cmd += (["--korquad", self.korquad] if s.endswith("kq") else ["--realtimeqa", self.realtimeqa])
        self.log(f"{s} {','.join(c[:8] for c in commits)}")
        with open(logf, "a", encoding="utf-8") as f:
            f.write(f"# {time.strftime('%Y-%m-%d %H:%M:%S')} load {_load()} {s} "
                    f"{','.join(commits)}\n")
            f.flush()
            r = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT,
                               preexec_fn=_cap_memory)
            f.write(f"# {time.strftime('%Y-%m-%d %H:%M:%S')} exit {r.returncode}\n")
        if r.returncode:
            if len(commits) > 1:  # retry one at a time (a worker may have been killed, e.g. OOM)
                for c in commits:
                    self.measure_val(s, [c], jobs=1)
                return
            tr = tree(commits[0])
            write(OUT / "val" / s / f"{tr[:12]}.json",
                  {"set": s, "commit": commits[0], "tree": tr,
                   "error": f"rrsi_ood_diag exit {r.returncode} (alone, --jobs 1); see "
                            f"{logf.relative_to(ROOT)}"})
            return
        res = read(tmp)
        for run in res["runs"]:
            tr = tree(run["commit"])
            run.update({"set": s, "tree": tr, "patch": res["patch"].get(run["commit"])})
            write(OUT / "val" / s / f"{tr[:12]}.json", run)
        tmp.unlink()


MEM_CAP_GB = 5  # per process (RLIMIT_DATA, inherited by the pool workers)


def _cap_memory():
    """A harness whose memory grows without bound (r1B's soft-match cache on a 733-paragraph
    store reached 14 GB and took the machine down) fails alone instead."""
    import resource
    cap = MEM_CAP_GB * 1024 ** 3
    resource.setrlimit(resource.RLIMIT_DATA, (cap, cap))


def _load():
    try:
        return Path("/proc/loadavg").read_text().split()[0]
    except OSError:
        return "?"


# ---------------------------------------------------------------- replay

def state_of(meter, commit, label, edits):
    """The rules' measurement dict of a harness state (None fields when missing)."""
    tr = tree(commit)
    ev = meter.evolve(tr) or {}
    out = {"label": label, "commit": commit, "tree": tr, "edits": edits,
           "S": ev.get("S"), "C": ev.get("C"), "evolve_source": ev.get("source")}
    if "error" in ev:
        out["gate_failure"] = "eval_error: " + ev["error"]
    for s in RR.VAL_SETS:
        v = meter.val(s, tr)
        out[s] = None if v is None else v.get("acc")
        if v is not None and "error" in v:
            out.setdefault("val_error", {})[s] = v["error"]
    return out


def missing(meter, commits):
    """{'evolve': [commit], 'v_kq': [...], 'v_rt': [...]} not yet measured (by tree)."""
    need = {"evolve": [], **{s: [] for s in RR.VAL_SETS}}
    seen = {k: set() for k in need}
    for c in commits:
        tr = tree(c)
        if meter.evolve(tr) is None and tr not in seen["evolve"]:
            need["evolve"].append(c)
            seen["evolve"].add(tr)
        ev = meter.evolve(tr)
        if ev is not None and "error" in ev:
            continue
        for s in RR.VAL_SETS:
            if meter.val(s, tr) is None and tr not in seen[s]:
                need[s].append(c)
                seen[s].add(tr)
    return need


def measure(meter, commits, labels):
    need = missing(meter, commits)
    for c in need["evolve"]:
        meter.measure_evolve(c, labels.get(c, c[:8]))
    need = missing(meter, commits)  # a failed evolve drops its validation runs
    for s in RR.VAL_SETS:
        for i in range(0, len(need[s]), 2):
            meter.measure_val(s, need[s][i:i + 2])


def replay(rules, meter, builder, rounds=8, dry=False, log=print):
    """Walk the rounds for every rule (all rules advance a round together, so the round's
    missing measurements are made in one batch). Returns {rule: record} and the missing list
    (dry)."""
    P = pool()
    delta = read(DELTA_FROM)["delta"]
    h0 = state_of(meter, H0, "H_0", [])
    if not dry:
        measure(meter, [H0], {H0: "H_0"})
        h0 = state_of(meter, H0, "H_0", [])
    states = {r: RR.start(r, h0, delta) for r in rules}
    recs = {r: {"rule": r, "delta": delta, "start": _brief(h0), "rounds": []} for r in rules}
    gaps, stopped = [], set()
    for t in range(rounds):
        per_rule = {}
        for r in rules:
            if r in stopped:
                continue
            inc = states[r]["incumbent"]["commit"]
            cands = []
            for c in P[t]:
                b = builder.get(inc, c, dry)
                cands.append((c, b))
            per_rule[r] = cands
        commits = sorted({b["commit"] for cs in per_rule.values() for _, b in cs if b["commit"]})
        labels = {b["commit"]: c["label"] for cs in per_rule.values() for c, b in cs if b["commit"]}
        if dry:
            m = missing(meter, commits)
            if any(m.values()):
                gaps.append({"t": t, **{k: [labels.get(x, x[:8]) + "@" + x[:8] for x in v]
                                        for k, v in m.items()}})
        else:
            measure(meter, commits, labels)
        for r in per_rule:
            if any(b["status"] == "not built" for _, b in per_rule[r]):
                recs[r]["incomplete_at"] = t
                stopped.add(r)
                continue
            ms = []
            for c, b in per_rule[r]:
                if b["commit"] is None:
                    ms.append({"label": c["label"], "edits": c["edits"],
                               "gate_failure": b["status"], "build": b})
                    continue
                x = state_of(meter, b["commit"], c["label"], c["edits"])
                x["build"] = b
                ms.append(x)
            inc_m = states[r]["incumbent"]
            S_star = states[r]["S_star"]
            if any(x.get("S") is None and not x.get("gate_failure") for x in ms) or (
                    r != "R0" and any(x.get(s) is None for x in ms + [inc_m]
                                      if not x.get("gate_failure") and not x.get("val_error")
                                      for s in RR.VAL_SETS)):
                recs[r]["incomplete_at"] = t
                stopped.add(r)
                continue
            new, win, ds = RR.step(states[r], ms)
            recs[r]["rounds"].append({
                "t": t, "incumbent": _brief(inc_m), "S_star_before": S_star,
                "candidates": [{**_brief(x), "build": x.get("build"),
                                "decision": {k: v for k, v in vars(d).items()
                                             if k not in ("rule", "variant", "components")},
                                "outcome": ("ACCEPTED" if i == win else
                                            "LOST" if d.admissible else
                                            "REJECTED" if x.get("S") is not None else
                                            x.get("gate_failure"))}
                               for i, (x, d) in enumerate(zip(ms, ds))],
                "winner": None if win is None else ms[win]["label"],
                "S_star_after": new["S_star"]})
            states[r] = new
            log(f"{r} round {t}: winner {recs[r]['rounds'][-1]['winner']}")
    for r in rules:
        recs[r]["final"] = _brief(states[r]["incumbent"])
        recs[r]["S_star"] = states[r]["S_star"]
    return recs, gaps


def _brief(x):
    out = {k: x.get(k) for k in ("label", "commit", "tree", "S", "C", "v_kq", "v_rt",
                                 "evolve_source")}
    if x.get("S") is not None and x.get("v_kq") is not None and x.get("v_rt") is not None:
        out["pooled"] = RR.pooled(x)
    for k in ("gate_failure", "val_error"):
        if x.get(k):
            out[k] = x[k]
    return out


def summary(recs):
    """Per rule: the winner of each round and the final (commit, tree)."""
    return {r: {"winners": [x["winner"] for x in rec["rounds"]],
                "final": {k: rec["final"].get(k) for k in ("label", "commit", "tree", "S",
                                                           "v_kq", "v_rt", "pooled")},
                "complete": len(rec["rounds"]) == 8 and "incomplete_at" not in rec}
            for r, rec in recs.items()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run")
    p.add_argument("--korquad", required=True, help="KorQuAD 1.0 train file or its directory")
    p.add_argument("--realtimeqa", required=True, help="Ko-RealtimeQA clone or release dir")
    p.add_argument("--scratch", required=True, help="directory for worktrees and extracted trees")
    p.add_argument("--rules", default=",".join(RR.RULES))
    p.add_argument("--rounds", type=int, default=8)
    p.add_argument("--dry", action="store_true", help="decide from the cache; list what is missing")
    args = ap.parse_args(argv)
    log = lambda s: print(time.strftime("%H:%M:%S"), s, flush=True)  # noqa: E731
    meter = Meter(args.scratch, args.korquad, args.realtimeqa, log)
    builder = Builder(args.scratch)
    rules = args.rules.split(",")
    recs, gaps = replay(rules, meter, builder, args.rounds, args.dry, log)
    if args.dry:
        print(json.dumps({"summary": summary(recs), "missing": gaps}, indent=1))
        return 0
    for r, rec in recs.items():
        write(OUT / f"{r}.json", rec)
    write(OUT / "summary.json", summary(recs))
    print(json.dumps(summary(recs), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
