# -*- coding: utf-8 -*-
"""Shared parts for solving the lower level (venue assignment with a fixed day schedule) while varying CP-SAT parameters, the model, and partial fixing.

  run_s(inst, p, tl, workers, seed, params=..., ignore=..., model="table"|"nosym"|"group", fix=..., hint=...)
    -> a dict of the same shape as solve_pattern (../2026-10-13_wc2030/model_s.py) (objective / miles / bound / trajectory / sol_raw ...)
  run_portfolio(inst_path, p, tl, procs, workers, seeds, params)
    -> runs procs independent processes at once and returns them as one run whose trajectory is merged by time (configuration C)
  GroupModel: a model whose objective is written with product Booleans over "venue set per group x round" (group-level variables suggested by the supervisor, M1)

The existing code (wcg, model_s) is only read, never edited.
"""
import math, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WC = HERE / ".." / "2026-10-13_wc2030"
sys.path.insert(0, str(WC))
from ortools.sat.python import cp_model                                    # noqa: E402
from wcg import Instance, cost, integer_cost, check_full, sol_to_json      # noqa: E402
from model_s import SModel, _Traj, canon_hint                              # noqa: E402

INST_DIR = WC / "instances"

# configuration B: restrict full (complete search) to the two workers max_lp and quick_restart_no_lp, and give the freed slots to LNS
IGNORE_B = ["core", "default_lp", "no_lp", "quick_restart", "reduced_costs"]
CONFIGS = {
    "A": dict(params={}, ignore=[]),                                          # default (control)
    "B": dict(params={"num_full_subsolvers": 2}, ignore=IGNORE_B),            # LNS-heavy
    "C": dict(procs=5, workers=2, params={"use_lns_only": True}, ignore=[]),  # 5 processes x 2 workers, LNS only
}


class GroupModel:
    """Keeps the skeleton of the S model (v, u, window AllDifferent, load, fixing, venue restrictions, fix-host, symmetry) as is, and writes only the objective
    with w[g,r,s] = u[(g,r,0)][s] + u[(g,r,1)][s] (group g uses venue s in round r, 0/1) and
    the product p[g,r,s,t] = w[g,r,s]*w[g,r+1,t]. p is determined by the two equalities sum_t p[s,.] = 2 w_s and sum_s p[.,t] = 2 w_t
    (for each (g,r), w has exactly two 1s, so the 1s are confined to a 2x2 submatrix). Cost = sum ID[s][t]*p.
    SModel.__init__ builds the objective as well, so the skeleton was copied from model_s.py (same content)."""

    def __init__(self, inst, pattern, sym=True):
        S = inst.S; NV = S.nv; self.S = S; self.inst = inst; self.pattern = pattern
        self.pat = S.representatives()[pattern]
        self.day = S.day_map(self.pat); self.wins = S.windows(self.day)
        host = inst.fixed_idx(); self.host = host; ID = inst.idist
        mo = cp_model.CpModel(); self.mo = mo
        self.v = {m: mo.NewIntVar(0, NV - 1, f"v{m[0]}{m[1]}{m[2]}") for m in S.matches}
        self.u = {m: [mo.NewBoolVar(f"u{m[0]}{m[1]}{m[2]}_{s}") for s in range(NV)] for m in S.matches}
        for m in S.matches:
            mo.AddExactlyOne(self.u[m])
            mo.Add(self.v[m] == sum(s * self.u[m][s] for s in range(NV)))
        for m in S.matches:
            al = set(inst.allowed(m))
            for s in range(NV):
                if s not in al: mo.Add(self.u[m][s] == 0)
        for m, s in host.items(): mo.Add(self.v[m] == s)
        for w in self.wins: mo.AddAllDifferent([self.v[m] for m in w])
        for s in range(NV):
            lo_s, hi_s = S.load_of(s)
            tot = sum(self.u[m][s] for m in S.matches); mo.Add(tot >= lo_s); mo.Add(tot <= hi_s)
        for w in self.wins:
            hs = [host[m] for m in w if m in host]
            for m in w:
                if m in host: continue
                for s in hs: mo.Add(self.u[m][s] == 0)
        self.swaps = S.swap_groups_of(self.pat) if sym else []
        share = {(m, n) for w in self.wins for m in w for n in w}
        if sym:
            for g in S.groups:
                for r in (1, 2, 3):
                    if (g, r, 0) in host or (g, r, 1) in host or self.day[(g, r, 0)] != self.day[(g, r, 1)]: continue
                    mo.Add(self.v[(g, r, 0)] < self.v[(g, r, 1)])
            for g1, g2 in self.swaps:
                m1 = mo.NewIntVar(0, NV - 1, ""); m2 = mo.NewIntVar(0, NV - 1, "")
                mo.AddMinEquality(m1, [self.v[(g1, 1, 0)], self.v[(g1, 1, 1)]])
                mo.AddMinEquality(m2, [self.v[(g2, 1, 0)], self.v[(g2, 1, 1)]])
                mo.Add(m1 < m2)
        # assumption for w in {0,1}: two matches of the same group in the same round cannot use the same venue (they share a window, or their allowed venues
        # do not overlap; in 2030, R1 of D, E, F uses the fixed South American venues, which do not overlap with Europe/Africa)
        al = {m: set(inst.allowed(m)) for m in S.matches}
        for g in S.groups:
            for r in (1, 2, 3):
                a, b = (g, r, 0), (g, r, 1)
                ok = (a, b) in share or not (al[a] & al[b])
                if not ok: raise ValueError(f"GroupModel assumption violated: {a} {b} can use the same venue")
        coefs, terms = [], []
        for g in S.groups:
            for r in (1, 2):
                A0, A1, B0, B1 = (g, r, 0), (g, r, 1), (g, r + 1, 0), (g, r + 1, 1)
                ss = sorted(al[A0] | al[A1]); ts = sorted(al[B0] | al[B1])
                ws = {s: self.u[A0][s] + self.u[A1][s] for s in ss}
                wt = {t: self.u[B0][t] + self.u[B1][t] for t in ts}
                P = {(s, t): mo.NewBoolVar("") for s in ss for t in ts}
                for s in ss: mo.Add(sum(P[(s, t)] for t in ts) == 2 * ws[s])
                for t in ts: mo.Add(sum(P[(s, t)] for s in ss) == 2 * wt[t])
                for (s, t), pv in P.items():
                    if ID[s][t] > 0: terms.append(pv); coefs.append(ID[s][t])
        self.obj = cp_model.LinearExpr.WeightedSum(terms, coefs); mo.Minimize(self.obj)

    def set_hint(self, sol):
        self.mo.ClearHints()
        for m in self.S.matches:
            self.mo.AddHint(self.v[m], sol[m])
            for s in range(self.S.nv): self.mo.AddHint(self.u[m][s], int(sol[m] == s))

    def value_sol(self, cb):
        return {m: cb.Value(self.v[m]) for m in self.S.matches}


