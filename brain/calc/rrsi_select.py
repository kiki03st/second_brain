# Portions Copyright 2026 Google LLC and The rrsi Authors, from github.com/google-research/rrsi,
# licensed under the Apache License, Version 2.0 (brain/calc/LICENSE.rrsi); see brain/calc/NOTICE.
# Modified for this repository as described in the docstring.
"""RRSI selection, schedule and history for the retrieval-harness loop (docs/bench/rrsi_criteria.md).

Ported from google-research/rrsi (Apache License 2.0, commit be50316: rrsi/schedule.py,
rrsi/selection.py, rrsi/history.py, rrsi/components.py, rrsi/calibrate.py); see
brain/calc/NOTICE. Changes: the component vocabulary K is this harness's; cost C is wall seconds
per evolve query instead of tokens; delta comes from a query bootstrap of H_0's evaluation (our
evaluation is deterministic, so there are no repeated trials); the hyperparameters are the
criteria's; a CLI for the orchestrator, a context printer and a denylist screen are added.

    Annealed edit budget   b_t = ceil(b_min + (b_max - b_min) * 1/2 (1 + cos(pi t / T)))
    Algorithm 2            dS = S' - S_t,  dC = (C' - C_t) / C_t
                           floor: S' >= S* - delta
                           c: dC <= beta0 + beta1 dS            if dS > delta
                              w_s dS - w_c dC + w_n nu > 0      otherwise
                           H_{t+1} = argmax S' over admissible, else H_t; S* = max(S*, S_{t+1})
    History                T_t tried components, g_t(l) recent best gain over n_prune rounds,
                           U_t = K \\ T_t, sigma_t = 1[S_t - S_{t-w} <= delta], B_t = {g_t <= 0}

CLI (the orchestrator's; files under runs/rrsi/):

    python -m brain.calc.rrsi_select init --h0 runs/rrsi/h0_evolve.json --commit SHA
    python -m brain.calc.rrsi_select context --round t
    python -m brain.calc.rrsi_select screen --diff FILE
    python -m brain.calc.rrsi_select judge --incumbent a.json --candidates b.json c.json --round t
    python -m brain.calc.rrsi_select heldout --round t --json id.json
    python -m brain.calc.rrsi_select status

A candidate JSON is bench.rrsi_eval's --json output (S, C, label, edits) plus optional "commit"
and "diff"; a candidate dropped before evaluation is {"label", "edits", "gate_failure", "detail"}
without S.
"""

import argparse
import json
import math
import re
import statistics
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RUNS = ROOT / "runs" / "rrsi"

# ---------------------------------------------------------------- components

K_STR = ["new_arm", "index"]
K = ["tokenizer", "lexical", "graph", "temporal", "fusion", "rescoring", "decision", "dedup",
     "config"] + K_STR


@dataclass
class Config:
    T: int = 8
    m: int = 2
    b_min: int = 1
    b_max: int = 3
    w: int = 3
    m_draft: int = 1
    delta_z: float = 2.0
    boot_n: int = 1000
    boot_seed: int = 7
    beta0: float = 0.15
    beta1: float = 20.0
    w_s: float = 200.0
    w_c: float = 2.0
    w_n: float = 0.5
    n_prune: int = 3
    repair_rounds: int = 2
    n_fail_traces: int = 25
    n_success_traces: int = 5


CFG = Config()


# ---------------------------------------------------------------- schedule

def edit_budget(t, T, b_min, b_max):
    """b_t for round t (0-indexed) of a T-round run."""
    if T <= 0:
        return int(b_max)
    t = max(0, min(int(t), int(T)))
    v = b_min + (b_max - b_min) * 0.5 * (1.0 + math.cos(math.pi * t / T))
    return int(math.ceil(round(v, 9)))  # 1.0000000002 -> 1, not 2


def budget_table(T, b_min, b_max):
    return [edit_budget(t, T, b_min, b_max) for t in range(T)]


# ---------------------------------------------------------------- noise band

def delta_from_outcomes(outcomes, n=1000, seed=7, z=2.0):
    """delta = z * sd of the null difference of S between two evaluations of the same harness.

    `outcomes` maps each set to its per-query 0/1 correctness. Each set's queries are resampled
    with replacement (n resamples, numpy default_rng(seed), per set); S_b is the mean over sets of
    the resampled accuracies; two independent evaluations differ by sqrt(2) * sd(S_b)."""
    import numpy as np
    per_set = []
    for key in sorted(outcomes):
        v = np.asarray(outcomes[key], dtype=float)
        rs = np.random.default_rng(seed).integers(0, len(v), size=(n, len(v)))
        per_set.append(v[rs].mean(axis=1))
    s_b = np.mean(per_set, axis=0)
    se = float(np.std(s_b))
    sd_null = math.sqrt(2) * se
    return {"delta": z * sd_null, "z": z, "sd_null": sd_null, "se": se, "resamples": n,
            "seed": seed, "sets": sorted(outcomes)}


