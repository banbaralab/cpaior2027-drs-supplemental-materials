# -*- coding: utf-8 -*-
"""Simulate time-allocation ideas on paper from the trajectories of the full sweep (the same "resampling" as #38; no new runs).
   ../../.venv/bin/python sim_alloc.py [--n 3000] -> results/sim_alloc.md, sim_alloc.json
   Records: 2026 main = #15 (593 x 5 seeds x 180 s), wc2030_64 = #43 (360 x 3 seeds x 180 s)
   One run (schedule p for t s): draw one run from the records of p (with replacement) and take its trajectory value at t s. Runs longer than 180 s cannot be made
   Policies (2 hours minus the ranking time. The screening set is as in v6: within LP 1%, at least 20, at most 100, in LP order)
     v6-tie   screening 60 s -> cycle through the top 5 (at most 2 ties) at 180 s each
     v6-rot1  as above; from pass 2 keep the best 4 and give 1 slot to the next unfocused schedule in screening order (current DRS)
     idea 1   screening 30 s -> extend the top 20 to 150 s (continuing the same run) -> v6-rot1 focus
     idea 2   screening 60 s; every 15 schedules, run the best not-yet-dug schedule by screening value for 180 s -> v6-rot1 focus
     idea 3   screening 60 s -> each time give 180 s to the schedule minimizing "best - c sigma / sqrt(n)" (several values of c)
     idea 5   stop each v6-rot1 run after "S s without improvement" (the saved time goes to the next run)
   Metrics: mean final value, share reaching the optimum (best known), mean time to reach it, mean best value at 10, 30, 60 min"""
import argparse, bisect, glob, json, math, os, random, statistics
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
E = os.path.join(HERE, "..")
OUT = os.path.join(HERE, "results")


class Run:
    __slots__ = ("ts", "vs")
    def __init__(self, traj):
        self.ts = [float(t) for t, _ in traj]; self.vs = []
        m = float("inf")
        for _, v in traj:
            m = min(m, float(v)); self.vs.append(m)
    def at(self, t):
        i = bisect.bisect_right(self.ts, t)
        return self.vs[i - 1] if i else float("inf")
    def stop_time(self, tl, S):
        """Time at which the run is stopped after S s without improvement (not counted before the first solution)"""
        if not self.ts or self.ts[0] >= tl: return tl
        prev = self.ts[0]
        for t in self.ts[1:]:
            if t >= tl: break
            if t - prev > S: return min(tl, prev + S)
            prev = t
        return min(tl, prev + S)


def load_2026():
    runs, lb = {}, {}
    for f in glob.glob(os.path.join(E, "2026-09-25_htcondor_sweep/results/sweep/p*_s*.json")):
        d = json.load(open(f)); runs.setdefault(int(d["result"]["pattern"]), []).append(Run(d["trajectory"]))
    d = json.load(open(os.path.join(E, "2026-10-13_wc2030/results/rank/lp_real.json")))
    lb = {int(p): r["lb"] for p, r in d["results"].items()}
    return runs, lb, 60.0, 29552.3, 900.0


def load_64():
    runs = {}
    for f in glob.glob(os.path.join(E, "2026-10-22_sweep64/results/sweep64_*.jsonl")):
        for L in open(f):
            d = json.loads(L); runs.setdefault(int(d["pattern"]), []).append(Run(d["trajectory"]))
    d = json.load(open(os.path.join(E, "2026-10-13_wc2030/results/rank/lp_wc2030_64.json")))
    lb = {int(p): r["lb"] for p, r in d["results"].items()}
    best = min(r.at(180) for rs in runs.values() for r in rs)
    return runs, lb, 40.0, best, 750.0


def screening_set(lb, gap=1.0, topk=100, min_screen=20):
    ranked = sorted(lb, key=lambda p: (lb[p], p)); m0 = lb[ranked[0]]
    top = [p for p in ranked[:topk] if lb[p] <= m0 * (1 + gap / 100) + 1e-9]
    return top if len(top) >= min_screen else ranked[:min_screen]


def capped(ps, key, max_tie=2):
    head, tail, cnt = [], [], {}
    for p in ps:
        k = round(key(p), 1); (head if cnt.get(k, 0) < max_tie else tail).append(p); cnt[k] = cnt.get(k, 0) + 1
    return head + tail


