# -*- coding: utf-8 -*-
"""The S configuration of the lower level (venue assignment with the day schedule fixed), made instance-aware (a port of `../2026-09-24/cegar_test/v2.py`).

Venue-number model: channel v_m (venue number) with u_ms (0-1); windows (5a)(5b) as AllDifferent; load (3); host-country fixing Sect. 4;
fix-host preprocessing; symmetry (v0 < v1 for the 2 matches of the same round; ordering of 2 groups with identical schedules).
Objective: table (per-pair table lookup, for upper bounds) or r1set (one-sided set table, for lower bounds).

  solve_pattern(inst, pattern, tl, workers, seed, enc="table") -> dict
"""
import math, time
from collections import Counter
from ortools.sat.python import cp_model
from wc import (MATCHES, PAIRS, GROUPS, R1, NV, SCALE, HOST_G, day_map, windows, representatives,
                swap_groups_of, cost, integer_cost, check_full, sol_to_json)


def canon_hint(sol, swaps, host):
    """Reorder the hint to match the symmetry ordering (the objective value is unchanged)"""
    sol = dict(sol)
    for a, b in swaps:
        if min(sol[(a, 1, 0)], sol[(a, 1, 1)]) > min(sol[(b, 1, 0)], sol[(b, 1, 1)]):
            for r in (1, 2, 3):
                for i in (0, 1): sol[(a, r, i)], sol[(b, r, i)] = sol[(b, r, i)], sol[(a, r, i)]
    for g in GROUPS:
        for r in (1, 2, 3):
            if (g, r, 0) in host: continue
            if sol[(g, r, 0)] > sol[(g, r, 1)]: sol[(g, r, 0)], sol[(g, r, 1)] = sol[(g, r, 1)], sol[(g, r, 0)]
    return sol


class SModel:
    def __init__(self, inst, pattern, enc="table", ub=None, sym=True):
        self.inst = inst; self.pattern = pattern
        d2, d3 = representatives()[pattern]; self.d2, self.d3 = d2, d3
        self.day = day_map(d2, d3); self.wins = windows(self.day)
        host = inst.host_idx(); self.host = host; ID = inst.idist
        mo = cp_model.CpModel(); self.mo = mo
        self.v = {m: mo.NewIntVar(0, NV - 1, f"v{m[0]}{m[1]}{m[2]}") for m in MATCHES}
        self.u = {m: [mo.NewBoolVar(f"u{m[0]}{m[1]}{m[2]}_{s}") for s in range(NV)] for m in MATCHES}
        for m in MATCHES:
            mo.AddExactlyOne(self.u[m])
            mo.Add(self.v[m] == sum(s * self.u[m][s] for s in range(NV)))
        for m, s in host.items(): mo.Add(self.v[m] == s)                       # §4
        for w in self.wins: mo.AddAllDifferent([self.v[m] for m in w])         # (5a)(5b)
        for s in range(NV):                                                   # (3)
            tot = sum(self.u[m][s] for m in MATCHES); mo.Add(tot >= 3); mo.Add(tot <= 5)
        for w in self.wins:                                                   # fix-host preprocessing
            hs = [host[m] for m in w if m in host]
            for m in w:
                if m in host: continue
                for s in hs: mo.Add(self.u[m][s] == 0)
        self.swaps = swap_groups_of(d2, d3) if sym else []
        if sym:                                                               # symmetry
            for g in GROUPS:
                for r in (1, 2, 3):
                    if (g, r, 0) in host: continue
                    mo.Add(self.v[(g, r, 0)] < self.v[(g, r, 1)])
            for g1, g2 in self.swaps:
                m1 = mo.NewIntVar(0, NV - 1, ""); m2 = mo.NewIntVar(0, NV - 1, "")
                mo.AddMinEquality(m1, [self.v[(g1, 1, 0)], self.v[(g1, 1, 1)]])
                mo.AddMinEquality(m2, [self.v[(g2, 1, 0)], self.v[(g2, 1, 1)]])
                mo.Add(m1 < m2)
        hi = max(max(r) for r in ID); terms = []
        if enc == "table":
            tbl = [(i, j, ID[i][j]) for i in range(NV) for j in range(NV)]
            for a, b in PAIRS:
                q = mo.NewIntVar(0, hi, ""); mo.AddAllowedAssignments([self.v[a], self.v[b], q], tbl); terms.append(q)
        elif enc == "r1set":
            for g in GROUPS:
                for ra, rb in ((1, 2), (2, 3)):
                    for i in (0, 1):
                        A, B0, B1 = (g, ra, i), (g, rb, 0), (g, rb, 1)
                        sb = [(host[B0], t) for t in range(NV) if t != host[B0]] if B0 in host else \
                             [(s, t) for s in range(NV) for t in range(s + 1, NV)]
                        sa = [host[A]] if A in host else list(range(NV))
                        rows = [(s, t0, t1, ID[s][t0] + ID[s][t1]) for s in sa for t0, t1 in sb]
                        q = mo.NewIntVar(0, 2 * hi, ""); mo.AddAllowedAssignments([self.v[A], self.v[B0], self.v[B1], q], rows); terms.append(q)
        else:
            raise ValueError(enc)
        self.obj = sum(terms); mo.Minimize(self.obj)
        if ub is not None: mo.Add(self.obj <= int(round(ub * SCALE)))

    def set_hint(self, sol):
        self.mo.ClearHints()
        for m in MATCHES:
            self.mo.AddHint(self.v[m], sol[m])
            for s in range(NV): self.mo.AddHint(self.u[m][s], int(sol[m] == s))

    def value_sol(self, cb):
        return {m: cb.Value(self.v[m]) for m in MATCHES}


