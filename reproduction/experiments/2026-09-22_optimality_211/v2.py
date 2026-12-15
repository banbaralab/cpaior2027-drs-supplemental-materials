# -*- coding: utf-8 -*-
"""Improved model for stage 2 (venue assignment) (2026-09-21). Based on v/all/fix-host of cegar.py; improvements are toggled by flags.

Baseline (same as cegar.py --model v --cut all --fix-host):
  ../.venv/bin/python v2.py --pattern 211 --tl 180 --workers 10 --seed 100 --out ../results/improve_211/base

Improvement flags
  --sym {none,all,r1,r23}   break the swap symmetry of the 2 matches of a round by v0 < v1 (except groups with host-country fixed matches)
  --sym-kl                  break symmetry between interchangeable groups with identical schedules (K,L for #211) by ordering min(R1 venue)
  --ub MILES                give an upper bound on the objective in advance
  --hint FILE               use data/best_211_*.json as a hint (reordered to match when used with --sym)
  --free GROUPS             LNS: fix all groups except the given ones to the hint values (e.g. --free DEHK)
  --enc {table,element,pairset,r1set}
                            table: a (va, vb, d) table per pair (baseline)
                            element: d = AddElement(16*va+vb, DIST)
                            pairset: one (va0, va1, vb0, vb1, D4) table per group x round pair (includes v0<v1; looks up the sum of 4 distances directly)
                            r1set:   (va, vb0, vb1, D2) table (set-based on one side only)
  --chan {lin,enc}          channeling between v and u: linear sum (baseline) / explicit encoding v==s ⇔ u[s]
  --redundant-w             add per-window at-most-one (Σ_m u[m][s] ≤ 1) redundantly on top of AllDifferent (= 1 for windows with 16 matches)
  --group-obj               create a partial-sum variable c_g per group, objective = Σ c_g, with a per-group lower bound on c_g
  --no-fix-host             disable the fix-host preprocessing
  --params k=v,k=v          CP-SAT parameters (e.g. linearization_level=2,symmetry_level=3)
  --cegar-load              CEGAR: start without the load constraint (3), add it for violated venues and re-solve (--round-tl sets seconds per iteration)
  --log                     save the CP-SAT search log to <out>/<tag>.cplog
"""
import argparse, json, math, sys, time
from collections import Counter
from itertools import combinations
from pathlib import Path
from ortools.sat.python import cp_model

sys.path.insert(0, str(Path(__file__).resolve().parent / "../lazy_pairs_test"))
from venue_assign import (MATCHES, PAIRS, HOST, DIST, SCALE, NV, VIDX, VENUES, GROUPS, day_map, windows, cost,
                          integer_cost)
from count_days import representatives, R1

IDIST = [[int(round(DIST[i][j] * SCALE)) for j in range(NV)] for i in range(NV)]


def load_hint(path):
    j = json.loads(Path(path).read_text())
    return {m: j["sol"][f"{m[0]}{m[1]}{m[2]}"] for m in MATCHES}


def canon_hint(sol, sym, sym_kl, swap_groups):
    """reorder the hint to match the ordering of --sym / --sym-kl (objective unchanged)"""
    sol = dict(sol)
    rounds = {"none": (), "all": (1, 2, 3), "r1": (1,), "r23": (2, 3)}[sym]
    if sym_kl:
        for a, b in swap_groups:
            if min(sol[(a, 1, 0)], sol[(a, 1, 1)]) > min(sol[(b, 1, 0)], sol[(b, 1, 1)]):
                for r in (1, 2, 3):
                    for i in (0, 1):
                        sol[(a, r, i)], sol[(b, r, i)] = sol[(b, r, i)], sol[(a, r, i)]
    for g in GROUPS:
        for r in rounds:
            if (g, r, 0) in HOST: continue
            if sol[(g, r, 0)] > sol[(g, r, 1)]:
                sol[(g, r, 0)], sol[(g, r, 1)] = sol[(g, r, 1)], sol[(g, r, 0)]
    return sol


