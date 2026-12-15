# -*- coding: utf-8 -*-
"""Baseline: solve the paper's formulation (no aggregate variables, (1)-(9) with Sect. 4 and Sect. 5.1) directly with CP-SAT.
`../2026-08-06_monolithic/cpsat_4h.py` made instance-aware; instead of Excel output, the trajectory of the best solution (time x objective) is saved to JSON.
Same formulation as cpsat_4h.py ((8) stated explicitly, a strengthening constraint equating x of the 2 teams of the same match, product Booleans of the objective as one-sided clauses).

  python baseline.py --instance instances/real.json --tl 7200 --workers 12 --seed 1 --out results/base_real.json
"""
import argparse, json, math, time
from collections import defaultdict
from pathlib import Path
from ortools.sat.python import cp_model
from wc import (MATCHES, GROUPS, R1, D2, D3, NV, SCALE, TEAMS_OF, HOST_DAY, Instance, day_map, windows, check_full,
                cost, sol_to_json)

DAYS = list(range(1, 18)); D1 = list(range(1, 8)); DR = {1: D1, 2: D2, 3: D3}
D1_EXC = {1, 2}; PARTNER_SKIP = {1, 2, 3}


def build(inst):
    ID = inst.idist; S = range(NV); host = inst.host_idx()
    teams = {m: tuple(f"{m[0]}{k}" for k in TEAMS_OF[(m[1], m[2])]) for m in MATCHES}
    T = [f"{g}{k}" for g in GROUPS for k in (1, 2, 3, 4)]
    mo = cp_model.CpModel()
    x = {(t, s, r): mo.NewBoolVar(f"x[{t},{s},{r}]") for t in T for s in S for r in (1, 2, 3)}
    y = {(m, s, d): mo.NewBoolVar("") for m in MATCHES for s in S for d in DR[m[1]]}
    for t in T:                                                            # (8)
        for r in (1, 2, 3): mo.AddExactlyOne(x[t, s, r] for s in S)
    for g in GROUPS:                                                       # strengthening: the 2 teams of the same match share a venue
        for s in S:
            for m in MATCHES:
                if m[0] != g: continue
                ta, tb = teams[m]; mo.Add(x[ta, s, m[1]] == x[tb, s, m[1]])
    p_vars, p_coefs = [], []                                               # (9) -> Prop. 1 -> product Booleans (one-sided clauses)
    for t in T:
        for ra, rb in ((1, 2), (2, 3)):
            for s1 in S:
                for s2 in S:
                    if ID[s1][s2] == 0: continue
                    v = mo.NewBoolVar(""); mo.AddBoolOr([x[t, s1, ra].Not(), x[t, s2, rb].Not(), v])
                    p_vars.append(v); p_coefs.append(ID[s1][s2])
    mo.Minimize(cp_model.LinearExpr.WeightedSum(p_vars, p_coefs))
    for m in MATCHES:                                                      # (7)
        for s in S:
            for t in teams[m]: mo.Add(sum(y[m, s, d] for d in DR[m[1]]) <= x[t, s, m[1]])
    for m in MATCHES: mo.AddExactlyOne(y[m, s, d] for s in S for d in DR[m[1]])      # (1)
    for r in (1, 2):                                                       # (2a)
        for d in DR[r]:
            if d not in D1_EXC: mo.Add(sum(y[m, s, d] for s in S for m in MATCHES if m[1] == r) == 4)
    for d in D3: mo.Add(sum(y[m, s, d] for s in S for m in MATCHES if m[1] == 3) == 6)   # (2b)
    for s in S:                                                            # (3)
        tot = sum(y[m, s, d] for m in MATCHES for d in DR[m[1]]); mo.Add(tot >= 3); mo.Add(tot <= 5)
    for g in GROUPS:                                                       # (4)
        for r in (1, 2, 3):
            mA, mB = (g, r, 0), (g, r, 1)
            for d in DR[r]:
                if d in PARTNER_SKIP: continue
                mo.Add(sum(y[mA, s, d] for s in S) == sum(y[mB, s, d] for s in S))
    ys = lambda s, d: sum(y[m, s, d] for m in MATCHES if d in DR[m[1]])
    for s in S:
        for i in range(1, 17): mo.Add(ys(s, i) + ys(s, i + 1) <= 1)                      # (5b) i = 1..16
        for i in range(1, 14): mo.Add(ys(s, i) + ys(s, i + 1) + ys(s, i + 2) <= 1)       # (5a)
    GMIN, GMAX = {1: 5, 2: 4}, {1: 7, 2: 6}
    for g in GROUPS:                                                       # (6a)(6b)
        for i in (0, 1):
            for r in (1, 2):
                m, nm = (g, r, i), (g, r + 1, i)
                for d in DR[r]:
                    elig = [dp for dp in DR[r + 1] if d + GMIN[r] <= dp <= d + GMAX[r]]
                    lhs = sum(y[m, s, d] for s in S)
                    if elig: mo.Add(lhs <= sum(y[nm, s, dp] for s in S for dp in elig))
                    else: mo.Add(lhs == 0)
    for g in GROUPS:                                                       # Sect. 5.1 R1 day anchoring
        for i in (0, 1): mo.Add(sum(y[(g, 1, i), s, R1[g][i]] for s in S) == 1)
    for m, sfix in host.items():                                           # Sect. 4 host-country venue and day fixing
        dfix = HOST_DAY[(m[0], m[1])]
        for s in S:
            for d in DR[m[1]]:
                mo.Add(y[m, s, d] == (1 if (s == sfix and d == dfix) else 0))
    return mo, x, y, teams, T


class _Traj(cp_model.CpSolverSolutionCallback):
    def __init__(self, t0):
        super().__init__(); self.t0 = t0; self.traj = []
    def on_solution_callback(self):
        self.traj.append((round(time.monotonic() - self.t0, 2), round(self.ObjectiveValue() / SCALE, 1)))


def run(a):
    inst = Instance.load(a.instance); t0 = time.monotonic()
    mo, x, y, teams, T = build(inst)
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
        sol = {}; day = {}
        for m in MATCHES:
            for s in range(NV):
                for d in DR[m[1]]:
                    if sv.Value(y[m, s, d]): sol[m] = s; day[m] = d
        miles = cost(sol, inst.dist)                                       # distances of the 96 pairs = sum of team travel distances
        wins = windows(day); ok = check_full(sol, wins, inst.host_idx())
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
