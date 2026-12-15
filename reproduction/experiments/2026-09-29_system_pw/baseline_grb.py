# -*- coding: utf-8 -*-
"""Baseline (Gurobi version): solve the paper's formulation as a MIQP with Gurobi, as in the official implementation.
`../2026-08-06_monolithic/mip_4h.py` (official version) made instance-aware; instead of Excel output, the trajectory of the best solution (time x objective) is saved to JSON.
Same formulation as mip_4h.py: the objective is x·x, (9) made quadratic by Prop. 1; (8) is not added (as in the official implementation); a strengthening constraint equates x of the 2 teams of the same match.
Differences from the CP-SAT baseline.py: whether (8) is present and how the objective is written (here the quadratic expression is passed to Gurobi as is).

So that it can be stopped midway:
  - each time the best solution improves, the JSON at --out is rewritten (status is "RUNNING")
  - placing a STOP file in the same place as --out (default results/grb/STOP) cuts off at the next callback, writes the JSON, and exits
  - Ctrl-C (SIGINT) also makes Gurobi stop; the JSON is written and it exits

  ../../.venv/bin/python baseline_grb.py --instance instances/real.json --tl 7200 --out results/grb/baseline_grb_real.json
"""
import argparse, json, os, time
from pathlib import Path
import gurobipy as gp
from gurobipy import GRB, quicksum
from wc import (MATCHES, GROUPS, R1, D2, D3, NV, TEAMS_OF, HOST_DAY, Instance, day_map, windows, check_full,
                cost, sol_to_json)

DAYS = list(range(1, 18)); D1 = list(range(1, 8)); DR = {1: D1, 2: D2, 3: D3}
D1_EXC = {1, 2}; PARTNER_SKIP = {1, 2, 3}


def build(inst, mo):
    L = inst.dist; S = range(NV); host = inst.host_idx()
    teams = {m: tuple(f"{m[0]}{k}" for k in TEAMS_OF[(m[1], m[2])]) for m in MATCHES}
    T = [f"{g}{k}" for g in GROUPS for k in (1, 2, 3, 4)]
    x = mo.addVars(T, S, (1, 2, 3), vtype=GRB.BINARY, name="x")
    y = mo.addVars([(m, s, d) for m in MATCHES for s in S for d in DR[m[1]]], vtype=GRB.BINARY, name="y")
    for g in GROUPS:                                                       # strengthening: the 2 teams of the same match share a venue
        for m in MATCHES:
            if m[0] != g: continue
            ta, tb = teams[m]
            for s in S: mo.addConstr(x[ta, s, m[1]] == x[tb, s, m[1]])
    mo.setObjective(quicksum(L[s1][s2] * x[t, s1, ra] * x[t, s2, rb]      # (9) -> Prop. 1 (quadratic)
                             for t in T for ra, rb in ((1, 2), (2, 3)) for s1 in S for s2 in S if L[s1][s2] > 0), GRB.MINIMIZE)
    for m in MATCHES:                                                      # (7)
        for s in S:
            for t in teams[m]: mo.addConstr(quicksum(y[m, s, d] for d in DR[m[1]]) <= x[t, s, m[1]])
    for m in MATCHES: mo.addConstr(quicksum(y[m, s, d] for s in S for d in DR[m[1]]) == 1)   # (1)
    for r in (1, 2):                                                       # (2a)
        for d in DR[r]:
            if d not in D1_EXC: mo.addConstr(quicksum(y[m, s, d] for s in S for m in MATCHES if m[1] == r) == 4)
    for d in D3: mo.addConstr(quicksum(y[m, s, d] for s in S for m in MATCHES if m[1] == 3) == 6)   # (2b)
    for s in S:                                                            # (3)
        tot = quicksum(y[m, s, d] for m in MATCHES for d in DR[m[1]]); mo.addConstr(tot >= 3); mo.addConstr(tot <= 5)
    for g in GROUPS:                                                       # (4)
        for r in (1, 2, 3):
            mA, mB = (g, r, 0), (g, r, 1)
            for d in DR[r]:
                if d in PARTNER_SKIP: continue
                mo.addConstr(quicksum(y[mA, s, d] for s in S) == quicksum(y[mB, s, d] for s in S))
    ys = lambda s, d: quicksum(y[m, s, d] for m in MATCHES if d in DR[m[1]])
    for s in S:
        for i in range(1, 17): mo.addConstr(ys(s, i) + ys(s, i + 1) <= 1)                  # (5b) i = 1..16
        for i in range(1, 14): mo.addConstr(ys(s, i) + ys(s, i + 1) + ys(s, i + 2) <= 1)   # (5a)
    GMIN, GMAX = {1: 5, 2: 4}, {1: 7, 2: 6}
    for g in GROUPS:                                                       # (6a)(6b)
        for i in (0, 1):
            for r in (1, 2):
                m, nm = (g, r, i), (g, r + 1, i)
                for d in DR[r]:
                    elig = [dp for dp in DR[r + 1] if d + GMIN[r] <= dp <= d + GMAX[r]]
                    lhs = quicksum(y[m, s, d] for s in S)
                    if elig: mo.addConstr(lhs <= quicksum(y[nm, s, dp] for s in S for dp in elig))
                    else: mo.addConstr(lhs == 0)
    for g in GROUPS:                                                       # Sect. 5.1 R1 day anchoring
        for i in (0, 1): mo.addConstr(quicksum(y[(g, 1, i), s, R1[g][i]] for s in S) == 1)
    for m, sfix in host.items():                                           # Sect. 4 host-country venue and day fixing
        dfix = HOST_DAY[(m[0], m[1])]
        for s in S:
            for d in DR[m[1]]:
                v = y[m, s, d]
                if s == sfix and d == dfix: v.LB = 1.0
                else: v.UB = 0.0
    return x, y


