# -*- coding: utf-8 -*-
"""Figure for #58 (50 instances with relocated venues + 2026WC, 30 min): per instance, the distances of the 3 methods (top) and the gap between DRS and the better existing formulation (bottom). For the 11/25 lab seminar
   ../../.venv/bin/python plot_var_bars.py   ->  results/var_bars.pdf / .png
   Values are verified distances: miles for Gurobi and CP-SAT, best.miles for DRS. Both panels are sorted by the gap in the bottom panel"""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
plt.rcParams["font.family"] = "Hiragino Sans"

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "results", "condor")
OUT = os.path.join(HERE, "results", "var_bars")
FS = dict(tick=8.5, lab=9.5, title=10, leg=9, txt=8)


def miles(kind, name):
    d = json.load(open(os.path.join(SRC, f"{kind}_{name}_s1.json")))
    assert d["verified"], (kind, name)
    return d["best"]["miles"] if kind == "TA" else d["miles"]


rows = []
for n in ["real"] + [f"var{k:02d}" for k in range(1, 51)]:
    g, c, t = miles("grb", n), miles("cpsat", n), miles("TA", n)
    rows.append((100 * (t / min(g, c) - 1), n, g, c, t))
rows.sort()
X = range(len(rows))
win = sum(r[0] < 0 for r in rows)

fig, (a, b) = plt.subplots(2, 1, figsize=(8.6, 5.2), sharex=True, constrained_layout=True, gridspec_kw=dict(height_ratios=[1.25, 1]))
for i, r in enumerate(rows):  # connect the 3 points of the same instance with a thin line
    a.plot([i, i], [min(r[2:]), max(r[2:])], color="0.8", lw=0.8, zorder=1)
a.scatter(X, [r[2] for r in rows], s=22, marker="s", facecolors="none", edgecolors="tab:green", linewidths=1.1, label="Existing formulation (Gurobi)", zorder=2)
a.scatter(X, [r[3] for r in rows], s=24, marker="^", facecolors="none", edgecolors="tab:blue", linewidths=1.1, label="Existing formulation (CP-SAT)", zorder=2)
a.scatter(X, [r[4] for r in rows], s=26, marker="o", color="tab:red", label="DRS (CP-SAT)", zorder=1.5)
a.set_ylabel("Total travel distance [miles]", fontsize=FS["lab"])
a.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
a.set_title(f"Total travel distance after 30 min (lower is better): DRS shortest on {win} of 51 instances", fontsize=FS["title"], loc="left")
a.legend(loc="lower left", bbox_to_anchor=(0, 1.12), ncol=3, fontsize=FS["leg"], frameon=False, borderaxespad=0, handletextpad=0.2)

b.bar(X, [r[0] for r in rows], width=0.72, color=["tab:red" if r[0] < 0 else "0.35" for r in rows])
b.axhline(0, color="0.3", lw=0.8)
mean = sum(r[0] for r in rows) / len(rows)
b.axhline(mean, color="0.3", lw=0.8, ls=":")
b.text(len(rows) - 0.4, mean - 0.4, f"mean −{abs(mean):.1f}%", ha="right", va="top", fontsize=FS["txt"], color="0.2")
for i, r in enumerate(rows):
    if r[0] > 0:  # instances where DRS lost
        b.text(i + (-0.3 if i == len(rows) - 1 else 0.3), r[0] + 0.4, f"+{r[0]:.1f}%", ha="left" if i == len(rows) - 1 else "right", va="bottom", fontsize=FS["txt"], color="0.2")
b.set_ylim(-23, 4)
b.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:+.0f}%".replace("-", "−") if v else "0%"))
b.set_ylabel("Gap", fontsize=FS["lab"])
b.set_title("Gap between DRS and the better existing formulation (shorter of Gurobi and CP-SAT; negative means DRS is shorter)", fontsize=FS["title"], loc="left")
b.set_xticks(list(X))
b.set_xticklabels(["2026WC" if r[1] == "real" else r[1][3:] for r in rows], rotation=90, fontsize=6.5)
for lab, r in zip(b.get_xticklabels(), rows):
    if r[1] == "real":
        lab.set_fontweight("bold"); lab.set_fontsize(8)
b.set_xlabel("Instance (numbers are var indices; further left, DRS is much shorter than the existing formulation)", fontsize=FS["lab"])
for ax in (a, b):
    ax.tick_params(axis="y", labelsize=FS["tick"])
    ax.grid(True, axis="y", lw=0.3, color="0.85"); ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
b.set_xlim(-0.8, len(rows) + 0.9)
fig.savefig(OUT + ".pdf"); fig.savefig(OUT + ".png", dpi=200)
print("wrote", OUT, "win", win, "mean", round(mean, 2))
