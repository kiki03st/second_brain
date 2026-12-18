"""Probe (measurement only): for F_fix (ac58822) on a data set, the link-share check's inputs on
every call: number of link nouns, bridge distinct tokens, link share of the bridge's IDF mass.

    python -m runs.rrsi_hopfix.ood.link_share korquad PATH OUT.json   (run from the repo root)
"""
import json
import statistics
import sys
import tempfile
from pathlib import Path

from bench import rrsi_eval as E
from bench import rrsi_ood_diag as D


def main(data, src, out):
    tmp = tempfile.mkdtemp()
    D.extract("ac58822", tmp)
    h = E.load_harness(tmp)
    g = sys.modules["brain.calc.harness.graph"]
    rec, inner = [], g.names_only

    def probe(links, bridge_tokens, idf, *a, **k):
        total = sum(idf(t) for t in set(bridge_tokens))
        share = sum(idf(t) for t in links) / total if total else 0.0
        ok = inner(links, bridge_tokens, idf, *a, **k)
        rec.append({"links": len(links), "bridge_types": len(set(bridge_tokens)),
                    "share": share, "pass": bool(ok)})
        return ok
    g.names_only = probe
    store = D.load_store(data, src)
    E.search_store(h, store, "all", E._kiwi())
    summ = {}
    for name, sel in (("pass", True), ("blocked", False)):
        xs = [r for r in rec if r["pass"] is sel]
        if xs:
            q = lambda v: statistics.quantiles(v, n=4) if len(v) > 1 else v  # noqa: E731
            summ[name] = {"n": len(xs),
                          "links_quartiles": q([r["links"] for r in xs]),
                          "bridge_types_quartiles": q([r["bridge_types"] for r in xs]),
                          "share_quartiles": q([r["share"] for r in xs]),
                          "one_link": sum(r["links"] == 1 for r in xs)}
    Path(out).write_text(json.dumps({"data": data, "calls": len(rec), "summary": summ},
                                    indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
