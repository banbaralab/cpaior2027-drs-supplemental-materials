# -*- coding: utf-8 -*-
"""Compare the baseline (the paper's formulation with CP-SAT) and the proposed method (system) per instance.

  ../../.venv/bin/python analyze_pw.py [--dir results_pw]   # results/pw_summary.md and results/pw_curves.png

What is compared (budget T seconds, wall clock for both)
  final value  best value at T seconds and the improvement (base - sys) / base
  time to reach  seconds until the proposed method went below the baseline's final value (— if never)
  area         difference of the integral of the best-value trajectory f(t) over [t_first, T] (baseline - proposed, mile x seconds; positive = proposed is better)
"""
import argparse, glob, json, os
from pathlib import Path

HERE = Path(__file__).resolve().parent


def step_at(curve, t):
    """Best value up to time t (None if none)"""
    best = None
    for tt, mm, *_ in curve:
        if tt <= t: best = mm if best is None else min(best, mm)
    return best


def area(curve, T, start):
    """Σ f(t) dt over [start, T]. f is the step function of the best value. Intervals before start with no solution are filled with the first solution's value"""
    pts = sorted((c[0], c[1]) for c in curve if c[0] <= T)
    if not pts: return None
    tot = 0.0; cur = pts[0][1]; t = start
    for tt, mm in pts:
        if tt > t: tot += cur * (tt - t); t = tt
        cur = min(cur, mm)
    tot += cur * (T - t)
    return tot


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", default="results_pw"); a = ap.parse_args()
    d = HERE / a.dir
    insts = sorted({os.path.basename(f)[len("system_"):-5] for f in glob.glob(str(d / "system_*.json"))} |
                   {os.path.basename(f)[len("baseline_"):-5] for f in glob.glob(str(d / "baseline_*.json"))})
    rows = []; curves = {}
    for inst in insts:
        b = s = None
        if (d / f"baseline_{inst}.json").exists(): b = json.load(open(d / f"baseline_{inst}.json"))
        if (d / f"system_{inst}.json").exists(): s = json.load(open(d / f"system_{inst}.json"))
        T = min(x for x in [b and b["tl"], s and s["budget"]] if x) if (b or s) else 7200
        bc = b["trajectory"] if b else []; sc = s["curve"] if s else []
        bfin = step_at(bc, T); sfin = step_at(sc, T)
        t_beat = next((tt for tt, mm, *_ in sorted(sc) if bfin is not None and mm <= bfin + 1e-6), None)
        t_beat_b = next((tt for tt, mm in sorted(bc) if sfin is not None and mm <= sfin + 1e-6), None)
        start = max(x for x in [bc[0][0] if bc else 0, sc[0][0] if sc else 0])
        ab = area(bc, T, start); as_ = area(sc, T, start)
        rows.append({"instance": inst, "T": T, "base_final": bfin, "sys_final": sfin,
                     "improve_pct": None if not (bfin and sfin) else round((bfin - sfin) / bfin * 100, 2),
                     "sys_beats_base_at": t_beat, "base_beats_sys_at": t_beat_b, "sys_best_pattern": s and s["best"] and s["best"]["pattern"],
                     "sys_rank_seconds": s and s["rank_seconds"], "base_bound": b and b.get("bound"),
                     "area_gain": None if ab is None or as_ is None else round((ab - as_) / 3600, 0)})
        curves[inst] = (bc, sc, T)
    lines = ["# Baseline (paper's formulation with CP-SAT) vs proposed method (system)\n",
             "| Instance | Budget | Baseline final | Proposed final | Improvement | Time proposed went below baseline final | Time baseline went below proposed final | Proposed best schedule | Ranking time | Area difference (mile x hour, positive = proposed is better) |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for r in rows:
        f = lambda v, fmt="{:,.1f}": "—" if v is None else fmt.format(v)
        lines.append(f"| {r['instance']} | {f(r['T'], '{:.0f}')} s | {f(r['base_final'])} | {f(r['sys_final'])} | {f(r['improve_pct'], '{:+.2f}%')} | "
                     f"{f(r['sys_beats_base_at'], '{:.0f} s')} | {f(r['base_beats_sys_at'], '{:.0f} s')} | {f(r['sys_best_pattern'], '#{}')} | {f(r['sys_rank_seconds'], '{:.0f} s')} | {f(r['area_gain'], '{:,.0f}')} |")
    imp = [r["improve_pct"] for r in rows if r["improve_pct"] is not None]
    if imp: lines.append(f"\nImprovement: mean {sum(imp) / len(imp):+.2f}%, min {min(imp):+.2f}%, max {max(imp):+.2f}% ({len(imp)} instances)")
    (HERE / "results/pw_summary.md").write_text("\n".join(lines) + "\n"); print("\n".join(lines))
    json.dump(rows, open(HERE / "results/pw_summary.json", "w"), ensure_ascii=False, indent=1)
    # Figure: trajectory per instance (small multiples)
    try:
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        BLUE, ORANGE, GRID, SURF, TXT, TXT2 = "#2a78d6", "#eb6834", "#e6e5e1", "#fcfcfb", "#0b0b0b", "#52514e"
        plt.rcParams.update({"font.family": "Hiragino Sans", "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": TXT2,
                             "xtick.color": TXT2, "ytick.color": TXT2, "axes.spines.top": False, "axes.spines.right": False,
                             "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF})
        n = len(curves); cols = 4; rws = (n + cols - 1) // cols
        fig, axes = plt.subplots(rws, cols, figsize=(14, 3.2 * rws), squeeze=False)
        for ax, (inst, (bc, sc, T)) in zip(axes.flat, curves.items()):
            for c, col, lab in ((bc, ORANGE, "Baseline (paper's formulation)"), (sc, BLUE, "Proposed method")):
                if not c: continue
                pts = sorted((x[0], x[1]) for x in c); xs, ys = [], []; cur = None
                for tt, mm in pts:
                    cur = mm if cur is None else min(cur, mm); xs.append(tt); ys.append(cur)
                xs.append(T); ys.append(cur)
                ax.step(xs, ys, where="post", color=col, lw=2, label=lab)
            # Linear x axis (lab seminar: not logarithmic; methods are compared over 2 hours). Ticks every 30 minutes, shown in minutes
            ax.set_xlim(0, T); ax.grid(color=GRID, lw=0.8); ax.set_axisbelow(True)
            ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(1800 if T >= 3600 else max(60, T / 6)))
            ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v/60:.0f}"))
            ax.set_title(inst, loc="left", color=TXT, fontsize=11); ax.set_xlabel("Elapsed time (min)"); ax.set_ylabel("Best value (miles)")
            ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v/1000:.0f}k"))
        for ax in list(axes.flat)[n:]: ax.axis("off")
        axes.flat[0].legend(frameon=False, fontsize=9, labelcolor=TXT2, loc="upper right")
        fig.suptitle("Baseline (paper's formulation with CP-SAT) vs proposed method: best-value trajectory (2 hours each, 12 workers)", x=0.02, ha="left", color=TXT, fontsize=13)
        fig.tight_layout(rect=(0, 0, 1, 0.96)); fig.savefig(HERE / "results/pw_curves.png", dpi=160); fig.savefig(HERE / "results/pw_curves.pdf")
    except Exception as e:
        print("figure skipped:", e)


if __name__ == "__main__":
    main()