class Model:
    def __init__(self, pattern, a):
        d2, d3 = representatives()[pattern]
        self.d2, self.d3 = d2, d3
        self.day = day_map(d2, d3)
        self.wins = windows(self.day)
        self.a = a
        mo = cp_model.CpModel(); self.mo = mo
        self.v = {m: mo.NewIntVar(0, NV - 1, f"v{m[0]}{m[1]}{m[2]}") for m in MATCHES}
        self.u = {m: [mo.NewBoolVar(f"u{m[0]}{m[1]}{m[2]}_{s}") for s in range(NV)] for m in MATCHES}
        for m in MATCHES:
            mo.AddExactlyOne(self.u[m])
            if a.chan == "lin":
                mo.Add(self.v[m] == sum(s * self.u[m][s] for s in range(NV)))
            else:
                for s in range(NV):
                    mo.Add(self.v[m] == s).OnlyEnforceIf(self.u[m][s])
                    mo.Add(self.v[m] != s).OnlyEnforceIf(self.u[m][s].Not())
        for m, name in HOST.items():
            mo.Add(self.v[m] == VIDX[name])
        # (5a)(5b) windows
        for w in self.wins:
            mo.AddAllDifferent([self.v[m] for m in w])
            if a.redundant_w:
                for s in range(NV):
                    e = sum(self.u[m][s] for m in w)
                    if len(w) == NV: mo.Add(e == 1)
                    else: mo.Add(e <= 1)
        # (3) load
        self.load_added = set()
        self.load_tot = {s: sum(self.u[m][s] for m in MATCHES) for s in range(NV)}
        if not a.cegar_load:
            for s in range(NV): self.add_load(s)
        # fix-host preprocessing
        self.fixed_zero = 0
        if not a.no_fix_host:
            for w in self.wins:
                hosts = [(m, VIDX[HOST[m]]) for m in w if m in HOST]
                for m in w:
                    if m in HOST: continue
                    for hm, s in hosts:
                        mo.Add(self.u[m][s] == 0); self.fixed_zero += 1
        # symmetry
        rounds = {"none": (), "all": (1, 2, 3), "r1": (1,), "r23": (2, 3)}[a.sym]
        self.n_sym = 0
        for g in GROUPS:
            for r in rounds:
                if (g, r, 0) in HOST: continue
                mo.Add(self.v[(g, r, 0)] < self.v[(g, r, 1)]); self.n_sym += 1
        self.swap_groups = []
        if a.sym_kl:
            key = {g: (R1[g], d2[g], d3[g]) for g in GROUPS}
            for g1, g2 in combinations(GROUPS, 2):
                if key[g1] == key[g2] and g1 not in HOST_G and g2 not in HOST_G:
                    self.swap_groups.append((g1, g2))
                    m1 = mo.NewIntVar(0, NV - 1, ""); m2 = mo.NewIntVar(0, NV - 1, "")
                    mo.AddMinEquality(m1, [self.v[(g1, 1, 0)], self.v[(g1, 1, 1)]])
                    mo.AddMinEquality(m2, [self.v[(g2, 1, 0)], self.v[(g2, 1, 1)]])
                    mo.Add(m1 < m2); self.n_sym += 1
        # objective
        self.terms = []            # list of (group, IntVar, upper limit)
        self.build_objective()
        if a.group_obj:
            cg = []
            for g in GROUPS:
                ts = [t for gg, t, _ in self.terms if gg == g]
                hi = sum(h for gg, _, h in self.terms if gg == g)
                c = mo.NewIntVar(group_lb(g), hi, f"c{g}"); mo.Add(c == sum(ts)); cg.append(c)
            self.obj = sum(cg)
        else:
            self.obj = sum(t for _, t, _ in self.terms)
        mo.Minimize(self.obj)
        if a.ub is not None:
            mo.Add(self.obj <= int(round(a.ub * SCALE)))

    def add_load(self, s):
        if s in self.load_added: return
        self.load_added.add(s)
        self.mo.Add(self.load_tot[s] >= 3); self.mo.Add(self.load_tot[s] <= 5)

    def build_objective(self):
        mo, a, v = self.mo, self.a, self.v
        hi2 = max(max(r) for r in IDIST)
        if a.enc == "table":
            tbl = [(i, j, IDIST[i][j]) for i in range(NV) for j in range(NV)]
            for (p, q) in PAIRS:
                d = mo.NewIntVar(0, hi2, ""); mo.AddAllowedAssignments([v[p], v[q], d], tbl); self.terms.append((p[0], d, hi2))
        elif a.enc == "element":
            flat = [IDIST[i][j] for i in range(NV) for j in range(NV)]
            for (p, q) in PAIRS:
                d = mo.NewIntVar(0, hi2, ""); idx = mo.NewIntVar(0, NV * NV - 1, "")
                mo.Add(idx == NV * v[p] + v[q]); mo.AddElement(idx, flat, d); self.terms.append((p[0], d, hi2))
        elif a.enc == "pairset":
            for g in GROUPS:
                for ra, rb in ((1, 2), (2, 3)):
                    A0, A1, B0, B1 = (g, ra, 0), (g, ra, 1), (g, rb, 0), (g, rb, 1)
                    sa = [(VIDX[HOST[A0]], t) for t in range(NV) if t != VIDX[HOST[A0]]] if A0 in HOST else \
                         [(s, t) for s in range(NV) for t in range(s + 1, NV)]
                    sb = [(VIDX[HOST[B0]], t) for t in range(NV) if t != VIDX[HOST[B0]]] if B0 in HOST else \
                         [(s, t) for s in range(NV) for t in range(s + 1, NV)]
                    rows = [(s0, s1, t0, t1, IDIST[s0][t0] + IDIST[s0][t1] + IDIST[s1][t0] + IDIST[s1][t1])
                            for s0, s1 in sa for t0, t1 in sb]
                    D = mo.NewIntVar(0, 4 * hi2, f"D{g}{ra}{rb}")
                    mo.AddAllowedAssignments([v[A0], v[A1], v[B0], v[B1], D], rows); self.terms.append((g, D, 4 * hi2))
        elif a.enc == "r1set":
            # each a (one match on one side) with the set of the 2 matches of the other round: (va, vb0, vb1, d(a,b0)+d(a,b1))
            for g in GROUPS:
                for ra, rb in ((1, 2), (2, 3)):
                    for i in (0, 1):
                        A, B0, B1 = (g, ra, i), (g, rb, 0), (g, rb, 1)
                        sb = [(VIDX[HOST[B0]], t) for t in range(NV) if t != VIDX[HOST[B0]]] if B0 in HOST else \
                             [(s, t) for s in range(NV) for t in range(s + 1, NV)]
                        sa = [VIDX[HOST[A]]] if A in HOST else list(range(NV))
                        rows = [(s, t0, t1, IDIST[s][t0] + IDIST[s][t1]) for s in sa for t0, t1 in sb]
                        D = mo.NewIntVar(0, 2 * hi2, ""); mo.AddAllowedAssignments([v[A], v[B0], v[B1], D], rows)
                        self.terms.append((g, D, 2 * hi2))
        else:
            raise ValueError(a.enc)

    def set_hint(self, sol):
        self.mo.ClearHints()
        for m in MATCHES:
            self.mo.AddHint(self.v[m], sol[m])
            for s in range(NV): self.mo.AddHint(self.u[m][s], int(sol[m] == s))

    def fix_from(self, sol, free):
        n = 0
        for m in MATCHES:
            if m[0] not in free and m not in HOST:
                self.mo.Add(self.v[m] == sol[m]); n += 1
        return n

    def value_sol(self, cb):
        return {m: cb.Value(self.v[m]) for m in MATCHES}


