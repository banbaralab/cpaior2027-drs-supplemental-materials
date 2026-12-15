# -*- coding: utf-8 -*-
"""Compare indicators for ranking schedules (LP lower bound, Lagrangian lower bound, price-and-branch upper bound, etc.) against the "ground truth" of the sweep (best value of every schedule).

  Ground-truth data
    2026 real: ../2026-09-29_sweep_vs_lp/results/joined.csv (best ub180_best over 593 schedules x 180 s x 5 seeds; Gurobi lp_lb)
    wc2014 / wc2018: ../2026-10-05_rank_short/results/local_sweep/sweep_<inst>_*_s1.json (201 schedules x 180 s x 1 seed)
  Indicator file (--score): JSON. {pattern: number}, {pattern: {"lb": .., "ub": ..}}, or the form of lp_lb.py --out ("results": {pattern: {...}})
    --key selects which value in the dict to use (lb / ub / mix). mix = (lb + ub) / 2 (lb for schedules without ub)

  ../../.venv/bin/python eval_rank.py --inst real --score results/lp_real.json --key lb
  Output: rank of the best schedule, rank of schedules within +1%, Spearman, how many of the top-N best values fall in the top K
"""
import argparse, csv, glob, json, statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent


def truth(inst):
    """{pattern: best value (miles)}"""
    if inst == "real":
        rows = list(csv.DictReader(open(EXP / "2026-09-29_sweep_vs_lp/results/joined.csv")))
        return {int(r["pattern"]): float(r["ub180_best"]) for r in rows}
    out = {}
    for f in sorted(glob.glob(str(EXP / f"2026-10-05_rank_short/results/local_sweep/sweep_{inst}_*_s1.json"))):
        for k, v in json.load(open(f))["runs"].items():
            if v.get("miles") is not None: out[int(k)] = float(v["miles"])
    return out


def load_scores(path, key):
    j = json.load(open(path))
    if "results" in j and isinstance(j["results"], dict): j = j["results"]
    if "lb" in j and isinstance(j["lb"], dict): j = j["lb"]                       # the form of rank_all.py
    out = {}
    for p, v in j.items():
        if isinstance(v, dict):
            lb, ub = v.get("lb"), v.get("ub")
            if key == "lb": s = lb
            elif key == "ub": s = ub if ub is not None else float("inf")
            else: s = (lb + ub) / 2 if ub is not None else lb
        elif isinstance(v, (list, tuple)): s = v[0]
        else: s = v
        if s is not None: out[int(p)] = float(s)
    return out


def spearman(xs, ys):
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]: j += 1
            for k in range(i, j + 1): r[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return r
    rx, ry = ranks(xs), ranks(ys); n = len(xs); mx, my = sum(rx) / n, sum(ry) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry)); sxx = sum((a - mx) ** 2 for a in rx); syy = sum((b - my) ** 2 for b in ry)
    return sxy / (sxx * syy) ** 0.5 if sxx and syy else float("nan")


def evaluate(scores, tr, label=""):
    pats = [p for p in tr if p in scores]
    ranked = sorted(pats, key=lambda p: scores[p]); pos = {p: i + 1 for i, p in enumerate(ranked)}
    by_ub = sorted(pats, key=lambda p: tr[p]); best = tr[by_ub[0]]
    within = lambda g: [p for p in by_ub if tr[p] <= best * (1 + g)]
    res = {"label": label, "n": len(pats), "best_pattern": by_ub[0], "best_value": best, "best_rank": pos[by_ub[0]],
           "rank_within_1pct": [pos[p] for p in within(0.01)], "rank_within_2pct": [pos[p] for p in within(0.02)],
           "spearman": round(spearman([scores[p] for p in pats], [tr[p] for p in pats]), 3),
           "topK_capture": {K: {N: sum(1 for p in by_ub[:N] if pos[p] <= K) for N in (1, 3, 10)} for K in (10, 20, 30, 50)},
           "first_rank_of_top3": min(pos[p] for p in by_ub[:3]),
           "top10_by_score": [(p, round(scores[p], 1), round(tr[p], 1), by_ub.index(p) + 1) for p in ranked[:10]]}
    return res


def fmt(r):
    cap = " ".join(f"K={K}:" + "/".join(str(r['topK_capture'][K][N]) for N in (1, 3, 10)) for K in (10, 20, 30, 50))
    return (f"{r['label']}: n={r['n']} rank of best #{r['best_pattern']} ({r['best_value']:,.1f}) {r['best_rank']}, rank within +1% {r['rank_within_1pct']}, "
            f"within +2% {r['rank_within_2pct']}, Spearman {r['spearman']:+.3f}, number of best 1/3/10 in top K {cap}\n"
            f"  top 10 by indicator (schedule, indicator, best value, rank by best value): " + " ".join(f"#{p}({s:,.0f},{v:,.0f},rank {k})" for p, s, v, k in r["top10_by_score"]))


INST_PATH = {"real": EXP / "2026-09-29_system_pw/instances/real.json",
             "wc2014": EXP / "2026-10-04_past_cups/instances/wc2014.json", "wc2018": EXP / "2026-10-04_past_cups/instances/wc2018.json"}


def min_class(inst_name):
    """Set of schedules in the minimum gap class (schedules with the smallest Σ_teams |gap1 - gap2|). For checking whether the 2026 filtering also works for other tournaments"""
    from wcg import Instance
    S = Instance.load(INST_PATH[inst_name]).S; reps = S.representatives()
    w = {p: S.interval_within(reps[p]) for p in range(len(reps))}; m = min(w.values())
    return {p for p in w if w[p] == m}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--inst", required=True, help="real / wc2014 / wc2018")
    ap.add_argument("--score", nargs="+", required=True); ap.add_argument("--key", default="lb")
    ap.add_argument("--class-filter", action="store_true", help="filter to the minimum gap class before ranking (filter + indicator). Schedules outside the class are ranked last")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    tr = truth(a.inst); out = []
    cls = min_class(a.inst) if a.class_filter else None
    for f in a.score:
        sc = load_scores(f, a.key)
        if cls is not None:
            big = max(sc.values()) + 1
            sc = {p: (v if p in cls else big + v) for p, v in sc.items()}                 # schedules outside the class go to the back
        r = evaluate(sc, tr, f"{a.inst} {Path(f).name} [{a.key}{', filtered to class of ' + str(len(cls)) if cls is not None else ''}]")
        if cls is not None: r["class_size"] = len(cls); r["best_in_class"] = r["best_pattern"] in cls
        out.append(r); print(fmt(r))
    if a.out: json.dump(out, open(a.out, "w"), ensure_ascii=False, indent=1)
