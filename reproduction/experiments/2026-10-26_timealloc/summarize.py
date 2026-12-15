# -*- coding: utf-8 -*-
"""Summarize the actual runs: compare idea 2 (home, inter_*) and idea 1f (go, stage2_*) with v6-rot1 of the same seeds (#39 real, #42 2030), and tabulate the idea-4 pilot (w10 / w5).
   ../../.venv/bin/python summarize.py → results/summary.md"""
import glob, json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.join(HERE, ".."); R = os.path.join(HERE, "results")
OPT = {"real": 29552.3}
BASE2H = {"real": [31624.3, 32101.2, 31166.0], "wc2030_64": [49931.3, 49455.9, 49891.8]}   # baseline (CP-SAT, 2 hours) values for the same seeds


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


def ref(inst, s):
    p = os.path.join(E, "2026-10-21_rotate1/results", f"rot1_real_s{s}.json") if inst == "real" else os.path.join(E, "2026-10-22_final2030/results", f"final_{inst}_s{s}.json")
    return json.load(open(p)) if os.path.exists(p) else None


md = ["# Results of actual runs (morning of 10/26)", ""]
md += ["## 2-hour comparison (with v6-rot1 of the same seeds)", "",
       "| instance | seed | version | final value | day schedule | 10 min | 30 min | 60 min | time below the baseline 2-hour value | time to optimum | runs |", "|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|"]
for f in sorted(glob.glob(os.path.join(R, "inter_*.json")) + glob.glob(os.path.join(R, "stage2_*.json"))):
    d = json.load(open(f)); inst = d["instance"]; s = d["params"]["seed_base"] // 10000 + 1
    for label, x in ((d["version"], d), ("v6-rot1", ref(inst, s))):
        if x is None: continue
        b = x["best"]; tb = t_reach(x, BASE2H[inst][s - 1]); to = t_reach(x, OPT[inst]) if inst in OPT else None
        md.append(f"| {inst} | {s} | {label} | {b['objective']:,.1f} | #{b['pattern']} | {curve_at(x, 600):,.0f} | {curve_at(x, 1800):,.0f} | {curve_at(x, 3600):,.0f} "
                  f"| {'—' if tb is None else f'{tb:,.0f} s'} | {'—' if to is None else f'{to:,.0f} s'} | {len(x['runs'])} |")
md.append("")

rows = {}
for f in glob.glob(os.path.join(R, "w*_part0.jsonl")):
    kind = os.path.basename(f).split("_")[0]
    for L in open(f):
        d = json.loads(L); key = (d["instance"], d["pattern"], d["seed"] if kind != "w5b" else d["seed"] - 50)
        rows.setdefault(key, {})[kind] = d["objective"]
md += ["## Idea-4 pilot: 10 workers x 180 s x 1 run vs 5 workers x 180 s x 2 runs at once", "",
       "| instance | day schedule | seed | w10 | w5 (a) | w5 (b) | min(w5) | min(w5) − w10 |", "|---|---|---:|---:|---:|---:|---:|---:|"]
diffs = {}
for (inst, p, s), r in sorted(rows.items()):
    if not all(k in r for k in ("w10", "w5a", "w5b")): continue
    m = min(r["w5a"], r["w5b"]); d = m - r["w10"]; diffs.setdefault(inst, []).append(d)
    md.append(f"| {inst} | #{p} | {s} | {r['w10']:,.1f} | {r['w5a']:,.1f} | {r['w5b']:,.1f} | {m:,.1f} | {d:+,.1f} |")
md.append("")
for inst, ds in diffs.items():
    md.append(f"- {inst}: {len(ds)} pairs, mean of min(w5) − w10 {np.mean(ds):+,.1f}, median {np.median(ds):+,.1f}, wins of 5 workers x 2: {sum(d < 0 for d in ds)} / {len(ds)}")
md.append("")
for inst in diffs:
    singles = [r["w5a"] - r["w10"] for (i, p, s), r in rows.items() if i == inst and "w5a" in r and "w10" in r] + \
              [r["w5b"] - r["w10"] for (i, p, s), r in rows.items() if i == inst and "w5b" in r and "w10" in r]
    md.append(f"- {inst}: mean of 5 workers 1 run − 10 workers 1 run (same 180 s) {np.mean(singles):+,.1f} ({len(singles)} runs)")
open(os.path.join(R, "summary.md"), "w").write("\n".join(md)); print("\n".join(md))
