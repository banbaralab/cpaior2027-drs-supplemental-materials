# -*- coding: utf-8 -*-
"""Paper simulation, from the sweep records, of "solve in LP order for 180 s each, and when values clearly get worse, stop pass 1 and move to pass 2" (resampling as in sim_alloc.py).
   ../../.venv/bin/python sim_stop.py [--n 1000] → results/sim_stop.md
   Stopping rules (window of W runs, threshold delta):
     median  median of the last W runs is delta worse than the median of the first W runs
     best    none of the last W runs is within "best so far x (1+delta)"
     topN    none of the last W runs is in "the top N at that time" (top5 / top10)
   Pass 2 onward: restart = the schedules solved in pass 1 again in LP order (new seeds), sorted = all in order of pass-1 value, top5 = repeat the fixed top 5, rot1 = sort by pass-1 value and run the v6-rot1 focus
   Comparison: fixed K% (LP top K% at 180 s -> same pass 2), v6-rot1 (60-s screening of the 1% window -> rot1)"""
import argparse, os, random, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_alloc as S
HERE = os.path.dirname(os.path.abspath(__file__))


def pass1(sim, order, rule, W, delta, tl=180.0, kmax=None):
    vals = []; pats = []
    for k, p in enumerate(order):
        if sim.left() < 10 or (kmax is not None and k >= kmax): break
        v, _ = sim.do(p, tl); vals.append(v); pats.append(p)
        if rule is None or len(vals) < 2 * W: continue
        last = vals[-W:]
        if rule == "median" and statistics.median(last) > statistics.median(vals[:W]) * (1 + delta): break
        if rule == "best" and min(last) > min(vals[:-W]) * (1 + delta): break
        if rule.startswith("top"):                                   # topN: none of the last W runs is in the top N at that time
            topn = sorted(vals)[:int(rule[3:])]
            if not any(v <= topn[-1] for v in last): break
    return pats, vals


