# -*- coding: utf-8 -*-
"""Version with passes over the LP window and growing time per run (../2026-11-11_rollgrow/, #53): a copy of ../2026-11-06_lproll/system13.py with --roll-grow added (11/11).
  If --roll-grow g > 0, each run in pass k gets --roll-tl1 + g x (k - 1) s (tl1 = 100, g = 100 gives 100k s, no upper limit). g = 0 is the same as system13.py.
Description of system13.py below:
Passes over the LP window (../2026-11-06_lproll/, #52): a copy of ../2026-11-04_roundcap/system12.py with --roll-gap added (11/6).
  Take the schedules whose LP lower bound is within --roll-gap % of the minimum (LP order; at most --roll-cap if --roll-cap > 0), and solve all of them, at --roll-tl1 s in pass 1 and --roll-tl2 s from pass 2.
  At the end of each pass, reorder by current best value. If --roll-refilter >= 0, keep for the next pass only schedules within +x % of the overall best (dropped schedules do not return).
  Screening, stopping and focus are not used (call with --patience-w 0 --focus-cap 0 --focus-round 0 --rotate 0).
Description of DRS-P round below:
DRS-P round (../2026-11-04_roundcap/, #51): a copy of ../2026-10-30_patience/system11.py with --focus-round K added (11/4).
  Screening is as in DRS-P. The focus gets "the schedules in screening order up to the last one that entered the top --patience-n" (the trailing --patience-w that triggered the stop are excluded).
  The focus runs in passes: pass 1 one run each in order of screening value; from pass 2 reorder by current best (min of screening and focus) and run all again. Up to K passes.
  If time remains after K passes, add the continuation in LP order (unscreened schedules) as in cap, up to K runs per schedule. --focus-round 0 is the same as system11.py.
Description of DRS-P below:
DRS-P (DRS-Patience, ../2026-10-30_patience/): a copy of ../2026-10-26_timealloc/system10.py with --patience-n / --patience-w added.
  Screening is extended to all schedules in LP order (--topk, --gap, --screen-frac have no effect), at --screen-tl s each. When --patience-w consecutive runs miss "the top
  --patience-n screening values so far", screening stops and the focus (same as v6-rot1) proceeds in order of screening value. The number screened is not fixed (policy after the 10/29 interim presentation).
  Defaults are the proposed DRS-P(5, 20, 120) with focus cap3 (at most 3 runs per schedule; decided 11/4 from the results of #49). To reproduce rot1 of #48, use --focus-cap 0.
Description of the v7 candidate below:
DRS v7 candidate (../2026-10-26_timealloc/): a copy of system9.py (v6-rot) with time-allocation ideas added.
  --interleave N (idea 2): after every N screened schedules, dig the best not-yet-dug schedule by screening value for one run of --focus-tl s (alternate screening and focus)
  --bandit c (idea 3): after screening, instead of cycling through a fixed --focus schedules, each time give the next --focus-tl s to the schedule minimizing "its best - c x sigma / sqrt(runs)"
                    (sigma is the run-to-run spread of the instance, given by --sigma; default is 1/3 of the standard deviation of the screening values)
  --stall S (idea 5): stop each run after "S s without improvement" (the cap tl is unchanged). The saved time goes to the next run
Description of v6-rot below:
DRS v6-rot (../2026-10-21_rotate/): a copy of ../2026-10-20_tiecap/system8.py with --rotate added. From pass 2 of the focus (restart),
  keep only the --focus - --rotate best focused schedules (by the min of screening and focus), and give the remaining slots to not-yet-focused schedules in screening order (0 = same as v6-tie).
  In v6-gap, screening ends after 20-40 schedules and the focus has 27-34 runs, but the best appears by pass 3 and the same 5 schedules are repeated a lot. On real, the optimal schedule #211
  never enters the focus if it falls to rank 8-9 in the 60-s screening (#34 s2, #35 s3).
Description of v6-tie below:
DRS v6-tie (../2026-10-20_tiecap/): a copy of ../2026-10-19_lpgap/system7.py with --max-tie added. Schedules are sent to the focus in order of screening value, but
  at most --max-tie schedules with the same screening value (in units of 0.1) (0 = no limit). On real, schedules tied at 30,247.4 filled the focus slots and the optimal schedule #211 was left out (#34 real s2).
Description of v6-gap below:
DRS v6-gap (../2026-10-19_lpgap/): a copy of system5.py of v5 with --gap added. Of the LP top --topk schedules, only those whose
  LP lower bound is within (1 + --gap/100) times the minimum are screened (at least --min-screen are always screened). Narrows adaptively by the LP gap rather than by count. --gap 0 is the same as v5.
Description of v5 below:
DRS v5: v4 (../2026-10-13_wc2030/system.py) with the Solve stage replaced.
  - The lower level is replaced by the group-level model (GroupModel in ../2026-10-16_solve_kernel/common.py) (conclusion of #24)
  - Screening is widened to "LP top --topk (default 100) x --screen-tl s (default 60)" (#25: the LP order is unreliable within the top 100)
  - The focus is chosen by --focus-mode: restart = same as v4 (the top --focus by screening value at --focus-tl s each, repeated with different seeds),
    split = split the remaining time equally among the top --focus by screening value, one run each
  When screening exceeds --screen-frac of the budget, screening stops and the focus begins (leaves time for the focus even with a large topk).
  v5.1 (--promote P): after --promote-warmup schedules have been screened, a schedule that enters the top P by screening value is extended on the spot by one run of --promote-tl s
  (v5 did not dig good schedules until all 100 were screened, and took 6,312 s to reach the optimum on 2026 main). The focus is chosen by the better of the screening and extension values.

  ../../.venv/bin/python system5.py --instance ../2026-10-13_wc2030/instances/wc2030.json --budget 7200 --out results/v5_wc2030_s1.json
Output has the same shape as v4 (best / curve / runs / ranking).
"""
import argparse, json, statistics, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / ".." / "2026-10-16_solve_kernel"))
from common import Instance, run_s, cost, check_full                       # noqa: E402
from lp_lb import rank_patterns_lp                                          # noqa: E402
import math, threading
from ortools.sat.python import cp_model                                     # noqa: E402
sys.path.insert(0, str(HERE / ".." / "2026-10-13_wc2030"))
from common import build, sol_to_json                                       # noqa: E402
from wcg import sol_from_json                                               # noqa: E402
from model_s import _Traj                                                   # noqa: E402