# ---------------------------------------------------------------- Algorithm 2

def novelty(edit_components, incumbent_counts):
    """nu: structural components the candidate touches that no accepted edit has touched."""
    return sum(1 for c in set(edit_components) if c in K_STR and incumbent_counts.get(c, 0) == 0)


def relative_cost_change(c_cand, c_inc):
    """dC = (C' - C_t) / C_t; 0 when either is missing."""
    if not c_cand or not c_inc:
        return 0.0
    return (c_cand - c_inc) / c_inc


def cost_rule(dS, dC, nov, delta, cfg=CFG):
    """c of Algorithm 2: (holds, why)."""
    if dS > delta:
        budget = cfg.beta0 + cfg.beta1 * dS
        ok = dC <= budget
        return ok, (f"gain {dS:+.4f} > delta {delta:.4f}; cost change {dC:+.3f} "
                    f"{'<=' if ok else '>'} budget {budget:.3f} ({cfg.beta0} + {cfg.beta1} * dS)")
    shaped = cfg.w_s * dS - cfg.w_c * dC + cfg.w_n * nov
    ok = shaped > 0
    return ok, (f"gain {dS:+.4f} within delta {delta:.4f}; shaped {cfg.w_s}*dS - {cfg.w_c}*dC + "
                f"{cfg.w_n}*nu = {shaped:+.4f} {'>' if ok else '<='} 0 (nu={nov})")


@dataclass
class Decision:
    variant: str
    admissible: bool
    reason: str
    S: float = None
    C: float = None
    delta_S: float = None
    delta_C: float = None
    novelty: int = 0
    components: list = field(default_factory=list)


def components_of(cand):
    return [e.get("component") for e in cand.get("edits") or [] if e.get("component")]


def judge(cand, incumbent, S_star, delta, incumbent_counts, cfg=CFG):
    """One candidate (dict with S, C, edits, label) against the incumbent (dict with S, C)."""
    name = cand.get("label") or cand.get("variant") or "?"
    comps = components_of(cand)
    if cand.get("S") is None:
        return Decision(name, False, cand.get("gate_failure") or "not evaluated", components=comps)
    S = cand["S"]
    dS = S - incumbent["S"]
    dC = relative_cost_change(cand.get("C"), incumbent.get("C"))
    nov = novelty(comps, incumbent_counts)
    d = Decision(name, False, "", S=S, C=cand.get("C"), delta_S=dS, delta_C=dC, novelty=nov,
                 components=comps)
    if S < S_star - delta:
        d.reason = f"below noise-adjusted floor: S' {S:.4f} < S* {S_star:.4f} - delta {delta:.4f}"
        return d
    ok, why = cost_rule(dS, dC, nov, delta, cfg)
    if not ok:
        d.reason = f"cost rule failed: {why}"
        return d
    d.admissible = True
    d.reason = f"admissible: {why}"
    return d


def select_round(cands, incumbent, S_star, delta, incumbent_counts, cfg=CFG):
    """(index of the winner or None, decisions): argmax S' over the admissible candidates; the
    first listed wins a tie."""
    decisions = [judge(c, incumbent, S_star, delta, incumbent_counts, cfg) for c in cands]
    adm = [i for i, d in enumerate(decisions) if d.admissible]
    if not adm:
        return None, decisions
    return max(adm, key=lambda i: (decisions[i].S, -i)), decisions


# ---------------------------------------------------------------- history

def stall_flag(trajectory, t, w, delta):
    """sigma_t = 1[S_t - S_{t-w} <= delta]; 0 while fewer than w rounds exist."""
    if t < w or t >= len(trajectory):
        return 0
    return int(trajectory[t] - trajectory[t - w] <= delta)


