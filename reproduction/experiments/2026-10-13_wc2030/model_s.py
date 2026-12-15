# -*- coding: utf-8 -*-
"""The S configuration of the lower level (venue assignment with the day schedule fixed). `../2026-09-29_system_pw/model_s.py` adapted to wcg (any tournament).

Venue-number model: channel v_m (venue number) with u_ms (0-1); windows (5) as AllDifferent; load (3) (per venue); venue fixing Sect. 4
(host country + fixed of 2030; inst.fixed_idx()); per-group venue restrictions; fix-host preprocessing; symmetry (v0 < v1 for the 2 matches of the same round (when neither
is fixed); ordering of 2 groups with identical schedules).
Objective: table (per-pair table lookup, for upper bounds) or r1set (one-sided set table, for lower bounds).
On existing instances (without fixed or venue_load) this is the same model as `../2026-10-04_past_cups/model_s.py` (the CpModel protos match; test_regression.py).

  solve_pattern(inst, pattern, tl, workers, seed, enc="table") -> dict
"""
import math, time
from ortools.sat.python import cp_model
from wcg import SCALE, cost, integer_cost, check_full, sol_to_json


def canon_hint(S, sol, swaps, host, day):
    """Reorder the hint to match the symmetry ordering (the objective value is unchanged). The 2 matches of the same round are swapped only when on the same day"""
    sol = dict(sol)
    for a, b in swaps:
        if min(sol[(a, 1, 0)], sol[(a, 1, 1)]) > min(sol[(b, 1, 0)], sol[(b, 1, 1)]):
            for r in (1, 2, 3):
                for i in (0, 1): sol[(a, r, i)], sol[(b, r, i)] = sol[(b, r, i)], sol[(a, r, i)]
    for g in S.groups:
        for r in (1, 2, 3):
            if (g, r, 0) in host or (g, r, 1) in host or day[(g, r, 0)] != day[(g, r, 1)]: continue
            if sol[(g, r, 0)] > sol[(g, r, 1)]: sol[(g, r, 0)], sol[(g, r, 1)] = sol[(g, r, 1)], sol[(g, r, 0)]
    return sol


class SModel:
    def __init__(self, inst, pattern, enc="table", ub=None, sym=True, pat=None):
        S = inst.S; NV = S.nv; self.S = S
        self.inst = inst; self.pattern = pattern
        self.pat = pat if pat is not None else S.representatives()[pattern]     # passing pat allows schedules other than the representatives (e.g. the official schedule)
        self.day = S.day_map(self.pat); self.wins = S.windows(self.day)
        host = inst.fixed_idx(); self.host = host; ID = inst.idist         # matches with a fixed venue (host country + fixed)
        mo = cp_model.CpModel(); self.mo = mo
        self.v = {m: mo.NewIntVar(0, NV - 1, f"v{m[0]}{m[1]}{m[2]}") for m in S.matches}
        self.u = {m: [mo.NewBoolVar(f"u{m[0]}{m[1]}{m[2]}_{s}") for s in range(NV)] for m in S.matches}
        for m in S.matches:
            mo.AddExactlyOne(self.u[m])
            mo.Add(self.v[m] == sum(s * self.u[m][s] for s in range(NV)))
        for m in S.matches:                                                   # per-group venue restrictions (none in 2026)
            al = set(inst.allowed(m))
            for s in range(NV):
                if s not in al: mo.Add(self.u[m][s] == 0)
        for m, s in host.items(): mo.Add(self.v[m] == s)                       # §4
        for w in self.wins: mo.AddAllDifferent([self.v[m] for m in w])         # (5)
        for s in range(NV):                                                   # (3) load per venue
            lo_s, hi_s = S.load_of(s)
            tot = sum(self.u[m][s] for m in S.matches); mo.Add(tot >= lo_s); mo.Add(tot <= hi_s)
        for w in self.wins:                                                   # fix-host preprocessing
            hs = [host[m] for m in w if m in host]
            for m in w:
                if m in host: continue
                for s in hs: mo.Add(self.u[m][s] == 0)
        self.swaps = S.swap_groups_of(self.pat) if sym else []
        share = {(m, n) for w in self.wins for m in w for n in w}            # match pairs in the same window (distinct venues)
        if sym:                                                               # symmetry
            for g in S.groups:
                for r in (1, 2, 3):
                    # Swapping the venues of the 2 matches of the same round is a symmetry only when they are on the same day (on different days the windows change, and the same venue is legal)
                    if (g, r, 0) in host or (g, r, 1) in host or self.day[(g, r, 0)] != self.day[(g, r, 1)]: continue
                    mo.Add(self.v[(g, r, 0)] < self.v[(g, r, 1)])
            for g1, g2 in self.swaps:
                m1 = mo.NewIntVar(0, NV - 1, ""); m2 = mo.NewIntVar(0, NV - 1, "")
                mo.AddMinEquality(m1, [self.v[(g1, 1, 0)], self.v[(g1, 1, 1)]])
                mo.AddMinEquality(m2, [self.v[(g2, 1, 0)], self.v[(g2, 1, 1)]])
                mo.Add(m1 < m2)
        hi = max(max(r) for r in ID); terms = []
        if enc == "table":
            tbl = [(i, j, ID[i][j]) for i in range(NV) for j in range(NV)]
            for a, b in S.pairs:
                q = mo.NewIntVar(0, hi, ""); mo.AddAllowedAssignments([self.v[a], self.v[b], q], tbl); terms.append(q)
        elif enc == "r1set":
            for g in S.groups:
                for ra, rb in ((1, 2), (2, 3)):
                    for i in (0, 1):
                        A, B0, B1 = (g, ra, i), (g, rb, 0), (g, rb, 1)
                        sh = (B0, B1) in share; same = self.day[B0] == self.day[B1]
                        if B0 in host: sb = [(host[B0], t) for t in range(NV) if not (sh and t == host[B0])]
                        elif B1 in host: sb = [(s, host[B1]) for s in range(NV) if not (sh and s == host[B1])]
                        elif same and sym: sb = [(s, t) for s in range(NV) for t in range(s + 1, NV)]            # consistent with the ordering v0 < v1
                        else: sb = [(s, t) for s in range(NV) for t in range(NV) if not (sh and s == t)]
                        sa = [host[A]] if A in host else list(range(NV))
                        rows = [(s, t0, t1, ID[s][t0] + ID[s][t1]) for s in sa for t0, t1 in sb]
                        q = mo.NewIntVar(0, 2 * hi, ""); mo.AddAllowedAssignments([self.v[A], self.v[B0], self.v[B1], q], rows); terms.append(q)
        else:
            raise ValueError(enc)
        self.obj = sum(terms); mo.Minimize(self.obj)
        if ub is not None: mo.Add(self.obj <= int(round(ub * SCALE)))

    def set_hint(self, sol):
        self.mo.ClearHints()
        for m in self.S.matches:
            self.mo.AddHint(self.v[m], sol[m])
            for s in range(self.S.nv): self.mo.AddHint(self.u[m][s], int(sol[m] == s))

    def value_sol(self, cb):
        return {m: cb.Value(self.v[m]) for m in self.S.matches}