class Sim:
    def __init__(self, runs, top, t0, target, rng, budget=7200.0, stall=0.0):
        self.runs, self.top, self.t, self.target, self.rng, self.budget, self.stall = runs, top, t0, target, rng, budget, stall
        self.best = float("inf"); self.t_hit = None; self.curve = []; self.nruns = 0
    def left(self): return self.budget - self.t
    def do(self, p, tl, cont=None):
        """Schedule p for tl s. If cont is given, continue that run (extension). Returns (value, run)"""
        tl = min(tl, self.left())
        r = cont if cont is not None else self.rng.choice(self.runs[p])
        dur = r.stop_time(tl, self.stall) if self.stall > 0 and cont is None else tl
        v = r.at(dur); self.t += dur; self.nruns += 1
        if v < self.best - 1e-6:
            self.best = v; self.curve.append((self.t, v))
            if self.t_hit is None and v <= self.target + 1e-6: self.t_hit = self.t
        return v, r
    def at(self, t):
        v = float("inf")
        for tt, vv in self.curve:
            if tt > t: break
            v = vv
        return v


def focus_rot(sim, order, val, rotate, focus_n=5, tl=180.0):
    """Focus of v6-tie (rotate=0) / v6-rot (rotate=1)"""
    focus = order[:focus_n]; cur = dict(val); tried = set(focus); seed = 1
    while sim.left() >= 10 and focus:
        for p in focus:
            if sim.left() < 10: break
            v, _ = sim.do(p, tl); cur[p] = min(cur[p], v)
        seed += 1
        if rotate > 0 and sim.left() >= 10:
            rt = capped(sorted(tried, key=lambda q: (cur[q], order.index(q))), lambda q: cur[q])
            keep = rt[:focus_n - rotate]; new = [q for q in order if q not in tried][:focus_n - len(keep)]
            focus = keep + new + [q for q in rt if q not in keep][:focus_n - len(keep) - len(new)]; tried |= set(new)


def policy_v6(sim, rotate, screen_tl=60.0, interleave=0, frac=0.85):
    val = {}; dug = {}
    for k, p in enumerate(sim.top):
        if sim.left() < 10 or sim.t > frac * sim.budget: break
        v, _ = sim.do(p, screen_tl); val[p] = v
        if interleave and (k + 1) % interleave == 0 and sim.left() >= 10:
            cand = [q for q in sorted(val, key=val.get) if q not in dug]
            if cand:
                q = cand[0]; vq, _ = sim.do(q, 180.0); dug[q] = vq; val[q] = min(val[q], vq)
    order = capped(sorted(val, key=lambda p: (val[p], sim.top.index(p))), lambda p: val[p])
    focus_rot(sim, order, val, rotate)


def policy_two_stage(sim, s1=30.0, keep=20, s2=150.0):
    val = {}; cont = {}
    for p in sim.top:
        if sim.left() < 10: break
        v, r = sim.do(p, s1); val[p] = v; cont[p] = r
    for p in sorted(val, key=val.get)[:keep]:
        if sim.left() < 10: break
        v, _ = sim.do(p, s2 - s1, cont=cont[p]); val[p] = min(val[p], v)
    order = capped(sorted(val, key=lambda p: (val[p], sim.top.index(p))), lambda p: val[p])
    focus_rot(sim, order, val, 1)


def policy_two_stage_fresh(sim, s1=30.0, keep=10, s2=150.0):
    """Implementable form of idea 1: all for 30 s -> top keep in new runs for s2 s (CP-SAT cannot resume a run, so a new run instead of an extension)"""
    val = {}
    for p in sim.top:
        if sim.left() < 10: break
        v, _ = sim.do(p, s1); val[p] = v
    for p in sorted(val, key=val.get)[:keep]:
        if sim.left() < 10: break
        v, _ = sim.do(p, s2); val[p] = min(val[p], v)
    order = capped(sorted(val, key=lambda p: (val[p], sim.top.index(p))), lambda p: val[p])
    focus_rot(sim, order, val, 1)


