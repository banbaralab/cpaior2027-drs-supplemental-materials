# -*- coding: utf-8 -*-
"""Lower bound by Lagrangian relaxation (the lower-bound part of `../2026-09-21_lagrangian/lagr.py`, made instance-aware).

Window conflicts across groups and load (3) go into the objective with multipliers, and each group is solved exactly (enumerating all ordered pairs of the 2 R2 venues x R1/R3).
The best value as the multipliers are raised by subgradient (Polyak) steps is the Lagrangian lower bound. No Gurobi needed, numpy only. For #211, 99.4% of the column-generation LP in 20 seconds.

  lagrangian_lb(inst, pattern, tl=5) -> (best_L, iterations)
"""
import math, time
import numpy as np
from wc import (MATCHES, GROUPS, NV, day_map, windows, representatives)

INF = 1e9


def lagrangian_lb(inst, pattern, tl=5.0, theta=2.0, delta=1000.0, delta_min=5.0, stall_n=200):
    D = np.array(inst.dist)
    d2, d3 = representatives()[pattern]; day = day_map(d2, d3); wins = windows(day)
    midx = {m: i for i, m in enumerate(MATCHES)}; W = len(wins)
    A = np.zeros((W, 72))
    for w, ms in enumerate(wins):
        for m in ms: A[w, midx[m]] = 1
    host = inst.host_idx()
    forbid = np.zeros((72, NV), dtype=bool)                       # host-country fixing + fix-host preprocessing
    for m, s in host.items():
        forbid[midx[m], :] = True; forbid[midx[m], s] = False
    for ms in wins:
        hs = [host[m] for m in ms if m in host]
        for m in ms:
            if m not in host:
                for s in hs: forbid[midx[m], s] = True
    groups = [[midx[(g, r, i)] for r in (1, 2, 3) for i in (0, 1)] for g in GROUPS]
    shares = np.zeros((72, 72), dtype=bool)
    for ms in wins:
        for m in ms:
            for n in ms: shares[midx[m], midx[n]] = True
    eye = np.eye(NV, dtype=bool); ar = np.arange(NV)

    def solve_group(P, i10, i11, i20, i21, i30, i31):
        def side(ia, ib):
            ca = D[:, :, None] + D[:, None, :] + P[ia][:, None, None]
            cb = D[:, :, None] + D[:, None, :] + P[ib][:, None, None]
            T = ca.transpose(1, 2, 0)[:, :, :, None] + cb.transpose(1, 2, 0)[:, :, None, :]   # (a, b, v0, v1)
            if shares[ia, ib]: T = np.where(eye[None, None, :, :], INF, T)
            if shares[ia, i20]: T = np.where((ar[:, None, None, None] == ar[None, None, :, None]), INF, T)
            if shares[ia, i21]: T = np.where((ar[None, :, None, None] == ar[None, None, :, None]), INF, T)
            if shares[ib, i20]: T = np.where((ar[:, None, None, None] == ar[None, None, None, :]), INF, T)
            if shares[ib, i21]: T = np.where((ar[None, :, None, None] == ar[None, None, None, :]), INF, T)
            flat = T.reshape(NV, NV, NV * NV); k = flat.argmin(axis=2)
            return np.take_along_axis(flat, k[:, :, None], axis=2)[:, :, 0], k // NV, k % NV
        b1, a1, c1 = side(i10, i11); b3, a3, c3 = side(i30, i31)
        grid = P[i20][:, None] + P[i21][None, :] + b1 + b3
        if shares[i20, i21]: grid = np.where(eye, INF, grid)
        aa, bb = np.unravel_index(np.argmin(grid), grid.shape)
        return grid[aa, bb], aa, bb, {i10: a1[aa, bb], i11: c1[aa, bb], i30: a3[aa, bb], i31: c3[aa, bb]}

    lam = np.zeros((W, NV)); mu_hi = np.zeros(NV); mu_lo = np.zeros(NV)
    stall = 0; it = 0; best_L = -math.inf; delta = float(delta)
    t0 = time.monotonic(); deadline = t0 + tl                     # time is used only for the iterations (setup not included)
    while it == 0 or time.monotonic() < deadline:
        it += 1
        P = A.T @ lam + mu_hi[None, :] - mu_lo[None, :]; P = np.where(forbid, INF, P)
        x = np.zeros((72, NV)); total = 0.0
        for i10, i11, i20, i21, i30, i31 in groups:
            best, aa, bb, arg = solve_group(P, i10, i11, i20, i21, i30, i31)
            if best >= INF / 2: raise RuntimeError(f"pattern {pattern}: group infeasible")
            total += best; x[i20, aa] = 1; x[i21, bb] = 1
            for i, v in arg.items(): x[i, v] = 1
        L = total - lam.sum() - 5 * mu_hi.sum() + 3 * mu_lo.sum()
        cnt = A @ x; load = x.sum(axis=0)
        g_lam = cnt - 1; g_hi = load - 5; g_lo = 3 - load
        if L > best_L + 1e-6: best_L, stall = L, 0
        else:
            stall += 1
            if stall >= stall_n: delta = max(delta_min, delta * 0.7); stall = 0
        gl = np.where((g_lam < 0) & (lam <= 0), 0.0, g_lam); gh = np.where((g_hi < 0) & (mu_hi <= 0), 0.0, g_hi)
        glo = np.where((g_lo < 0) & (mu_lo <= 0), 0.0, g_lo)
        norm2 = float((gl ** 2).sum() + (gh ** 2).sum() + (glo ** 2).sum())
        if norm2 < 1e-9: break                                        # relaxed solution is feasible
        t = theta * (max(best_L + delta, L + 1.0) - L) / norm2
        lam = np.maximum(0.0, lam + t * g_lam); mu_hi = np.maximum(0.0, mu_hi + t * g_hi); mu_lo = np.maximum(0.0, mu_lo + t * g_lo)
    return float(best_L), it


def _work(args):
    path, pattern, tl = args
    from wc import Instance
    inst = Instance.load(path)
    L, it = lagrangian_lb(inst, pattern, tl)
    return pattern, L, it


def rank_patterns(inst_path, patterns, tl=5.0, procs=4):
    """Compute the Lagrangian lower bound of each of patterns in parallel and return {pattern: (L, iterations)}"""
    out = {}
    jobs = [(inst_path, p, tl) for p in patterns]
    try:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max_workers=procs) as ex:
            for p, L, it in ex.map(_work, jobs): out[p] = (L, it)
    except (PermissionError, OSError) as e:                      # sequential when a process pool is unavailable (e.g. in a sandbox)
        print(f"  ProcessPool unavailable ({e}) -> computing sequentially", flush=True)
        for j in jobs:
            p, L, it = _work(j); out[p] = (L, it)
    return out
