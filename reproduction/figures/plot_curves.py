# -*- coding: utf-8 -*-
"""Figure: time x objective value (cluster, 4 hours, 3 seeds). The main 2026 instance and the 64-team 2030 instance.
   python plot_curves.py  ->  curves.pdf
   The baseline uses trajectory, DRS uses curve (both [seconds, objective, ...]; the objective is the sum of distances rounded to 0.1 mile).
   Both the existing formulation (Gurobi, CP-SAT) and DRS ran on the cluster (Gurobi and CP-SAT from #46, type-A from #53).
   Matched to p.13 of the 11/5 interim presentation slides: linear x axis in hours; added the Gurobi line and the line for the solution of prior work
   Matched to the 11/12 interim presentation slides (final version): DRS changed to type-A (#53), Gurobi 2030WC to 3 runs, legend order Gurobi -> CP-SAT -> DRS,
         titles 2026WC and 2030WC. Type-A 2030WC ran for 8 hours, so it is cut at 4 hours. The previous version (round3) is in the git history (69accfb)"""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

E = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "curves.pdf")


def load(rel):
    p = os.path.join(E, rel)
    if not os.path.exists(p):
        return None
    d = json.load(open(p))
    pts = d.get("trajectory") or d.get("curve") or []
    return [(float(r[0]), float(r[1])) for r in pts]


def step(ax, pts, T=14400, **kw):
    pts = [(t, v) for t, v in (pts or []) if t <= T]  # evaluate up to 4 hours (improvements after that are not drawn)
    if not pts:
        return
    xs, ys = [], []
    for t, v in pts:
        if xs:
            xs.append(t); ys.append(ys[-1])
        xs.append(t); ys.append(v)
    xs.append(T); ys.append(ys[-1])
    ax.plot([x / 3600 for x in xs], ys, **kw)


def panel(ax, title, series, ylim, opt=None, ref=None):
    for label, files, style in series:
        first = True
        for f in files:
            pts = load(f)
            if pts is None:
                continue
            step(ax, pts, label=label if first else None, **style)
            first = False
    if opt:
        ax.axhline(opt, color="0.5", lw=0.6, ls=":")
        ax.text(0.05, opt, "optimum", ha="left", va="top", fontsize=6.5, color="0.35")  # 11/12 above the line it overlaps the DRS line, so put it below
    if ref:  # solution of prior work (Gutierrez et al.). The left end overlaps the curves, so write it at the right end
        ax.axhline(ref, color="0.5", lw=0.6, ls=":")
        ax.text(3.95, ref, "Gutierrez et al.", ha="right", va="bottom", fontsize=6.5, color="0.35",
                bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.9))  # 11/12 white background because it overlaps the line
    ax.set_xlim(0, 4); ax.set_xticks(range(5)); ax.set_ylim(*ylim)
    ax.set_xlabel("time [h]", fontsize=8); ax.set_title(title, fontsize=9)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.tick_params(labelsize=7)
    ax.grid(True, which="major", lw=0.3, color="0.85")


# Same conditions as the main table of the paper: cluster (Mac mini, 12 workers), 4 hours x 3 runs. DRS is type-A (#53: all within 1% of the LP lower bound, pass k gives 100k s per day schedule),
# existing formulation (Gurobi, CP-SAT) from #46. The 3rd Gurobi 2030WC run was redone on 10/29
base = "2026-10-26_timealloc/results/condor/base/base_{}_s{}.json"
drs = "2026-11-11_rollgrow/results/condor/TA_{}_s{}.json"
grb = "2026-10-26_timealloc/results/condor/grb/grb_{}_s{}.json"
# 11/19 added colors (CP-SAT blue, DRS red, Gurobi green). Line styles kept for black-and-white printing
S_BASE = dict(color="#1f77b4", ls="--", lw=0.9)
S_GRB = dict(color="#2ca02c", ls="-.", lw=0.9)
S_DRS = dict(color="#d62728", ls="-", lw=1.1)
fig, axes = plt.subplots(1, 2, figsize=(4.8 * 1.0, 2.0), constrained_layout=True)  # 11/12 height 2.2 -> 2.0 to fit the English version's body into 15 pages
def series(inst):
    return [("Existing (Gurobi)", [grb.format(inst, s) for s in (1, 2, 3)], S_GRB),
            ("Existing (CP-SAT)", [base.format(inst, s) for s in (1, 2, 3)], S_BASE),
            ("DRS", [drs.format(inst, s) for s in (1, 2, 3)], S_DRS)]
panel(axes[0], "2026WC", series("real"), (29200, 33300), opt=29552.3, ref=30860.7)  # 11/12 lower limit set to 29,200 to place the optimum label below the line
panel(axes[1], "2030WC", series("wc2030_64"), (45500, 52000))
axes[0].set_ylabel("total travel [miles]", fontsize=8)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="outside lower center", ncol=3, fontsize=7, frameon=False)
fig.savefig(OUT)
print("wrote", OUT)
