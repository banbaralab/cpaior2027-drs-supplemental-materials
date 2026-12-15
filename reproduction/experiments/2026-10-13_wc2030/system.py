# -*- coding: utf-8 -*-
"""Proposed method (system): input (instance) -> decompose into day-schedule patterns -> rank by an indicator -> solve from the top with the S configuration.
`../2026-09-29_system_pw/system.py` (v1 / v2 / v4 behavior and arguments unchanged) adapted to wcg (any tournament).

  1. Minimum gap class (only the schedules with the smallest Σ_teams |gap1 - gap2|; all with --no-class)
  2. Rank by the Lagrangian lower bound (two stages: all for --lagr-tl seconds -> top --lagr-refine for --lagr-refine-tl seconds)
  3. Screen the top --topk for --screen-tl seconds -> focus --focus-tl seconds each on the best --focus of screening + the Lagrangian top --focus-keep,
     the remaining budget repeats with different seeds (--screen-tl 0 gives v1: top K for --tl seconds x --seeds passes)
  For tournaments with fewer patterns than topk (20 for 2006, 2010, etc.), all are screened.

  python system.py --instance instances/wc2018.json --budget 7200 --out results/system_wc2018.json
"""
import argparse, json, time
from pathlib import Path
from wcg import Instance, cost, check_full
from lagr_lb import rank_patterns
from lp_lb import rank_patterns_lp
from model_s import solve_pattern


class Tracker:
    """Overall best value and its trajectory (wall clock)"""
    def __init__(self, t0): self.t0 = t0; self.curve = []; self.best = None; self.best_m = float("inf"); self.runs = []
    def add(self, r, p, seed, stage, ts):
        for tt, mm in r["trajectory"]:
            if mm < self.best_m - 1e-6: self.best_m = mm; self.curve.append((round(ts + tt, 1), mm, p, seed))
        if r["sol_raw"] is not None and (self.best is None or r["objective"] < self.best["objective"]):   # choose by the objective (units of 0.1 mile), same definition as curve
            self.best = {"pattern": p, "seed": seed, "objective": r["objective"], "miles": r["miles"], "sol": r["sol"], "sol_raw": r["sol_raw"]}
        self.runs.append({"stage": stage, "pattern": p, "seed": seed, "miles": r["miles"], "objective": r["objective"], "bound": r["bound"],
                          "time_to_best": r["time_to_best"], "seconds": r["seconds"], "t_start": round(ts, 1)})


