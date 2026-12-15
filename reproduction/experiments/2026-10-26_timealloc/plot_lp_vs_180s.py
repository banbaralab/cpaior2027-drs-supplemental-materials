# -*- coding: utf-8 -*-
"""x = rank of the column-generation LP lower bound, y = value after solving that day schedule for 180 s (full sweep). 2026 (real, 593 schedules x 5 seeds, sweep of #15, table) and
wc2030_64 (360 schedules x 3 seeds, sweep of #43, group). ../../.venv/bin/python plot_lp_vs_180s.py -> results/lp_vs_180s.png"""
import csv, glob, json, os, statistics, collections
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
matplotlib.rcParams["font.family"] = ["Hiragino Sans", "Hiragino Maru Gothic Pro", "DejaVu Sans"]
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.join(HERE, "..")

# --- real: joined.csv (lp_rank, ub180_best/median/worst)
real = {}
for r in csv.DictReader(open(os.path.join(E, "2026-09-29_sweep_vs_lp/results/joined.csv"))):
    real[int(r["pattern"])] = (int(r["lp_rank"]), float(r["ub180_best"]), float(r["ub180_median"]), float(r["ub180_worst"]))
# --- wc2030_64: sweep64 jsonl + LP ranks of v6
vals = collections.defaultdict(list)
for f in glob.glob(os.path.join(E, "2026-10-22_sweep64/results/sweep64_*.jsonl")):
    for line in open(f):
        d = json.loads(line); vals[d["pattern"]].append(d["objective"])
lp64 = {r["pattern"]: r["rank"] for r in json.load(open(os.path.join(HERE, "results/condor/v6_wc2030_64_s1.json")))["ranking"]}
wc = {p: (lp64[p], min(v), statistics.median(v), max(v), len(v)) for p, v in vals.items()}
print("real", len(real), "schedules, wc2030_64", len(wc), "schedules, distribution of seed counts", collections.Counter(x[4] for x in wc.values()))

fig, axes = plt.subplots(1, 2, figsize=(14, 5.2))
for ax, data, title, opt, optlabel, win, ylim, marks in (
    (axes[0], {p: v[:4] for p, v in real.items()}, "2026 (real, 593 schedules x 180 s x 5 seeds)", 29552.3, "optimum 29,552.3", 40, (29000, 40000), {211: ("#211", (8, -12))}),
    (axes[1], {p: v[:4] for p, v in wc.items()}, "wc2030_64 (360 schedules x 180 s x 3 seeds)\nred: schedules that were good in 4 hours, and #154, rank 1 of the 180-s sweep", 45986.5, "best known 45,986.5 (4 hours)", 100, (45500, 53000),
     {134: ("#134", (10, 22)), 145: ("#145", (10, 10)), 268: ("#268", (-80, -16)), 269: ("#269", (12, -4)), 148: ("#148", (10, 6)), 154: ("#154", (10, -14))}),
):
    xs = [v[0] for v in data.values()]; best = [v[1] for v in data.values()]; med = [v[2] for v in data.values()]; worst = [v[3] for v in data.values()]
    ax.vlines(xs, best, worst, color="0.85", lw=0.8, zorder=1)
    ax.scatter(xs, med, s=9, color="0.55", label="median", zorder=2)
    ax.scatter(xs, best, s=12, color="tab:blue", label="best (min over seeds)", zorder=3)
    ax.axhline(opt, color="tab:red", lw=1, ls="--", label=optlabel)
    ax.axvline(win + 0.5, color="tab:green", lw=1, ls=":", label=f"screening window {win}")
    for p, (lab, off) in marks.items():
        x, b = data[p][0], data[p][1]
        ax.scatter([x], [b], s=60, facecolor="none", edgecolor="tab:red", lw=1.5, zorder=4)
        ax.annotate(f"{lab} (LP rank {x}, {b:,.0f})", (x, b), xytext=off, textcoords="offset points", fontsize=8, color="tab:red",
                    arrowprops=dict(arrowstyle="-", color="tab:red", lw=0.6) if abs(off[0]) > 20 else None)
    clipped = sum(b > ylim[1] for b in best)
    ax.set_xlim(0, len(data) + 1); ax.set_ylim(*ylim)
    ax.set_xlabel("Rank of the column-generation LP lower bound (1 = smallest bound)"); ax.set_ylabel("Solution after 180 s (miles)")
    ax.set_title(title + (f"\n{clipped} schedules with best above {ylim[1]:,} are outside the plot" if clipped else ""), fontsize=10)
    ax.legend(fontsize=8, loc="upper right"); ax.grid(alpha=0.3)
fig.tight_layout(); out = os.path.join(HERE, "results/lp_vs_180s.png"); fig.savefig(out, dpi=150); print("→", out)

# numbers: how many of the top N by 180-s best fall within the LP top K
for name, data in (("real", real), ("wc2030_64", wc)):
    order = sorted(data, key=lambda p: data[p][1])
    print(name, "top 10 by 180-s best:", [(p, data[p][0], round(data[p][1])) for p in order[:10]])
    for K in (20, 40, 50, 100, 150):
        print(f"  within LP top {K}: {sum(data[p][0] <= K for p in order[:10])} of the 180-s-best top10, {sum(data[p][0] <= K for p in order[:30])} of the top30")
