# -*- coding: utf-8 -*-
"""Baseline: solve the paper's formulation (no aggregate variables, (1)-(9) with Sect. 4 and Sect. 5.1) directly with CP-SAT.
`../2026-09-29_system_pw/baseline.py` adapted to wcg (any tournament). The numbers in each constraint of the formulation (candidate days, matches per day,
round gaps, venue windows, venue loads, host-country fixings) are taken from the instance's "structure".

Differences from 2026 (both equivalent for 2026)
  - candidate days of y for R1 are only the anchoring days of Sect. 5.1 (originally days 1-7 + equalities)
  - (4) "same group, same day" always for R3, and for R2 only when structure.r2_same_day (in past tournaments the 2 R2 matches are on different days)
  - (6) round gaps per team (position) (originally only for match pairs with the same index; equivalent when R2 is on one day by (4))
  - matches per day in R3 is structure.r3_per_day (6 in 2026), in R2 r2_per_day (4 in 2026)
  - venue restrictions per group (Korea / Japan in 2002)
  - the fixings of Sect. 4 are inst.fixed_idx() (host country + fixed of 2030). Fixed days dfix only for host-country matches (S.host_day). For fixed matches only the venue is fixed,
    and the day stays among the candidate days. Load (3) is per venue (S.load_of)

  python baseline.py --instance instances/wc2018.json --tl 7200 --workers 12 --seed 1 --out results/baseline_wc2018.json
"""
import argparse, json, time
from pathlib import Path
from ortools.sat.python import cp_model
from wcg import SCALE, TEAMS_OF, Instance, check_full, cost, sol_to_json


def build(inst):
    S = inst.S; ID = inst.idist; NV = S.nv; Sset = range(NV); host = inst.fixed_idx()     # matches with a fixed venue (host country + fixed)
    teams = {m: tuple(f"{m[0]}{k}" for k in TEAMS_OF[(m[1], m[2])]) for m in S.matches}
    T = [f"{g}{k}" for g in S.groups for k in (1, 2, 3, 4)]
    DR = {m: ([S.r1[m[0]][m[2]]] if m[1] == 1 else (S.d2 if m[1] == 2 else S.d3)) for m in S.matches}   # candidate days per match
    mo = cp_model.CpModel()
    x = {(t, s, r): mo.NewBoolVar(f"x[{t},{s},{r}]") for t in T for s in Sset for r in (1, 2, 3)}
    y = {(m, s, d): mo.NewBoolVar("") for m in S.matches for s in Sset for d in DR[m]}
    for t in T:                                                            # (8)
        for r in (1, 2, 3): mo.AddExactlyOne(x[t, s, r] for s in Sset)
    for g in S.groups:                                                     # strengthening: the 2 teams of the same match share a venue
        for s in Sset:
            for m in S.matches:
                if m[0] != g: continue
                ta, tb = teams[m]; mo.Add(x[ta, s, m[1]] == x[tb, s, m[1]])
    p_vars, p_coefs = [], []                                               # (9) -> Prop. 1 -> product Booleans (one-sided clauses)
    for t in T:
        for ra, rb in ((1, 2), (2, 3)):
            for s1 in Sset:
                for s2 in Sset:
                    if ID[s1][s2] == 0: continue
                    v = mo.NewBoolVar(""); mo.AddBoolOr([x[t, s1, ra].Not(), x[t, s2, rb].Not(), v])
                    p_vars.append(v); p_coefs.append(ID[s1][s2])
    mo.Minimize(cp_model.LinearExpr.WeightedSum(p_vars, p_coefs))
    for m in S.matches:                                                    # (7)
        for s in Sset:
            for t in teams[m]: mo.Add(sum(y[m, s, d] for d in DR[m]) <= x[t, s, m[1]])
    for m in S.matches: mo.AddExactlyOne(y[m, s, d] for s in Sset for d in DR[m])      # (1)
    for d in S.d2:                                                         # (2a) matches per day in R2
        mo.Add(sum(y[m, s, d] for s in Sset for m in S.matches if m[1] == 2) == S.r2_per_day.get(d, 0))
    for d in S.d3:                                                         # (2b) matches per day in R3
        mo.Add(sum(y[m, s, d] for s in Sset for m in S.matches if m[1] == 3) == S.r3_per_day.get(d, 0))
    for s in Sset:                                                         # (3) load per venue
        lo_s, hi_s = S.load_of(s)
        tot = sum(y[m, s, d] for m in S.matches for d in DR[m]); mo.Add(tot >= lo_s); mo.Add(tot <= hi_s)
    for g in S.groups:                                                     # (4) same group, same day (always for R3; for R2 depends on the structure)
        for r in ((2, 3) if S.r2_same_day else (3,)):
            mA, mB = (g, r, 0), (g, r, 1)
            for d in DR[mA]: mo.Add(sum(y[mA, s, d] for s in Sset) == sum(y[mB, s, d] for s in Sset))
    ys = lambda s, d: sum(y[m, s, d] for m in S.matches if d in DR[m])
    for s in Sset:                                                         # (5) venue windows
        for a, L in S.windows_spec: mo.Add(sum(ys(s, d) for d in range(a, a + L)) <= 1)
    for g in S.groups:                                                     # (6a)(6b) round gaps per team (with per-group overrides)
        GAP = {1: S.gap12_g[g], 2: S.gap23_g[g]}
        for pos in (1, 2, 3, 4):
            for r in (1, 2):
                m = (g, r, next(i for i in (0, 1) if pos in TEAMS_OF[(r, i)]))
                nm = (g, r + 1, next(i for i in (0, 1) if pos in TEAMS_OF[(r + 1, i)]))
                lo, hi = GAP[r]
                for d in DR[m]:
                    elig = [dp for dp in DR[nm] if d + lo <= dp <= d + hi]
                    lhs = sum(y[m, s, d] for s in Sset)
                    if elig: mo.Add(lhs <= sum(y[nm, s, dp] for s in Sset for dp in elig))
                    else: mo.Add(lhs == 0)
    for m, sfix in host.items():                                           # Sect. 4 venue fixing (day too for the host country; venue only for fixed)
        dfix = S.host_day.get((m[0], m[1])) if m in S.host_matches else None
        for s in Sset:
            for d in DR[m]:
                mo.Add(y[m, s, d] == (1 if (s == sfix and (dfix is None or d == dfix)) else 0))
    for m in S.matches:                                                    # venue restrictions per group
        al = set(inst.allowed(m))
        for s in Sset:
            if s in al: continue
            for d in DR[m]: mo.Add(y[m, s, d] == 0)
    return mo, x, y, teams, T, DR


