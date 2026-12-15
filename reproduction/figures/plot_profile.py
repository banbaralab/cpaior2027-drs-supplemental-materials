"""Fig. 4 of the paper: performance profiles on the instances with relocated venues (30 minutes, one run per method).

Reads the result files of ../experiments/2026-11-23_variants/ (2026WC and its 50 relocated instances) and
../experiments/2026-11-26_variants_2030/ (2030WC and its 50), and writes profile.pdf here.
For each method and each ratio tau, the fraction of the instances on which the total travel
distance of the method is at most tau times the shortest of the three methods.
"""
import json
import os

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42  # TrueType instead of Type 3 fonts
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.join(HERE, "..", "experiments")
OUT = os.path.join(HERE, "profile.pdf")
METHODS = [  # result-file prefix, label, style (the same as Fig. 3)
    ("grb", "Existing (Gurobi)", dict(color="#2ca02c", ls="-.", lw=1.1)),
    ("cpsat", "Existing (CP-SAT)", dict(color="#1f77b4", ls="--", lw=1.1)),
    ("TA", "DRS", dict(color="#d62728", ls="-", lw=1.4)),
]
DATA = [(("2026-11-23_variants", ["real"] + [f"var{k:02d}" for k in range(1, 51)]), "(a) 2026WC and 50 relocated instances"),
        (("2026-11-26_variants_2030", ["wc2030_64"] + [f"var30_{k:02d}" for k in range(1, 51)]), "(b) 2030WC and 50 relocated instances")]
XMAX = 1.40


def miles(exp, kind, name):
    d = json.load(open(os.path.join(EXP, exp, "results", "condor", f"{kind}_{name}_s1.json")))
    assert d["verified"], (kind, name)
    return d["best"]["miles"] if kind == "TA" else d["miles"]


def load(path):
    exp, names = path
    rows = []
    for n in names:
        v = [miles(exp, kind, n) for kind, _, _ in METHODS]
        rows.append([x / min(v) for x in v])
    return rows


def main():
    fig, axes = plt.subplots(1, 2, figsize=(4.8, 2.0), sharey=True, constrained_layout=True)
    for ax, (path, title) in zip(axes, DATA):
        rows = load(path)
        n = len(rows)
        assert n == 51, n
        for k, (_, label, style) in enumerate(METHODS):
            ratios = sorted(r[k] for r in rows)
            assert ratios[-1] <= XMAX
            xs, ys = [1.0], [0.0]
            for i, t in enumerate(ratios):
                xs += [t, t]
                ys += [ys[-1], (i + 1) / n]
            xs.append(XMAX)
            ys.append(1.0)
            ax.plot(xs, ys, label=label, clip_on=False, zorder=3 if k == 2 else 2, **style)
            best = sum(t == 1.0 for t in ratios)
            print(f"{title} {label}: best on {best}, max ratio {ratios[-1]:.3f}")
        ax.set_xlim(1.0, XMAX)
        ax.set_ylim(0, 1.08)
        ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
        ax.set_xticks([1.0, 1.1, 1.2, 1.3, 1.4])
        ax.set_title(title, fontsize=7.5)
        ax.set_xlabel(r"ratio $\tau$ to the shortest", fontsize=7.5)
        ax.tick_params(labelsize=6.5)
        ax.grid(True, lw=0.3, color="0.85")
    axes[0].set_ylabel("fraction of instances", fontsize=7.5)
    axes[1].legend(loc="lower right", fontsize=6.5, frameon=True, framealpha=0.95, edgecolor="none")
    fig.savefig(OUT, metadata={"CreationDate": None})
    print("wrote", OUT)


if __name__ == "__main__":
    main()
