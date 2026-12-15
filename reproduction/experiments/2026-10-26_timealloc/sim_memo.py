# -*- coding: utf-8 -*-
"""Paper simulation of the idea from the interim-presentation memo (10/29) (resampling as in sim_alloc.py).
   Solve in LP order for 180 s each; stop pass 1 when "W consecutive runs did not enter the top N at that time",
   then solve from the top by pass-1 value (top5 fixed / sorted all / rot1). Difference from topN of sim_stop.py: no minimum wait of 2W runs; counts consecutive misses
   ../../.venv/bin/python sim_memo.py [--n 1000] → results/sim_memo.md"""
import argparse, os, random, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_alloc as S
import sim_stop as T
HERE = os.path.dirname(os.path.abspath(__file__))


def pass1_streak(sim, order, N, W, tl=180.0):
    vals, pats, streak = [], [], 0
    for p in order:
        if sim.left() < 10: break
        v, _ = sim.do(p, tl); vals.append(v); pats.append(p)
        streak = 0 if sum(x < v for x in vals) < N else streak + 1   # in the top N at the time it was added (ties count as entered)
        if streak >= W: break
    return pats, vals


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=1000); a = ap.parse_args()
    rules = [(5, 20), (10, 10)]
    md = ["# Paper simulation of the memo idea (stop after W runs without entering the top N -> solve from the top)", "",
          f"`sim_memo.py --n {a.n}`. Each 180-s run is resampled from the sweep records (2026 = #15, 593 x 5 seeds; 64 teams = #44, 360 x 3 seeds; M4, 10 workers). "
          "Solve in LP order for 180 s each; stop pass 1 when W consecutive runs miss \"the top N at that time\". Pass 2 starts from the top by pass-1 value: top5 = cycle through the fixed top 5, sorted = cycle through all in order of value, rot1 = focus of the current DRS (5 schedules, 1 slot swapped from pass 2).", ""]
    for name, loader in (("2026 main", S.load_2026), ("2030, 64 teams", S.load_64)):
        runs, lb, t0, target, _ = loader()
        order = sorted(lb, key=lambda p: (lb[p], p)); n = len(order)
        good = sorted(lb, key=lambda p: min(r.at(180) for r in runs[p]))[:10]
        md += [f"## {name} ({n} schedules; LP ranks of the top 10 by 180-s best: {sorted(order.index(p) + 1 for p in good)})", "",
               "### Where pass 1 stops", "", "| rule | runs before stop, mean [min-max] | pass-1 time | top 10 solved in pass 1 | mean pass-1 best |", "|---|---:|---:|---:|---:|"]
        for N, W in rules:
            ks, hits, b = [], [], []
            for i in range(a.n):
                sim = S.Sim(runs, order, t0, target, random.Random(i), budget=1e9)
                pats, vals = pass1_streak(sim, order, N, W); ks.append(len(pats)); hits.append(sum(p in pats for p in good)); b.append(min(vals))
            md.append(f"| {W} runs without top {N} | {statistics.mean(ks):.0f} [{min(ks)}-{max(ks)}] | {statistics.mean(ks) * 180 / 60:.0f} min | {statistics.mean(hits):.1f}/10 | {statistics.mean(b):,.1f} |")
        pols = [("v6-rot1 (current DRS-60: 60-s screening of the 1% window -> rot1)", "v6"),
                ("v7-stage2 (30 s -> top 1/4 for 150 s -> rot1)", "v7")]
        for N, W in rules:
            for mode in ("top5", "sorted", "rot1"):
                pols.append((f"{W} runs without top {N} -> {mode}", (N, W, mode)))
        two = name.startswith("2026")
        for budget in (7200.0, 14400.0):
            md += ["", f"### Budget {budget / 3600:.0f} hours", "",
                   ("| policy | share reaching optimum | median time to reach | 30 min | 60 min | mean final value |" if two else "| policy | mean final value | worst | best | 30 min | 60 min |"),
                   "|---|---:|---:|---:|---:|---:|"]
            for label, spec in pols:
                hit, th, fin, a30, a60 = [], [], [], [], []
                for i in range(a.n):
                    rng = random.Random(1000 + i)
                    if spec == "v6":
                        sim = S.Sim(runs, S.screening_set(lb), t0, target, rng, budget=budget); S.policy_v6(sim, 1)
                    elif spec == "v7":
                        sim = S.Sim(runs, S.screening_set(lb), t0, target, rng, budget=budget)
                        S.policy_two_stage_fresh(sim, 30.0, max(5, round(len(sim.top) / 4)), 150.0)
                    else:
                        sim = S.Sim(runs, order, t0, target, rng, budget=budget)
                        pats, vals = pass1_streak(sim, order, spec[0], spec[1]); T.second(sim, pats, vals, spec[2])
                    hit.append(sim.t_hit is not None); th.append(sim.t_hit if sim.t_hit is not None else budget)
                    fin.append(sim.best); a30.append(sim.at(1800)); a60.append(sim.at(3600))
                m = lambda xs: statistics.mean(xs)
                if two:
                    md.append(f"| {label} | {m(hit):.1%} | {statistics.median(th):,.0f} s | {m(a30):,.0f} | {m(a60):,.0f} | {m(fin):,.1f} |")
                else:
                    md.append(f"| {label} | {m(fin):,.1f} | {max(fin):,.1f} | {min(fin):,.1f} | {m(a30):,.0f} | {m(a60):,.0f} |")
                print(name, budget, md[-1], flush=True)
        md.append("")
    out = os.path.join(HERE, "results/sim_memo.md"); open(out, "w").write("\n".join(md)); print("\n".join(md))


if __name__ == "__main__":
    main()
