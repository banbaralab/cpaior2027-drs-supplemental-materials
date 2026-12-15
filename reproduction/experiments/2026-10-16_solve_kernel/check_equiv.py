# -*- coding: utf-8 -*-
"""Empirical check of whether the best solution of the baseline (the monolithic model of the paper) can be expressed in DRS's lower-level S model (venue assignment with a fixed day schedule).

  ../../.venv/bin/python check_equiv.py                 # all steps (about 15 min)
  ../../.venv/bin/python check_equiv.py --quick         # steps 1-3 only (tens of seconds)

Steps
  1. Read sol / days / miles of the baseline results (../2026-10-13_wc2030/results/long7200/baseline_*.json)
  2. Build the day-schedule pattern from days and map it to its representative (index in representatives) with Structure.canon. Permute groups within
     the symmetry class to match the representative, and reorder the match keys of the solution by the same permutation (swap_groups)
  3. Fix the baseline solution completely in v of SModel(sym=True / False) and solve with tl=60 -> is it feasible, and does the objective equal the baseline miles?
     If infeasible, find the cause with copies of the model that drop one constraint family at a time (and also count violations per constraint directly in Python)
  4. Solve with the baseline solution as a hint, tl=120, 10 workers, seed=1 -> value and time of the first solution, best and lower bound after 120 s
  5. Solve #874 (the day schedule of baseline s3) with ub=40300 for 180 s, 10 workers, seed=1,2 -> is a solution found, its value and time
Results go to results/check_equiv.json and stdout. The code of ../2026-10-13_wc2030/ (wcg / model_s) is only read, never edited.
"""
import argparse, json, sys, time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
WC = HERE / ".." / "2026-10-13_wc2030"
sys.path.insert(0, str(WC))
from ortools.sat.python import cp_model                                   # noqa: E402
from wcg import SCALE, Instance, check_full, cost, integer_cost, parse_key, sol_from_json   # noqa: E402
from model_s import SModel, canon_hint, solve_pattern                     # noqa: E402

CASES = [  # (baseline result file, instance, day-schedule number stated in the README)
    ("baseline_wc2030_s1.json", "wc2030.json", 728),
    ("baseline_wc2030_s2.json", "wc2030.json", 1025),
    ("baseline_wc2030_s3.json", "wc2030.json", 874),
    ("baseline_wc2030_18_s1.json", "wc2030_18.json", 1021),
]
RES_DIR = WC / "results" / "long7200"
INST_DIR = WC / "instances"
OUT = HERE / "results" / "check_equiv.json"


# ---------------------------------------------------------------- step 2: baseline days -> representative day schedule and reordered solution
def pattern_of_days(S, days):
    """Build {g: (d2a, d2b, d3)} from the baseline days (match -> day). Also cross-checks the R1 days and the common R3 day"""
    pat = {}
    for g in S.groups:
        d1 = (days[(g, 1, 0)], days[(g, 1, 1)])
        assert d1 == S.r1[g], (g, d1, S.r1[g])
        assert days[(g, 3, 0)] == days[(g, 3, 1)], (g, days[(g, 3, 0)], days[(g, 3, 1)])
        pat[g] = (days[(g, 2, 0)], days[(g, 2, 1)], days[(g, 3, 0)])
    return pat


