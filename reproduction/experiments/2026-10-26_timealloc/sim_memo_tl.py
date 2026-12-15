# -*- coding: utf-8 -*-
"""Vary the per-run seconds of pass 1 of sim_memo.py (30-180 s). Pass 2 is rot1 (180 s).
   ../../.venv/bin/python sim_memo_tl.py [--n 1000] → results/sim_memo_tl.md"""
import argparse, os, random, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_alloc as S
import sim_stop as T
from sim_memo import pass1_streak
HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=1000); a = ap.parse_args()
    md = ["# Memo idea: varying the seconds of pass 1", "", f"`sim_memo_tl.py --n {a.n}`. Solve in LP order for t s each, stop when W consecutive runs miss the top N, sort by the pass-1 values and run rot1 (180 s). 2026: hit rate (median time); 64 teams: mean final value (worst).", ""]
    for name, loader in (("2026 main", S.load_2026), ("2030, 64 teams", S.load_64)):
        runs, lb, t0, target, _ = loader(); order = sorted(lb, key=lambda p: (lb[p], p)); two = name.startswith("2026")
        md += [f"## {name}", "", "| pass 1 | rule | runs before stop (min) | 2 hours | 4 hours |", "|---:|---|---:|---:|---:|"]
        for tl in (30, 45, 60, 90, 120, 150, 180):
            for N, W in ((5, 20), (10, 10)):
                cells = []; ks = []
                for budget in (7200.0, 14400.0):
                    hit, th, fin = [], [], []
                    for i in range(a.n):
                        sim = S.Sim(runs, order, t0, target, random.Random(1000 + i), budget=budget)
                        pats, vals = pass1_streak(sim, order, N, W, tl=float(tl)); ks.append(len(pats)); T.second(sim, pats, vals, "rot1")
                        hit.append(sim.t_hit is not None); th.append(sim.t_hit if sim.t_hit is not None else budget); fin.append(sim.best)
                    cells.append(f"{statistics.mean(hit):.0%} ({statistics.median(th):,.0f} s)" if two else f"{statistics.mean(fin):,.0f} ({max(fin):,.0f})")
                k = statistics.mean(ks[a.n:])
                md.append(f"| {tl} s | {W} runs without top {N} | {k:.0f} ({k * tl / 60:.0f} min) | {cells[0]} | {cells[1]} |"); print(name, md[-1], flush=True)
        md.append("")
    open(os.path.join(HERE, "results/sim_memo_tl.md"), "w").write("\n".join(md))


if __name__ == "__main__":
    main()
