# -*- coding: utf-8 -*-
"""Compare v1-v7 and the baselines under the same conditions on the cluster, 4 hours x 3 seeds (#46). Three agreed metrics:
   1. real: hit rate of the optimum 29,552.3 and median time to reach it
   2. wc2030_64: mean and worst final value
   3. progress: values at 10, 30, 60 min (mean of 3 seeds)
   Input: results/condor/{v6,v7}_*.json (#46), results/condor/ver/{v1..v5}_*.json, results/condor/base/base_*.json, results/condor/grb/grb_*.json
   ../../.venv/bin/python ver_summary.py → results/condor/ver_summary.md"""
import glob, json, os, statistics
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(HERE, "results", "condor")
OPT = 29552.3
ORDER = ["base", "grb", "v1", "v2", "v3", "v4", "v5", "v6", "v7"]
LABEL = {"base": "baseline (existing model, CP-SAT)", "grb": "baseline (existing model, Gurobi)", "v1": "v1 Lagrangian order x 180 s", "v2": "v2 screening 90 -> focus 300, hint", "v3": "v3 screening 60 -> focus 180",
         "v4": "v4 LP order, top 30 x 90 -> focus 180", "v5": "v5 group objective, top 100 x 60", "v6": "v6-rot1 1% window, tie 2, swap 1", "v7": "v7-stage2 screening 30 -> top 1/4 for 150"}


def obj(d):
    """Final value. best.objective for DRS JSON, objective for the baselines (baseline.py / baseline_grb.py)"""
    return d["best"]["objective"] if isinstance(d.get("best"), dict) else d["objective"]


def curve(d):
    return d.get("curve") or d.get("trajectory") or []


def at(d, t):
    v = float("inf")
    for row in curve(d):
        if row[0] > t: break
        v = min(v, row[1])
    return v


def reach(d, x):
    for row in curve(d):
        if row[1] <= x + 1e-6: return row[0]
    return None


res = {}
for f in glob.glob(os.path.join(R, "*.json")) + glob.glob(os.path.join(R, "ver", "*.json")) + glob.glob(os.path.join(R, "base", "*.json")) + glob.glob(os.path.join(R, "grb", "*.json")):
    name = os.path.basename(f)[:-5]
    ver, rest = name.split("_", 1); inst, s = rest.rsplit("_s", 1)
    if int(s) > 3: continue
    res.setdefault((ver, inst), {})[int(s)] = json.load(open(f))


def fmt(v):
    return "—" if v is None or v == float("inf") else f"{v:,.0f}"


md = ["# v1-v7 and baselines under the same conditions (cluster, 4 hours x 3 seeds, 12 workers, #46)", "",
      "## 1. real: reaching the optimum 29,552.3", "",
      "| version | reached | time to reach [s] (s1 / s2 / s3) | median [s] | final value (s1 / s2 / s3) |", "|---|---:|---|---:|---|"]
for ver in ORDER:
    rs = res.get((ver, "real"), {})
    if not rs: continue
    ts = [reach(rs[s], OPT) if s in rs else None for s in (1, 2, 3)]
    hit = [t for t in ts if t is not None]
    fin = [f"{obj(rs[s]):,.1f}" if s in rs else "—" for s in (1, 2, 3)]
    md.append(f"| {LABEL[ver]} | {len(hit)}/{len(rs)} | {' / '.join(fmt(t) for t in ts)} | {fmt(statistics.median(hit)) if hit else '—'} | {' / '.join(fin)} |")
md += ["", "## 2. wc2030_64: final value", "", "| version | mean | worst | best | s1 / s2 / s3 |", "|---|---:|---:|---:|---|"]
for ver in ORDER:
    rs = res.get((ver, "wc2030_64"), {})
    if not rs: continue
    vs = [obj(rs[s]) for s in sorted(rs)]
    md.append(f"| {LABEL[ver]} | {np.mean(vs):,.1f} | {max(vs):,.1f} | {min(vs):,.1f} | {' / '.join(f'{v:,.1f}' for v in vs)} |")
for inst in ("real", "wc2030_64"):
    md += ["", f"## 3. {inst}: progress (mean of 3 seeds; — means no run has a solution)", "", "| version | 10 min | 30 min | 60 min | 120 min | 240 min |", "|---|---:|---:|---:|---:|---:|"]
    for ver in ORDER:
        rs = res.get((ver, inst), {})
        if not rs: continue
        cells = []
        for t in (600, 1800, 3600, 7200, 14400):
            vs = [at(d, t) for d in rs.values()]
            cells.append("—" if any(v == float("inf") for v in vs) else f"{np.mean(vs):,.0f}")
        md.append(f"| {LABEL[ver]} | " + " | ".join(cells) + " |")
md.append("")
open(os.path.join(R, "ver_summary.md"), "w").write("\n".join(md))
print("\n".join(md))