def extract(inst, y, val):
    sol = {}; day = {}
    for m in MATCHES:
        for s in range(NV):
            for d in DR[m[1]]:
                if val[y[m, s, d]] > 0.5: sol[m] = s; day[m] = d
    return sol, day


def run(a):
    inst = Instance.load(a.instance); t0 = time.monotonic()
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    stop = Path(a.stop_file) if a.stop_file else out.parent / "STOP"
    env = gp.Env(params={"LogFile": a.log or "", "LogToConsole": 0}) if a.log else gp.Env(params={"LogToConsole": 0})
    mo = gp.Model(f"grb_{inst.name}", env=env)
    x, y = build(inst, mo)
    mo.Params.TimeLimit = a.tl; mo.Params.Seed = a.seed
    if a.threads: mo.Params.Threads = a.threads
    res = {"instance": inst.name, "method": "baseline_grb", "tl": a.tl, "threads": a.threads or "auto", "seed": a.seed,
           "status": "RUNNING", "seconds": None, "trajectory": [], "bound": None, "bound_trajectory": []}

    def dump():
        tmp = out.with_suffix(".tmp"); tmp.write_text(json.dumps(res, ensure_ascii=False, indent=1)); os.replace(tmp, out)

    last_bound = [None, 0.0]

    def cb(model, where):
        if where == GRB.Callback.MIPSOL:
            t = round(time.monotonic() - t0, 2); obj = model.cbGet(GRB.Callback.MIPSOL_OBJ)
            if not res["trajectory"] or obj < res["trajectory"][-1][1] - 1e-6:
                res["trajectory"].append((t, round(obj, 1))); res["seconds"] = t; dump()
                print(f"  {inst.name} {t:8.1f}s  best {obj:,.1f}", flush=True)
        elif where == GRB.Callback.MIP:
            now = time.monotonic() - t0
            if now - last_bound[1] >= 60:                                  # record the lower bound and check STOP every minute
                bd = model.cbGet(GRB.Callback.MIP_OBJBND); last_bound[1] = now
                res["bound_trajectory"].append((round(now, 1), round(bd, 1))); dump()
            if stop.exists():
                print(f"  {inst.name}: detected {stop} -> stopping", flush=True); model.terminate()

    dump()
    print(f"baseline_grb {inst.name}: start ({a.tl:.0f} s, threads {a.threads or 'auto'})", flush=True)
    mo.optimize(cb)
    res["status"] = {GRB.OPTIMAL: "OPTIMAL", GRB.TIME_LIMIT: "TIME_LIMIT", GRB.INTERRUPTED: "INTERRUPTED",
                     GRB.INFEASIBLE: "INFEASIBLE"}.get(mo.Status, str(mo.Status))
    res["seconds"] = round(time.monotonic() - t0, 1)
    try: res["bound"] = round(mo.ObjBound, 1)
    except gp.GurobiError: pass
    if mo.SolCount > 0:
        sol, day = extract(inst, y, {v: v.X for v in y.values()})
        miles = cost(sol, inst.dist); ok = check_full(sol, windows(day), inst.host_idx())
        res.update({"miles": round(miles, 1), "objective": round(mo.ObjVal, 1), "verified": ok,
                    "sol": sol_to_json(sol), "days": {f"{m[0]}{m[1]}{m[2]}": d for m, d in day.items()}})
    dump()
    print(f"baseline_grb {inst.name}: {res['status']}  best {res.get('miles')}  lower bound {res['bound']}  {res['seconds']}s  verified {res.get('verified')}", flush=True)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--instance", required=True); ap.add_argument("--tl", type=float, default=7200)
    ap.add_argument("--threads", type=int, default=0, help="0 = leave it to Gurobi (10 on this Mac)")
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--out", required=True)
    ap.add_argument("--log", default=None); ap.add_argument("--stop-file", default=None)
    run(ap.parse_args())
