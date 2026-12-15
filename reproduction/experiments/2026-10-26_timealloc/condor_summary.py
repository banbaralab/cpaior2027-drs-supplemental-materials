# -*- coding: utf-8 -*-
"""Summarize the 4-hour cluster results (results/condor/{v7,v6}_{real,wc2030_64}_s{1,2,3}.json).
   ../../.venv/bin/python condor_summary.py -> results/condor/summary.md, and LaTeX rows for slides and the paper on stdout.
   real: time (s) to reach the optimum 29,552.3; wc2030_64: final value (miles). Also values at 10, 30, 60, 120 min."""
import glob, json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(HERE, "results", "condor")
OPT = {"real": 29552.3}
LABEL = {"v7": "v7-stage2", "v6": "v6-rot1"}


def curve_at(d, t):
    v = float("inf")
    for row in d["curve"]:
        if row[0] > t: break
        v = min(v, row[1])
    return v


def t_reach(d, target):
    for row in d["curve"]:
        if row[1] <= target + 1e-6: return row[0]
    return None


res = {}
for f in sorted(glob.glob(os.path.join(R, "*.json"))):
    name = os.path.basename(f)[:-5]          # v7_real_s1
    ver, rest = name.split("_", 1); inst, s = rest.rsplit("_s", 1)
    if s == "9": continue                     # smoke test
    res[(ver, inst, int(s))] = json.load(open(f))

md = ["# 4-hour comparison on the cluster (#46, condor-node01-07, 1 job per node, 12 workers)", "",
      "| instance | seed | version | final value | day schedule | 10 min | 30 min | 60 min | 120 min | time to optimum | runs |", "|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|"]
for (ver, inst, s), d in sorted(res.items(), key=lambda kv: (kv[0][1], kv[0][2], kv[0][0] != "v7")):
    b = d["best"]; to = t_reach(d, OPT[inst]) if inst in OPT else None
    md.append(f"| {inst} | {s} | {LABEL.get(ver, ver)} | {b['objective']:,.1f} | #{b['pattern']} | {curve_at(d, 600):,.0f} | {curve_at(d, 1800):,.0f} | {curve_at(d, 3600):,.0f} | {curve_at(d, 7200):,.0f} "
              f"| {'—' if to is None else f'{to:,.0f} s'} | {len(d['runs'])} |")
md.append("")

# summary per version
for inst in ("real", "wc2030_64"):
    for ver in ("v7", "v6"):
        ds = [res[k] for k in sorted(res) if k[0] == ver and k[1] == inst]
        if not ds: continue
        if inst in OPT:
            ts = [t_reach(d, OPT[inst]) for d in ds]
            md.append(f"- {inst} {LABEL[ver]}: time to optimum {', '.join('—' if t is None else f'{t:,.0f}' for t in ts)} s (reached {sum(t is not None for t in ts)}/{len(ts)}"
                      + (f", mean {np.mean([t for t in ts if t is not None]):,.0f} s" if any(t is not None for t in ts) else "") + ")")
        else:
            vs = [d["best"]["objective"] for d in ds]
            md.append(f"- {inst} {LABEL[ver]}: final values {', '.join(f'{v:,.1f}' for v in vs)} (mean {np.mean(vs):,.1f}, best {min(vs):,.1f})")
md.append("")

os.makedirs(R, exist_ok=True)
open(os.path.join(R, "summary.md"), "w").write("\n".join(md))
print("\n".join(md))

# LaTeX rows (the four 4-hour columns of tab:alloc in the paper, slide appendix 4)
print("\n% --- tab:alloc 4-hour columns (real v6, v7 [s] | 64 v6, v7)---")
for s in (1, 2, 3):
    cells = []
    for inst in ("real", "wc2030_64"):
        for ver in ("v6", "v7"):
            d = res.get((ver, inst, s))
            if d is None: cells.append("--"); continue
            if inst in OPT:
                t = t_reach(d, OPT[inst]); cells.append("--" if t is None else f"\\num{{{t:.0f}}}")
            else:
                cells.append(f"\\num{{{d['best']['objective']:.1f}}}")
    print(f"{s} & " + " & ".join(cells) + r" \\")