def build(inst, p, model="table"):
    if model == "table": return SModel(inst, p, enc="table", sym=True)
    if model == "nosym": return SModel(inst, p, enc="table", sym=False)
    if model == "group": return GroupModel(inst, p, sym=True)
    raise ValueError(model)


def run_s(inst, p, tl, workers, seed, params=None, ignore=(), model="table", fix=None, hint=None, logfile=None):
    """Same as solve_pattern, except that CP-SAT parameters (params / ignore), the model type, and a partial fixing fix of matches can be passed"""
    t0 = time.monotonic()
    M = build(inst, p, model)
    if fix:
        for m, s in fix.items(): M.mo.Add(M.v[m] == s)
    if hint is not None:
        M.set_hint(canon_hint(inst.S, hint, M.swaps, M.host, M.day) if M.swaps or model != "nosym" else hint)
    sv = cp_model.CpSolver()
    sv.parameters.max_time_in_seconds = tl                                   # same as solve_pattern (model-building time not included)
    sv.parameters.num_workers = workers; sv.parameters.random_seed = seed
    for k, v in (params or {}).items(): setattr(sv.parameters, k, v)
    if ignore: sv.parameters.ignore_subsolvers.extend(ignore)
    fh = None
    if logfile:
        sv.parameters.log_search_progress = True; sv.parameters.log_to_stdout = False
        fh = open(logfile, "w"); sv.log_callback = lambda s: (fh.write(s + "\n"), fh.flush())
    cb = _Traj(M, t0)
    st = sv.Solve(M.mo, cb)
    if fh: fh.close()
    bound = 0.0 if st == cp_model.INFEASIBLE else sv.BestObjectiveBound()
    miles = None if cb.best is None else round(cost(inst.S, cb.best, inst.dist), 1)
    status = "OPTIMAL" if (cb.best is not None and bound >= cb.best_int - 1e-6) else ("FEASIBLE" if cb.best else sv.StatusName(st))
    return {"pattern": p, "seed": seed, "tl": tl, "workers": workers, "model": model, "status": status, "solver_status": sv.StatusName(st),
            "miles": miles, "objective": None if cb.best is None else round(cb.best_int / 10, 1),
            "bound": round(bound / 10, 1), "seconds": round(time.monotonic() - t0, 1),
            "time_to_best": cb.traj[-1][0] if cb.traj else None, "trajectory": cb.traj,
            "sol": None if cb.best is None else sol_to_json(cb.best), "sol_raw": cb.best}


def _child(args):
    inst_path, p, tl, workers, seed, params, model = args
    inst = Instance.load(inst_path)
    r = run_s(inst, p, tl, workers, seed, params=params, model=model)
    r.pop("sol_raw", None)
    return r


def run_portfolio(inst_path, p, tl, procs, workers, seeds, params, model="table"):
    """Launch procs runs at once (spawn). Returns a dict for one run: trajectory is the running min of the improvements of all runs in time order"""
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    t0 = time.monotonic()
    with ProcessPoolExecutor(procs, mp_context=mp.get_context("spawn")) as ex:
        rs = list(ex.map(_child, [(str(inst_path), p, tl, workers, s, params, model) for s in seeds]))
    ev = sorted((t, v) for r in rs for t, v in r["trajectory"])
    traj, best = [], math.inf
    for t, v in ev:
        if v < best - 1e-9: best = v; traj.append((t, v))
    win = min((r for r in rs if r["objective"] is not None), key=lambda r: r["objective"], default=None)
    return {"pattern": p, "seed": list(seeds), "tl": tl, "workers": workers, "procs": procs, "model": model,
            "status": None if win is None else win["status"], "miles": None if win is None else win["miles"],
            "objective": None if win is None else win["objective"], "bound": max(r["bound"] for r in rs),
            "seconds": round(time.monotonic() - t0, 1), "time_to_best": traj[-1][0] if traj else None, "trajectory": traj,
            "sol": None if win is None else win["sol"], "members": [{k: r[k] for k in ("seed", "objective", "time_to_best", "bound")} for r in rs]}


def value_at(traj, t):
    """Best value in trajectory up to time t (None if none)"""
    v = None
    for tt, mm in traj:
        if tt <= t: v = mm
    return v