def map_to_representative(S, pat, sol):
    """Find the representative p in the same symmetry class as pat, compute the group permutation perm (baseline g -> representative h) and the
    position relabeling relabel, and map the solution to the match keys of the representative. Returns (p, sol2, perm, relabel); p = None if not found"""
    reps = S.representatives()
    key = S.canon(pat)
    p = next((i for i, r in enumerate(reps) if S.canon(r) == key), None)
    if p is None: return None, None, None, None
    rep = reps[p]
    norm = lambda g, v: v if g in S.no_relabel_g else (min(v[:2]), max(v[:2]), v[2])
    perm = {g: g for g in S.groups}
    for c in S.sym_classes():
        used = set()
        for g in c:
            h = next(h for h in c if h not in used and norm(h, rep[h]) == norm(g, pat[g]))
            used.add(h); perm[g] = h
    # groups that need the relabeling of positions 1<->2, 3<->4 (swaps match labels 0<->1 in R2 and R3)
    relabel = {g for g in S.groups if rep[perm[g]] != pat[g]}
    assert all(g not in S.no_relabel_g and rep[perm[g]] == (pat[g][1], pat[g][0], pat[g][2]) for g in relabel), relabel
    sol2 = {}
    for (g, r, i), s in sol.items():
        j = (1 - i) if (g in relabel and r in (2, 3)) else i
        sol2[(perm[g], r, j)] = s
    assert all(rep[h] == {perm[g]: (pat[g] if g not in relabel else (pat[g][1], pat[g][0], pat[g][2])) for g in S.groups}[h] for h in S.groups)
    return p, sol2, perm, relabel


# ---------------------------------------------------------------- step 3: direct check per constraint, and model copies dropping one family at a time
def violations(inst, pat, sol, sym):
    """Check the constraints of SModel one by one in Python. Returns the list of violations (empty if all are satisfied)"""
    S = inst.S; day = S.day_map(pat); wins = S.windows(day); host = inst.fixed_idx(); out = []
    for m in S.matches:
        if not 0 <= sol[m] < S.nv: out.append(("domain", m, sol[m]))
        if sol[m] not in inst.allowed(m): out.append(("allowed/full", m, sol[m]))
    for m, s in host.items():
        if sol[m] != s: out.append(("host_fixed", m, sol[m], s))
    for (a, L), w in zip(S.windows_spec, wins):
        if len({sol[m] for m in w}) != len(w): out.append(("window", (a, L), sorted(Counter(sol[m] for m in w).items())))
    c = Counter(sol.values())
    for s in range(S.nv):
        lo, hi = S.load_of(s)
        if not lo <= c.get(s, 0) <= hi: out.append(("load", s, c.get(s, 0), (lo, hi)))
    for w in wins:
        hs = {host[m] for m in w if m in host}
        for m in w:
            if m not in host and sol[m] in hs: out.append(("fix_host_pre", m, sol[m]))
    if sym:
        for g in S.groups:
            for r in (1, 2, 3):
                if (g, r, 0) in host or (g, r, 1) in host or day[(g, r, 0)] != day[(g, r, 1)]: continue
                if not sol[(g, r, 0)] < sol[(g, r, 1)]: out.append(("sym_round_order", g, r, sol[(g, r, 0)], sol[(g, r, 1)]))
        for a, b in S.swap_groups_of(pat):
            ma = min(sol[(a, 1, 0)], sol[(a, 1, 1)]); mb = min(sol[(b, 1, 0)], sol[(b, 1, 1)])
            if not ma < mb: out.append(("sym_group_order", a, b, ma, mb))
    return out


FAMILIES = ("allowed", "host", "window", "load", "fixhost_pre", "sym_round", "sym_group", "objective_table")


