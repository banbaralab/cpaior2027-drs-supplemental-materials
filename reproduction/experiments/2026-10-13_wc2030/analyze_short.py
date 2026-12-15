# -*- coding: utf-8 -*-
"""Tabulate and plot, per instance, the trajectories of the baseline (the paper's formulation with CP-SAT) vs the proposed method (DRS) (linear x axis, minutes).

  ../../.venv/bin/python analyze_short.py --dir results/short900 -> results/short900/summary.md, curves.png
Files read: <dir>/baseline_<inst>[_s<seed>].json, <dir>/system_v4_<inst>[_s<seed>].json
"""
import argparse, glob, json, os, re, statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent


def curve_of(j):
    return j["curve"] if "curve" in j else j["trajectory"]


def step_at(curve, t):
    best = None
    for tt, mm, *_ in curve:
        if tt <= t: best = mm if best is None else min(best, mm)
    return best


def first_beat(curve, target):
    return None if target is None else next((tt for tt, mm, *_ in sorted(curve) if mm <= target + 1e-6), None)


def area(curve, T, start):
    pts = sorted((c[0], c[1]) for c in curve if c[0] <= T)
    if not pts: return None
    tot = 0.0; cur = pts[0][1]; t = start
    for tt, mm in pts:
        if tt > t: tot += cur * (tt - t); t = tt
        cur = min(cur, mm)
    return tot + cur * (T - t)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", default="results/short900"); ap.add_argument("--T", type=float, default=None)
    a = ap.parse_args(); d = HERE / a.dir
    runs = {}
    for f in glob.glob(str(d / "*.json")):
        m = re.match(r"(baseline|system_v4|system)_(\w+?)(?:_s(\d+))?$", os.path.basename(f)[:-5])
        if not m: continue
        j = json.load(open(f)); j["_seed"] = int(m.group(3) or 1)
        runs.setdefault(m.group(2), {}).setdefault("baseline" if m.group(1) == "baseline" else "system", []).append(j)
    rows = []; curves = {}
    fmt = lambda v, f="{:,.1f}": "—" if v is None else f.format(v)
    for inst in sorted(runs):
        R = runs[inst]; T = a.T or min(j.get("tl") or j.get("budget") for ms in R.values() for j in ms)
        cv = {m: (curve_of(R[m][0]) if R.get(m) else []) for m in ("baseline", "system")}
        fin = {m: step_at(cv[m], T) if cv[m] else None for m in cv}
        start = max([c[0][0] for c in cv.values() if c] or [0])
        ab = area(cv["baseline"], T, start) if cv["baseline"] else None; as_ = area(cv["system"], T, start) if cv["system"] else None
        srep = R.get("system", [None])[0]
        rows.append({"instance": inst, "T": T, "baseline": fin["baseline"], "system": fin["system"],
                     "improve_pct": None if not (fin["baseline"] and fin["system"]) else round((fin["baseline"] - fin["system"]) / fin["baseline"] * 100, 2),
                     "sys_beats_base_at": first_beat(cv["system"], fin["baseline"]), "base_beats_sys_at": first_beat(cv["baseline"], fin["system"]),
                     "first_solution": (cv["baseline"][0][0] if cv["baseline"] else None, cv["system"][0][0] if cv["system"] else None),
                     "sys_pattern": srep and srep["best"] and srep["best"]["pattern"], "n_patterns": srep and srep.get("n_patterns"),
                     "rank_seconds": srep and srep.get("rank_seconds"), "base_bound": R.get("baseline", [{}])[0].get("bound"),
                     "area_gain_h": None if ab is None or as_ is None else round((ab - as_) / 3600, 0)})
        curves[inst] = (cv, T)
    lines = [f"# Baseline (paper's formulation with CP-SAT) vs proposed DRS ({a.dir})\n",
             "| Instance | Budget | Baseline | Proposed | Improvement | Proposed below baseline final | Baseline below proposed final | First solution (baseline / proposed) | Proposed schedule | Schedules | Ranking | Baseline lower bound | Area difference (mile x hour) |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for r in rows:
        lines.append(f"| {r['instance']} | {fmt(r['T'], '{:.0f}')} s | {fmt(r['baseline'])} | {fmt(r['system'])} | {fmt(r['improve_pct'], '{:+.2f}%')} | "
                     f"{fmt(r['sys_beats_base_at'], '{:.0f} s')} | {fmt(r['base_beats_sys_at'], '{:.0f} s')} | {fmt(r['first_solution'][0], '{:.0f} s')} / {fmt(r['first_solution'][1], '{:.0f} s')} | "
                     f"{fmt(r['sys_pattern'], '#{}')} | {fmt(r['n_patterns'], '{}')} | {fmt(r['rank_seconds'], '{:.0f} s')} | {fmt(r['base_bound'])} | {fmt(r['area_gain_h'], '{:,.0f}')} |")
    (d / "summary.md").write_text("\n".join(lines) + "\n"); print("\n".join(lines))
    json.dump(rows, open(d / "summary.json", "w"), ensure_ascii=False, indent=1)
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    COL = {"baseline": "#eb6834", "system": "#2a78d6"}; LAB = {"baseline": "CP-SAT baseline (paper's formulation)", "system": "Proposed DRS"}
    GRID, SURF, TXT, TXT2 = "#e6e5e1", "#fcfcfb", "#0b0b0b", "#52514e"
    plt.rcParams.update({"font.family": "Hiragino Sans", "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": TXT2, "xtick.color": TXT2, "ytick.color": TXT2,
                         "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF})
    n = len(curves); fig, axes = plt.subplots(1, max(1, n), figsize=(5.6 * max(1, n), 3.6), squeeze=False)
    for ax, (inst, (cv, T)) in zip(axes.flat, curves.items()):
        finals = []
        for m in ("baseline", "system"):
            c = cv.get(m)
            if not c: continue
            pts = sorted((x[0], x[1]) for x in c); xs, ys = [], []; cur = None
            for tt, mm in pts:
                cur = mm if cur is None else min(cur, mm); xs.append(tt); ys.append(cur)
            xs.append(T); ys.append(cur); ax.step(xs, ys, where="post", color=COL[m], lw=2, label=LAB[m]); finals.append(cur)
        # Linear x axis (lab seminar: not logarithmic). Ticks in minutes. The y axis is limited to +15% of the final value (so the large values of the first seconds do not squash it)
        ax.set_xlim(0, T); ax.grid(color=GRID, lw=0.8); ax.set_axisbelow(True)
        if finals: ax.set_ylim(min(finals) * 0.99, min(finals) * 1.15)
        ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(1800 if T >= 3600 else max(60, round(T / 6 / 60) * 60)))
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v/60:.0f}"))
        ax.set_title(inst, loc="left", color=TXT, fontsize=11); ax.set_xlabel("Elapsed time (min)"); ax.set_ylabel("Best value (miles)")
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v/1000:.0f}k"))
    axes.flat[0].legend(frameon=False, fontsize=9, labelcolor=TXT2, loc="upper right")
    fig.suptitle("Hypothetical 2030: baseline vs proposed DRS (10 workers)", x=0.02, ha="left", color=TXT, fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(d / "curves.png", dpi=160); fig.savefig(d / "curves.pdf")


if __name__ == "__main__":
    main()
