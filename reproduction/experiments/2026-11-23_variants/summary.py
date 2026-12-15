# -*- coding: utf-8 -*-
"""Summary of #58: tabulate the total travel distance of 51 instances x 3 methods (30 min).
   ../../.venv/bin/python summary.py   ->  results/summary.md (per-instance table) and overall numbers on screen
   Values are verified distances: miles for Gurobi and CP-SAT, best.miles for DRS"""
import json, os, statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "results", "condor")
NAMES = ["real"] + [f"var{k:02d}" for k in range(1, 51)]


def load(kind, name):
    d = json.load(open(os.path.join(SRC, f"{kind}_{name}_s1.json")))
    assert d["verified"], (kind, name)
    return d


rows = []
for n in NAMES:
    g, c, t = load("grb", n), load("cpsat", n), load("TA", n)
    rows.append(dict(name=n, grb=g["miles"], cpsat=c["miles"], drs=t["best"]["miles"], pat=t["best"]["pattern"], nwin=len(t["runs"])))

out = ["# #58 total travel distance per instance (30 min, miles)", "",
       "Gap is the ratio between DRS and the better existing formulation (shorter of Gurobi and CP-SAT). Bold is the shortest value for the instance.", "",
       "| instance | Gurobi | CP-SAT | DRS | gap | DRS day schedule |", "|---|---:|---:|---:|---:|---:|"]
for r in rows:
    m = min(r["grb"], r["cpsat"], r["drs"])
    f = lambda v: f"**{v:,.1f}**" if abs(v - m) < 0.05 else f"{v:,.1f}"
    r["rel"] = r["drs"] / min(r["grb"], r["cpsat"]) - 1
    out.append(f"| {'2026WC' if r['name'] == 'real' else r['name']} | {f(r['grb'])} | {f(r['cpsat'])} | {f(r['drs'])} | {100 * r['rel']:+.1f}% | #{r['pat']} |")
open(os.path.join(HERE, "results", "summary.md"), "w").write("\n".join(out) + "\n")

for label, rs in (("51 instances", rows), ("50 relocated-venue instances", rows[1:])):
    G, C, T = [r["grb"] for r in rs], [r["cpsat"] for r in rs], [r["drs"] for r in rs]
    print(f"== {label}")
    print(f"  mean  Gurobi {st.mean(G):,.1f}  CP-SAT {st.mean(C):,.1f}  DRS {st.mean(T):,.1f}")
    for nm, B in (("Gurobi", G), ("CP-SAT", C), ("better", [min(g, c) for g, c in zip(G, C)])):
        rel = [t / b - 1 for t, b in zip(T, B)]
        print(f"  DRS vs {nm}: shorter {sum(t < b - 0.05 for t, b in zip(T, B))} / {len(rs)}, mean gap {100 * st.mean(rel):+.2f}%, median {100 * st.median(rel):+.2f}%, range {100 * min(rel):+.2f}% to {100 * max(rel):+.2f}%")
    print(f"  at least 10% shorter (vs. the better one): {sum(r['rel'] <= -0.10 for r in rs)} instances, at least 5%: {sum(r['rel'] <= -0.05 for r in rs)} instances")
    print(f"  CP-SAT shorter than Gurobi: {sum(c < g - 0.05 for g, c in zip(G, C))} instances")
    print(f"  number of distinct DRS best day schedules: {len(set(r['pat'] for r in rs))}")
print("wrote results/summary.md")