def run_watch(inst, p, tl, workers, seed, should_stop, model="group"):
    """Same as run_s, but checks should_stop(elapsed seconds, trajectory) every 0.5 s and stops the search if true (stall stop of idea 5, early stop of idea 1h)"""
    t0 = time.monotonic(); M = build(inst, p, model); sv = cp_model.CpSolver()
    sv.parameters.max_time_in_seconds = tl; sv.parameters.num_workers = workers; sv.parameters.random_seed = seed
    cb = _Traj(M, t0); stop = threading.Event()
    def watch():
        while not stop.wait(0.5):
            if should_stop(time.monotonic() - t0, cb.traj): sv.stop_search(); return
    th = threading.Thread(target=watch, daemon=True); th.start()
    st = sv.Solve(M.mo, cb); stop.set(); th.join()
    bound = 0.0 if st == cp_model.INFEASIBLE else sv.BestObjectiveBound()
    miles = None if cb.best is None else round(cost(inst.S, cb.best, inst.dist), 1)
    status = "OPTIMAL" if (cb.best is not None and bound >= cb.best_int - 1e-6) else ("FEASIBLE" if cb.best else sv.StatusName(st))
    return {"pattern": p, "seed": seed, "tl": tl, "workers": workers, "model": model, "status": status, "solver_status": sv.StatusName(st),
            "miles": miles, "objective": None if cb.best is None else round(cb.best_int / 10, 1),
            "bound": round(bound / 10, 1), "seconds": round(time.monotonic() - t0, 1),
            "time_to_best": cb.traj[-1][0] if cb.traj else None, "trajectory": cb.traj,
            "sol": None if cb.best is None else sol_to_json(cb.best), "sol_raw": cb.best}


