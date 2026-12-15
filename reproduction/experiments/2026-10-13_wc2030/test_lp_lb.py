# -*- coding: utf-8 -*-
"""Validation of lp_lb.py. Imports with the stable version (wcg / lagr_lb of ../2026-10-04_past_cups) put first on the path.

  1. Compare the LP lower bounds of the 593 schedules of the 2026 real data with Gurobi's values (lp_lb in ../2026-09-29_sweep_vs_lp/results/joined.csv)
  2. Run time (procs=8 and a single process)
  3. Compare with the Lagrangian lower bound (lagr_lb, tl=5) on #211 (lb_LP ≥ lb_Lagr)
  4. lb and time for all schedules of wc2018 / wc2014 / wc2002, and the LP rank of the sweep's best schedule
  5. Try price-and-branch (ub_tl=1) on 6 schedules
  Results -> results/lp_lb_validation.json

  ../../.venv/bin/python test_lp_lb.py [--procs 8] [--quick]
"""
import sys, os, time, json, csv, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(HERE)
STABLE = os.path.join(EXP, "2026-10-04_past_cups")   # not included in this repository
sys.path.insert(0, STABLE)
if HERE not in sys.path: sys.path.insert(1, HERE)
import numpy as np
import wcg, lagr_lb, lp_lb

REAL = f"{EXP}/2026-09-29_system_pw/instances/real.json"
JOINED = f"{EXP}/2026-09-29_sweep_vs_lp/results/joined.csv"
PAST = {y: f"{STABLE}/instances/wc{y}.json" for y in (2018, 2014, 2002)}
PAST_RANK = {y: f"{STABLE}/results/rank/wc{y}_5s.json" for y in (2018, 2014, 2002)}
MARK = {2014: [197, 110, 74], 2018: [43, 60, 175]}
UB_CASES = [("real", REAL, [211, 109, 52]), ("wc2014", PAST[2014], [197, 110]), ("wc2018", PAST[2018], [43])]


def ranks_of(lb_by_pat):
    """{pattern: lb} -> {pattern: 1-based rank (ascending; among ties the one that came first ranks higher)}"""
    order = sorted(lb_by_pat, key=lambda p: (lb_by_pat[p], p))
    return {p: i + 1 for i, p in enumerate(order)}


def tie_ranks(lb_by_pat, p):
    """(strict rank = 1 + number smaller than itself, loose rank = number less than or equal to itself). Both are given since there are many ties"""
    v = lb_by_pat[p]
    return 1 + sum(1 for q in lb_by_pat.values() if q < v - 1e-6), sum(1 for q in lb_by_pat.values() if q <= v + 1e-6)