def second(sim, pats, vals, mode, tl=180.0):
    best = {}
    for p, v in zip(pats, vals): best[p] = min(best.get(p, float("inf")), v)
    if mode == "restart":
        while sim.left() >= 10:
            for p in pats:
                if sim.left() < 10: break
                sim.do(p, tl)
    elif mode == "rot1":
        order = S.capped(sorted(best, key=lambda p: (best[p], pats.index(p))), lambda p: best[p])
        S.focus_rot(sim, order, best, 1)
    elif mode == "sorted":                                           # re-solve all in order of pass-1 value (passes)
        order = sorted(best, key=lambda p: (best[p], pats.index(p)))
        while sim.left() >= 10:
            for p in order:
                if sim.left() < 10: break
                sim.do(p, tl)
    elif mode == "top5":
        top = sorted(best, key=best.get)[:5]
        while sim.left() >= 10:
            for p in top:
                if sim.left() < 10: break
                sim.do(p, tl)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=1000); a = ap.parse_args()
    md = ["# Paper simulation of \"move to pass 2 when values clearly get worse\"", "", f"`sim_stop.py --n {a.n}`. Each 180-s run is resampled from the sweep records. 2026: hit rate of the optimum and median time to reach it; 64 teams: mean final value (worst).", ""]
    for name, loader in (("2026 main", S.load_2026), ("2030, 64 teams", S.load_64)):
        runs, lb, t0, target, sigma = loader()
        order = sorted(lb, key=lambda p: (lb[p], p)); n = len(order)
        good = sorted(lb, key=lambda p: min(r.at(180) for r in runs[p]))[:10]
        md += [f"## {name} ({n} schedules, LP ranks of the top 10 by 180-s best: {sorted(order.index(p) + 1 for p in good)})", ""]
        # --- 1. where the stopping rules fire
        md += ["### Where pass 1 stops (LP rank, mean over {} repetitions [min-max])".format(min(a.n, 300)), "", "| rule | W | delta | stop rank | top 10 solved before stopping |", "|---|---:|---:|---:|---:|"]
        rules = [("median", W, d) for W in (10, 20) for d in (0.02, 0.05, 0.10)] + [("best", W, d) for W in (10, 20) for d in (0.0, 0.02)] + [("top5", W, 0) for W in (10, 20, 30)] + [("top10", W, 0) for W in (10, 15, 20, 30)]
        for rule, W, d in rules:
            ks, hits = [], []
            for i in range(min(a.n, 300)):
                rng = random.Random(i); sim = S.Sim(runs, order, t0, target, rng, budget=1e9)
                pats, vals = pass1(sim, order, rule, W, d); ks.append(len(pats)); hits.append(sum(p in pats for p in good))
            md.append(f"| {rule} | {W} | {d:.0%} | {statistics.mean(ks):.0f} [{min(ks)}-{max(ks)}] | {statistics.mean(hits):.1f}/10 |")
        # --- 2. comparison of policies
        md += ["", "### Comparison of policies", ""]
        pols = [("v6-rot1 (1% window 60 s -> rot1, current DRS)", "v6")]
        for K in (10, 30):
            for mode in ("restart", "rot1"):
                pols.append((f"fixed LP top {K}% -> {mode}", ("fixed", K, mode)))
        for rule, W, d in (("median", 20, 0.05), ("best", 20, 0.02), ("top5", 10, 0), ("top5", 15, 0), ("top5", 20, 0), ("top5", 30, 0), ("top10", 10, 0), ("top10", 15, 0), ("top10", 20, 0), ("top10", 30, 0)):
            for mode in ("restart", "sorted", "top5", "rot1"):
                pols.append((f"{rule} W={W} δ={d:.0%} → {mode}", ("stop", rule, W, d, mode)))
        for rule, W, d in (("top5", 20, 0), ("top5", 30, 0), ("best", 20, 0.02), ("best", 30, 0.02)):
            pols.append((f"pass 1 60 s, {rule} W={W} delta={d:.0%} -> rot1", ("stop60", rule, W, d, "rot1")))
        for budget in (7200.0, 14400.0, 28800.0):
            md += [f"#### Budget {budget / 3600:.0f} hours", "", "| policy | hit rate / mean final value | median time to reach / worst | pass-1 runs |", "|---|---:|---:|---:|"]
            for label, spec in pols:
                hit, th, fin, nk = [], [], [], []
                for i in range(a.n):
                    rng = random.Random(1000 + i)
                    if spec == "v6":
                        sim = S.Sim(runs, S.screening_set(lb), t0, target, rng, budget=budget); S.policy_v6(sim, 1); nk.append(len(sim.top))
                    else:
                        sim = S.Sim(runs, order, t0, target, rng, budget=budget)
                        if spec[0] == "fixed": pats, vals = pass1(sim, order, None, 0, 0, kmax=round(n * spec[1] / 100)); mode = spec[2]
                        elif spec[0] == "stop60": pats, vals = pass1(sim, order, spec[1], spec[2], spec[3], tl=60.0); mode = spec[4]
                        else: pats, vals = pass1(sim, order, spec[1], spec[2], spec[3]); mode = spec[4]
                        nk.append(len(pats)); second(sim, pats, vals, mode)
                    hit.append(sim.t_hit is not None); th.append(sim.t_hit if sim.t_hit is not None else budget); fin.append(sim.best)
                if name.startswith("2026"):
                    md.append(f"| {label} | {statistics.mean(hit):.1%} | {statistics.median(th):,.0f} s | {statistics.mean(nk):.0f} |")
                else:
                    md.append(f"| {label} | {statistics.mean(fin):,.0f} | {max(fin):,.0f} | {statistics.mean(nk):.0f} |")
            md.append("")
    out = os.path.join(HERE, "results/sim_stop.md"); open(out, "w").write("\n".join(md)); print("\n".join(md))


if __name__ == "__main__":
    main()
