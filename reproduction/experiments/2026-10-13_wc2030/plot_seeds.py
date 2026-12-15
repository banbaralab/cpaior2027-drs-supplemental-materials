"""Plot the convergence curves of all seeds in one figure (baseline vs proposed DRS).

  ../../.venv/bin/python plot_seeds.py --dir results/long7200 --T 7200 → <dir>/curves_seeds.png / .pdf
Files read: <dir>/baseline_<inst>_s<seed>.json (trajectory), <dir>/system_v4_<inst>_s<seed>.json (curve)
Linear x axis (lab seminar: not logarithmic), minutes. The y axis is limited to +12% of the final value.
"""
import argparse, glob, json, os, re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def curve_of(j):
    if "curve" in j:
        return sorted((x[0], x[1]) for x in j["curve"])
    return sorted((x[0], x[1]) for x in j["trajectory"])


def monotone(pts, T):
    xs, ys, cur = [], [], None
    for t, v in pts:
        if t > T: break
        cur = v if cur is None else min(cur, v); xs.append(t); ys.append(cur)
    if cur is not None: xs.append(T); ys.append(cur)
    return xs, ys


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", default="results/long7200"); ap.add_argument("--T", type=float, default=7200)
    ap.add_argument("--out", default="curves_seeds"); ap.add_argument("--insts", nargs="*", default=None, help="instances to plot (all if omitted)")
    a = ap.parse_args(); d = HERE / a.dir; T = a.T
    runs = {}
    for f in sorted(glob.glob(str(d / "*.json"))):
        m = re.match(r"(baseline|system_v4)_(\w+?)(?:_s(\d+))?$", os.path.basename(f)[:-5])
        if not m: continue
        j = json.load(open(f)); seed = int(m.group(3) or 1)
        runs.setdefault(m.group(2), {}).setdefault("baseline" if m.group(1) == "baseline" else "system", {})[seed] = j
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    SHADES = {"baseline": ["#f08a5d", "#e85d1f", "#9c3a0d"], "system": ["#7fb0e8", "#2a78d6", "#123f7a"]}
    LAB = {"baseline": "CP-SAT baseline (paper's formulation)", "system": "Proposed DRS"}
    GRID, SURF, TXT, TXT2 = "#e6e5e1", "#fcfcfb", "#0b0b0b", "#52514e"
    plt.rcParams.update({"font.family": "Hiragino Sans", "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": TXT2, "xtick.color": TXT2, "ytick.color": TXT2,
                         "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF})
    insts = [i for i in (a.insts or ("wc2030", "wc2030_64", "wc2030_18")) if i in runs]
    fig, axes = plt.subplots(1, len(insts), figsize=(6.2 * len(insts), 4.2), squeeze=False)
    for ax, inst in zip(axes.flat, insts):
        R = runs[inst]; finals = []; labels = []
        for m in ("baseline", "system"):
            for seed, j in sorted(R.get(m, {}).items()):
                xs, ys = monotone(curve_of(j), T)
                if not xs: continue
                col = SHADES[m][(seed - 1) % 3]
                ax.step(xs, ys, where="post", color=col, lw=1.8, label=f"{LAB[m]} s{seed}")
                ax.plot([xs[-1]], [ys[-1]], "o", color=col, ms=4); finals.append(ys[-1]); labels.append((ys[-1], col))
        ax.set_xlim(0, T * 1.1); ax.grid(color=GRID, lw=0.8); ax.set_axisbelow(True)
        if finals:
            lo, hi = min(finals) * 0.997, max(max(finals) * 1.012, min(finals) * 1.03); ax.set_ylim(lo, hi)
            # Stack the final-value labels from the bottom, shifting up only as much as they overlap
            gap = (hi - lo) * 0.05; y_prev = None
            for y, col in sorted(labels):
                y_lab = y if y_prev is None else max(y, y_prev + gap); y_prev = y_lab
                ax.annotate(f"{y:,.0f}", (T, y), xytext=(T * 1.015, y_lab), textcoords="data", fontsize=8, color=col, va="center",
                            arrowprops=None if abs(y_lab - y) < gap * 0.3 else dict(arrowstyle="-", color=col, lw=0.6))
        ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(1800)); ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v/60:.0f}"))
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v/1000:.1f}k"))
        nb, ns = len(R.get("baseline", {})), len(R.get("system", {}))
        ax.set_title(f"{inst} (baseline {nb} runs, DRS {ns} runs)", loc="left", color=TXT, fontsize=11); ax.set_xlabel("Elapsed time (min)"); ax.set_ylabel("Best value (miles)")
        ax.legend(frameon=False, fontsize=8, labelcolor=TXT2, loc="best", ncol=2)
    fig.suptitle("Hypothetical 2030: baseline vs proposed DRS (2 hours each, 10 workers, per seed)", x=0.02, ha="left", color=TXT, fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(d / f"{a.out}.png", dpi=160); fig.savefig(d / f"{a.out}.pdf")
    print(d / f"{a.out}.png")


if __name__ == "__main__":
    main()