class _Traj(cp_model.CpSolverSolutionCallback):
    def __init__(self, t0):
        super().__init__(); self.t0 = t0; self.traj = []
    def on_solution_callback(self):
        self.traj.append((round(time.monotonic() - self.t0, 2), round(self.ObjectiveValue() / SCALE, 1)))


def extract(inst, sv, y, DR):
    S = inst.S; sol = {}; day = {}
    for m in S.matches:
        for s in range(S.nv):
            for d in DR[m]:
                if sv.Value(y[m, s, d]): sol[m] = s; day[m] = d
    return sol, day


def run(a):
    inst = Instance.load(a.instance); t0 = time.monotonic(); S = inst.S
    mo, x, y, teams, T, DR = build(inst)
    sv = cp_model.CpSolver()
    sv.parameters.max_time_in_seconds = a.tl; sv.parameters.num_workers = a.workers; sv.parameters.random_seed = a.seed
    if a.log:
        sv.parameters.log_search_progress = True; sv.parameters.log_to_stdout = False
        fh = open(a.log, "w"); sv.log_callback = lambda s: (fh.write(s + "\n"), fh.flush())
    cb = _Traj(t0); st = sv.Solve(mo, cb)
    res = {"instance": inst.name, "method": "baseline", "tl": a.tl, "workers": a.workers, "seed": a.seed,
           "status": sv.StatusName(st), "seconds": round(time.monotonic() - t0, 1), "trajectory": cb.traj,
           "bound": round(sv.BestObjectiveBound() / SCALE, 1) if st != cp_model.INFEASIBLE else None}
    if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        sol, day = extract(inst, sv, y, DR)
        miles = cost(S, sol, inst.dist)                                    # sum of pair distances = sum of team travel distances
        ok = check_full(inst, sol, S.windows(day))
        res.update({"miles": round(miles, 1), "objective": round(sv.ObjectiveValue() / SCALE, 1), "verified": ok,
                    "sol": sol_to_json(sol), "days": {f"{m[0]}{m[1]}{m[2]}": d for m, d in day.items()}})
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(f"baseline {inst.name}: {res['status']}  best {res.get('miles')}  lower bound {res['bound']}  {res['seconds']}s  verified {res.get('verified')}", flush=True)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--instance", required=True); ap.add_argument("--tl", type=float, default=7200)
    ap.add_argument("--workers", type=int, default=12); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", required=True); ap.add_argument("--log", default=None)
    run(ap.parse_args())
