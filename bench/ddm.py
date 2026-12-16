"""Benchmark for calc-ddm. Run from the repo root: python bench/ddm.py"""

import json
import pathlib
import sys
from statistics import mean

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain.calc.ddm import decide_text, simulate_trial, single_run_argmax  # noqa: E402

DATA = ROOT / "bench" / "data"


def verdict(ok):
    return "met" if ok else "lower than expected"


def main():
    s = json.loads((DATA / "ddm_settings.json").read_text(encoding="utf-8"))
    o = json.loads((DATA / "options.json").read_text(encoding="utf-8"))

    print("## Simulated trials")
    print(f"sigma={s['sigma']}, {s['trials_per_setting']} trials per setting, seeds {s['base_seed']}..")
    print()
    print("| drift | theta | accuracy | mean steps | forced at max_steps |")
    print("|---|---|---|---|---|")
    table = {}
    for v in s["drifts"]:
        for th in s["thetas"]:
            ds = [
                simulate_trial(v, s["sigma"], th, s["base_seed"] + i, s["max_steps"])
                for i in range(s["trials_per_setting"])
            ]
            acc = sum(d.choice == "A" for d in ds) / len(ds)
            steps = mean(d.steps for d in ds)
            forced = sum(not d.reached for d in ds)
            table[(v, th)] = (acc, steps)
            print(f"| {v} | {th} | {acc:.4f} | {steps:.1f} | {forced} |")
    print()

    c1_parts = []
    for v in s["drifts"]:
        accs = [table[(v, th)][0] for th in s["thetas"]]
        steps = [table[(v, th)][1] for th in s["thetas"]]
        acc_ok = all(b >= a for a, b in zip(accs, accs[1:]))
        steps_ok = all(b > a for a, b in zip(steps, steps[1:]))
        c1_parts.append((v, acc_ok, steps_ok))
    c1 = all(a and b for _, a, b in c1_parts)
    lo, hi = min(s["thetas"]), max(s["thetas"])
    gain = table[(0.05, hi)][0] - table[(0.05, lo)][0]
    c2 = gain >= 0.15

    print("## options.json")
    print(f"{len(o['items'])} items, theta={o['theta']}")
    print()
    print("| id | category | label | accumulated | reached | steps | diff | first-run argmax | last-run argmax |")
    print("|---|---|---|---|---|---|---|---|---|")
    rows = []
    for it in o["items"]:
        d = decide_text(it["runs"], it["A"], it["B"], o["theta"])
        first = single_run_argmax(it["runs"][0], it["A"], it["B"])
        last = single_run_argmax(it["runs"][-1], it["A"], it["B"])
        rows.append((it, d, first, last))
        print(
            f"| {it['id']} | {it['category']} | {it['choice']} | {d.choice} | {d.reached} | "
            f"{d.steps} | {d.difference:+.3f} | {first} | {last} |"
        )
    print()
    n = len(rows)
    acc_acc = sum(d.choice == it["choice"] for it, d, _, _ in rows) / n
    acc_first = sum(f == it["choice"] for it, _, f, _ in rows) / n
    acc_last = sum(l == it["choice"] for it, _, _, l in rows) / n
    print("| category | n | accumulated | first-run argmax | last-run argmax |")
    print("|---|---|---|---|---|")
    cats = []
    for it, *_ in rows:
        if it["category"] not in cats:
            cats.append(it["category"])
    for c in cats:
        sub = [r for r in rows if r[0]["category"] == c]
        k = len(sub)
        print(
            f"| {c} | {k} | {sum(d.choice == it['choice'] for it, d, _, _ in sub) / k:.3f} | "
            f"{sum(f == it['choice'] for it, _, f, _ in sub) / k:.3f} | "
            f"{sum(l == it['choice'] for it, _, _, l in sub) / k:.3f} |"
        )
    print(f"| all | {n} | {acc_acc:.3f} | {acc_first:.3f} | {acc_last:.3f} |")
    print()
    c3a = acc_acc >= 0.70
    c3b = acc_acc - acc_first >= 0.1
    c3 = c3a and c3b

    print("## Criteria")
    print()
    print("| # | criterion | number | verdict |")
    print("|---|---|---|---|")
    detail = "; ".join(
        f"drift {v}: accuracy non-decreasing={a}, steps rising={b}" for v, a, b in c1_parts
    )
    print(f"| 1 | speed-accuracy trade-off monotonic for every drift | {detail} | {verdict(c1)} |")
    print(
        f"| 2 | drift 0.05: acc(theta={hi}) - acc(theta={lo}) >= 0.15 | "
        f"{table[(0.05, hi)][0]:.4f} - {table[(0.05, lo)][0]:.4f} = {gain:+.4f} | {verdict(c2)} |"
    )
    print(
        f"| 3 | options: accumulated >= 0.70 and >= first-run argmax + 0.1 | "
        f"{acc_acc:.3f} vs {acc_first:.3f} (diff {acc_acc - acc_first:+.3f}); "
        f">=0.70: {c3a}, +0.1: {c3b} | {verdict(c3)} |"
    )


if __name__ == "__main__":
    main()