HOST_G = {m[0] for m in HOST}


def group_lb(g):
    """lower bound for the 8 pairs of group g (ignores windows and load; only the minimum that the 2 R1 matches are at different venues, likewise R2/R3)"""
    # could be 0 ignoring host-country fixing; a simple bound would be the minimum nonzero distance per pair... but the same venue is allowed, so 0
    return 0


def check_full(sol, wins):
    """whether both the windows and the load are satisfied"""
    if not all(len({sol[m] for m in w}) == len(w) for w in wins): return False
    c = Counter(sol.values())
    return all(3 <= c.get(s, 0) <= 5 for s in range(NV))


class Traj(cp_model.CpSolverSolutionCallback):
    def __init__(self, M, t0, quiet=False):
        super().__init__(); self.M, self.t0, self.quiet = M, t0, quiet
        self.traj = []; self.best = None; self.best_int = math.inf; self.bad = []
    def on_solution_callback(self):
        sol = self.M.value_sol(self); c = integer_cost(sol); t = time.monotonic() - self.t0
        ok = check_full(sol, self.M.wins)
        if ok and c < self.best_int:
            self.best, self.best_int = sol, c; self.traj.append((round(t, 1), round(c / SCALE, 1)))
            if not self.quiet: print(f"  ★ {c / SCALE:,.1f}  {t:.0f}s", flush=True)
        elif not ok:
            self.bad.append(sol)


def make_solver(a, tl, seed, logfile=None):
    sv = cp_model.CpSolver()
    sv.parameters.max_time_in_seconds = tl; sv.parameters.num_workers = a.workers; sv.parameters.random_seed = seed
    if a.params:
        for kv in a.params.split(","):
            k, val = kv.split("="); cur = getattr(sv.parameters, k)
            if isinstance(cur, bool): val = val.lower() in ("1", "true")
            elif isinstance(cur, float): val = float(val)
            else: val = int(val)
            setattr(sv.parameters, k, val)
    if logfile:
        sv.parameters.log_search_progress = True; sv.parameters.log_to_stdout = False
        fh = open(logfile, "w"); sv.log_callback = lambda s: (fh.write(s + "\n"), fh.flush())
        sv._fh = fh
    return sv


