# -*- coding: utf-8 -*-
"""Baseline (Gurobi version): solve the paper's formulation as a MIQP with Gurobi, as in the official implementation. `../2026-10-04_past_cups/baseline_grb.py` adapted to the 2030 problem (fixed matches, per-venue loads, per-group gaps) (handled the same way as the CP-SAT baseline.py).
Same formulation as the official implementation (`../2026-08-06_monolithic/mip_4h.py`): the objective is x·x, (9) made quadratic by Prop. 1; (8) is not added; a strengthening constraint equates x of the 2 teams of the same match.
The numbers in the constraints (candidate days, matches per day, round gaps, venue windows, venue loads, host-country fixings, venue countries) are taken from "structure", as in the CP-SAT baseline.py.
The license is WLS (gurobi.lic given by GRB_LICENSE_FILE; the node must reach the internet). On the cluster, the gurobipy wheel is unpacked onto PYTHONPATH.

So that it can be stopped midway: each time the best solution improves, --out is rewritten (status "RUNNING"); a STOP file in the same place as --out cuts it off.

  ../../.venv/bin/python baseline_grb.py --instance instances/wc2018.json --tl 7200 --out results/grb/baseline_grb_wc2018.json
"""
import argparse, json, os, time
from pathlib import Path
import gurobipy as gp
from gurobipy import GRB, quicksum
from wcg import TEAMS_OF, Instance, check_full, cost, sol_to_json


def build(inst, mo):
    S = inst.S; L = inst.dist; NV = S.nv; Sset = range(NV); host = inst.fixed_idx()     # matches with a fixed venue (host country + fixed of 2030)
    teams = {m: tuple(f"{m[0]}{k}" for k in TEAMS_OF[(m[1], m[2])]) for m in S.matches}
    T = [f"{g}{k}" for g in S.groups for k in (1, 2, 3, 4)]
    DR = {m: ([S.r1[m[0]][m[2]]] if m[1] == 1 else (S.d2 if m[1] == 2 else S.d3)) for m in S.matches}
    x = mo.addVars(T, Sset, (1, 2, 3), vtype=GRB.BINARY, name="x")
    y = mo.addVars([(m, s, d) for m in S.matches for s in Sset for d in DR[m]], vtype=GRB.BINARY, name="y")
    for m in S.matches:                                                    # strengthening: the 2 teams of the same match share a venue
        ta, tb = teams[m]
        for s in Sset: mo.addConstr(x[ta, s, m[1]] == x[tb, s, m[1]])
    mo.setObjective(quicksum(L[s1][s2] * x[t, s1, ra] * x[t, s2, rb]      # (9) -> Prop. 1 (quadratic)
                             for t in T for ra, rb in ((1, 2), (2, 3)) for s1 in Sset for s2 in Sset if L[s1][s2] > 0), GRB.MINIMIZE)
    for m in S.matches:                                                    # (7)
        for s in Sset:
            for t in teams[m]: mo.addConstr(quicksum(y[m, s, d] for d in DR[m]) <= x[t, s, m[1]])
    for m in S.matches: mo.addConstr(quicksum(y[m, s, d] for s in Sset for d in DR[m]) == 1)   # (1)
    for d in S.d2:                                                         # (2a)
        mo.addConstr(quicksum(y[m, s, d] for s in Sset for m in S.matches if m[1] == 2) == S.r2_per_day.get(d, 0))
    for d in S.d3:                                                         # (2b)
        mo.addConstr(quicksum(y[m, s, d] for s in Sset for m in S.matches if m[1] == 3) == S.r3_per_day.get(d, 0))
    for s in Sset:                                                         # (3) load per venue
        lo_s, hi_s = S.load_of(s)
        tot = quicksum(y[m, s, d] for m in S.matches for d in DR[m]); mo.addConstr(tot >= lo_s); mo.addConstr(tot <= hi_s)
    for g in S.groups:                                                     # (4) same group, same day (always for R3; for R2 depends on the structure)
        for r in ((2, 3) if S.r2_same_day else (3,)):
            mA, mB = (g, r, 0), (g, r, 1)
            for d in DR[mA]: mo.addConstr(quicksum(y[mA, s, d] for s in Sset) == quicksum(y[mB, s, d] for s in Sset))
    ys = lambda s, d: quicksum(y[m, s, d] for m in S.matches if d in DR[m])
    for s in Sset:                                                         # (5) venue windows
        for a, Lw in S.windows_spec: mo.addConstr(quicksum(ys(s, d) for d in range(a, a + Lw)) <= 1)
    for g in S.groups:                                                     # (6a)(6b) round gaps per team (with per-group overrides)
        GAP = {1: S.gap12_g[g], 2: S.gap23_g[g]}
        for pos in (1, 2, 3, 4):
            for r in (1, 2):
                m = (g, r, next(i for i in (0, 1) if pos in TEAMS_OF[(r, i)]))
                nm = (g, r + 1, next(i for i in (0, 1) if pos in TEAMS_OF[(r + 1, i)]))
                lo, hi = GAP[r]
                for d in DR[m]:
                    elig = [dp for dp in DR[nm] if d + lo <= dp <= d + hi]
                    lhs = quicksum(y[m, s, d] for s in Sset)
                    if elig: mo.addConstr(lhs <= quicksum(y[nm, s, dp] for s in Sset for dp in elig))
                    else: mo.addConstr(lhs == 0)
    for m, sfix in host.items():                                           # Sect. 4 venue fixing (day too for the host country; venue only for fixed)
        dfix = S.host_day.get((m[0], m[1])) if m in S.host_matches else None
        for s in Sset:
            for d in DR[m]:
                v = y[m, s, d]
                if s == sfix and (dfix is None or d == dfix): v.LB = 1.0
                else: v.UB = 0.0
    for m in S.matches:                                                    # venue restrictions per group
        al = set(inst.allowed(m))
        for s in Sset:
            if s in al: continue
            for d in DR[m]: y[m, s, d].UB = 0.0
    return x, y, DR


def extract(inst, y, DR, val):
    sol = {}; day = {}
    for m in inst.S.matches:
        for s in range(inst.S.nv):
            for d in DR[m]:
                if val[y[m, s, d]] > 0.5: sol[m] = s; day[m] = d
    return sol, day


def run(a):
    inst = Instance.load(a.instance); S = inst.S; t0 = time.monotonic()
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    stop = Path(a.stop_file) if a.stop_file else out.parent / "STOP"
    env = gp.Env(params={"LogFile": a.log or "", "LogToConsole": 0}) if a.log else gp.Env(params={"LogToConsole": 0})
    mo = gp.Model(f"grb_{inst.name}", env=env)
    x, y, DR = build(inst, mo)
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
            if now - last_bound[1] >= 60:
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
        sol, day = extract(inst, y, DR, {v: v.X for v in y.values()})
        miles = cost(S, sol, inst.dist); ok = check_full(inst, sol, S.windows(day))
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