class _Traj(cp_model.CpSolverSolutionCallback):
    def __init__(self, M, t0):
        super().__init__(); self.M, self.t0 = M, t0; self.traj = []; self.best = None; self.best_int = math.inf
    def on_solution_callback(self):
        sol = self.M.value_sol(self); c = integer_cost(sol, self.M.inst.idist)
        if c < self.best_int and check_full(sol, self.M.wins, self.M.host):
            self.best, self.best_int = sol, c; self.traj.append((round(time.monotonic() - self.t0, 2), round(c / SCALE, 1)))


def solve_pattern(inst, pattern, tl, workers, seed, enc="table", hint=None, ub=None, logfile=None):
    t0 = time.monotonic()
    M = SModel(inst, pattern, enc=enc, ub=ub)
    if hint is not None: M.set_hint(canon_hint(hint, M.swaps, M.host))
    sv = cp_model.CpSolver()
    sv.parameters.max_time_in_seconds = tl; sv.parameters.num_workers = workers; sv.parameters.random_seed = seed
    if logfile:
        sv.parameters.log_search_progress = True; sv.parameters.log_to_stdout = False
        fh = open(logfile, "w"); sv.log_callback = lambda s: (fh.write(s + "\n"), fh.flush())
    cb = _Traj(M, t0)
    st = sv.Solve(M.mo, cb)
    bound = 0.0 if st == cp_model.INFEASIBLE else sv.BestObjectiveBound()
    if logfile: fh.close()
    miles = None if cb.best is None else round(cost(cb.best, inst.dist), 1)
    status = "OPTIMAL" if (cb.best is not None and bound >= cb.best_int - 1e-6) else ("FEASIBLE" if cb.best else sv.StatusName(st))
    return {"pattern": pattern, "seed": seed, "tl": tl, "workers": workers, "enc": enc, "status": status, "miles": miles,
            "bound": round(bound / SCALE, 1), "seconds": round(time.monotonic() - t0, 1),
            "time_to_best": cb.traj[-1][0] if cb.traj else None, "trajectory": cb.traj,
            "sol": None if cb.best is None else sol_to_json(cb.best), "sol_raw": cb.best}
