"""Selection-rule variants R0-R3 for the RRSI replay (docs/bench/rrsi_rule_criteria.md).

Pure functions of measurements; nothing here reads files, runs code or is wired into run.py or
roles. A measurement is a dict

    {"label": str, "S": evolve S, "C": seconds per evolve query, "v_kq": acc@1 on V_kq,
     "v_rt": acc@1 on V_rt, "edits": [{"component": ...}, ...]}

(a candidate that was not evaluated, for instance a diff that did not apply, has no "S" and a
"gate_failure"). Every rule keeps rrsi_select's Algorithm 2 (floor S' >= S* - delta, the cost
rule with beta0, beta1, w_s, w_c, w_n and novelty, argmax over the admissible candidates, the
first listed winning a tie) and the noise band delta; only what is compared changes:

    R0  unchanged: S = evolve S.
    R1  floor: R0's decision, and admissible only if acc@1 on V_kq and on V_rt are each
        >= the incumbent's - VAL_FLOOR (0.005).
    R2  pooled: S = mean(evolve S, V_kq acc@1, V_rt acc@1); dS, the floor, S* and the argmax
        use it.
    R3  worst case: as R2 (S* and the floor track pooled S, the argmax is over pooled S), but the
        cost rule's dS is the smallest of the three per-set gains (candidate minus incumbent).

R0 calls rrsi_select.judge itself, so it is the recorded rule by construction.
"""

import statistics
from dataclasses import dataclass, field

from brain.calc import rrsi_select as RS

RULES = ("R0", "R1", "R2", "R3")
VAL_SETS = ("v_kq", "v_rt")
VAL_FLOOR = 0.005


def pooled(m):
    """Mean of evolve S and the two validation acc@1."""
    return statistics.mean([m["S"]] + [m[k] for k in VAL_SETS])


def rule_S(rule, m):
    """The S a rule compares: evolve S (R0, R1) or the pooled S (R2, R3)."""
    if rule not in RULES:
        raise ValueError(rule)
    return m["S"] if rule in ("R0", "R1") else pooled(m)


def gains(cand, inc):
    """Per-set gains, candidate minus incumbent: evolve S, V_kq, V_rt."""
    return {"S": cand["S"] - inc["S"], **{k: cand[k] - inc[k] for k in VAL_SETS}}


def rule_dS(rule, cand, inc):
    """The dS a rule's cost rule reads: R3 the worst per-set gain, else the rule's S difference."""
    if rule == "R3":
        return min(gains(cand, inc).values())
    return rule_S(rule, cand) - rule_S(rule, inc)


@dataclass
class RuleDecision:
    rule: str
    variant: str
    admissible: bool
    reason: str
    S: float = None          # the rule's S of the candidate
    delta_S: float = None    # the rule's dS (R3: worst per-set gain)
    delta_C: float = None
    novelty: int = 0
    gains: dict = field(default_factory=dict)
    components: list = field(default_factory=list)


def judge(rule, cand, inc, S_star, delta, counts, cfg=RS.CFG):
    """One candidate against the incumbent under `rule`. `S_star` is on the rule's scale."""
    name = cand.get("label") or "?"
    comps = RS.components_of(cand)
    if cand.get("S") is None:
        return RuleDecision(rule, name, False, cand.get("gate_failure") or "not evaluated",
                            components=comps)
    if rule == "R0":
        d = RS.judge(cand, inc, S_star, delta, counts, cfg)
        return RuleDecision(rule, name, d.admissible, d.reason, d.S, d.delta_S, d.delta_C,
                            d.novelty, {"S": d.delta_S}, comps)
    need = [k for k in VAL_SETS if cand.get(k) is None or inc.get(k) is None]
    if need:
        return RuleDecision(rule, name, False, f"no validation measurement: {need}",
                            components=comps)
    S = rule_S(rule, cand)
    dS = rule_dS(rule, cand, inc)
    dC = RS.relative_cost_change(cand.get("C"), inc.get("C"))
    nov = RS.novelty(comps, counts)
    g = gains(cand, inc)
    d = RuleDecision(rule, name, False, "", S, dS, dC, nov, g, comps)
    if S < S_star - delta:
        d.reason = (f"below noise-adjusted floor: S' {S:.4f} < S* {S_star:.4f} - delta "
                    f"{delta:.4f}")
        return d
    ok, why = RS.cost_rule(dS, dC, nov, delta, cfg)
    if not ok:
        d.reason = f"cost rule failed: {why}"
        return d
    if rule == "R1":
        low = [k for k in VAL_SETS if g[k] < -VAL_FLOOR]
        if low:
            d.reason = ("validation floor: " + ", ".join(
                f"{k} {cand[k]:.4f} < incumbent {inc[k]:.4f} - {VAL_FLOOR}" for k in low))
            return d
    d.admissible = True
    d.reason = f"admissible: {why}"
    return d


def select(rule, cands, inc, S_star, delta, counts, cfg=RS.CFG):
    """(index of the winner or None, decisions): argmax of the rule's S over the admissible
    candidates; the first listed wins a tie."""
    ds = [judge(rule, c, inc, S_star, delta, counts, cfg) for c in cands]
    adm = [i for i, d in enumerate(ds) if d.admissible]
    if not adm:
        return None, ds
    return max(adm, key=lambda i: (ds[i].S, -i)), ds


def start(rule, h0, delta):
    """A rule's state at t = 0 from H_0's measurement."""
    return {"rule": rule, "incumbent": dict(h0), "S_star": rule_S(rule, h0), "delta": delta,
            "counts": {}, "trajectory": []}


def step(state, cands, cfg=RS.CFG):
    """One round: returns (new state, winner index or None, decisions). The state is not
    changed in place."""
    rule, inc = state["rule"], state["incumbent"]
    win, ds = select(rule, cands, inc, state["S_star"], state["delta"], state["counts"], cfg)
    new = {**state, "counts": dict(state["counts"]), "trajectory": list(state["trajectory"])}
    if win is not None:
        w = cands[win]
        new["incumbent"] = dict(w)
        new["S_star"] = max(state["S_star"], rule_S(rule, w))
        for c in RS.components_of(w):
            new["counts"][c] = new["counts"].get(c, 0) + 1
    new["trajectory"].append({"winner": None if win is None else ds[win].variant,
                              "incumbent": new["incumbent"].get("label"),
                              "S_star": new["S_star"]})
    return new, win, ds
