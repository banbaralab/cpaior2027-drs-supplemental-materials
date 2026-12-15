# -*- coding: utf-8 -*-
"""Lower bound by Dantzig–Wolfe column generation (LP relaxation) with one day schedule fixed. No Gurobi needed; HiGHS (highspy) + numpy.

The optimal value of the dual of lagr_lb.py (Lagrangian relaxation + subgradient) = the optimal value of the master LP solved here. There is no time cutoff, so
the same schedule always gives the same value, and it takes 0.1-0.3 seconds per schedule.

  Column c = venue assignment for one group (venues of the 6 matches (g,1,0),(g,1,1),(g,2,0),(g,2,1),(g,3,0),(g,3,1))
      γ_c = Σ_{(a,b)∈S.pairs (for that group)} dist[v_a][v_b] (miles, float inst.dist)
  min Σ γ_c z_c
  s.t. Σ_{c∈g} z_c = 1                      ∀g                 (convexity)         dual π_g
       Σ_c a_c(w,s) z_c ≤ 1                 ∀window w, venue s (window (5))      dual μ_ws ≤ 0
       lo_s ≤ Σ_c b_c(s) z_c ≤ hi_s         ∀venue s           (load (3))        dual ν_s
       z ≥ 0
  Only columns satisfying the within-group window constraints (matches of the same group in the same window have distinct venues), host-country fixing, inst.allowed(m),
  and fix-host preprocessing (matches sharing a window with a host-country match cannot use its venue; same as forbid in lagr_lb; does not change the LP value).

  Pricing (per group, exact): reduced cost = γ_c - π_g + Σ_m P[m, v_m], P[m,s] = -(Σ_{w∋m} μ_ws + ν_s).
  The same full enumeration as lagr_lb.solve_group (R2 ordered pairs (a,b) x R1 ordered pairs x R3 ordered pairs) is done with numpy,
  collecting the best column for each R2 pair (a,b) and adding cols_per_group of them in increasing order of reduced cost.
  Convergence: stop when Σ_g min(0, min_c rc_c) ≥ -tol·max(1, |obj|). The returned lb is obj + Σ_g min(0, min rc) (always a valid lower bound; the LP value at convergence).
  Initialization: the best cols_per_group columns of each group priced with zero duals + artificial variables (convexity, load lower bounds; cost big-M).
  If artificial variables are still positive at the end, big-M is multiplied by 100 and it continues; if still positive, feasible=False (the schedule is infeasible even in the relaxation).

  lp_lb(inst, pattern, max_iter=500, cols_per_group=15, tol=1e-6, ub_tl=0.0) -> dict
  rank_patterns_lp(inst_path, patterns, procs=4, **kw) -> {pattern: dict}
  python lp_lb.py --instance <json> --patterns all|0,1,2 --procs 8 [--ub-tl 1] --out results/xxx.json
"""
import argparse, json, os, sys, time
import numpy as np
# OR-Tools (libortools) bundles HiGHS, and if highspy's libhighs.1.dylib is loaded first the symbols do not match and importing cp_model crashes
# (macOS, ortools 9.15 x highspy 1.15). Always load OR-Tools first
from ortools.sat.python import cp_model as _cp_model  # noqa: F401
import highspy
from wcg import Instance, check_full, cost, sol_to_json

INF = 1e15                      # value added to forbidden combinations in pricing (must be much larger than big-M, since misjudgments occur unless the big-M duals ≪ INF)
HINF = highspy.kHighsInf


def _highs(threads=1):
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("threads", int(threads))
    h.setOptionValue("parallel", "off")
    h.setOptionValue("presolve", "off")
    h.setOptionValue("simplex_strategy", 4)        # right after adding columns the basis is primal feasible and dual infeasible, so re-optimize with primal simplex
    return h