def exploration(stall, tried, m_draft=CFG.m_draft):
    """E_t: sigma_t, the untried components U_t and the text for the proposer."""
    untried = [c for c in K if c not in tried]
    if stall and untried:
        text = (f"STALL: the incumbent has not moved by more than the noise band over the last "
                f"rounds (sigma_t = 1). {m_draft} candidate slot(s) this round are RESERVED for "
                f"exploratory edits on components the run has never exercised: {untried}. A "
                f"variant holding a reserved slot must put at least one edit on one of those "
                f"components.")
    elif untried:
        text = (f"Components not yet exercised in this run: {untried}. Not mandatory this round "
                f"(sigma_t = 0), but evidence about them is still missing.")
    else:
        text = "Every component in K has been exercised at least once."
    return {"sigma": stall, "untried": untried, "m_draft": m_draft, "text": text}


class History:
    """The edit history L_t: one JSONL record per edit; a candidate bundling n edits gives each
    the candidate's measurement. Unmeasured candidates (critic reject) have delta_S None and do
    not enter T_t or g_t."""

    def __init__(self, path=RUNS / "history.jsonl"):
        self.path = Path(path)

    def records(self):
        if not self.path.exists():
            return []
        return [json.loads(x) for x in self.path.read_text(encoding="utf-8").splitlines() if x.strip()]

    def append(self, rec):
        rec = dict(rec)
        rec.setdefault("ts", time.strftime("%Y-%m-%d %H:%M:%S"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def append_candidate(self, t, variant, edits, outcome, decision, commit=None, diff=None):
        for k, e in enumerate(edits or [{"component": None, "hypothesis": None}], 1):
            self.append({
                "t": t, "variant": variant, "edit_id": e.get("id") or f"E{k}",
                "component": e.get("component"), "hypothesis": e.get("hypothesis"),
                "delta_S": None if decision.delta_S is None else round(decision.delta_S, 6),
                "delta_C": None if decision.delta_C is None else round(decision.delta_C, 6),
                "accepted": outcome == "ACCEPTED", "outcome": outcome,
                "S": None if decision.S is None else round(decision.S, 6),
                "C": decision.C, "novelty": decision.novelty, "bundle": len(edits or []),
                "commit": commit, "diff": diff, "detail": decision.reason[:600],
            })

    def has_round(self, t):
        return any(r.get("t") == t for r in self.records())

    def measured(self):
        return [r for r in self.records() if r.get("delta_S") is not None and r.get("component") in K]

    def tried(self):
        """T_t: components with at least one measured edit."""
        return {r["component"] for r in self.measured()}

    def accepted_edits(self):
        out = {c: [] for c in K}
        for r in self.records():
            if r.get("accepted") and r.get("component") in out:
                out[r["component"]].append({"t": r["t"], "edit_id": r.get("edit_id"),
                                            "hypothesis": r.get("hypothesis"),
                                            "delta_S": r.get("delta_S")})
        return out

    def incumbent_component_counts(self):
        return {c: len(v) for c, v in self.accepted_edits().items()}

    def yield_g(self, t, n_prune):
        """g_t(l): best dS of l's measured edits in the last n_prune rounds; -inf if none."""
        g = {c: -math.inf for c in self.tried()}
        for r in self.measured():
            if t - int(r["t"]) <= n_prune:
                g[r["component"]] = max(g[r["component"]], float(r["delta_S"]))
        return g

    def prune_set(self, t, n_prune):
        """B_t: tried components whose recent best gain is <= 0, with their accepted edits."""
        g, acc = self.yield_g(t, n_prune), self.accepted_edits()
        return [{"component": c, "recent_best_gain": None if g[c] == -math.inf else round(g[c], 5),
                 "accepted_edits_in_incumbent": acc.get(c, [])}
                for c in sorted(g) if g[c] <= 0]

    def table(self):
        """The full edit history: component, hypothesis, dS, dC, verdict per edit."""
        keys = ("t", "variant", "edit_id", "component", "hypothesis", "delta_S", "delta_C",
                "outcome", "bundle", "detail")
        return [{k: r.get(k) for k in keys} for r in self.records()]


# ---------------------------------------------------------------- frontier

def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def init_frontier(h0, commit, cfg=CFG, eval_path=None):
    """The frontier at t = 0 from H_0's evolve evaluation."""
    cal = delta_from_outcomes(h0["outcomes"], cfg.boot_n, cfg.boot_seed, cfg.delta_z)
    inc = {"t": 0, "commit": commit, "S": h0["S"], "C": h0["C"],
           "harness_digest": h0.get("harness_digest"), "eval": eval_path}
    return {"config": asdict(cfg), "delta": cal["delta"], "calibration": cal, "S_star": h0["S"],
            "incumbent": inc, "trajectory": [{"t": 0, "S": h0["S"], "C": h0["C"], "commit": commit}]}


def context(frontier, history, t, cfg=CFG):
    """What the proposer gets besides the code and the analyst's digest."""
    traj = [x["S"] for x in frontier["trajectory"]]
    sigma = stall_flag(traj, t, cfg.w, frontier["delta"])
    tried = history.tried()
    return {"t": t, "T": cfg.T, "b_t": edit_budget(t, cfg.T, cfg.b_min, cfg.b_max),
            "m": cfg.m, "delta": frontier["delta"], "S_star": frontier["S_star"],
            "incumbent": frontier["incumbent"], "trajectory": frontier["trajectory"],
            "components": K, "structural": K_STR, "tried": sorted(tried),
            "untried": [c for c in K if c not in tried],
            "explore": exploration(sigma, tried, cfg.m_draft),
            "reserved_slots": cfg.m_draft if sigma and len(tried) < len(K) else 0,
            "prune_set": history.prune_set(t, cfg.n_prune), "history": history.table()}


def judge_round(frontier, history, t, incumbent, cands, cfg=CFG):
    """Algorithm 2 for round t; appends the history and returns (new frontier, decisions,
    winner index)."""
    if history.has_round(t):
        raise SystemExit(f"round {t} is already in {history.path}")
    if len(frontier["trajectory"]) != t + 1:
        raise SystemExit(f"round {t} needs a trajectory up to t={t}; the frontier has "
                         f"{len(frontier['trajectory'])} entries")
    counts = history.incumbent_component_counts()
    win, decisions = select_round(cands, incumbent, frontier["S_star"], frontier["delta"], counts, cfg)
    for i, (c, d) in enumerate(zip(cands, decisions)):
        outcome = (c.get("gate_failure") or "not_evaluated") if c.get("S") is None else (
            "ACCEPTED" if i == win else ("LOST" if d.admissible else "REJECTED"))
        history.append_candidate(t, d.variant, c.get("edits"), outcome, d, c.get("commit"),
                                 c.get("diff"))
    fr = json.loads(json.dumps(frontier))
    if win is not None:
        w = cands[win]
        fr["incumbent"] = {"t": t + 1, "commit": w.get("commit"), "S": w["S"], "C": w["C"],
                           "harness_digest": w.get("harness_digest"), "eval": w.get("eval_path"),
                           "variant": decisions[win].variant}
        fr["S_star"] = max(fr["S_star"], w["S"])
    entry = {"t": t + 1, "S": fr["incumbent"]["S"], "C": fr["incumbent"]["C"],
             "commit": fr["incumbent"]["commit"]}
    fr["trajectory"] = fr["trajectory"][:t + 1] + [entry]
    return fr, decisions, win


# ---------------------------------------------------------------- critic denylist

# (pattern, reason) over added code lines of harness files (comments stripped).
DENYLIST = [
    (r"(?i)\bgold", "reads gold answers"),
    (r"(?i)\blabels?\b", "reads labels"),
    (r"""["'](kind|kinds|category|tier|question_type|split|conv|doc|gold|labels)["']""",
     "reads a query/episode field the harness does not get (kind, split, tier, ...)"),
    (r"(?<![.\w])split\b(?!\s*\()", "refers to the data split"),
    (r"(?i)(?<![\w])(dev|test|heldout|held_out|ood|evolve)(?![\w])", "refers to a split or set"),
    (r"(?i)locomo|klue|combo2?_all|\bcombo2\b|bench/data|data/combo|queries\.json|episodes\.json"
     r"|meta\.json|\.tsv\b", "names a dataset or its files"),
    (r"(?m)^\s*(from|import)\s+bench\b|\bbench\.", "imports the bench (data loaders)"),
    (r"\bopen\(|read_text|read_bytes|write_text|\bPath\(|pathlib|\bos\.|\bglob\b|__file__|shutil",
     "file system access"),
    (r"importlib|sys\.modules|\binspect\b|subprocess|socket|urllib|requests|http\.client"
     r"|(?<![\w.])eval\(|(?<![\w.])exec\(|__import__|globals\(\)", "dynamic import, IO or network"),
    (r"(?i)anthropic|openai|https?://", "LLM or network call"),
    (r"\bimport\s+random\b|\brandom\.|time\.time|perf_counter|datetime\.now|date\.today"
     r"|\bos\.urandom|\buuid", "non-deterministic (random or clock)"),
    (r"conv-\d+|klue-mrc|\bD\d+:\d+\b|[\"']q\d{2,}[\"']|[\"']\d+:\d+[\"']", "a query or record id"),
]
HARNESS_PREFIX = "brain/calc/harness/"
_STR = re.compile(r"""(?:[rbuf]{0,2})("([^"\\]|\\.)*"|'([^'\\]|\\.)*')""")
_WORD = re.compile(r"\w+", re.UNICODE)


def diff_added(diff):
    """{path: [added lines]} from a unified diff."""
    out, path = {}, None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            p = line[4:].strip()
            path = None if p == "/dev/null" else re.sub(r"^b/", "", p)
            out.setdefault(path, [])
        elif line.startswith("diff --git "):
            m = re.search(r" b/(\S+)$", line)
            if m:
                out.setdefault(m.group(1), [])
        elif path and line.startswith("+") and not line.startswith("+++"):
            out[path].append(line[1:])
    return out


def _code(line):
    """The line without a trailing # comment (outside strings, approximately)."""
    s = _STR.sub(lambda m: "_" * len(m.group(0)), line)
    i = s.find("#")
    return line if i < 0 else line[:i]


def evolve_texts():
    """Query and episode texts of the evolve set (combo2 dev queries, LoCoMo dev queries, and the
    episodes of both stores)."""
    data = ROOT / "bench" / "data"
    texts = []
    for name in ("combo2", "locomo"):
        qs = read_json(data / name / "queries.json")
        eps = read_json(data / name / "episodes.json")
        texts += [q["text"] for q in qs if q["split"] == "dev"] + [e["text"] for e in eps]
    return texts


def screen(diff, texts=None, ngram=3, rare_df=5):
    """{"violations": [...], "warnings": [...]} for a candidate diff. Violations: files outside
    brain/calc/harness/, denylist hits, imports of packages that are not installed, string
    literals holding a run of >= `ngram` words that occurs verbatim in an evolve text, or 12+
    characters of an evolve text verbatim. Warnings (for the critic's review): words of a literal
    (not a docstring, not a lower-case key) found in 1..rare_df evolve texts (rare in the data, so
    maybe copied from it), and capitalised literal words found in more (names from the data?)."""
    import importlib.util
    v, warn = [], []
    added = diff_added(diff)
    for path in added:
        if path and not path.startswith(HARNESS_PREFIX):
            v.append({"file": path, "line": None, "reason": "changes a file outside " + HARNESS_PREFIX})
    texts = evolve_texts() if texts is None else texts
    low = [t.lower() for t in texts]
    joined = "\n".join(low)
    df_cache = {}

    def df(w):
        if w not in df_cache:
            pat = re.compile(r"(?<!\w)" + re.escape(w) + r"(?!\w)")
            df_cache[w] = sum(1 for t in low if pat.search(t))
        return df_cache[w]

    for path, lines in added.items():
        if not path or not path.startswith(HARNESS_PREFIX):
            continue
        for line in lines:
            code = _code(line)
            for pat, why in DENYLIST:
                if re.search(pat, code):
                    v.append({"file": path, "line": line.strip(), "reason": why})
            m = re.match(r"\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))", code)
            if m:
                mod = (m.group(1) or m.group(2)).split(".")[0]
                if mod and importlib.util.find_spec(mod) is None:
                    v.append({"file": path, "line": line.strip(), "reason": f"package {mod} not installed"})
            for sm in _STR.finditer(code):
                lit = sm.group(1)[1:-1]
                words = [w.lower() for w in _WORD.findall(lit)]
                for i in range(len(words) - ngram + 1):
                    run = words[i:i + ngram]
                    pat = r"(?<!\w)" + r"\W+".join(re.escape(w) for w in run) + r"(?!\w)"
                    if re.search(pat, joined):
                        v.append({"file": path, "line": line.strip(),
                                  "reason": f"string literal copies evolve text: {' '.join(run)!r}"})
                        break
                plain = lit.strip().lower()
                if len(plain) >= 12 and not re.search(r"[\\\[\](){}|*+?^$]", plain) and plain in joined:
                    v.append({"file": path, "line": line.strip(),
                              "reason": f"string literal found verbatim in evolve text: {plain[:40]!r}"})
                if re.match(r"""\s*[rbuf]{0,2}(\"\"\"|\'\'\')""", code) or re.fullmatch(r"[a-z0-9_]*", lit):
                    continue  # docstrings and lower-case keys are not word lists
                for w in sorted(set(words)):
                    if len(w) >= 3 and not w.isdigit() and 1 <= df(w) <= rare_df:
                        warn.append({"file": path, "line": line.strip(),
                                     "reason": f"literal word {w!r} occurs in {df(w)} evolve text(s)"})
                for w in sorted(set(_WORD.findall(lit))):
                    if len(w) >= 3 and w[0].isupper() and df(w.lower()) > rare_df:
                        warn.append({"file": path, "line": line.strip(),
                                     "reason": f"capitalised literal word {w!r} occurs in "
                                               f"{df(w.lower())} evolve texts (a name from the data?)"})
    return {"violations": v, "warnings": warn}


# ---------------------------------------------------------------- CLI

def _paths(args):
    runs = Path(args.runs_dir)
    return runs / "frontier.json", History(runs / "history.jsonl")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m brain.calc.rrsi_select")
    ap.add_argument("--runs-dir", default=str(RUNS))
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init", help="seed the frontier (delta, S*, trajectory) from H_0")
    p.add_argument("--h0", required=True, help="bench.rrsi_eval --set evolve --json of H_0")
    p.add_argument("--commit", required=True)
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("context", help="the proposer's context for round t")
    p.add_argument("--round", type=int, required=True)
    p = sub.add_parser("judge", help="Algorithm 2 for round t; appends the history")
    p.add_argument("--incumbent", help="the incumbent's evolve JSON (default: the frontier's)")
    p.add_argument("--candidates", nargs="+", required=True)
    p.add_argument("--round", type=int, required=True)
    p = sub.add_parser("screen", help="critic denylist over a candidate diff")
    p.add_argument("--diff", required=True)
    p = sub.add_parser("heldout", help="log an ID held-out evaluation (never read by selection)")
    p.add_argument("--round", type=int, required=True)
    p.add_argument("--json", required=True)
    sub.add_parser("status", help="frontier and history summary")
    sub.add_parser("budget", help="b_t for every round")
    args = ap.parse_args(argv)
    fpath, hist = _paths(args)
    pr = lambda o: print(json.dumps(o, ensure_ascii=False, indent=1))  # noqa: E731

    if args.cmd == "budget":
        pr(budget_table(CFG.T, CFG.b_min, CFG.b_max))
    elif args.cmd == "init":
        if fpath.exists() and not args.force:
            raise SystemExit(f"{fpath} exists (use --force)")
        fr = init_frontier(read_json(args.h0), args.commit, eval_path=args.h0)
        write_json(fpath, fr)
        pr({k: fr[k] for k in ("delta", "S_star", "incumbent")})
    elif args.cmd == "context":
        pr(context(read_json(fpath), hist, args.round))
    elif args.cmd == "judge":
        fr = read_json(fpath)
        inc = read_json(args.incumbent or fr["incumbent"]["eval"])
        if abs(inc["S"] - fr["incumbent"]["S"]) > 1e-12:
            raise SystemExit(f"--incumbent S {inc['S']} != frontier incumbent S {fr['incumbent']['S']}")
        cands = [read_json(c) for c in args.candidates]
        for c, path in zip(cands, args.candidates):
            c.setdefault("label", Path(path).parent.name if Path(path).stem == "eval" else Path(path).stem)
            c["eval_path"] = path
        new, decisions, win = judge_round(fr, hist, args.round, inc, cands)
        write_json(fpath, new)
        pr({"round": args.round, "winner": None if win is None else decisions[win].variant,
            "S_star": new["S_star"], "incumbent": new["incumbent"],
            "decisions": [asdict(d) for d in decisions]})
    elif args.cmd == "screen":
        res = screen(Path(args.diff).read_text(encoding="utf-8"))
        pr(res)
        return 1 if res["violations"] else 0
    elif args.cmd == "heldout":
        ev = read_json(args.json)
        rec = {"t": args.round, "set": ev.get("set"), "S": ev["S"], "C": ev.get("C"),
               "harness_digest": ev.get("harness_digest"), "label": ev.get("label"),
               "sets": {k: {"acc": m["acc"], "hits": m["hits"], "n": m["n"]}
                        for k, m in ev["sets"].items()}}
        History(Path(args.runs_dir) / "heldout.jsonl").append(rec)
        pr(rec)
    elif args.cmd == "status":
        fr = read_json(fpath)
        pr({"delta": fr["delta"], "S_star": fr["S_star"], "incumbent": fr["incumbent"],
            "trajectory": fr["trajectory"], "edits": len(hist.records())})
    return 0


if __name__ == "__main__":
    sys.exit(main())