def run(a):
    t0 = time.monotonic(); inst = Instance.load(a.instance); S = inst.S
    reps = S.representatives(); n = len(reps)
    left = lambda: a.budget - (time.monotonic() - t0)
    # 1. Filter by gap class
    within = {p: S.interval_within(reps[p]) for p in range(n)}
    cls = [p for p in range(n) if within[p] == min(within.values())] if a.use_class else list(range(n))
    # 2. Rank by a lower bound. --rank lp: column-generation LP (HiGHS, exact and deterministic, 0.05 s each; lp_lb.py) / --rank lagr: Lagrangian subgradient (two stages, up to v4)
    if a.rank == "lp":
        lbs = {p: (r["lb"], r["iters"]) for p, r in rank_patterns_lp(a.instance, cls, procs=a.procs).items()}
        ranked = sorted(cls, key=lambda p: (lbs[p][0], p)); lb1 = {p: lbs[p][0] for p in cls}       # ties by number (deterministic)
    else:
        lbs = rank_patterns(a.instance, cls, tl=a.lagr_tl, procs=a.procs)
        ranked = sorted(cls, key=lambda p: lbs[p][0]); lb1 = {p: lbs[p][0] for p in cls}
        if a.lagr_refine > 0 and len(ranked) > 1:
            top = ranked[:a.lagr_refine]
            lbs2 = rank_patterns(a.instance, top, tl=a.lagr_refine_tl, procs=a.procs)
            for p in top: lbs[p] = lbs2[p]
            ranked = sorted(top, key=lambda p: lbs[p][0]) + ranked[a.lagr_refine:]
    t_rank = time.monotonic() - t0
    how = "column-generation LP" if a.rank == "lp" else f"Lagrangian {a.lagr_tl}s" + (f" -> top {a.lagr_refine} for {a.lagr_refine_tl}s" if a.lagr_refine else "")
    print(f"{inst.name}: {n} schedules -> class {len(cls)}, {how} x {len(cls)} ({a.procs} parallel) {t_rank:.0f}s", flush=True)
    T = Tracker(t0); top = ranked[:a.topk]
    if a.screen_tl <= 0:                                          # --- v1: top K for tl seconds x passes
        for seed in range(1, a.seeds + 1):
            for k, p in enumerate(top):
                if left() < 10: break
                ts = time.monotonic() - t0
                r = solve_pattern(inst, p, min(a.tl, left()), a.workers, a.seed_base + 1000 * seed + p, enc="table")
                T.add(r, p, seed, f"v1 pass {seed}", ts)
                print(f"  pass {seed} rank {k + 1} #{p}: {r['miles']}  ({r['seconds']}s)  overall best {T.best_m:,.1f}", flush=True)
    else:                                                          # --- v2/v4: screening -> focus -> repeat
        screen = {}
        for k, p in enumerate(top):
            if left() < 10: break
            ts = time.monotonic() - t0
            r = solve_pattern(inst, p, min(a.screen_tl, left()), a.workers, a.seed_base + 100 + p, enc="table")
            T.add(r, p, 0, "screening", ts); screen[p] = r
            print(f"  screening rank {k + 1} #{p}: {r['miles']}  ({r['seconds']}s)  overall best {T.best_m:,.1f}", flush=True)
        by_ub = sorted((p for p in screen if screen[p]["miles"] is not None), key=lambda p: screen[p]["miles"])
        focus = []
        for p in by_ub[:a.focus] + top[:a.focus_keep]:
            if p not in focus: focus.append(p)
        print(f"  focus: {' '.join(f'#{p}({screen[p]['miles'] if p in screen else 'not screened'})' for p in focus)}", flush=True)
        seed = 1
        while left() >= 10 and focus:
            for p in focus:
                if left() < 10: break
                ts = time.monotonic() - t0
                hint = T.best["sol_raw"] if (T.best is not None and T.best["pattern"] == p) else \
                       (screen[p]["sol_raw"] if p in screen and screen[p]["sol_raw"] is not None else None)
                r = solve_pattern(inst, p, min(a.focus_tl, left()), a.workers, a.seed_base + 1000 * seed + p, enc="table", hint=hint if a.hint else None)
                T.add(r, p, seed, f"focus {seed}", ts)
                print(f"  focus {seed} #{p}: {r['miles']}  ({r['seconds']}s)  overall best {T.best_m:,.1f}", flush=True)
            seed += 1
    ok = None; best = T.best
    if best is not None:
        wins = S.windows(S.day_map(reps[best["pattern"]]))
        ok = check_full(inst, best["sol_raw"], wins) and abs(cost(S, best["sol_raw"], inst.dist) - best["miles"]) < 0.05
        best["days"] = {f"{m[0]}{m[1]}{m[2]}": d for m, d in S.day_map(reps[best["pattern"]]).items()}
        del best["sol_raw"]
    res = {"instance": inst.name, "method": "system", "version": "v1" if a.screen_tl <= 0 else ("v4" if not a.hint else "v2"), "rank": a.rank, "budget": a.budget,
           "params": {k: v for k, v in vars(a).items() if k not in ("instance", "out")},
           "n_patterns": n, "class_size": len(cls), "rank_seconds": round(t_rank, 1), "seconds": round(time.monotonic() - t0, 1),
           "best": best, "verified": ok, "curve": T.curve, "runs": T.runs,
           "ranking": [{"rank": i + 1, "pattern": p, "lagr_lb": round(lbs[p][0], 1), "lagr_lb_stage1": round(lb1[p], 1), "within": within[p]}
                       for i, p in enumerate(ranked)]}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(f"system {inst.name}: best {None if best is None else best['miles']} (#{None if best is None else best['pattern']})"
          f"  ranking {t_rank:.0f}s  total {res['seconds']}s  verified {ok}", flush=True)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--instance", required=True); ap.add_argument("--budget", type=float, default=7200)
    ap.add_argument("--workers", type=int, default=12); ap.add_argument("--procs", type=int, default=6)
    ap.add_argument("--no-class", dest="use_class", action="store_false")
    ap.add_argument("--rank", choices=("lp", "lagr"), default="lp", help="lower bound for ranking schedules: lp = column-generation LP (default), lagr = Lagrangian subgradient (up to v4)")
    ap.add_argument("--lagr-tl", type=float, default=5.0); ap.add_argument("--lagr-refine", type=int, default=60)
    ap.add_argument("--lagr-refine-tl", type=float, default=20.0)
    ap.add_argument("--topk", type=int, default=20)
    ap.add_argument("--tl", type=float, default=180); ap.add_argument("--seeds", type=int, default=2)          # v1
    ap.add_argument("--screen-tl", type=float, default=90); ap.add_argument("--focus", type=int, default=5)      # v2
    ap.add_argument("--focus-keep", type=int, default=2); ap.add_argument("--focus-tl", type=float, default=300)
    ap.add_argument("--no-hint", dest="hint", action="store_false")
    ap.add_argument("--seed-base", type=int, default=0, help="value added to the CP-SAT seed (for reruns with other seeds)")
    ap.add_argument("--out", required=True)
    run(ap.parse_args())