def replica_feasible(inst, pat, sol, sym, skip, tl=20):
    """Fix the solution completely in a copy of SModel with one constraint family (skip) removed, and solve. True if feasible"""
    S = inst.S; NV = S.nv; day = S.day_map(pat); wins = S.windows(day); host = inst.fixed_idx(); ID = inst.idist
    mo = cp_model.CpModel(); v = {m: mo.NewIntVar(0, NV - 1, "") for m in S.matches}
    u = {m: [mo.NewBoolVar("") for s in range(NV)] for m in S.matches}
    for m in S.matches:
        mo.AddExactlyOne(u[m]); mo.Add(v[m] == sum(s * u[m][s] for s in range(NV)))
    if skip != "allowed":
        for m in S.matches:
            al = set(inst.allowed(m))
            for s in range(NV):
                if s not in al: mo.Add(u[m][s] == 0)
    if skip != "host":
        for m, s in host.items(): mo.Add(v[m] == s)
    if skip != "window":
        for w in wins: mo.AddAllDifferent([v[m] for m in w])
    if skip != "load":
        for s in range(NV):
            lo, hi = S.load_of(s); tot = sum(u[m][s] for m in S.matches); mo.Add(tot >= lo); mo.Add(tot <= hi)
    if skip != "fixhost_pre":
        for w in wins:
            hs = [host[m] for m in w if m in host]
            for m in w:
                if m in host: continue
                for s in hs: mo.Add(u[m][s] == 0)
    if sym and skip != "sym_round":
        for g in S.groups:
            for r in (1, 2, 3):
                if (g, r, 0) in host or (g, r, 1) in host or day[(g, r, 0)] != day[(g, r, 1)]: continue
                mo.Add(v[(g, r, 0)] < v[(g, r, 1)])
    if sym and skip != "sym_group":
        for g1, g2 in S.swap_groups_of(pat):
            m1 = mo.NewIntVar(0, NV - 1, ""); m2 = mo.NewIntVar(0, NV - 1, "")
            mo.AddMinEquality(m1, [v[(g1, 1, 0)], v[(g1, 1, 1)]]); mo.AddMinEquality(m2, [v[(g2, 1, 0)], v[(g2, 1, 1)]]); mo.Add(m1 < m2)
    if skip != "objective_table":
        hi = max(max(r) for r in ID); tbl = [(i, j, ID[i][j]) for i in range(NV) for j in range(NV)]; terms = []
        for a, b in S.pairs:
            q = mo.NewIntVar(0, hi, ""); mo.AddAllowedAssignments([v[a], v[b], q], tbl); terms.append(q)
        mo.Minimize(sum(terms))
    for m in S.matches: mo.Add(v[m] == sol[m])
    sv = cp_model.CpSolver(); sv.parameters.max_time_in_seconds = tl; sv.parameters.num_workers = 1
    return sv.Solve(mo) in (cp_model.OPTIMAL, cp_model.FEASIBLE)


def solve_fixed(inst, p, sol, sym, tl=60):
    """Fix the solution completely in SModel and solve. With sym=True, reorder with canon_hint first"""
    t0 = time.monotonic()
    M = SModel(inst, p, enc="table", sym=sym)
    fixed = canon_hint(inst.S, sol, M.swaps, M.host, M.day) if sym else dict(sol)
    for m in inst.S.matches: M.mo.Add(M.v[m] == fixed[m])
    sv = cp_model.CpSolver(); sv.parameters.max_time_in_seconds = tl; sv.parameters.num_workers = 1
    st = sv.Solve(M.mo)
    ok = st in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    obj = round(sv.ObjectiveValue() / SCALE, 1) if ok else None
    return {"status": sv.StatusName(st), "feasible": ok, "objective": obj, "seconds": round(time.monotonic() - t0, 2),
            "violations_direct": [list(map(str, x)) for x in violations(inst, M.pat, fixed, sym)],
            "n_swaps": len(M.swaps), "fixed_sol": fixed}