def run(a):
    t0 = time.monotonic()
    M = Model(a.pattern, a)
    hint = None
    if a.hint:
        hint = canon_hint(load_hint(a.hint), a.sym, a.sym_kl, M.swap_groups); M.set_hint(hint)
    n_fixed = M.fix_from(hint, set(a.free)) if a.free else 0
    build_s = time.monotonic() - t0
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    tag = a.tag or f"p{a.pattern}_s{a.seed}"
    cb = Traj(M, t0, a.quiet)
    hist = []; bound = 0.0; rounds = 0; deadline = t0 + a.tl; status_name = "UNKNOWN"
    while True:
        rem = deadline - time.monotonic()
        if rem <= 0.5: break
        slice_s = min(rem, a.round_tl) if a.cegar_load else rem
        sv = make_solver(a, slice_s, a.seed + rounds, str(out / f"{tag}.cplog") if a.log and rounds == 0 else None)
        st = sv.Solve(M.mo, cb); rounds += 1; status_name = sv.StatusName(st)
        if st != cp_model.INFEASIBLE: bound = max(bound, sv.BestObjectiveBound())
        row = {"round": rounds, "status": status_name, "bound": round(bound / SCALE, 1), "t": round(time.monotonic() - t0, 1),
               "best": None if cb.best is None else round(cb.best_int / SCALE, 1), "loads": len(M.load_added)}
        if not a.cegar_load:
            hist.append(row); break
        # --- CEGAR (load)
        new = 0
        cands = ([M.value_sol(sv)] if st in (cp_model.OPTIMAL, cp_model.FEASIBLE) else []) + cb.bad; cb.bad = []
        for sol in cands:
            c = Counter(sol.values())
            for s in range(NV):
                if not (3 <= c.get(s, 0) <= 5) and s not in M.load_added: M.add_load(s); new += 1
        row["new_loads"] = new; row["relaxed"] = None if not cands else round(cost(cands[0]), 1); hist.append(row)
        if not a.quiet: print("  " + json.dumps(row), flush=True)
        if st == cp_model.INFEASIBLE: break
        if new == 0 and st == cp_model.OPTIMAL: break
        if new == 0 and cb.best is not None and bound >= cb.best_int - 1e-6: break
        if new == 0: continue
        if cb.best is not None: M.set_hint(cb.best)
        elif cands: M.set_hint(cands[0])
    miles = None if cb.best is None else round(cost(cb.best), 1)
    status = "OPTIMAL" if (cb.best is not None and bound >= cb.best_int - 1e-6) else ("FEASIBLE" if cb.best else status_name)
    res = {"pattern": a.pattern, "seed": a.seed, "tl": a.tl, "workers": a.workers, "status": status, "miles": miles,
           "bound": round(bound / SCALE, 1), "build_s": round(build_s, 2), "seconds": round(time.monotonic() - t0, 1),
           "n_sym": M.n_sym, "fixed_zero": M.fixed_zero, "n_fixed": n_fixed, "rounds": rounds,
           "time_to_best": cb.traj[-1][0] if cb.traj else None, "flags": vars(a)}
    (out / f"{tag}.json").write_text(json.dumps({"result": res, "history": hist, "trajectory": cb.traj,
        "sol": None if cb.best is None else {f"{m[0]}{m[1]}{m[2]}": s for m, s in cb.best.items()}}, ensure_ascii=False, indent=1))
    print(f"{tag}: {status}  best {miles}  bound {res['bound']}  reached {res['time_to_best']}s  {res['seconds']}s", flush=True)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pattern", type=int, default=211); ap.add_argument("--tl", type=float, default=180)
    ap.add_argument("--workers", type=int, default=10); ap.add_argument("--seed", type=int, default=100)
    ap.add_argument("--out", default="../results/improve_211/tmp"); ap.add_argument("--tag", default=None)
    ap.add_argument("--sym", choices=["none", "all", "r1", "r23"], default="none"); ap.add_argument("--sym-kl", action="store_true")
    ap.add_argument("--ub", type=float, default=None); ap.add_argument("--hint", default=None); ap.add_argument("--free", default="")
    ap.add_argument("--enc", choices=["table", "element", "pairset", "r1set"], default="table")
    ap.add_argument("--chan", choices=["lin", "enc"], default="lin"); ap.add_argument("--redundant-w", action="store_true")
    ap.add_argument("--group-obj", action="store_true"); ap.add_argument("--no-fix-host", action="store_true")
    ap.add_argument("--params", default=""); ap.add_argument("--cegar-load", action="store_true")
    ap.add_argument("--round-tl", type=float, default=1e9, help="time limit in seconds per iteration of --cegar-load")
    ap.add_argument("--log", action="store_true"); ap.add_argument("--quiet", action="store_true")
    run(ap.parse_args())


if __name__ == "__main__":
    main()
