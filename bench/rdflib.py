"""Benchmark for calc-rdflib (docs/bench/criteria.md). Run from the repo root: python bench/rdflib.py"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# This file is named rdflib.py: drop its own folder from the path so `import rdflib` finds the package.
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != ROOT / "bench"]
sys.path.insert(0, str(ROOT))

import ast  # noqa: E402
import inspect  # noqa: E402
import json  # noqa: E402
import statistics  # noqa: E402
import subprocess  # noqa: E402
import textwrap  # noqa: E402
import time  # noqa: E402
from importlib import metadata  # noqa: E402

from brain import load  # noqa: E402
from brain.calc import baseline  # noqa: E402
from brain.calc import rdflib as calc  # noqa: E402

DATA = ROOT / "bench" / "data"


def lines(text: str) -> int:
    return sum(1 for line in text.splitlines() if line.strip())


def body_lines(func) -> int:
    """Non-blank lines of a function without its def line and docstring."""
    source = textwrap.dedent(inspect.getsource(func))
    body = ast.parse(source).body[0].body
    if isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    text = source.splitlines()[body[0].lineno - 1 : body[-1].end_lineno]
    return sum(1 for line in text if line.strip())


def sparql_lines(qid: str) -> int:
    if qid == "shortest_hops":
        return lines(calc.HOPS_QUERY) + body_lines(calc.shortest_hops)
    return lines(calc.QUERIES[qid][1])


def timed(func, *args):
    start = time.perf_counter()
    value = func(*args)
    return value, time.perf_counter() - start


def fresh_process(code: str) -> float:
    out = subprocess.run([sys.executable, "-I", "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


COLD = """
import sys, time, json
sys.path.insert(0, '.')
import rdflib
from brain import load
from brain.calc import baseline
from brain.calc import rdflib as calc
brain = load()
memory = baseline.traces(json.load(open('bench/data/memory.json', encoding='utf-8')))
records = baseline.replay(brain, memory, json.load(open('bench/data/runs.json', encoding='utf-8'))['runs'])
t = time.perf_counter()
graph = calc.export(brain, records)
calc.answer(graph, 'threat_ibn')
print(time.perf_counter() - t)
"""

IMPORT = "import time; t = time.perf_counter(); import rdflib, rdflib.plugins.sparql; print(time.perf_counter() - t)"


def installed_size(dist: str) -> int:
    files = metadata.distribution(dist).files or []
    return sum(f.locate().stat().st_size for f in files if f.locate().exists())


def main() -> int:
    brain = load()
    memory = baseline.traces(json.loads((DATA / "memory.json").read_text(encoding="utf-8")))
    runs = json.loads((DATA / "runs.json").read_text(encoding="utf-8"))["runs"]
    questions = json.loads((DATA / "questions.json").read_text(encoding="utf-8"))["questions"]
    records = baseline.replay(brain, memory, runs)
    graph, _ = timed(calc.export, brain, records)

    print(f"dataset: {len(questions)} questions, {len(records)} runs, {len(memory)} memory traces at start, "
          f"{len(brain.regions)} regions, {len(brain.connections)} connections, graph {len(graph)} triples")
    print()
    print(f"{'question':<22} {'equal':>5} {'sparql_lines':>12} {'python_lines':>12} {'sparql_ms':>9} {'python_ms':>9}")
    equal = 0
    total_sparql = total_python = 0
    mismatches = []
    for q in questions:
        qid = q["id"]
        got, t_sparql = timed(calc.answer, graph, qid)
        want, t_python = timed(baseline.ANSWERS[qid], brain, records)
        same = got == want
        equal += same
        if not same:
            mismatches.append((qid, got, want))
        ls, lp = sparql_lines(qid), body_lines(baseline.ANSWERS[qid])
        total_sparql += ls
        total_python += lp
        print(f"{qid:<22} {('yes' if same else 'NO'):>5} {ls:>12} {lp:>12} {t_sparql * 1000:>9.1f} {t_python * 1000:>9.1f}")
    print(f"{'total':<22} {equal:>2}/{len(questions):<2} {total_sparql:>12} {total_python:>12}")
    for qid, got, want in mismatches:
        print(f"mismatch {qid}: sparql={got!r} python={want!r}")

    export_lines = lines(calc.PREFIXES) + body_lines(calc.export) + body_lines(calc._run) + body_lines(calc.answer) + body_lines(calc.query)
    helper_lines = sum(body_lines(f) for f in (baseline.results, baseline.ancestors, baseline.connected))
    print()
    print(f"shared code outside the answers: sparql side (PREFIXES, export, _run, answer, query) {export_lines} lines; "
          f"python side (results, ancestors, connected) {helper_lines} lines")
    print(f"totals with shared code: sparql {total_sparql + export_lines}, python {total_python + helper_lines}")

    warm = []
    for _ in range(20):
        start = time.perf_counter()
        calc.answer(calc.export(brain, records), "threat_ibn")
        warm.append(time.perf_counter() - start)
    builds = [timed(calc.export, brain, records)[1] for _ in range(20)]
    cold = [fresh_process(COLD) for _ in range(5)]
    imports = [fresh_process(IMPORT) for _ in range(5)]
    size = installed_size("rdflib") + installed_size("pyparsing")
    print()
    print(f"build graph, median of 20:                         {statistics.median(builds) * 1000:8.1f} ms")
    print(f"build + one query (threat_ibn), warm, median of 20: {statistics.median(warm) * 1000:8.1f} ms")
    print(f"build + first query in a fresh process, max of 5:  {max(cold) * 1000:8.1f} ms")
    print(f"import rdflib + sparql in a fresh process, median of 5: {statistics.median(imports) * 1000:8.1f} ms")
    print(f"added dependency size (rdflib {metadata.version('rdflib')} + pyparsing {metadata.version('pyparsing')}): "
          f"{size / 1e6:.1f} MB installed")

    worst = max(cold) + statistics.median(imports)
    print()
    shorter = sum(sparql_lines(q["id"]) < body_lines(baseline.ANSWERS[q["id"]]) for q in questions)
    print(f"sparql shorter than python on {shorter} of {len(questions)} questions")
    print()
    rows = [
        ("1 correctness: sparql == python", f"{equal}/{len(questions)} equal", equal == len(questions)),
        ("2 ease: sparql lines < python lines", f"{total_sparql} vs {total_python}", total_sparql < total_python),
        ("3 cost: build + one query < 2 s", f"{max(cold):.3f} s cold, {worst:.3f} s with import", max(cold) < 2),
    ]
    print(f"{'criterion':<38} {'number':<34} verdict")
    for name, number, ok in rows:
        print(f"{name:<38} {number:<34} {'met' if ok else 'lower than expected'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