# ---------------------------------------------------------------- main
def fmt(x):
    return "—" if x is None else (f"{x:,.1f}" if isinstance(x, float) else str(x))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="steps 1-3 only")
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--hint-tl", type=float, default=120); ap.add_argument("--ub-tl", type=float, default=180)
    ap.add_argument("--ub", type=float, default=40300); ap.add_argument("--ub-pattern", type=int, default=874)
    ap.add_argument("--ub-seeds", default="1,2")
    a = ap.parse_args()
    T0 = time.monotonic()
    import ortools
    res = {"date": time.strftime("%F %T"), "ortools": getattr(ortools, "__version__", "?"), "workers": a.workers,
           "step2_mapping": [], "step3_fixed": [], "step4_hint": [], "step5_ub": []}
    insts = {}; prepared = []

    def save():
        res["elapsed_total_s"] = round(time.monotonic() - T0, 1)
        OUT.parent.mkdir(parents=True, exist_ok=True); OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1))

    # ---- steps 1 and 2
    print("## Steps 1 and 2: best baseline solution -> representative day schedule (canon) and reordered solution", flush=True)
    print(f"{'file':<28} {'base miles':>10} {'objective':>9} {'sched':>6} {'README':>6} {'match':>4} {'permutation':<22} {'pair sum':>9} {'check_full':>10}")
    for fn, iname, expect in CASES:
        b = json.loads((RES_DIR / fn).read_text())
        if iname not in insts: insts[iname] = Instance.load(INST_DIR / iname)
        inst = insts[iname]; S = inst.S
        sol = sol_from_json(b["sol"]); days = {parse_key(k): int(d) for k, d in b["days"].items()}
        pat = pattern_of_days(S, days)
        t = time.monotonic(); p, sol2, perm, relabel = map_to_representative(S, pat, sol); t_map = time.monotonic() - t
        row = {"file": fn, "instance": inst.name, "seed": b["seed"], "baseline_miles": b["miles"], "baseline_objective": b["objective"],
               "baseline_bound": b["bound"], "pattern": p, "readme_pattern": expect, "match_readme": p == expect,
               "pattern_days": {g: list(pat[g]) for g in S.groups}, "perm": {g: h for g, h in (perm or {}).items() if g != h},
               "relabel": sorted(relabel or []), "sym_classes": S.sym_classes(), "n_patterns": len(S.representatives()), "map_seconds": round(t_map, 1)}
        if p is not None:
            rep = S.representatives()[p]; wins = S.windows(S.day_map(rep))
            row.update({"pair_objective": round(integer_cost(S, sol2, inst.idist) / SCALE, 1), "pair_miles": round(cost(S, sol2, inst.dist), 1),
                        "check_full": check_full(inst, sol2, wins), "pattern_feasible": S.pattern_feasible(pat),
                        "swap_groups_of_rep": S.swap_groups_of(rep)})
            prepared.append((fn, inst, p, sol2, b))
        res["step2_mapping"].append(row)
        sw = ",".join(f"{g}→{h}" for g, h in row["perm"].items()) or "none"
        print(f"{fn:<28} {fmt(b['miles']):>10} {fmt(b['objective']):>9} {('#' + str(p)) if p is not None else 'not found':>6} {'#' + str(expect):>6} "
              f"{'○' if p == expect else '×':>4} {sw:<22} {fmt(row.get('pair_objective')):>9} {str(row.get('check_full')):>10}", flush=True)
    save()

    # ---- step 3
    print("\n## Step 3: baseline solution completely fixed in the S model (tl=60)", flush=True)
    print(f"{'file':<28} {'sched':>6} {'sym':>5} {'status':<10} {'objective':>9} {'= base':>8} {'sec':>6} {'direct violations':<20}")
    for fn, inst, p, sol2, b in prepared:
        for sym in (True, False):
            r = solve_fixed(inst, p, sol2, sym)
            fixed = r.pop("fixed_sol")
            r.update({"file": fn, "pattern": p, "sym": sym, "equals_baseline_objective": (r["objective"] is not None and abs(r["objective"] - b["objective"]) < 0.05)})
            if not r["feasible"]:  # drop one constraint family at a time and see which removal makes it feasible
                r["feasible_when_skipping"] = [f for f in FAMILIES if replica_feasible(inst, inst.S.representatives()[p], fixed, sym, f)]
            res["step3_fixed"].append(r)
            vi = "none" if not r["violations_direct"] else ", ".join(x[0] for x in r["violations_direct"])
            extra = "" if r["feasible"] else f"  feasible when dropping: {r.get('feasible_when_skipping')}"
            print(f"{fn:<28} {'#' + str(p):>6} {str(sym):>5} {r['status']:<10} {fmt(r['objective']):>9} {'○' if r['equals_baseline_objective'] else '×':>8} "
                  f"{r['seconds']:>6.2f} {vi:<20}{extra}", flush=True)
    save()
    if a.quick:
        print(f"\n(--quick) total {time.monotonic() - T0:.0f}s"); return

    # ---- step 4
    print(f"\n## Step 4: solve the S model with the baseline solution as a hint (tl={a.hint_tl:.0f}, workers={a.workers}, seed=1)", flush=True)
    print(f"{'file':<28} {'sched':>6} {'first sol':>10} {'time':>7} {'hint rep':>8} {'best':>10} {'reached':>8} {'LB':>10} {'status':<9} {'improve':>7}")
    for fn, inst, p, sol2, b in prepared:
        log = HERE / "results" / f"hint_{inst.name}_{p}.cpsat.log"
        r = solve_pattern(inst, p, a.hint_tl, a.workers, 1, enc="table", hint=sol2, logfile=str(log))
        r.pop("sol_raw"); tr = r["trajectory"]
        first = tr[0] if tr else None
        row = {"file": fn, "instance": inst.name, "pattern": p, "baseline_objective": b["objective"], "first_solution": first,
               "hint_reproduced": first is not None and abs(first[1] - b["objective"]) < 0.05,
               "best_objective": r["objective"], "best_miles": r["miles"], "bound": r["bound"], "time_to_best": r["time_to_best"],
               "status": r["status"], "seconds": r["seconds"], "improvement_vs_baseline": None if r["objective"] is None else round(b["objective"] - r["objective"], 1),
               "trajectory": tr, "sol": r["sol"], "log": log.name}
        res["step4_hint"].append(row); save()
        print(f"{fn:<28} {'#' + str(p):>6} {fmt(first[1] if first else None):>10} {fmt(first[0] if first else None):>7} {'○' if row['hint_reproduced'] else '×':>8} "
              f"{fmt(r['objective']):>10} {fmt(r['time_to_best']):>8} {fmt(r['bound']):>10} {r['status']:<9} {fmt(row['improvement_vs_baseline']):>7}", flush=True)

    # ---- step 5
    inst = insts["wc2030.json"]
    print(f"\n## Step 5: solve #{a.ub_pattern} with ub={a.ub:.0f} (tl={a.ub_tl:.0f}, workers={a.workers})", flush=True)
    print(f"{'seed':>4} {'status':<10} {'first sol':>10} {'time':>7} {'best':>10} {'reached':>8} {'LB':>10} {'#sols':>6}")
    for seed in [int(s) for s in a.ub_seeds.split(",") if s]:
        log = HERE / "results" / f"ub_{inst.name}_{a.ub_pattern}_s{seed}.cpsat.log"
        r = solve_pattern(inst, a.ub_pattern, a.ub_tl, a.workers, seed, enc="table", ub=a.ub, logfile=str(log))
        r.pop("sol_raw"); tr = r["trajectory"]; first = tr[0] if tr else None
        row = {"pattern": a.ub_pattern, "ub": a.ub, "seed": seed, "status": r["status"], "first_solution": first, "best_objective": r["objective"],
               "best_miles": r["miles"], "bound": r["bound"], "time_to_best": r["time_to_best"], "seconds": r["seconds"], "n_solutions": len(tr),
               "trajectory": tr, "sol": r["sol"], "log": log.name}
        res["step5_ub"].append(row); save()
        print(f"{seed:>4} {r['status']:<10} {fmt(first[1] if first else None):>10} {fmt(first[0] if first else None):>7} {fmt(r['objective']):>10} "
              f"{fmt(r['time_to_best']):>8} {fmt(r['bound']):>10} {len(tr):>6}", flush=True)
    save()
    print(f"\ntotal {time.monotonic() - T0:.0f}s -> {OUT}")


if __name__ == "__main__":
    main()
