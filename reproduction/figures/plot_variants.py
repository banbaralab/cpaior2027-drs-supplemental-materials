# -*- coding: utf-8 -*-
"""Figure: per-instance results on the 50 instances with changed coordinates + 2026WC (#58, 30 min, 1 run). The figure of Sect. 6.4 of the English version (fig:variants).
   python plot_variants.py  ->  variants.pdf
   Originally experiments/2026-11-23_variants/plot_var_bars.py (figure for the 11/25 group seminar). Translated to English for the paper on 12/2.
   Feedback at the 11/25 group seminar: extend the y axis of the lower bars up to about +25% as well (-25% to +25%); the title should show how much was improved.
   In the paper the var numbers carry no meaning, so the x-axis numbers were removed and only 2026WC is labeled.
   Values are verified distances: miles for Gurobi and CP-SAT, best.miles for DRS. Both panels are sorted by the lower difference, smallest first (DRS much shorter first)"""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "experiments", "2026-11-23_variants", "results", "condor")
OUT = os.path.join(HERE, "variants.pdf")
FS = dict(tick=7, lab=7.5, title=7.5, leg=7, txt=6.5)  # about the same as the paper figure curves.pdf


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
mean = sum(r[0] for r in rows) / len(rows)

fig, (a, b) = plt.subplots(2, 1, figsize=(4.8, 3.9), sharex=True, constrained_layout=True, gridspec_kw=dict(height_ratios=[1.15, 1]))
for i, r in enumerate(rows):  # connect the 3 points of the same instance with a thin line
    a.plot([i, i], [min(r[2:]), max(r[2:])], color="0.8", lw=0.6, zorder=1)
a.scatter(X, [r[2] for r in rows], s=9, marker="s", facecolors="none", edgecolors="tab:green", linewidths=0.7, label="Existing (Gurobi)", zorder=2)
a.scatter(X, [r[3] for r in rows], s=10, marker="^", facecolors="none", edgecolors="tab:blue", linewidths=0.7, label="Existing (CP-SAT)", zorder=2)
a.scatter(X, [r[4] for r in rows], s=10, marker="o", color="tab:red", label="DRS", zorder=1.5)
a.set_ylabel("Total travel distance [miles]", fontsize=FS["lab"])
a.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
a.set_title("(a) Total travel distance after 30 minutes (lower is better)", fontsize=FS["title"], loc="left")
a.legend(loc="lower left", bbox_to_anchor=(0, 1.13), ncol=3, fontsize=FS["leg"], frameon=False, borderaxespad=0, handletextpad=0.1, columnspacing=1.2)

b.bar(X, [r[0] for r in rows], width=0.72, color=["tab:red" if r[0] < 0 else "0.35" for r in rows])
b.axhline(0, color="0.3", lw=0.6)
b.axhline(mean, color="0.3", lw=0.6, ls=":")
b.text(len(rows) - 0.4, mean - 1.0, f"Average {mean:.1f}%".replace("-", "−"), ha="right", va="top", fontsize=FS["txt"], color="0.2")
for i, r in enumerate(rows):
    if r[0] > 0:  # instances where DRS lost
        b.text(i + (-0.3 if i == len(rows) - 1 else 0.3), r[0] + 0.8, f"+{r[0]:.1f}%", ha="left" if i == len(rows) - 1 else "right", va="bottom", fontsize=FS["txt"], color="0.2")
b.set_ylim(-25, 25)
b.set_yticks(range(-20, 21, 10))
b.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:+.0f}%".replace("-", "−") if v else "0%"))
b.set_ylabel("Change", fontsize=FS["lab"])
b.set_title("(b) Change by DRS from the better existing formulation (< 0%: shorter)", fontsize=FS["title"], loc="left")
real = next(i for i, r in enumerate(rows) if r[1] == "real")
b.set_xticks([real])
b.set_xticklabels(["2026WC"], fontsize=FS["tick"], fontweight="bold")
b.set_xlabel(f"{len(rows)} instances, sorted by the change in (b)", fontsize=FS["lab"])
for ax in (a, b):
    ax.tick_params(axis="y", labelsize=FS["tick"])
    ax.grid(True, axis="y", lw=0.3, color="0.85"); ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
b.set_xlim(-0.8, len(rows) + 0.9)
fig.savefig(OUT)
fig.savefig(OUT.replace(".pdf", ".png"), dpi=250)
le5 = sum(r[0] <= -5 for r in rows); le10 = sum(r[0] <= -10 for r in rows)
print("wrote", OUT, "| win", win, "| mean %.2f" % mean, "| <=-5%:", le5, "| <=-10%:", le10, "| losses", [(r[1], round(r[0], 2)) for r in rows if r[0] > 0])
