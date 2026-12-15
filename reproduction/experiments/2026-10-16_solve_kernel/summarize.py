# -*- coding: utf-8 -*-
"""Put e1 / e3 / e5 / e5b / e5c into one table by day schedule x configuration/model, and cross-check new best solutions as verify does (check_full and recomputed cost) -> results/summary.md"""
import json, statistics as st
from common import HERE, INST_DIR, Instance
from wcg import sol_from_json, check_full, cost

rows = [json.loads(l) for t in ("e1", "e3", "e5", "e5b", "e5c") for l in open(HERE / "results" / f"{t}.jsonl")]
cell = {}
for r in rows: cell.setdefault((r["instance"], r["pattern"], f"{r['config']}/{r['model']}"), []).append(r)
L = ["# solve_kernel summary (180 s x 10 workers; values are objective values in units of 0.1 miles)", "",
     "| instance | day schedule | config/model | runs | median | best | worst | median at 90 s | median lower bound | values |",
     "| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
for (i, p, k), v in sorted(cell.items(), key=lambda x: (x[0][0], -len(cell[(x[0][0], x[0][1], 'A/table')]) if (x[0][0], x[0][1], 'A/table') in cell else 0, x[0][1], x[0][2])):
    o = [r["objective"] for r in v]
    L.append(f"| {i} | #{p} | {k} | {len(o)} | {st.median(o):,.1f} | {min(o):,.1f} | {max(o):,.1f} | {st.median(r['at90'] for r in v):,.1f} | "
             f"{st.median(r['bound'] for r in v):,.1f} | {' / '.join(f'{x:,.1f}' for x in o)} |")
L += ["", "## Cross-check of best solutions", ""]
insts = {}
for i in sorted({r["instance"] for r in rows}):
    best = min((r for r in rows if r["instance"] == i), key=lambda r: r["objective"])
    inst = insts.setdefault(i, Instance.load(str(INST_DIR / f"{i}.json"))); S = inst.S
    sol = sol_from_json(best["sol"]); wins = S.windows(S.day_map(S.representatives()[best["pattern"]]))
    ok = check_full(inst, sol, wins); miles = round(cost(S, sol, inst.dist), 1)
    L.append(f"- {i}: #{best['pattern']} {best['config']}/{best['model']} seed {best['seed']} -> objective {best['objective']:,.1f}, "
             f"recomputed {miles:,.1f} miles, check_full {ok} ({best['tag']})")
(HERE / "results" / "summary.md").write_text("\n".join(L) + "\n"); print("\n".join(L))