def lagr_ranks(path):
    """Read the Lagrangian lower-bound ranks from the results of rank_all.py (results/rank/*_5s.json)"""
    try:
        j = json.load(open(path))
    except FileNotFoundError:
        return None
    lb = j.get("lb")
    if isinstance(lb, dict): lb = {int(k): (v[0] if isinstance(v, (list, tuple)) else v) for k, v in lb.items()}
    elif isinstance(lb, list): lb = {i: (v[0] if isinstance(v, (list, tuple)) else v) for i, v in enumerate(lb)}
    else: return None
    return ranks_of({p: v for p, v in lb.items() if v is not None})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--quick", action="store_true", help="reduce the single-process measurement to 100 schedules")
    ap.add_argument("--out", default=os.path.join(HERE, "results", "lp_lb_validation.json"))
    a = ap.parse_args()
    out = {"date": time.strftime("%Y-%m-%d %H:%M"), "procs": a.procs, "highspy": getattr(lp_lb.highspy, "__version__", "?")}

    # ---------------------------------------------------------------- 1. 2026 vs Gurobi
    print("1. 2026 real data, 593 schedules vs Gurobi LP", flush=True)
    inst = wcg.Instance.load(REAL); n26 = len(inst.S.representatives())
    t0 = time.time(); res26 = lp_lb.rank_patterns_lp(REAL, "all", procs=a.procs); t8 = time.time() - t0
    grb = {int(r["pattern"]): float(r["lp_lb"]) for r in csv.DictReader(open(JOINED))}
    lb26 = {p: r["lb"] for p, r in res26.items()}
    diffs = {p: lb26[p] - grb[p] for p in lb26 if p in grb}
    ad = np.abs(np.array(list(diffs.values())))
    worst = max(diffs, key=lambda p: abs(diffs[p]))
    r_lp = ranks_of(lb26); r_grb = ranks_of(grb)
    rank_mismatch = sum(1 for p in lb26 if r_lp[p] != r_grb[p])
    big_rank_moves = sorted(((abs(r_lp[p] - r_grb[p]), p) for p in lb26), reverse=True)[:5]
    ps = sorted(lb26)                                          # schedule pairs in reversed order (excluding ties from Gurobi's rounding to 0.1)
    disagree = sum(1 for i, p in enumerate(ps) for q in ps[i + 1:] if (lb26[p] - lb26[q]) * (grb[p] - grb[q]) < 0)
    out["v1_2026_vs_gurobi"] = {
        "n": n26, "compared": len(diffs), "max_abs_diff": float(ad.max()), "mean_abs_diff": float(ad.mean()),
        "n_within_0.5": int((ad <= 0.5).sum()), "worst_pattern": worst, "worst_lp": lb26[worst], "worst_grb": grb[worst],
        "all_converged": all(r["converged"] for r in res26.values()), "all_feasible": all(r["feasible"] for r in res26.values()),
        "iters_mean": float(np.mean([r["iters"] for r in res26.values()])), "iters_max": int(max(r["iters"] for r in res26.values())),
        "cols_mean": float(np.mean([r["cols"] for r in res26.values()])),
        "rank_mismatch_vs_gurobi": rank_mismatch, "largest_rank_moves": [(p, r_grb[p], r_lp[p]) for _, p in big_rank_moves],
        "order_disagreeing_pairs": disagree, "distinct_lp_values": int(len(np.unique(np.round(list(lb26.values()), 6)))),
        "top10_lp": sorted(lb26, key=lambda p: lb26[p])[:10], "top10_grb": sorted(grb, key=lambda p: grb[p])[:10],
        "lb_211": lb26[211], "grb_211": grb[211],
        "lb": {str(p): lb26[p] for p in sorted(lb26)}}
    print(f"   max abs diff {ad.max():.3f} / mean abs diff {ad.mean():.4f} miles (Gurobi values rounded to 0.1), within 0.5 {int((ad <= 0.5).sum())}/{len(diffs)}, "
          f"rank mismatches {rank_mismatch} (schedule pairs in reversed order {disagree}; mismatches are only rounding ties), worst #{worst} LP {lb26[worst]:.2f} vs Gurobi {grb[worst]:.1f}", flush=True)

    # ---------------------------------------------------------------- 2. time
    print("2. Run time", flush=True)
    pats_single = list(range(n26)) if not a.quick else list(range(0, n26, max(1, n26 // 100)))
    t0 = time.time(); res_s = lp_lb.rank_patterns_lp(REAL, pats_single, procs=1); t1 = time.time() - t0
    per_inner = float(np.mean([r["seconds"] for r in res_s.values()]))
    out["v2_time"] = {"procs": a.procs, "wall_procs": t8, "wall_procs_per_pattern": t8 / n26,
                      "single_n": len(pats_single), "single_wall": t1, "single_wall_per_pattern": t1 / len(pats_single),
                      "single_inner_per_pattern": per_inner,
                      "single_max_seconds": float(max(r["seconds"] for r in res_s.values()))}
    print(f"   procs={a.procs}: 593 in {t8:.1f} s ({t8 / n26:.3f} s each) / single: {len(pats_single)} in {t1:.1f} s ({t1 / len(pats_single):.3f} s each, "
          f"mean inside lp_lb {per_inner:.3f} s, max {out['v2_time']['single_max_seconds']:.3f} s)", flush=True)

    # ---------------------------------------------------------------- 3. #211 vs Lagrangian
    print("3. #211: LP vs Lagrangian (tl=5)", flush=True)
    t0 = time.time(); L, it = lagr_lb.lagrangian_lb(inst, 211, tl=5); tl_ = time.time() - t0
    out["v3_211"] = {"lp": lb26[211], "lagr_5s": L, "lagr_iters": it, "lagr_seconds": tl_, "gurobi": grb[211], "lp_ge_lagr": lb26[211] >= L - 1e-6}
    print(f"   LP {lb26[211]:.2f} ({res26[211]['seconds']:.3f} s) ≥ Lagrangian {L:.2f} ({it} iterations, {tl_:.1f} s): {lb26[211] >= L - 1e-6}, Gurobi {grb[211]:.1f}", flush=True)

    # ---------------------------------------------------------------- 4. past tournaments
    print("4. Past tournaments", flush=True)
    out["v4_past"] = {}
    for y in (2018, 2014, 2002):
        inst_y = wcg.Instance.load(PAST[y]); n = len(inst_y.S.representatives())
        t0 = time.time(); res = lp_lb.rank_patterns_lp(PAST[y], "all", procs=a.procs); el = time.time() - t0
        lb = {p: r["lb"] for p, r in res.items() if r["feasible"]}
        rk = ranks_of(lb); lr = lagr_ranks(PAST_RANK[y])
        marks = {p: {"lb": lb.get(p), "lp_rank": rk.get(p), "lp_rank_strict": tie_ranks(lb, p)[0], "lp_rank_loose": tie_ranks(lb, p)[1],
                     "lagr_rank_5s": (lr.get(p) if lr else None)} for p in MARK.get(y, [])}
        top = sorted(lb, key=lambda p: lb[p])[:10]
        out["v4_past"][f"wc{y}"] = {
            "n": n, "feasible": len(lb), "wall": el, "per_pattern_inner": float(np.mean([r["seconds"] for r in res.values()])),
            "all_converged": all(r["converged"] for r in res.values()), "iters_mean": float(np.mean([r["iters"] for r in res.values()])),
            "cols_mean": float(np.mean([r["cols"] for r in res.values()])),
            "min_lb": min(lb.values()), "max_lb": max(lb.values()), "top10": [(p, lb[p]) for p in top],
            "distinct_lp_values": int(len(np.unique(np.round(list(lb.values()), 6)))),
            "marks": marks, "lb": {str(p): lb[p] for p in sorted(lb)}}
        print(f"   wc{y}: {n} schedules {el:.1f} s ({out['v4_past'][f'wc{y}']['per_pattern_inner']:.3f} s each), lb {min(lb.values()):,.1f}-{max(lb.values()):,.1f}"
              f" ({out['v4_past'][f'wc{y}']['distinct_lp_values']} distinct values), top3 {[(p, round(lb[p], 1)) for p in top[:3]]}", flush=True)
        for p, m in marks.items():
            print(f"      #{p}: lb {m['lb']:,.1f}  LP rank {m['lp_rank_strict']}-{m['lp_rank_loose']}/{n} (with ties)  (rank by Lagrangian 5 s {m['lagr_rank_5s']})", flush=True)

    # ---------------------------------------------------------------- 5. price-and-branch
    print("5. price-and-branch (ub_tl=1)", flush=True)
    out["v5_ub"] = []
    for name, path, pats in UB_CASES:
        inst_u = wcg.Instance.load(path); inst_u.S.representatives()
        for p in pats:
            row = {"instance": name, "pattern": p}
            for tag, kw in (("pure_1s", dict(ub_tl=1.0, ub_enrich=0)), ("enrich1000_1s", dict(ub_tl=1.0, ub_enrich=1000)),
                            ("enrich1000_5s", dict(ub_tl=5.0, ub_enrich=1000))):
                r = lp_lb.lp_lb(inst_u, p, **kw)
                ok = r["sol"] is not None and wcg.check_full(inst_u, r["sol"], inst_u.S.windows(inst_u.S.day_map(inst_u.S.representatives()[p])))
                row[tag] = {"ub": r["ub"], "checked": bool(ok), "ub_seconds": r["ub_seconds"], "cols_ip": r.get("cols_ip"), "lb": r["lb"],
                            "gap_pct": (None if r["ub"] is None else 100 * (r["ub"] - r["lb"]) / r["ub"])}
            out["v5_ub"].append(row)
            print(f"   {name} #{p}: lb {row['pure_1s']['lb']:,.1f} / "
                  + " / ".join(f"{t}: ub {('—' if row[t]['ub'] is None else f'{row[t]['ub']:,.1f}')} verified {row[t]['checked']} {row[t]['ub_seconds']:.2f}s cols {row[t]['cols_ip']}"
                               for t in ("pure_1s", "enrich1000_1s", "enrich1000_5s")), flush=True)

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)
    print(f"→ {a.out}")


if __name__ == "__main__":
    main()
