# -*- coding: utf-8 -*-
"""Proposed method (system): input (instance) -> decompose into 593 day schedules -> rank by an indicator -> solve from the top with the S configuration.

v1 (9/29 morning; found 29,552.1 on real in 39 minutes): class -> Lagrangian lower bound tl seconds x all -> top K, one at a time, tl seconds x passes
v2 (9/29 midday): changed 3 points after seeing the real result
  1. Two-stage ranking: solve all briefly (--lagr-tl) -> re-solve only the top --lagr-refine for longer (--lagr-refine-tl) and re-rank.
     v1 spent 12% of the budget (857 seconds) on ranking
  2. Two-stage solving: look at the top K for --screen-tl seconds (screening), then for the best --focus of screening + the Lagrangian top --focus-keep,
     focus --focus-tl seconds each, passing the best screening solution as a hint. v1 spent a flat 180 seconds even on bad schedules
  3. The remaining budget keeps cycling the focus set with different seeds
  --screen-tl 0 behaves like v1 (top K for tl seconds x passes)

  python system.py --instance instances/real.json --budget 7200 --out results/sys_real.json
"""
import argparse, json, time
from pathlib import Path
from wc import (Instance, representatives, interval_within, windows, day_map, cost, check_full, sol_from_json)
from lagr_lb import rank_patterns
from model_s import solve_pattern


class Tracker:
    """Overall best value and its trajectory (wall clock)"""
    def __init__(self, t0): self.t0 = t0; self.curve = []; self.best = None; self.best_m = float("inf"); self.runs = []
    def add(self, r, p, seed, stage, ts):
        for tt, mm in r["trajectory"]:
            if mm < self.best_m - 1e-6: self.best_m = mm; self.curve.append((round(ts + tt, 1), mm, p, seed))
        if r["sol_raw"] is not None and (self.best is None or r["miles"] < self.best["miles"]):
            self.best = {"pattern": p, "seed": seed, "miles": r["miles"], "sol": r["sol"], "sol_raw": r["sol_raw"]}
        self.runs.append({"stage": stage, "pattern": p, "seed": seed, "miles": r["miles"], "bound": r["bound"],
                          "time_to_best": r["time_to_best"], "seconds": r["seconds"], "t_start": round(ts, 1)})


def run(a):
    t0 = time.monotonic(); inst = Instance.load(a.instance)
    reps = representatives(); n = len(reps)
    left = lambda: a.budget - (time.monotonic() - t0)
    # 1. Filter by gap class
    within = {p: interval_within(*reps[p]) for p in range(n)}
    cls = [p for p in range(n) if within[p] == min(within.values())] if a.use_class else list(range(n))
    # 2. Rank by the Lagrangian lower bound (two stages)
    lbs = rank_patterns(a.instance, cls, tl=a.lagr_tl, procs=a.procs)
    ranked = sorted(cls, key=lambda p: lbs[p][0]); lb1 = {p: lbs[p][0] for p in cls}
    if a.lagr_refine > 0:
        top = ranked[:a.lagr_refine]
        lbs2 = rank_patterns(a.instance, top, tl=a.lagr_refine_tl, procs=a.procs)
        for p in top: lbs[p] = lbs2[p]
        ranked = sorted(top, key=lambda p: lbs[p][0]) + ranked[a.lagr_refine:]
    t_rank = time.monotonic() - t0
    print(f"{inst.name}: class {len(cls)}, Lagrangian {a.lagr_tl}s x {len(cls)}"
          f"{f' -> top {a.lagr_refine} for {a.lagr_refine_tl}s' if a.lagr_refine else ''} ({a.procs} parallel) {t_rank:.0f}s", flush=True)
    T = Tracker(t0); top = ranked[:a.topk]
    if a.screen_tl <= 0:                                          # --- v1: top K for tl seconds x passes
        for seed in range(1, a.seeds + 1):
            for k, p in enumerate(top):
                if left() < 10: break
                ts = time.monotonic() - t0
                r = solve_pattern(inst, p, min(a.tl, left()), a.workers, a.seed_base + 1000 * seed + p, enc="table")
                T.add(r, p, seed, f"v1 pass {seed}", ts)
                print(f"  pass {seed} rank {k + 1} #{p}: {r['miles']}  ({r['seconds']}s)  overall best {T.best_m:,.1f}", flush=True)
    else:                                                          # --- v2: screening -> focus -> repeat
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
        print(f"  focus: {' '.join(f'#{p}({screen[p]['miles']})' for p in focus)}", flush=True)
        seed = 1
        while left() >= 10:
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
        d2, d3 = reps[best["pattern"]]
        ok = check_full(best["sol_raw"], windows(day_map(d2, d3)), inst.host_idx()) and abs(cost(best["sol_raw"], inst.dist) - best["miles"]) < 0.05
        del best["sol_raw"]
    res = {"instance": inst.name, "method": "system", "version": "v1" if a.screen_tl <= 0 else "v2", "budget": a.budget,
           "params": {k: v for k, v in vars(a).items() if k not in ("instance", "out")},
           "class_size": len(cls), "rank_seconds": round(t_rank, 1), "seconds": round(time.monotonic() - t0, 1),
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