class Tracker:
    """Overall best value and its history (wall clock). Same as v4"""
    def __init__(self, t0): self.t0 = t0; self.curve = []; self.best = None; self.best_m = float("inf"); self.runs = []
    def add(self, r, p, seed, stage, ts):
        for tt, mm in r["trajectory"]:
            if mm < self.best_m - 1e-6: self.best_m = mm; self.curve.append((round(ts + tt, 1), mm, p, seed))
        if r["sol_raw"] is not None and (self.best is None or r["objective"] < self.best["objective"]):
            self.best = {"pattern": p, "seed": seed, "objective": r["objective"], "miles": r["miles"], "sol": r["sol"], "sol_raw": r["sol_raw"]}
        self.runs.append({"stage": stage, "pattern": p, "seed": seed, "miles": r["miles"], "objective": r["objective"], "bound": r["bound"],
                          "time_to_best": r["time_to_best"], "seconds": r["seconds"], "t_start": round(ts, 1)})


def run(a):
    t0 = time.monotonic(); inst = Instance.load(a.instance); S = inst.S
    if a.roll_gap > 0 and (a.patience_w or a.focus_cap or a.focus_round or a.rotate or a.screen_from):
        raise SystemExit("--roll-gap must be used with --patience-w 0 --focus-cap 0 --focus-round 0 --rotate 0 and without --screen-from")
    def run_x(p, tl, seed, cut=None):
        """cut = (s1, threshold): stop if the value at s1 s is worse than the threshold (idea 1h). --stall always applies"""
        tests = []
        if a.stall > 0: tests.append(lambda t, tr: bool(tr) and t - tr[-1][0] > a.stall)
        if cut is not None: tests.append(lambda t, tr: t >= cut[0] and (not tr or tr[-1][1] > cut[1] + 1e-6))
        if not tests: return run_s(inst, p, tl, a.workers, seed, model=a.model)
        return run_watch(inst, p, tl, a.workers, seed, lambda t, tr: any(f(t, tr) for f in tests), model=a.model)
    reps = S.representatives(); n = len(reps)
    left = lambda: a.budget - (time.monotonic() - t0)
    lbs = {p: r["lb"] for p, r in rank_patterns_lp(a.instance, list(range(n)), procs=a.procs).items()}
    ranked = sorted(range(n), key=lambda p: (lbs[p], p))
    t_rank = time.monotonic() - t0
    print(f"{inst.name}: {n} day schedules, column-generation LP x {n} ({a.procs} parallel) {t_rank:.0f}s", flush=True)
    T = Tracker(t0); top = ranked[:a.topk]; screen = {}; promoted = {}
    streak = 0
    if a.patience_w > 0: top = list(ranked)                                   # DRS-P: screen all schedules in LP order; when to stop is decided by --patience
    elif a.gap > 0:                                                               # v6-gap: screen only schedules whose LP lower bound is within --gap% of the minimum
        m0 = lbs[ranked[0]]; top = [p for p in top if lbs[p] <= m0 * (1 + a.gap / 100) + 1e-9]
        if len(top) < a.min_screen: top = ranked[:min(a.min_screen, a.topk)]
        print(f"  within {a.gap}% of LP lower bound {m0:,.1f}: screening {len(top)} schedules", flush=True)
    val = lambda p: min(x["objective"] for x in (screen.get(p), promoted.get(p)) if x is not None and x["objective"] is not None)

    def promote(p):                                                             # extend on the spot a schedule that enters the top during screening (v5.1)
        if p in promoted or left() < 10: return
        ts = time.monotonic() - t0
        r = run_x(p, min(a.promote_tl, left()), a.seed_base + 500 + p)
        T.add(r, p, 0, "promote", ts); promoted[p] = r
        print(f"  promote #{p}: {r['objective']}  ({r['seconds']}s)  overall best {T.best_m:,.1f}", flush=True)

    if a.screen_from:                                                           # copy screening from a previous run (same instance, same screening settings) and run only the focus from its end time
        J = json.loads(Path(a.screen_from).read_text()); sr = [x for x in J["runs"] if x["stage"] == "screening"]
        s_end = max(x["t_start"] + x["seconds"] for x in sr); t0 = time.monotonic() - s_end; T.t0 = t0; top = []
        for x in sr: screen[x["pattern"]] = {"objective": x["objective"]}; T.runs.append(x)
        T.curve = [tuple(c) for c in J["curve"] if c[0] <= s_end]; T.best_m = min(c[1] for c in T.curve)
        if J["best"] and J["best"]["objective"] <= T.best_m + 0.05:
            T.best = dict(J["best"]); T.best.pop("days", None); T.best["sol_raw"] = sol_from_json(J["best"]["sol"])
        print(f"  copying {len(sr)} screening runs from {a.screen_from} (up to {s_end:.0f}s, best {T.best_m:,.1f})", flush=True)
    if a.roll_gap > 0:                                                          # --- #52: passes over the LP window
        m0 = lbs[ranked[0]]; win = [p for p in ranked if lbs[p] <= m0 * (1 + a.roll_gap / 100) + 1e-9]; n_win = len(win)
        if a.roll_cap > 0: win = win[:a.roll_cap]
        print(f"  within {a.roll_gap}% of LP lower bound {m0:,.1f}: {n_win} schedules, {len(win)} in passes", flush=True)
        top = []; cur = {p: float("inf") for p in win}; cnt = {p: 0 for p in win}; roll = list(win); k = 1
        while left() >= 10 and roll:
            tl = a.roll_tl1 + a.roll_grow * (k - 1) if a.roll_grow > 0 else (a.roll_tl1 if k == 1 else a.roll_tl2)
            print(f"  pass {k}: {tl:g} s per run, {len(roll)} schedules", flush=True)
            for p in roll:
                if left() < 10: break
                ts = time.monotonic() - t0; cnt[p] += 1
                r = run_x(p, min(tl, left()), a.seed_base + 1000 * cnt[p] + p)
                T.add(r, p, cnt[p], f"pass {k}", ts)
                if r["objective"] is not None: cur[p] = min(cur[p], r["objective"])
                print(f"  pass {k} #{p}: {r['objective']}  ({r['seconds']}s)  overall best {T.best_m:,.1f}", flush=True)
            if left() < 10: break
            roll = sorted(cur, key=lambda q: (cur[q], ranked.index(q))); inc = cur[roll[0]]
            if a.roll_refilter >= 0: roll = [q for q in roll if cur[q] <= inc * (1 + a.roll_refilter / 100) + 1e-9]
            k += 1
            print(f"  pass {k} targets {len(roll)} schedules (best {inc:,.1f}): " + " ".join(f"#{q}({cur[q]})" for q in roll[:10]), flush=True)
    s1vals = []
    for k, p in enumerate(top):                                                # --- screening
        if left() < 10 or (a.patience_w <= 0 and (time.monotonic() - t0) > a.screen_frac * a.budget): break
        ts = time.monotonic() - t0
        cut = None
        if a.halve > 0 and len(s1vals) >= a.halve:                              # idea 1h: stop if not within the top --halve so far at --screen-s1 s
            cut = (a.screen_s1, sorted(s1vals)[a.halve - 1])
        r = run_x(p, min(a.screen_tl, left()), a.seed_base + 100 + p, cut=cut)
        if a.halve > 0:
            v1 = min((v for t, v in r["trajectory"] if t <= a.screen_s1), default=float("inf")); s1vals.append(v1)
        T.add(r, p, 0, "screening", ts); screen[p] = r
        print(f"  screening rank {k + 1} #{p}: {r['objective']}  ({r['seconds']}s)  overall best {T.best_m:,.1f}", flush=True)
        if a.patience_w > 0:                                                    # DRS-P: reset the count if in the top N at that time, otherwise +1
            v = r["objective"] if r["objective"] is not None else float("inf")
            better = sum(1 for q in screen if q != p and screen[q]["objective"] is not None and screen[q]["objective"] < v)
            streak = 0 if better < a.patience_n else streak + 1
            if streak >= a.patience_w:
                print(f"  {a.patience_w} consecutive runs outside the top {a.patience_n}; screening stopped after {k + 1} schedules (up to LP rank {k + 1})", flush=True); break
        if a.interleave and (k + 1) % a.interleave == 0 and left() >= 10:     # idea 2: every N schedules, dig one run on the best not-yet-dug schedule by screening value
            cand = [q for q in sorted(screen, key=lambda q: screen[q]["objective"] if screen[q]["objective"] is not None else float("inf")) if q not in promoted]
            if cand:
                q = cand[0]; ts = time.monotonic() - t0
                r = run_x(q, min(a.focus_tl, left()), a.seed_base + 2000 + q)
                T.add(r, q, 0, "interleave", ts); promoted[q] = r
                print(f"  interleave #{q}: {r['objective']}  ({r['seconds']}s)  overall best {T.best_m:,.1f}", flush=True)
        if a.promote and k + 1 >= a.promote_warmup:                            # extend those that enter the top --promote by screening value
            ok_ = sorted((q for q in screen if screen[q]["objective"] is not None), key=lambda q: screen[q]["objective"])[:a.promote]
            for q in ok_: promote(q)
    K2 = a.stage2 if a.stage2 > 0 else (max(5, round(len(screen) * a.stage2_frac)) if a.stage2_frac > 0 else 0)
    if K2 > 0:                                                                  # v7-stage2: the top K2 by screening value (--stage2, or screened count x --stage2-frac) in new runs for --stage2-tl s
        print(f"  stage 2: top {K2} of {len(screen)} screened in new runs for {a.stage2_tl:.0f} s", flush=True)
        for p in sorted((q for q in screen if screen[q]["objective"] is not None), key=lambda q: screen[q]["objective"])[:K2]:
            if left() < 10: break
            ts = time.monotonic() - t0
            r = run_x(p, min(a.stage2_tl, left()), a.seed_base + 3000 + p)
            T.add(r, p, 0, "stage 2", ts); promoted[p] = r
            print(f"  stage 2 #{p}: {r['objective']}  ({r['seconds']}s)  overall best {T.best_m:,.1f}", flush=True)
    by_ub = sorted((p for p in set(screen) | set(promoted) if any(x is not None and x["objective"] is not None for x in (screen.get(p), promoted.get(p)))), key=val)

    def capped(ps, key):                                                        # schedules with the same value (units of 0.1): at most --max-tie in front, the overflow goes to the back
        if a.max_tie <= 0: return list(ps)
        head, tail, cnt = [], [], {}
        for p in ps:
            k = round(key(p), 1); (head if cnt.get(k, 0) < a.max_tie else tail).append(p); cnt[k] = cnt.get(k, 0) + 1
        return head + tail
    order = capped(by_ub, val); focus = order[:a.focus]
    print(f"  screening stopped after {len(screen)} schedules ({time.monotonic() - t0:.0f}s). focus ({a.focus_mode}): "
          + " ".join(f"#{p}({val(p)})" for p in focus), flush=True)
    if a.focus_mode == "split":                                                 # --- focus: split the remaining time equally, one run each
        for i, p in enumerate(focus):
            if left() < 10: break
            ts = time.monotonic() - t0; tl = left() / (len(focus) - i)
            r = run_x(p, tl, a.seed_base + 1000 + p)
            T.add(r, p, 1, "focus", ts)
            print(f"  focus #{p}: {r['objective']}  ({r['seconds']}s)  overall best {T.best_m:,.1f}", flush=True)
    elif a.focus_round > 0:                                                     # --- focus roundK (#51): K passes over the schedules up to the last one that entered the top N. Pass 1 in screening-value order, from pass 2 in current-best order
        sl = list(screen); last = -1                                            # screen is in screening order (LP order)
        for i, p in enumerate(sl):                                              # same test as the stop: "entered the top N" if fewer than N better values exist at that time
            v = screen[p]["objective"] if screen[p]["objective"] is not None else float("inf")
            if sum(1 for q in sl[:i] if screen[q]["objective"] is not None and screen[q]["objective"] < v) < a.patience_n: last = i
        cur = {p: val(p) for p in by_ub}; cnt = {p: 0 for p in cur}
        ring = sorted((p for p in sl[:last + 1] if p in cur), key=lambda q: (cur[q], ranked.index(q)))
        print(f"  focus round{a.focus_round}: of {len(sl)} screened, passes over the {len(ring)} schedules up to #{last + 1}, the last that entered the top {a.patience_n}", flush=True)
        for k in range(1, a.focus_round + 1):
            if k > 1: ring.sort(key=lambda q: (cur[q], ranked.index(q)))
            for p in ring:
                if left() < 10: break
                ts = time.monotonic() - t0; cnt[p] += 1
                r = run_x(p, min(a.focus_tl, left()), a.seed_base + 1000 * cnt[p] + p)
                T.add(r, p, cnt[p], f"focus {cnt[p]}", ts)
                if r["objective"] is not None: cur[p] = min(cur[p], r["objective"])
                print(f"  focus pass {k} #{p}: {r['objective']}  ({r['seconds']}s)  overall best {T.best_m:,.1f}", flush=True)
        extra = {}; nxt = [q for q in ranked if q not in screen]                # after the passes: add the continuation in LP order, up to K runs per schedule (as in cap)
        while left() >= 10:
            pool = [q for q in extra if cnt[q] < a.focus_round]
            if pool: p = min(pool, key=lambda q: (extra[q], ranked.index(q)))
            elif nxt: p = nxt.pop(0); extra[p] = float("inf"); cnt[p] = 0
            else: break
            ts = time.monotonic() - t0; cnt[p] += 1
            r = run_x(p, min(a.focus_tl, left()), a.seed_base + 1000 * cnt[p] + p)
            T.add(r, p, cnt[p], f"focus {cnt[p]}", ts)
            if r["objective"] is not None: extra[p] = min(extra[p], r["objective"])
            print(f"  focus continued #{p}({cnt[p]}/{a.focus_round}): {r['objective']}  ({r['seconds']}s)  overall best {T.best_m:,.1f}", flush=True)
    elif a.bandit > 0:                                                          # --- idea 3: bandit. Each time, the next run goes to the schedule minimizing "best - c sigma / sqrt(n)"
        cur = {p: val(p) for p in by_ub}; cnt = {p: 1 for p in by_ub}
        sig = a.sigma if a.sigma > 0 else (statistics.pstdev([cur[p] for p in by_ub]) / 3 if len(by_ub) > 1 else 1.0)
        print(f"  bandit c={a.bandit} σ={sig:,.1f}", flush=True)
        seed = 1
        while left() >= 10 and by_ub:
            p = min(by_ub, key=lambda q: (cur[q] - a.bandit * sig / math.sqrt(cnt[q]), order.index(q)))
            ts = time.monotonic() - t0
            r = run_x(p, min(a.focus_tl, left()), a.seed_base + 1000 * seed + p)
            T.add(r, p, seed, f"focus {seed}", ts); cnt[p] += 1
            if r["objective"] is not None: cur[p] = min(cur[p], r["objective"])
            print(f"  focus {seed} #{p}(n={cnt[p]}): {r['objective']}  ({r['seconds']}s)  overall best {T.best_m:,.1f}", flush=True)
            seed += 1
    elif a.focus_cap > 0:                                                       # --- focus capK: one run on the schedule with the best current value. At most --focus-cap runs per schedule; when exhausted, add the continuation in LP order
        cur = {p: val(p) for p in by_ub}; cnt = {p: 0 for p in by_ub}; nxt = [q for q in ranked if q not in screen]
        while left() >= 10:
            pool = [q for q in cur if cnt[q] < a.focus_cap]
            if pool: p = min(pool, key=lambda q: (cur[q], ranked.index(q)))
            elif nxt: p = nxt.pop(0); cur[p] = float("inf"); cnt[p] = 0
            else: break
            ts = time.monotonic() - t0; cnt[p] += 1
            r = run_x(p, min(a.focus_tl, left()), a.seed_base + 1000 * cnt[p] + p)
            T.add(r, p, cnt[p], f"focus {cnt[p]}", ts)
            if r["objective"] is not None: cur[p] = min(cur[p], r["objective"])
            print(f"  focus #{p}({cnt[p]}/{a.focus_cap}): {r['objective']}  ({r['seconds']}s)  overall best {T.best_m:,.1f}", flush=True)
    else:                                                                       # --- focus: restart (run as in v4, no hint)
        seed = 1; cur = {p: val(p) for p in by_ub}; tried = set(focus)
        while left() >= 10 and focus:
            for p in focus:
                if left() < 10: break
                ts = time.monotonic() - t0
                r = run_x(p, min(a.focus_tl, left()), a.seed_base + 1000 * seed + p)
                T.add(r, p, seed, f"focus {seed}", ts)
                if r["objective"] is not None: cur[p] = min(cur[p], r["objective"])
                print(f"  focus {seed} #{p}: {r['objective']}  ({r['seconds']}s)  overall best {T.best_m:,.1f}", flush=True)
            seed += 1
            if a.rotate > 0 and left() >= 10:                                   # v6-rot: keep the best --focus - --rotate, give the remaining slots to unfocused schedules in screening order
                rt = capped(sorted(tried, key=lambda q: (cur[q], order.index(q))), lambda q: cur[q])
                keep = rt[:a.focus - a.rotate]; new = [q for q in order if q not in tried][:a.focus - len(keep)]
                focus = keep + new + [q for q in rt if q not in keep][:a.focus - len(keep) - len(new)]; tried |= set(new)
                print(f"  focus {seed} members: " + " ".join(f"#{q}({cur[q]})" + ("*" if q in new else "") for q in focus), flush=True)
    ok = None; best = T.best
    if best is not None:
        wins = S.windows(S.day_map(reps[best["pattern"]]))
        ok = check_full(inst, best["sol_raw"], wins) and abs(cost(S, best["sol_raw"], inst.dist) - best["miles"]) < 0.05
        best["days"] = {f"{m[0]}{m[1]}{m[2]}": d for m, d in S.day_map(reps[best["pattern"]]).items()}
        del best["sol_raw"]
    res = {"instance": inst.name, "method": "system", "version": (f"drs-p-round{a.focus_round}" if a.focus_round > 0 else f"drs-p-cap{a.focus_cap}" if a.focus_cap > 0 else "drs-p") if a.patience_w > 0 else ("v7-" + "+".join(x for x, on in (("inter", a.interleave), ("bandit", a.bandit), ("stall", a.stall), ("stage2", a.stage2 or a.stage2_frac), ("halve", a.halve)) if on)) if (a.interleave or a.bandit or a.stall or a.stage2 or a.stage2_frac or a.halve) else (("v6-rot" if a.rotate > 0 else "v6-tie") if a.max_tie > 0 else "v6-gap") if a.gap > 0 else ("v5.1" if a.promote else "v5"), "rank": "lp", "budget": a.budget,
           "params": {k: v for k, v in vars(a).items() if k not in ("instance", "out")},
           "n_patterns": n, "rank_seconds": round(t_rank, 1), "n_screened": len(screen), "n_promoted": len(promoted), "seconds": round(time.monotonic() - t0, 1),
           "best": best, "best_value": None if T.best_m == float("inf") else T.best_m, "verified": ok, "screen_from": a.screen_from or None, "curve": T.curve, "runs": T.runs,
           "ranking": [{"rank": i + 1, "pattern": p, "lp_lb": round(lbs[p], 1)} for i, p in enumerate(ranked)]}
    if a.roll_gap > 0: res["version"] = f"lproll-gap{a.roll_gap:g}-cap{a.roll_cap}-tl{a.roll_tl1:g}_{a.roll_tl2:g}-ref{a.roll_refilter:g}" + (f"-grow{a.roll_grow:g}" if a.roll_grow > 0 else "")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(f"system {res['version']} {inst.name}: best {None if best is None else best['objective']} (#{None if best is None else best['pattern']})"
          f"  ranking {t_rank:.0f}s  total {res['seconds']}s  verified {ok}", flush=True)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--instance", required=True); ap.add_argument("--budget", type=float, default=7200)
    ap.add_argument("--workers", type=int, default=10); ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--model", default="group", choices=("group", "table"))
    ap.add_argument("--topk", type=int, default=100); ap.add_argument("--screen-tl", type=float, default=120)
    ap.add_argument("--screen-frac", type=float, default=0.85, help="upper limit of the budget used for screening (fraction)")
    ap.add_argument("--focus", type=int, default=5); ap.add_argument("--focus-tl", type=float, default=180)
    ap.add_argument("--focus-mode", choices=("restart", "split"), default="restart")
    ap.add_argument("--promote", type=int, default=0, help="v5.1: extend on the spot, by one run of --promote-tl s, a schedule that enters this top count by screening value (0 = v5)")
    ap.add_argument("--promote-warmup", type=int, default=10, help="number of screened schedules before extension starts")
    ap.add_argument("--promote-tl", type=float, default=180)
    ap.add_argument("--seed-base", type=int, default=0, help="offset added to CP-SAT seeds (for reruns with other seeds)")
    ap.add_argument("--gap", type=float, default=0, help="v6-gap: screen only schedules whose LP lower bound is within this %% of the minimum (0 = v5)")
    ap.add_argument("--max-tie", type=int, default=2, help="v6-tie: among schedules sent to the focus, at most this many with the same screening value (0 = no limit)")
    ap.add_argument("--rotate", type=int, default=1, help="v6-rot: from pass 2 of the focus, give this many slots to not-yet-focused schedules in screening order (0 = v6-tie)")
    ap.add_argument("--min-screen", type=int, default=20, help="screen at least this many even when narrowed by --gap")
    ap.add_argument("--interleave", type=int, default=0, help="idea 2: after every N screened, dig the best not-yet-dug schedule for --focus-tl s (0 = off)")
    ap.add_argument("--bandit", type=float, default=0, help="idea 3: make the focus a bandit. Value of c (0 = off)")
    ap.add_argument("--sigma", type=float, default=0, help="sigma of idea 3 (0 = 1/3 of the standard deviation of screening values)")
    ap.add_argument("--stall", type=float, default=0, help="idea 5: stop each run after S s without improvement (0 = off)")
    ap.add_argument("--stage2", type=int, default=0, help="idea 1f: the top K by screening value in new runs for --stage2-tl s (0 = off)")
    ap.add_argument("--stage2-tl", type=float, default=150)
    ap.add_argument("--stage2-frac", type=float, default=0, help="v7-stage2: number of stage-2 schedules = screened count x this fraction (lower priority than --stage2; 0 = off)")
    ap.add_argument("--halve", type=int, default=0, help="idea 1h: solve each screening run up to --screen-tl, but stop it if not within the top K so far at --screen-s1 s (0 = off)")
    ap.add_argument("--screen-s1", type=float, default=30)
    ap.add_argument("--patience-n", type=int, default=5, help="DRS-P: check whether a run enters this top count")
    ap.add_argument("--patience-w", type=int, default=20, help="DRS-P: stop screening when this many consecutive runs miss the top --patience-n (0 = off)")
    ap.add_argument("--focus-cap", type=int, default=3, help="make the focus \"one run on the schedule with the best current value, at most this many runs per schedule\" (0 = restart / rotate, rot1 of #48)")
    ap.add_argument("--focus-round", type=int, default=0, help="#51: run the focus in passes. K passes over schedules up to the last that entered the top --patience-n (0 = off)")
    ap.add_argument("--roll-gap", type=float, default=0, help="#52: passes over the LP window. LP lower bound within this %% of the minimum (0 = off)")
    ap.add_argument("--roll-cap", type=int, default=0, help="#52: maximum number of schedules in the passes (LP order, 0 = no limit)")
    ap.add_argument("--roll-tl1", type=float, default=100, help="#52: seconds per run in pass 1")
    ap.add_argument("--roll-tl2", type=float, default=100, help="#52: seconds per run from pass 2")
    ap.add_argument("--roll-grow", type=float, default=0, help="#53: seconds per run in pass k = tl1 + g x (k - 1) (0 = off)")
    ap.add_argument("--roll-refilter", type=float, default=-1, help="#52: at the end of each pass keep only schedules within +x %% of the best (negative = no filtering)")
    ap.add_argument("--screen-from", default="", help="copy screening from this JSON (a previous run on the same instance) and run only the focus")
    ap.add_argument("--out", required=True)
    run(ap.parse_args())
