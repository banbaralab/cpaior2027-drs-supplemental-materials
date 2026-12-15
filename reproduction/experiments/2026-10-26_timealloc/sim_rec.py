# -*- coding: utf-8 -*-
"""Paper simulation of the recommended allocation (adds to the policies of sim_alloc.py versions bounded by fractions of the budget).
   ../../.venv/bin/python sim_rec.py --n 2000 → results/sim_rec.md"""
import argparse, random
import numpy as np
from sim_alloc import load_2026, load_64, screening_set, capped, Sim, focus_rot, policy_v6, policy_two_stage_fresh


def policy_frac(sim, s1=30.0, s2=150.0, f_screen=0.35, f_stage2=0.25, kfrac=0.25, focus_tl=180.0):
    """Screening s1 s (up to f_screen of the budget) -> top kfrac by screening value (not exceeding f_stage2 of the budget) in new runs for s2 s -> rot1"""
    val = {}
    for p in sim.top:
        if sim.left() < 10 or sim.t > f_screen * sim.budget: break
        v, _ = sim.do(p, s1); val[p] = v
    order = capped(sorted(val, key=lambda p: (val[p], sim.top.index(p))), lambda p: val[p])
    K = min(max(5, round(len(val) * kfrac)), int(f_stage2 * sim.budget // s2)) if f_stage2 > 0 else 0
    for p in order[:K]:
        if sim.left() < 10: break
        v, _ = sim.do(p, s2); val[p] = min(val[p], v)
    order = capped(sorted(val, key=lambda p: (val[p], sim.top.index(p))), lambda p: val[p])
    focus_rot(sim, order, val, 1, tl=focus_tl)


def policy_v6_tl(sim, screen_tl, focus_tl, frac=0.85):
    val = {}
    for p in sim.top:
        if sim.left() < 10 or sim.t > frac * sim.budget: break
        v, _ = sim.do(p, screen_tl); val[p] = v
    order = capped(sorted(val, key=lambda p: (val[p], sim.top.index(p))), lambda p: val[p])
    focus_rot(sim, order, val, 1, tl=focus_tl)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=2000); a = ap.parse_args()
    md = ["# Simulation of the recommended allocation", "", f"`sim_rec.py --n {a.n}`", ""]
    for name, loader in (("2026 main", load_2026), ("2030, 64 teams", load_64)):
        runs, lb, t0, target, sigma = loader(); top = screening_set(lb)
        policies = [
            ("v6-rot1 (current DRS: 60-s screening -> 5 x 180 s rot1)", lambda s: policy_v6(s, 1)),
            ("A: screening 30 s -> rot1 (no stage 2)", lambda s: policy_v6_tl(s, 30.0, 180.0)),
            ("A': screening 30 s -> rot1 150 s", lambda s: policy_v6_tl(s, 30.0, 150.0)),
            ("B: screening 30 s (<=35%) -> top 1/4 (<=25%) for 150 s -> rot1", lambda s: policy_frac(s)),
            ("B': as above, top 1/2 (<=25%)", lambda s: policy_frac(s, kfrac=0.5)),
            ("B'': as above, top 1/4 (<=35%)", lambda s: policy_frac(s, f_stage2=0.35)),
            ("C: screening 30 s (<=25%) -> top 1/4 (<=25%) -> rot1", lambda s: policy_frac(s, f_screen=0.25)),
            ("reference 1f: 30 s -> 1/4 for 150 s -> rot1 (no fraction cap)", lambda s: policy_two_stage_fresh(s, 30.0, max(5, round(len(s.top) / 4)), 150.0)),
        ]
        md += [f"## {name}", "", f"- screening candidates {len(top)}, target {target:,.1f}", "",
               "| policy | mean final value | target reached | time to reach [s] | 10 min | 30 min | 60 min | runs |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
        for label, pol in policies:
            rng = random.Random(0); fin, hits, th, a10, a30, a60, nr = [], 0, [], [], [], [], []
            for _ in range(a.n):
                s = Sim(runs, top, t0, target, rng); pol(s)
                fin.append(s.best); nr.append(s.nruns); a10.append(s.at(600)); a30.append(s.at(1800)); a60.append(s.at(3600))
                if s.t_hit is not None: hits += 1; th.append(s.t_hit)
            m = lambda xs: np.mean([x for x in xs if np.isfinite(x)])
            md.append(f"| {label} | {m(fin):,.1f} | {100 * hits / a.n:.1f}% | {np.mean(th) if th else float('nan'):,.0f} | {m(a10):,.0f} | {m(a30):,.0f} | {m(a60):,.0f} | {np.mean(nr):.0f} |")
        md.append("")
    open("results/sim_rec.md", "w").write("\n".join(md)); print("\n".join(md))


if __name__ == "__main__":
    main()
