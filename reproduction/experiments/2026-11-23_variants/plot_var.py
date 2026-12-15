# -*- coding: utf-8 -*-
"""Figure for #58 (50 instances with relocated venues + 2026WC, 30 min): scatter plot of the distance of the existing formulation (x) vs. that of DRS (y).
   Points below the diagonal are instances where DRS is shorter. Left: comparison with Gurobi, right: with CP-SAT.
   ../../.venv/bin/python plot_var.py        ->  results/var_scatter.pdf / .png (default labels)
   ../../.venv/bin/python plot_var.py en     ->  results/var_scatter_en.pdf / .png (English, for the paper)
   Values are verified distances: miles for Gurobi and CP-SAT, best.miles for DRS (best_value is not used, since it is a sum rounded to 0.1 miles)"""
import json, math, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

EN = len(sys.argv) > 1 and sys.argv[1] == "en"
if not EN:
    plt.rcParams["font.family"] = "Hiragino Sans"
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "results", "condor")
OUT = os.path.join(HERE, "results", "var_scatter_en" if EN else "var_scatter")
NAMES = ["real"] + [f"var{k:02d}" for k in range(1, 51)]
COMMA = FuncFormatter(lambda v, _: f"{v:,.0f}")
# default mode: same size as the interim-presentation figure. English: same size as the paper figure (paper figures/plot_curves.py, width 4.8 inches)
FS = dict(tick=7, lab=8, txt=6.5) if EN else dict(tick=8.5, lab=9.5, txt=8)
SIZE = (4.8, 2.3) if EN else (6.3, 2.9)
MS = (9, 16) if EN else (15, 26)  # marker sizes (50 instances, 2026WC)
LIM = (25000, 61000)
T = dict(
    grb=("Existing (Gurobi)" if EN else "Existing formulation (Gurobi)"),  # English names match the paper figure curves.pdf
    cpsat=("Existing (CP-SAT)" if EN else "Existing formulation (CP-SAT)"),
    drs=("DRS" if EN else "DRS (CP-SAT)"),
    unit=(" [miles]" if EN else " [miles]"),
    shorter=("DRS shorter: {} / {}" if EN else "DRS shorter: {} / {} instances"),
    var=("50 variants" if EN else "50 relocated-venue instances"),
)


def miles(kind, name):
    d = json.load(open(os.path.join(SRC, f"{kind}_{name}_s1.json")))
    assert d["verified"], (kind, name)
    return d["best"]["miles"] if kind == "TA" else d["miles"]


def panel(ax, kind, color):
    xs = [miles(kind, n) for n in NAMES]
    ys = [miles("TA", n) for n in NAMES]
    ax.plot(LIM, LIM, color="0.45", lw=0.7)  # diagonal (equal distance)
    for pct in (10, 20):  # lines where DRS is 10% / 20% shorter
        f = 1 - pct / 100
        ax.plot(LIM, [LIM[0] * f, LIM[1] * f], color="0.75", lw=0.5, ls=":")
        ax.text(LIM[1] - 500, (LIM[1] - 500) * f + 350, f"−{pct}%", ha="right", va="bottom", fontsize=FS["txt"] - 1, color="0.45",
                rotation=math.degrees(math.atan(f)), rotation_mode="anchor")  # both axes have the same scale, so the line angle is atan(slope)
    ax.scatter(xs[1:], ys[1:], s=MS[0], facecolors="none", edgecolors=color, linewidths=0.7 if EN else 0.9, label=T["var"], zorder=3)
    ax.scatter(xs[:1], ys[:1], s=MS[1], marker="D", color="0.1", label="2026WC", zorder=4)
    n = sum(y < x - 0.05 for x, y in zip(xs, ys))
    # put the number of instances where DRS is shorter, and the legend, in the empty upper left (above the diagonal) (longer text on top; placed lower it would overlap the diagonal)
    ax.text(0.045, 0.96, T["shorter"].format(n, len(xs)), transform=ax.transAxes, ha="left", va="top", fontsize=FS["txt"], color="0.2")
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.9), fontsize=FS["txt"], frameon=False, handletextpad=0.2, borderaxespad=0.4)
    ax.set_xlim(*LIM); ax.set_ylim(*LIM); ax.set_aspect("equal")
    ax.set_xticks(range(30000, 60001, 10000)); ax.set_yticks(range(30000, 60001, 10000))
    ax.xaxis.set_major_formatter(COMMA); ax.yaxis.set_major_formatter(COMMA)
    ax.set_xlabel(T[kind] + T["unit"], fontsize=FS["lab"])
    ax.set_ylabel(T["drs"] + T["unit"], fontsize=FS["lab"])
    ax.tick_params(labelsize=FS["tick"])
    ax.grid(True, which="major", lw=0.3, color="0.85")
    ax.set_axisbelow(True)


# colors as in the interim-presentation figure (Gurobi green, CP-SAT blue)
fig, axes = plt.subplots(1, 2, figsize=SIZE, constrained_layout=True)
panel(axes[0], "grb", "tab:green")
panel(axes[1], "cpsat", "tab:blue")
fig.savefig(OUT + ".pdf")
fig.savefig(OUT + ".png", dpi=250)
print("wrote", OUT + ".pdf", OUT + ".png")
