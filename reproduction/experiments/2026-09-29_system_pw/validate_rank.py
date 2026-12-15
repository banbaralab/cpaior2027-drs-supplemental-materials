# -*- coding: utf-8 -*-
"""On the real data, check how close the ranking by the Lagrangian lower bound (tl seconds) is to the ranking by the column-generation LP lower bound LB_k, and at which rank #211 is.

  ../../.venv/bin/python validate_rank.py --tl 5 --procs 6     # results/lagr_rank_real_5s.json
"""
import argparse, csv, json, math, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from wc import representatives, interval_within
from lagr_lb import rank_patterns

HERE = Path(__file__).resolve().parent


def spearman(a, b):
    ks = sorted(a); ra = {p: i for i, p in enumerate(sorted(ks, key=lambda p: a[p]))}; rb = {p: i for i, p in enumerate(sorted(ks, key=lambda p: b[p]))}
    n = len(ks); ma = mb = (n - 1) / 2
    cov = sum((ra[p] - ma) * (rb[p] - mb) for p in ks); va = math.sqrt(sum((ra[p] - ma) ** 2 for p in ks)); vb = math.sqrt(sum((rb[p] - mb) ** 2 for p in ks))
    return cov / (va * vb)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tl", type=float, default=5); ap.add_argument("--procs", type=int, default=6)
    ap.add_argument("--all", action="store_true", help="all 593 without class filtering")
    a = ap.parse_args()
    reps = representatives(); w = {p: interval_within(*reps[p]) for p in range(len(reps))}
    pats = list(range(len(reps))) if a.all else [p for p in w if w[p] == min(w.values())]
    t0 = time.monotonic()
    lbs = rank_patterns(str(HERE / "instances/real.json"), pats, tl=a.tl, procs=a.procs)
    el = time.monotonic() - t0
    lp = {int(r["pattern"]): float(r["lp_lb"]) for r in csv.DictReader(open(HERE / "../2026-09-24_lp_top50/results/lp_order.csv"))}
    ub = {int(r["pattern"]): float(r["best"]) for r in csv.DictReader(open(HERE / "../2026-09-29_sweep_vs_lp/results/sweep593_180s_5seeds.csv"))}
    L = {p: lbs[p][0] for p in pats}
    order = sorted(pats, key=lambda p: L[p]); rank = {p: i + 1 for i, p in enumerate(order)}
    lp_order = sorted(pats, key=lambda p: lp[p]); lp_rank = {p: i + 1 for i, p in enumerate(lp_order)}
    ub_top = sorted(pats, key=lambda p: ub[p])[:10]
    out = {"tl": a.tl, "n": len(pats), "seconds": round(el, 1), "rank_211": rank[211], "lp_rank_211": lp_rank[211],
           "spearman_vs_lpk": round(spearman(L, {p: lp[p] for p in pats}), 3), "spearman_vs_ub180": round(spearman(L, {p: ub[p] for p in pats}), 3),
           "ratio_211": round(L[211] / lp[211], 4), "ub_top10_ranks": {p: rank[p] for p in ub_top},
           "top20_captures_ub_top10": sum(1 for p in ub_top if rank[p] <= 20),
           "ranking": [{"rank": i + 1, "pattern": p, "L": round(L[p], 1), "lp": lp[p], "ub180": ub[p]} for i, p in enumerate(order)]}
    (HERE / f"results/lagr_rank_real_{int(a.tl)}s{'_all' if a.all else ''}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "ranking"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