class _Pattern:
    """Precomputation for one schedule (windows, forbidden venues, pricing tables per group)"""

    def __init__(self, inst, pat):
        S = inst.S; self.S = S; self.inst = inst
        NV = S.nv; M = len(S.matches); midx = S.midx
        self.NV, self.M = NV, M
        self.D = np.asarray(inst.dist, dtype=float)
        self.pat = pat
        self.day = S.day_map(pat); self.wins = S.windows(self.day); W = len(self.wins); self.W = W
        self.win_of = [[] for _ in range(M)]
        for w, ms in enumerate(self.wins):
            for m in ms: self.win_of[midx[m]].append(w)
        A = np.zeros((W, M))
        for w, ms in enumerate(self.wins):
            for m in ms: A[w, midx[m]] = 1
        self.A = A
        fixed = inst.fixed_idx() if hasattr(inst, "fixed_idx") else inst.host_idx()
        self.fixed = fixed
        forbid = np.zeros((M, NV), dtype=bool)
        for m in S.matches:
            al = set(inst.allowed(m))
            for s in range(NV):
                if s not in al: forbid[midx[m], s] = True
        for m, s in fixed.items():
            forbid[midx[m], :] = True; forbid[midx[m], s] = False
        for ms in self.wins:                                       # fix-host preprocessing (does not change the LP value)
            hs = [fixed[m] for m in ms if m in fixed]
            for m in ms:
                if m not in fixed:
                    for s in hs: forbid[midx[m], s] = True
        self.forbid = forbid
        shares = np.zeros((M, M), dtype=bool)
        for ms in self.wins:
            for m in ms:
                for n in ms: shares[midx[m], midx[n]] = True
        self.shares = shares
        if hasattr(S, "load_of"):
            self.lo = np.array([S.load_of(s)[0] for s in range(NV)], dtype=float)
            self.hi = np.array([S.load_of(s)[1] for s in range(NV)], dtype=float)
        else:
            self.lo = np.full(NV, float(S.load[0])); self.hi = np.full(NV, float(S.load[1]))
        # Pricing tables. Dsum[a,b,v0,v1] = D[v0,a]+D[v0,b]+D[v1,a]+D[v1,b] (same for the R1 side and the R3 side)
        D = self.D; a_ = np.arange(NV)
        # Shape is (a, b, v0, v1). D.T[a, v0] = D[v0, a]
        self.Dsum = D.T[:, None, :, None] + D.T[None, :, :, None] + D.T[:, None, None, :] + D.T[None, :, None, :]
        eq_v0v1 = (a_[None, None, :, None] == a_[None, None, None, :])
        eq_av0 = (a_[:, None, None, None] == a_[None, None, :, None])
        eq_bv0 = (a_[None, :, None, None] == a_[None, None, :, None])
        eq_av1 = (a_[:, None, None, None] == a_[None, None, None, :])
        eq_bv1 = (a_[None, :, None, None] == a_[None, None, None, :])
        self._eq = (eq_v0v1, eq_av0, eq_bv0, eq_av1, eq_bv1)
        self.pen2 = np.where(np.eye(NV, dtype=bool), INF, 0.0)
        self.groups = []
        cache = {}
        for g in S.groups:
            idx = [midx[(g, r, i)] for r in (1, 2, 3) for i in (0, 1)]
            i10, i11, i20, i21, i30, i31 = idx
            for x in (i10, i11):
                for y in (i30, i31):
                    if shares[x, y]: raise NotImplementedError("structures where R1 and R3 share a window are not supported")
            k1 = (shares[i10, i11], shares[i10, i20], shares[i10, i21], shares[i11, i20], shares[i11, i21])
            k3 = (shares[i30, i31], shares[i30, i20], shares[i30, i21], shares[i31, i20], shares[i31, i21])
            self.groups.append((g, idx, self._base(k1, cache), self._base(k3, cache), bool(shares[i20, i21])))

    def _base(self, key, cache):
        if key in cache: return cache[key]
        pen = np.zeros_like(self.Dsum)
        for flag, eq in zip(key, self._eq):
            if flag: pen = np.where(eq, INF, pen)
        cache[key] = self.Dsum + pen
        return cache[key]

    def price_group(self, gi, P, pi_g, K, tol_abs):
        """Return up to K columns of group gi with the smallest reduced cost (a list of (rc, venues), rc ascending) and the minimum reduced cost"""
        g, (i10, i11, i20, i21, i30, i31), base1, base3, sh2 = self.groups[gi]
        NV = self.NV
        T = base1 + P[i10][None, None, :, None] + P[i11][None, None, None, :]
        flat = T.reshape(NV, NV, NV * NV); k1 = flat.argmin(axis=2)
        b1 = np.take_along_axis(flat, k1[:, :, None], axis=2)[:, :, 0]
        T = base3 + P[i30][None, None, :, None] + P[i31][None, None, None, :]
        flat = T.reshape(NV, NV, NV * NV); k3 = flat.argmin(axis=2)
        b3 = np.take_along_axis(flat, k3[:, :, None], axis=2)[:, :, 0]
        grid = P[i20][:, None] + P[i21][None, :] + b1 + b3
        if sh2: grid = grid + self.pen2
        rc = grid - pi_g
        order = np.argsort(rc, axis=None)[:K]
        out = []
        for f in order:
            v = float(rc.flat[f])
            if v >= -tol_abs or grid.flat[f] >= INF / 2: break
            a, b = divmod(int(f), NV)
            out.append((v, (int(k1[a, b] // NV), int(k1[a, b] % NV), a, b, int(k3[a, b] // NV), int(k3[a, b] % NV))))
        return out, float(rc.min())

    def price_group_many(self, gi, P, pi_g, N, k_side=4):
        """Collect up to N columns with small reduced cost broadly (for each R2 pair, combine the top k_side of R1 and R3 each). For adding columns for price-and-branch"""
        g, (i10, i11, i20, i21, i30, i31), base1, base3, sh2 = self.groups[gi]
        NV = self.NV; k = min(k_side, NV * NV)
        T = base1 + P[i10][None, None, :, None] + P[i11][None, None, None, :]
        flat = T.reshape(NV, NV, NV * NV); k1 = np.argpartition(flat, k - 1, axis=2)[:, :, :k]
        b1 = np.take_along_axis(flat, k1, axis=2)                                  # (a, b, k)
        T = base3 + P[i30][None, None, :, None] + P[i31][None, None, None, :]
        flat = T.reshape(NV, NV, NV * NV); k3 = np.argpartition(flat, k - 1, axis=2)[:, :, :k]
        b3 = np.take_along_axis(flat, k3, axis=2)
        grid = P[i20][:, None] + P[i21][None, :]
        if sh2: grid = grid + self.pen2
        tot = grid[:, :, None, None] + b1[:, :, :, None] + b3[:, :, None, :] - pi_g   # (a, b, k, k)
        order = np.argsort(tot, axis=None)[:N]
        out = []
        for f in order:
            v = float(tot.flat[f])
            if v >= INF / 2: break
            a, b, i, j = np.unravel_index(int(f), tot.shape)
            r1 = int(k1[a, b, i]); r3 = int(k3[a, b, j])
            out.append((v, (r1 // NV, r1 % NV, int(a), int(b), r3 // NV, r3 % NV)))
        return out

    def gamma(self, v):
        D = self.D; v10, v11, v20, v21, v30, v31 = v
        return float(D[v10, v20] + D[v10, v21] + D[v11, v20] + D[v11, v21] + D[v20, v30] + D[v20, v31] + D[v21, v30] + D[v21, v31])


class _Master:
    """Restricted master LP (HiGHS). Rows: G convexity rows, W·NV window x venue rows, NV load rows. Columns: artificial variables -> generated columns"""

    def __init__(self, pp, bigm, threads=1):
        self.pp = pp; S = pp.S; G = len(S.groups); NV = pp.NV; W = pp.W
        self.G, self.NV, self.W = G, NV, W
        self.row_pack0 = G; self.row_load0 = G + W * NV; nrow = G + W * NV + NV
        h = _highs(threads); self.h = h
        lo = np.concatenate([np.ones(G), np.full(W * NV, -HINF), pp.lo])
        hi = np.concatenate([np.ones(G), np.ones(W * NV), pp.hi])
        h.addRows(nrow, lo, hi, 0, np.zeros(0, dtype=np.int32), np.zeros(0, dtype=np.int32), np.zeros(0))
        # Artificial variables: G for convexity + NV for load lower bounds
        n_art = G + NV
        starts = np.arange(n_art, dtype=np.int32)
        index = np.concatenate([np.arange(G), self.row_load0 + np.arange(NV)]).astype(np.int32)
        h.addCols(n_art, np.full(n_art, float(bigm)), np.zeros(n_art), np.full(n_art, HINF), n_art, starts, index, np.ones(n_art))
        self.n_art = n_art; self.bigm = float(bigm)
        self.cols = []                                  # (gi, venues)
        self.seen = set()
        self.gamma = []

    def add_columns(self, items):
        """items: [(gi, venues)]. Duplicates are skipped. Returns the number added"""
        pp = self.pp; costs, starts, index, value = [], [], [], []
        n = 0
        for gi, v in items:
            key = (gi, v)
            if key in self.seen: continue
            self.seen.add(key)
            idx = pp.groups[gi][1]
            coef = {gi: 1.0}
            for m, s in zip(idx, v):
                for w in pp.win_of[m]:
                    r = self.row_pack0 + w * self.NV + s; coef[r] = coef.get(r, 0.0) + 1.0
                r = self.row_load0 + s; coef[r] = coef.get(r, 0.0) + 1.0
            starts.append(len(index))
            for r in sorted(coef): index.append(r); value.append(coef[r])
            gm = pp.gamma(v); costs.append(gm); self.gamma.append(gm)
            self.cols.append((gi, v)); n += 1
        if n:
            self.h.addCols(n, np.array(costs), np.zeros(n), np.full(n, HINF), len(index),
                           np.array(starts, dtype=np.int32), np.array(index, dtype=np.int32), np.array(value))
        return n

    def solve(self):
        self.h.run()
        st = self.h.getModelStatus()
        if st != highspy.HighsModelStatus.kOptimal:
            raise RuntimeError(f"HiGHS LP: {self.h.modelStatusToString(st)}")
        sol = self.h.getSolution()
        y = np.asarray(sol.row_dual)
        obj = self.h.getInfo().objective_function_value
        return obj, y, sol

    def duals_to_P(self, y):
        pp = self.pp; G, NV, W = self.G, self.NV, self.W
        pi = y[:G]
        mu = y[self.row_pack0:self.row_pack0 + W * NV].reshape(W, NV)
        nu = y[self.row_load0:self.row_load0 + NV]
        P = -(pp.A.T @ mu) - nu[None, :]
        P = np.where(pp.forbid, INF, P)
        return pi, P

    def artificial_values(self, sol):
        return np.asarray(sol.col_value)[:self.n_art]

    def raise_bigm(self, factor=100.0):
        self.bigm = min(self.bigm * factor, INF * 1e-4)
        self.h.changeColsCost(self.n_art, np.arange(self.n_art, dtype=np.int32), np.full(self.n_art, self.bigm))

    def solve_ip(self, tl):
        """Look for an integer solution using only the generated columns (price-and-branch). A list of (gi, venues) of the chosen columns, or None"""
        h = self.h; n = len(self.cols)
        if n == 0: return None
        h.changeColsBounds(self.n_art, np.arange(self.n_art, dtype=np.int32), np.zeros(self.n_art), np.zeros(self.n_art))
        h.changeColsIntegrality(n, (self.n_art + np.arange(n)).astype(np.int32),
                                np.full(n, int(highspy.HighsVarType.kInteger), dtype=np.uint8))
        h.changeColsBounds(n, (self.n_art + np.arange(n)).astype(np.int32), np.zeros(n), np.ones(n))
        h.setOptionValue("time_limit", float(tl))
        h.setOptionValue("mip_rel_gap", 0.0)
        h.setOptionValue("presolve", "on")                  # off for LP re-optimization, but presolve helps for the MIP
        h.run()
        info = h.getInfo()
        chosen = None
        if info.primal_solution_status == int(highspy.kSolutionStatusFeasible):
            x = np.asarray(h.getSolution().col_value)[self.n_art:self.n_art + n]
            chosen = [self.cols[i] for i in np.flatnonzero(x > 0.5)]
        return chosen


def lp_lb(inst, pattern, max_iter=500, cols_per_group=15, tol=1e-6, ub_tl=0.0, ub_enrich=0, ub_k_side=4,
          bigm=1e7, threads=1, verbose=False):
    """LP lower bound of schedule pattern (representative number or {g: (d2a, d2b, d3)}). Returns a dict (see the docstring)"""
    t0 = time.monotonic()
    S = inst.S
    pat = pattern if isinstance(pattern, dict) else S.representatives()[pattern]
    pp = _Pattern(inst, pat)
    G = len(S.groups); M = pp.M
    master = _Master(pp, bigm, threads)
    # Initial columns: pricing with zero duals
    P0 = np.where(pp.forbid, INF, 0.0)
    init = []
    for gi in range(G):
        cols, mn = pp.price_group(gi, P0, INF / 4, cols_per_group, 0.0)
        if mn >= INF / 2:
            return {"lb": float("inf"), "iters": 0, "cols": 0, "seconds": time.monotonic() - t0, "feasible": False,
                    "converged": True, "ub": None, "sol": None, "ub_seconds": 0.0, "infeasible_group": S.groups[gi]}
        init += [(gi, v) for _, v in cols]
    master.add_columns(init)
    it = 0; converged = False; lb = -float("inf"); obj = float("nan"); minrc_sum = 0.0; bumps = 0
    while it < max_iter:
        it += 1
        obj, y, sol = master.solve()
        pi, P = master.duals_to_P(y)
        tol_abs = tol * max(1.0, abs(obj))
        new = []; minrc_sum = 0.0
        for gi in range(G):
            cols, mn = pp.price_group(gi, P, pi[gi], cols_per_group, tol_abs)
            minrc_sum += min(0.0, mn)
            new += [(gi, v) for _, v in cols]
        lb = max(lb, obj + minrc_sum)
        if verbose:
            print(f"  it{it:4d} obj={obj:12.3f} lb={obj + minrc_sum:12.3f} minrc_sum={minrc_sum:10.4f} new={len(new):4d} cols={len(master.cols)}", flush=True)
        if minrc_sum >= -tol_abs:
            art = master.artificial_values(sol)
            if art.max() > 1e-7 and bumps < 2:                   # big-M may have been too small -> raise it and continue
                master.raise_bigm(); bumps += 1; lb = -float("inf"); continue
            converged = True
            break
        if master.add_columns(new) == 0:
            converged = True
            break
    art = master.artificial_values(sol)
    feasible = bool(art.max() <= 1e-7)
    seconds = time.monotonic() - t0
    out = {"lb": float(lb), "lp_obj": float(obj), "iters": it, "cols": len(master.cols),
           "seconds": seconds, "feasible": feasible, "converged": converged, "min_rc_sum": float(minrc_sum),
           "ub": None, "sol": None, "ub_seconds": 0.0}
    if not feasible: out["lb"] = float("inf")
    if ub_tl > 0 and feasible:
        t1 = time.monotonic()
        if ub_enrich > 0:                                        # with the final duals, add up to ub_enrich columns of small reduced cost per group
            extra = []
            for gi in range(G):
                extra += [(gi, v) for _, v in pp.price_group_many(gi, P, pi[gi], ub_enrich, ub_k_side)]
            master.add_columns(extra)
        out["cols_ip"] = len(master.cols)
        chosen = master.solve_ip(ub_tl)
        if chosen is not None and len(chosen) == G:
            sol_full = {}
            for gi, v in chosen:
                g = S.groups[gi]
                for (r, i), s in zip(((1, 0), (1, 1), (2, 0), (2, 1), (3, 0), (3, 1)), v): sol_full[(g, r, i)] = int(s)
            if len(sol_full) == M and check_full(inst, sol_full, pp.wins):
                out["ub"] = float(cost(S, sol_full, inst.dist)); out["sol"] = sol_full
        out["ub_seconds"] = time.monotonic() - t1
    return out


# ---------------------------------------------------------------- parallel ranking
_INST = {}


def _work(args):
    path, pattern, kw = args
    inst = _INST.get(path)
    if inst is None: inst = _INST[path] = Instance.load(path)
    return pattern, lp_lb(inst, pattern, **kw)


def rank_patterns_lp(inst_path, patterns, procs=4, **kw):
    """Compute the LP lower bound of each of patterns (a list of numbers, or "all") in parallel and return {pattern: result}"""
    if isinstance(patterns, str) and patterns == "all":
        patterns = list(range(len(Instance.load(inst_path).S.representatives())))
    jobs = [(inst_path, p, kw) for p in patterns]
    out = {}
    if procs <= 1:
        for j in jobs:
            p, r = _work(j); out[p] = r
        return out
    try:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max_workers=procs) as ex:
            for p, r in ex.map(_work, jobs, chunksize=max(1, len(jobs) // (procs * 8))): out[p] = r
    except (PermissionError, OSError) as e:
        print(f"  ProcessPool unavailable ({e}) -> computing sequentially", flush=True)
        for j in jobs:
            p, r = _work(j); out[p] = r
    return out


def _jsonable(r):
    r = dict(r)
    if r.get("sol") is not None: r["sol"] = sol_to_json(r["sol"])
    if r.get("lb") == float("inf"): r["lb"] = None
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--instance", required=True)
    ap.add_argument("--patterns", default="all")
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--ub-tl", type=float, default=0.0)
    ap.add_argument("--ub-enrich", type=int, default=0, help="number of columns added to each group before price-and-branch (0 = only the generated columns)")
    ap.add_argument("--cols-per-group", type=int, default=15)
    ap.add_argument("--max-iter", type=int, default=500)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    inst = Instance.load(a.instance); reps = inst.S.representatives()
    pats = list(range(len(reps))) if a.patterns == "all" else [int(x) for x in a.patterns.split(",")]
    t0 = time.time()
    res = rank_patterns_lp(a.instance, pats, procs=a.procs, ub_tl=a.ub_tl, ub_enrich=a.ub_enrich, cols_per_group=a.cols_per_group, max_iter=a.max_iter)
    el = time.time() - t0
    ranked = sorted((p for p in pats if res[p]["feasible"]), key=lambda p: res[p]["lb"])
    print(f"{inst.name}: {len(pats)} schedules / {el:.1f} s ({sum(r['seconds'] for r in res.values()) / len(pats):.3f} s per schedule)")
    for p in ranked[:10]:
        r = res[p]
        print(f"  #{p:4d}  lb={r['lb']:12,.1f}  it={r['iters']:3d} cols={r['cols']:5d} {r['seconds']:.2f}s"
              + (f"  ub={r['ub']:,.1f}" if r.get("ub") is not None else ""))
    bad = [p for p in pats if not res[p]["feasible"] or not res[p]["converged"]]
    if bad: print(f"  infeasible / not converged: {bad}")
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        json.dump({"instance": a.instance, "name": inst.name, "n": len(pats), "seconds": el, "procs": a.procs,
                   "ub_tl": a.ub_tl, "ub_enrich": a.ub_enrich, "cols_per_group": a.cols_per_group,
                   "ranked": ranked, "results": {str(p): _jsonable(res[p]) for p in pats}},
                  open(a.out, "w"), indent=1)
        print(f"→ {a.out}")
