"""Benchmark: structure-mapping analogy vs surface matching.

Run from the repo root: python bench/ex_analogy.py
Criteria: docs/bench/ex_criteria.md, section "Branch ex-analogy".
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain.calc import ex_analogy as ex  # noqa: E402

DATA = ROOT / "bench" / "data" / "analogy.json"


def correspondence(pairs, cases, match_attributes=True):
    rows = []
    for p in pairs:
        base, target = cases[p["base"]]["facts"], cases[p["target"]]["facts"]
        gold = p["gold"]
        m = ex.sme(base, target, match_attributes)
        sme_hits = ex.correspondence_hits(m["entities"], gold)
        tied = ex.sme_tied(base, target, match_attributes)
        sme_tie = sum(ex.correspondence_hits(t["entities"], gold) for t in tied) / len(tied)
        surf = ex.surface_correspondence(base, target)
        surf_strict = ex.correspondence_hits(surf, gold)
        surf_fill = ex.expected_hits_random_fill(
            surf, gold, ex.entities(base), ex.entities(target)
        )
        rows.append((p["id"], len(gold), sme_hits, sme_tie, len(tied), surf_strict, surf_fill,
                     m["score"]))
    return rows


def retrieval(queries, cases, match_attributes=True):
    rows = []
    for q in queries:
        probe = cases[q["probe"]]["facts"]
        sme_s = {c: ex.sme(cases[c]["facts"], probe, match_attributes)["score"] for c in q["pool"]}
        surf_s = {c: ex.surface_retrieval_score(probe, cases[c]["facts"]) for c in q["pool"]}
        rows.append((
            q["id"], q["gold"],
            max(sme_s, key=lambda c: (round(sme_s[c], 9), c)), ex.top1_credit(sme_s, q["gold"]),
            max(surf_s, key=lambda c: (surf_s[c], c)), ex.top1_credit(surf_s, q["gold"]),
            sme_s, surf_s,
        ))
    return rows


def verdict(ok: bool) -> str:
    return "met" if ok else "lower than expected"


def main() -> None:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    cases = data["cases"]

    print("# ex-analogy benchmark (structure-mapping vs surface matching)")
    print()
    print(f"dataset: {len(data['R'])} R pairs, {len(data['Y'])} Y pairs, "
          f"{len(data['retrieval'])} retrieval probes x 6 candidates, {len(cases)} cases")
    print(f"SME constants: self score {ex.SELF_SCORE}, trickle-down {ex.TRICKLE}, clamp {ex.CLAMP}")
    print()

    totals = {}
    for label, key in (("R", "R"), ("Y", "Y")):
        rows = correspondence(data[key], cases)
        print(f"## {label} pairs: entity correspondence (gold pairs reproduced)")
        print()
        print("| pair | gold | SME | SME tie-aware | top-tied kernels | surface strict "
              "| surface random-fill | SME score |")
        print("|---|---|---|---|---|---|---|---|")
        for pid, n, s, st, nt, bs, bf, sc in rows:
            print(f"| {pid} | {n} | {s} | {st:.2f} | {nt} | {bs} | {bf:.2f} | {sc:.2f} |")
        n = sum(r[1] for r in rows)
        acc = tuple(sum(r[i] for r in rows) / n for i in (2, 3, 5, 6))
        print(f"| all | {n} | {acc[0]:.3f} | {acc[1]:.3f} | | {acc[2]:.3f} | {acc[3]:.3f} | |")
        print()
        totals[label] = acc

    variant = correspondence(data["R"], cases, match_attributes=False)
    n = sum(r[1] for r in variant)
    acc_var_r = sum(r[2] for r in variant) / n
    variant_y = correspondence(data["Y"], cases, match_attributes=False)
    acc_var_y = sum(r[2] for r in variant_y) / sum(r[1] for r in variant_y)

    rrows = retrieval(data["retrieval"], cases)
    print("## Retrieval: top-1 (credit 1/k when the gold is among k tied at the top)")
    print()
    print("| probe | gold | SME top | SME credit | surface top | surface credit |")
    print("|---|---|---|---|---|---|")
    for qid, gold, st, sc, bt, bc, _, _ in rrows:
        print(f"| {qid} | {gold} | {st} | {sc:.2f} | {bt} | {bc:.2f} |")
    sme_top1 = sum(r[3] for r in rrows) / len(rrows)
    surf_top1 = sum(r[5] for r in rrows) / len(rrows)
    print(f"| all | | | {sme_top1:.3f} | | {surf_top1:.3f} |")
    print()
    print("Retrieval scores per candidate (SME score / surface score):")
    print()
    for qid, _, _, _, _, _, ss, bs in rrows:
        cells = ", ".join(f"{c} {ss[c]:.2f}/{bs[c]}" for c in ss)
        print(f"- {qid}: {cells}")
    print()

    vret = retrieval(data["retrieval"], cases, match_attributes=False)
    vret_top1 = sum(r[3] for r in vret) / len(vret)

    print("## Variant (report only): SME analogy rules, attributes matched only inside higher-order facts")
    print()
    print(f"R correspondence {acc_var_r:.3f}, Y correspondence {acc_var_y:.3f}, retrieval top-1 {vret_top1:.3f}")
    print()

    r_det, r_sme, r_strict, r_fill = totals["R"]
    c1 = r_sme >= 0.8 and r_sme >= r_fill + 0.3 and r_sme >= r_strict + 0.3
    c2 = sme_top1 >= 0.7 and sme_top1 >= surf_top1 + 0.3
    print("## Criteria")
    print()
    print("| # | criterion | measured | verdict |")
    print("|---|---|---|---|")
    print(f"| 1 | R: SME accuracy >= 0.8 and >= baseline + 0.3 | SME {r_sme:.3f} tie-aware ({r_det:.3f} name-order ties); baseline "
          f"{r_fill:.3f} (random-fill), {r_strict:.3f} (strict) | {verdict(c1)} |")
    print(f"| 2 | retrieval: SME top-1 >= 0.7 and >= baseline + 0.3 | SME {sme_top1:.3f}; "
          f"baseline {surf_top1:.3f} | {verdict(c2)} |")
    _, y_sme, y_strict, y_fill = totals["Y"]
    print(f"| 3 | Y: report only (predicted low) | SME {y_sme:.3f}; baseline {y_fill:.3f} "
          f"(random-fill), {y_strict:.3f} (strict) | reported |")


if __name__ == "__main__":
    main()