def policy_halving(sim, s1=30.0, keep=10, s2=150.0):
    """Single-run form of idea 1: solve each schedule up to s2 s, but stop it if its value at s1 s is not within the top keep of the s1-s values so far (the first keep always continue)"""
    val = {}; seen = []
    for p in sim.top:
        if sim.left() < 10: break
        v1, r = sim.do(p, s1); seen.append(v1)
        if len(seen) <= keep or v1 <= sorted(seen)[keep - 1]:
            v, _ = sim.do(p, s2 - s1, cont=r); val[p] = v
        else: val[p] = v1
    order = capped(sorted(val, key=lambda p: (val[p], sim.top.index(p))), lambda p: val[p])
    focus_rot(sim, order, val, 1)


def policy_bandit(sim, c, sigma, screen_tl=60.0, tl=180.0, topn=0):
    """If topn > 0, use only the top topn by screening value (at most 2 ties) as arms"""
    val = {}
    for p in sim.top:
        if sim.left() < 10 or sim.t > 0.85 * sim.budget: break
        v, _ = sim.do(p, screen_tl); val[p] = v
    cnt = {p: 1 for p in val}; order = capped(sorted(val, key=lambda p: (val[p], sim.top.index(p))), lambda p: val[p])
    arms = order[:topn] if topn > 0 else order
    while sim.left() >= 10 and arms:
        p = min(arms, key=lambda q: (val[q] - c * sigma / math.sqrt(cnt[q]), order.index(q)))
        v, _ = sim.do(p, tl); cnt[p] += 1; val[p] = min(val[p], v)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=3000); a = ap.parse_args()
    out = {}; md = ["# Paper simulation of time-allocation ideas", "", f"`sim_alloc.py --n {a.n}`. {a.n} repetitions per policy. Each run is resampled from the sweep records (optimistic, up to 180 s).", ""]
    for name, loader in (("2026 main", load_2026), ("2030, 64 teams", load_64)):
        runs, lb, t0, target, sigma = loader()
        top = screening_set(lb)
        policies = [("v6-tie (fixed 5)", lambda s: policy_v6(s, 0)),
                    ("v6-rot1 (current DRS)", lambda s: policy_v6(s, 1)),
                    ("idea 1: 30 s -> top 20 for 150 s -> rot1", policy_two_stage),
                    ("idea 1': 60 s -> top 20 for 150 s -> rot1", lambda s: policy_two_stage(s, 60.0, 20, 150.0)),
                    ("idea 2: interleave 180 s every 15 -> rot1", lambda s: policy_v6(s, 1, interleave=15, frac=0.9)),
                    ("idea 2': interleave every 10", lambda s: policy_v6(s, 1, interleave=10, frac=0.9)),
                    ("idea 3: bandit c=0.25", lambda s: policy_bandit(s, 0.25, sigma)),
                    ("idea 3: bandit c=0.5", lambda s: policy_bandit(s, 0.5, sigma)),
                    ("idea 3: bandit c=1", lambda s: policy_bandit(s, 1.0, sigma)),
                    ("idea 3: bandit c=2", lambda s: policy_bandit(s, 2.0, sigma)),
                    ("idea 3': bandit on top 10 only c=0.5", lambda s: policy_bandit(s, 0.5, sigma, topn=10)),
                    ("idea 3': bandit on top 10 only c=1", lambda s: policy_bandit(s, 1.0, sigma, topn=10)),
                    ("idea 3': bandit on top 8 only c=1", lambda s: policy_bandit(s, 1.0, sigma, topn=8)),
                    ("idea 3': bandit on top 15 only c=1", lambda s: policy_bandit(s, 1.0, sigma, topn=15)),
                    ("idea 1'': 30 s -> top 10 for 150 s -> rot1", lambda s: policy_two_stage(s, 30.0, 10, 150.0)),
                    ("idea 1'': 30 s -> top 30 for 150 s -> rot1", lambda s: policy_two_stage(s, 30.0, 30, 150.0)),
                    ("idea 1f: 30 s -> top 10 in new runs for 150 s -> rot1", lambda s: policy_two_stage_fresh(s, 30.0, 10, 150.0)),
                    ("idea 1f: 30 s -> top 10 in new runs for 180 s -> rot1", lambda s: policy_two_stage_fresh(s, 30.0, 10, 180.0)),
                    ("idea 1f: 60 s -> top 10 in new runs for 180 s -> rot1", lambda s: policy_two_stage_fresh(s, 60.0, 10, 180.0)),
                    ("idea 1f: 30 s -> top 5 in new runs for 180 s -> rot1", lambda s: policy_two_stage_fresh(s, 30.0, 5, 180.0)),
                    ("idea 1f: 30 s -> top 20 in new runs for 150 s -> rot1", lambda s: policy_two_stage_fresh(s, 30.0, 20, 150.0)),
                    ("idea 1f: 30 s -> top 25 in new runs for 150 s -> rot1", lambda s: policy_two_stage_fresh(s, 30.0, 25, 150.0)),
                    ("idea 1f: 30 s -> top 30 in new runs for 150 s -> rot1", lambda s: policy_two_stage_fresh(s, 30.0, 30, 150.0)),
                    ("idea 1f: 30 s -> 1/4 of screened in new runs for 150 s -> rot1", lambda s: policy_two_stage_fresh(s, 30.0, max(5, round(len(s.top) / 4)), 150.0)),
                    ("idea 1f: 30 s -> 1/4 of screened in new runs for 180 s -> rot1", lambda s: policy_two_stage_fresh(s, 30.0, max(5, round(len(s.top) / 4)), 180.0)),
                    ("idea 1f: 45 s -> 1/4 of screened in new runs for 150 s -> rot1", lambda s: policy_two_stage_fresh(s, 45.0, max(5, round(len(s.top) / 4)), 150.0)),
                    ("idea 1h: up to 150 s, stop if not in top 10 at 30 s -> rot1", lambda s: policy_halving(s, 30.0, 10, 150.0)),
                    ("idea 1h: up to 180 s, stop if not in top 10 at 60 s -> rot1", lambda s: policy_halving(s, 60.0, 10, 180.0)),
                    ("idea 1h: up to 150 s, stop if not in top 20 at 30 s -> rot1", lambda s: policy_halving(s, 30.0, 20, 150.0)),
                    ("idea 5: rot1 + stop after 30 s without improvement", ("stall", 30.0)),
                    ("idea 5: rot1 + stop after 45 s without improvement", ("stall", 45.0)),
                    ("idea 5: rot1 + stop after 60 s without improvement", ("stall", 60.0)),
                    ("idea 3'+5: bandit on top 10 c=1 + 45-s stall stop", ("stall_bandit", 45.0))]
        res = {}
        md += [f"## {name}", "", f"- screening {len(top)} schedules, ranking {t0:.0f} s, target {target:,.1f}, sigma = {sigma:.0f}", "",
               "| policy | mean final value | share reaching target | mean time to reach [s] | 10 min | 30 min | 60 min | runs |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
        for label, pol in policies:
            rng = random.Random(0); finals, hits, t_hits, a10, a30, a60, nr = [], 0, [], [], [], [], []
            for _ in range(a.n):
                stall = pol[1] if isinstance(pol, tuple) else 0.0
                s = Sim(runs, top, t0, target, rng, stall=stall)
                if isinstance(pol, tuple):
                    (policy_bandit(s, 1.0, sigma, topn=10) if pol[0] == "stall_bandit" else policy_v6(s, 1))
                else: pol(s)
                finals.append(s.best); nr.append(s.nruns)
                if s.t_hit is not None: hits += 1; t_hits.append(s.t_hit)
                a10.append(s.at(600)); a30.append(s.at(1800)); a60.append(s.at(3600))
            fin = lambda xs: float(np.mean([x for x in xs if np.isfinite(x)])) if any(np.isfinite(x) for x in xs) else float("nan")
            r = {"final_mean": fin(finals), "hit_rate": hits / a.n, "t_hit_mean": (sum(t_hits) / len(t_hits)) if t_hits else None,
                 "at10": fin(a10), "at30": fin(a30), "at60": fin(a60), "runs_mean": float(np.mean(nr))}
            res[label] = r
            md.append(f"| {label} | {r['final_mean']:,.1f} | {r['hit_rate']:.1%} | {'—' if r['t_hit_mean'] is None else f'{r['t_hit_mean']:,.0f}'} "
                      f"| {r['at10']:,.0f} | {r['at30']:,.0f} | {r['at60']:,.0f} | {r['runs_mean']:.0f} |")
            print(md[-1], flush=True)
        md.append(""); out[name] = res
    open(os.path.join(OUT, "sim_alloc.md"), "w").write("\n".join(md))
    json.dump(out, open(os.path.join(OUT, "sim_alloc.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
