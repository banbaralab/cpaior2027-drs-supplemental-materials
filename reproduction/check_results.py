# -*- coding: utf-8 -*-
"""Print the numbers of the tables of the paper and the count of the optimality proof from the result files (standard library only).

    python check_results.py

  Table S3 : total travel distance after four hours (2026WC and 2030WC x 3 methods x 3 runs)
  Table S4 : results after 30 minutes on the 51 instances with relocated venues
  Sect. 5.5: proof that 29,552.1 miles is optimal (all 593 candidates)
Table 2 (numbers of candidates) needs OR-Tools; see README.md.
The distances are recomputed from the obtained solutions with the unrounded distances (`miles` in the JSON files).
"""
import glob, json, os

E = os.path.join(os.path.dirname(os.path.abspath(__file__)), "experiments")
load = lambda rel: json.load(open(os.path.join(E, rel)))


def drs_at(d, t):
    """Shortest distance among the solutions found by DRS (result d) within t seconds from the start."""
    return min(r["miles"] for r in d["runs"]
               if r.get("miles") is not None and "t_start" in r and r["t_start"] + (r.get("time_to_best") or 0) <= t)


print("Table S3: total travel distance after four hours (miles)")
avg = {}
for inst, name in (("real", "2026WC"), ("wc2030_64", "2030WC")):
    rows = (("Existing (Gurobi)", [load(f"2026-10-26_timealloc/results/condor/grb/grb_{inst}_s{s}.json")["miles"] for s in (1, 2, 3)]),
            ("Existing (CP-SAT)", [load(f"2026-10-26_timealloc/results/condor/base/base_{inst}_s{s}.json")["miles"] for s in (1, 2, 3)]),
            # DRS on 2030WC was run for eight hours; take the value at four hours (14,400 s)
            ("DRS", [drs_at(load(f"2026-11-11_rollgrow/results/condor/TA_{inst}_s{s}.json"), 14400) for s in (1, 2, 3)]))
    for meth, v in rows:
        avg[name, meth] = sum(v) / 3
        print(f"  {name}  {meth:<18} " + "  ".join(f"{x:9,.1f}" for x in v) + f"   average {sum(v) / 3:9,.1f}   range {max(v) - min(v):7,.1f}")
    for meth in ("Existing (Gurobi)", "Existing (CP-SAT)"):
        print(f"    the average of DRS is {100 * (1 - avg[name, 'DRS'] / avg[name, meth]):.1f}% shorter than that of {meth}")

print("\nTable S4: total travel distance after 30 minutes on the 51 instances (miles)")
R = {}
for f in glob.glob(os.path.join(E, "2026-11-23_variants/results/condor/*.json")):
    kind, inst = os.path.basename(f)[:-5].split("_")[:2]
    d = json.load(open(f))
    R.setdefault(inst, {})[kind] = d["miles"] if "miles" in d else d["best"]["miles"]
names = {"grb": "Existing (Gurobi)", "cpsat": "Existing (CP-SAT)", "TA": "DRS"}
best = {k: sum(1 for i in R if min(R[i], key=R[i].get) == k) for k in names}
for k, nm in names.items():
    line = f"  {nm:<18} average {sum(R[i][k] for i in R) / len(R):9,.1f}   best on {best[k]:2d} instances"
    if k != "TA":
        n = sum(1 for i in R if R[i]["TA"] < R[i][k])
        p = 100 * sum((R[i][k] - R[i]["TA"]) / R[i][k] for i in R) / len(R)
        line += f"   DRS shorter on {n} / {len(R)} instances (by {p:.1f}% on average)"
    print(line)
gain = [1 - R[i]["TA"] / min(R[i]["grb"], R[i]["cpsat"]) for i in R]
print(f"  compared with the better existing formulation: {100 * sum(gain) / len(gain):.1f}% shorter on average, at least 5% on {sum(g >= 0.05 for g in gain)} instances, at least 10% on {sum(g >= 0.10 for g in gain)} instances")

print("\nSect. 5.5: proof that 29,552.1 miles is optimal")
steps = ("2026-09-22_optimality_211", "2026-09-24_lb_vs_proof", "2026-09-25_prove_all",
         "2026-09-29_prove_rest", "2026-10-07_prove_rest54", "2026-10-21_prove7")
closed = {}
for step in steps:
    for f in sorted(glob.glob(os.path.join(E, step, "results", "**", "*.json"), recursive=True)):
        r = json.load(open(f)).get("result") or {}
        p = r.get("pattern")
        if p is None or p in closed:
            continue
        if r["status"] == "INFEASIBLE" and (r.get("flags") or {}).get("ub") == 29552.2:
            closed[p] = step          # infeasible under the bound 29,552.2 = no solution shorter than 29,552.1 for this candidate
        elif r["status"] == "OPTIMAL" and p == 211:
            closed[p] = step          # the candidate of the best solution (#211) was solved to the optimal value 29,552.1
            print(f"  candidate #211: {r['status']}, {r['miles']:,.1f} miles")
for step in steps:
    print(f"  {step:<28} {sum(1 for v in closed.values() if v == step):3d} candidates")
print(f"  total {len(closed)} / 593 candidates" + ("" if len(closed) == 593 else f" (missing: {sorted(set(range(593)) - set(closed))})"))