class _Traj(cp_model.CpSolverSolutionCallback):
    def __init__(self, M, t0):
        super().__init__(); self.M, self.t0 = M, t0; self.traj = []; self.best = None; self.best_int = math.inf
    def on_solution_callback(self):
        sol = self.M.value_sol(self); c = integer_cost(self.M.S, sol, self.M.inst.idist)
        if c < self.best_int and check_full(self.M.inst, sol, self.M.wins):
            self.best, self.best_int = sol, c; self.traj.append((round(time.monotonic() - self.t0, 2), round(c / SCALE, 1)))


def solve_pattern(inst, pattern, tl, workers, seed, enc="table", hint=None, ub=None, logfile=None):
    t0 = time.monotonic()
    M = SModel(inst, pattern, enc=enc, ub=ub)
    if hint is not None: M.set_hint(canon_hint(inst.S, hint, M.swaps, M.host, M.day))
    sv = cp_model.CpSolver()
    sv.parameters.max_time_in_seconds = tl; sv.parameters.num_workers = workers; sv.parameters.random_seed = seed
    if logfile:
        sv.parameters.log_search_progress = True; sv.parameters.log_to_stdout = False
        fh = open(logfile, "w"); sv.log_callback = lambda s: (fh.write(s + "\n"), fh.flush())
    cb = _Traj(M, t0)
    st = sv.Solve(M.mo, cb)
    bound = 0.0 if st == cp_model.INFEASIBLE else sv.BestObjectiveBound()
    if logfile: fh.close()
    miles = None if cb.best is None else round(cost(inst.S, cb.best, inst.dist), 1)
    status = "OPTIMAL" if (cb.best is not None and bound >= cb.best_int - 1e-6) else ("FEASIBLE" if cb.best else sv.StatusName(st))
    return {"pattern": pattern, "seed": seed, "tl": tl, "workers": workers, "enc": enc, "status": status, "miles": miles,
            "objective": None if cb.best is None else round(cb.best_int / SCALE, 1),     # objective in units of 0.1 mile (same definition as trajectory)
            "bound": round(bound / SCALE, 1), "seconds": round(time.monotonic() - t0, 1),
            "time_to_best": cb.traj[-1][0] if cb.traj else None, "trajectory": cb.traj,
            "sol": None if cb.best is None else sol_to_json(cb.best), "sol_raw": cb.best}
