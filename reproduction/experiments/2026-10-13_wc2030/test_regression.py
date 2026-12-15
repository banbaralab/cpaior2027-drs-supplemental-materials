# -*- coding: utf-8 -*-
"""Check that wcg / model_s / baseline / lagr_lb with the 2030 extensions (per-venue load venue_load, venue fixing other than host countries fixed)
are exactly the same as `../2026-10-04_past_cups/` on existing instances, and that the new features work on a synthetic instance.

  ../../.venv/bin/python test_regression.py

  1. Schedule enumeration: representatives() matches the old code in count and order for 2026 (real.json), 2018, 2014, 2002
  2. S model: on the same schedules (2026 #211, 2018 #43, 2014 #110, 2002 #0) the CpModel proto exactly matches the old one (table, r1set)
  3. Lagrangian lower bound: L of the first iteration matches the old one (using the behavior that a tiny tl returns after 1 iteration)
  4. Baseline model: the proto of build() exactly matches the old one
  5. Synthetic test: copy wc2018, fix B11 to "Volgograd Arena, Volgograd", and set that venue's venue_load to [1, 1]
     (other venues [3, 5], windows shortened to 2 days; with 3-day windows, 12 matches fall on R3 days 12-14, which is infeasible with the remaining 11 venues)
     (i) B disappears from the swap candidates (sym_classes / swap_groups_of). In a copy with C11 fixed, the number of representatives changes. save/load round trip
     (ii) the solution of S solved for 20 seconds has B11 = Volgograd, other matches do not use Volgograd, and check_full is True
     (iii) the same for the baseline solved for 30 seconds (if it finds a solution)
     (iv) lagrangian_lb runs without exceptions and returns a finite value
The old code is only read (not edited). Same-named modules from the 2 directories are loaded into separate namespaces with importlib.
"""
import copy, importlib, json, math, sys, tempfile, time, types
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "2026-10-04_past_cups"
PW = HERE.parent / "2026-09-29_system_pw"
MODS = ("wcg", "model_s", "baseline", "lagr_lb")
# (name, instance, schedules to compare)
INSTS = [("wc2026", PW / "instances/real.json", 211), ("wc2018", OLD / "instances/wc2018.json", 43),
         ("wc2014", OLD / "instances/wc2014.json", 110), ("wc2002", OLD / "instances/wc2002.json", 0)]
WORKERS = 8


def load_dir(d):
    """Load wcg / model_s / baseline / lagr_lb of d and return them as a namespace. wcg is loaded first, so `from wcg import ...` in model_s etc.
    sees the wcg of d. After loading, they are removed from sys.modules so they do not clash with same-named modules of another directory"""
    saved = {n: sys.modules.pop(n) for n in MODS if n in sys.modules}
    sys.path.insert(0, str(d))
    try:
        mods = {n: importlib.import_module(n) for n in MODS}
    finally:
        sys.path.pop(0)
        for n in MODS: sys.modules.pop(n, None)
        sys.modules.update(saved)
    return types.SimpleNamespace(**mods)


def proto_bytes(mo):
    """Full representation of a CpModel proto (text format, since the pybind CpModelProto of OR-Tools 9.15 has no SerializeToString.
    Contains all variables, constraints, and objectives in the order they were added)"""
    p = mo.Proto()
    return p.SerializeToString() if hasattr(p, "SerializeToString") else str(p).encode()


def synthetic(new, tmp, fixed_key, venue, name):
    """Instance copied from wc2018 with match fixed_key fixed to venue, that venue's load [1, 1], others [3, 5], and windows of 2 days"""
    j = json.loads((OLD / "instances/wc2018.json").read_text())
    st = copy.deepcopy(j["structure"]); vidx = j["venues"].index(venue)
    st["name"] = name; st["fixed"] = [fixed_key]; st["venue_load"] = {str(vidx): [1, 1]}; st["load"] = [3, 5]
    st["windows"] = [[i, 2] for i in range(1, st["ndays"])]
    j["name"] = name; j["structure"] = st; j["fixed"] = {fixed_key: venue}
    path = Path(tmp) / f"{name}.json"; path.write_text(json.dumps(j, ensure_ascii=False))
    return new.wcg.Instance.load(path), vidx, path


def main():
    new = load_dir(HERE); old = load_dir(OLD)
    fails = 0

    def check(name, ok, detail=""):
        nonlocal fails
        print(f"  [{'OK' if ok else 'NG'}] {name} {detail}", flush=True); fails += (not ok)

    insts = {name: (new.wcg.Instance.load(p), old.wcg.Instance.load(p), pat) for name, p, pat in INSTS}

    print("1. Schedule enumeration (count and order match between new and old)")
    for name, (inst_n, inst_o, _) in insts.items():
        rn = inst_n.S.representatives(); ro = inst_o.S.representatives()
        check(name, len(rn) == len(ro) and all(a == b for a, b in zip(rn, ro)), f"{len(rn)} / {len(ro)}")
        check(f"{name} sym_classes / host_idx / fixed_idx / allowed", inst_n.S.sym_classes() == inst_o.S.sym_classes()
              and inst_n.fixed_idx() == inst_o.host_idx() == inst_n.host_idx()
              and all(list(inst_n.allowed(m)) == list(inst_o.allowed(m)) for m in inst_n.S.matches)
              and all(inst_n.S.load_of(s) == inst_o.S.load for s in range(inst_n.S.nv)))

    print("2. S model proto (exact match between new and old)")
    for name, (inst_n, inst_o, pat) in insts.items():
        for enc in ("table", "r1set"):
            a = proto_bytes(new.model_s.SModel(inst_n, pat, enc=enc).mo); b = proto_bytes(old.model_s.SModel(inst_o, pat, enc=enc).mo)
            check(f"{name} #{pat} {enc}", a == b, f"{len(a):,} / {len(b):,} bytes")

    print("3. Lagrangian lower bound (L of the first iteration matches between new and old)")
    for name, (inst_n, inst_o, pat) in insts.items():
        L1, i1 = new.lagr_lb.lagrangian_lb(inst_n, pat, tl=1e-9); L2, i2 = old.lagr_lb.lagrangian_lb(inst_o, pat, tl=1e-9)
        check(f"{name} #{pat}", i1 == i2 == 1 and abs(L1 - L2) < 1e-6, f"{L1:,.3f} ({i1} it) / {L2:,.3f} ({i2} it)")

    print("4. Baseline model proto (exact match between new and old)")
    for name, (inst_n, inst_o, _) in insts.items():
        a = proto_bytes(new.baseline.build(inst_n)[0]); b = proto_bytes(old.baseline.build(inst_o)[0])
        check(name, a == b, f"{len(a):,} / {len(b):,} bytes")

    print("5. Synthetic test (copy of wc2018: B11 fixed to Volgograd, that venue's load [1, 1])")
    from ortools.sat.python import cp_model
    venue = "Volgograd Arena, Volgograd"
    with tempfile.TemporaryDirectory() as tmp:
        inst, vidx, path = synthetic(new, tmp, "B11", venue, "wc2018_fixB11")
        S = inst.S; B11 = ("B", 1, 1); n18 = len(insts["wc2018"][0].S.representatives())
        # (i) symmetry and save/load
        reps = S.representatives()
        check("(i) structure: fixed_matches / fixed_g / venue_load", S.fixed_matches == {B11} and S.fixed_g == {"B"} and S.load_of(vidx) == (1, 1)
              and S.load_of((vidx + 1) % S.nv) == (3, 5))
        check("(i) fixed_idx contains B11 (3 host-country matches + 1)", inst.fixed_idx().get(B11) == vidx and len(inst.fixed_idx()) == 4)
        check("(i) allowed: B11 only its fixed venue; other matches cannot use Volgograd", inst.allowed(B11) == [vidx]
              and all(vidx not in inst.allowed(m) for m in S.matches if m != B11), f"full={sorted(inst.full)}")
        check("(i) B disappears from sym_classes / swap_groups_of", all("B" not in c for c in S.sym_classes())
              and all("B" not in pr for pat in reps for pr in S.swap_groups_of(pat)) and "B" in S.pinned_g, f"sym_classes={S.sym_classes()}")
        check("(i) fixing only in R1 does not change the number of representatives (B had no swap partner to begin with)", len(reps) == n18, f"{len(reps)} / {n18}")
        instC, _, _ = synthetic(new, tmp, "C11", venue, "wc2018_fixC11")
        repsC = instC.S.representatives()
        check("(i) fixing C11 removes the class [C, D] and increases the number of representatives", instC.S.sym_classes() == [] and len(repsC) > n18, f"{len(repsC)} > {n18}")
        inst.save(Path(tmp) / "roundtrip.json"); inst2 = new.wcg.Instance.load(Path(tmp) / "roundtrip.json")
        check("(i) save/load round trip", inst2.fixed_idx() == inst.fixed_idx() and inst2.S.venue_load == S.venue_load
              and inst2.S.fixed_matches == S.fixed_matches and inst2.idist == inst.idist and inst2.S.json == S.json)
        # (ii) S model
        pat = 43
        new.model_s.SModel(inst, pat, enc="r1set")                        # r1set can also be built (the fixed match enters the one-sided set table)
        t0 = time.monotonic(); r = new.model_s.solve_pattern(inst, pat, 20, WORKERS, 1)
        sol = r["sol_raw"]
        ok = sol is not None and sol[B11] == vidx and sum(1 for s in sol.values() if s == vidx) == 1 \
            and new.wcg.check_full(inst, sol, S.windows(S.day_map(reps[pat])))
        check(f"(ii) S #{pat} 20 seconds: B11 = Volgograd, others do not use it, check_full", ok,
              f"{r['status']} {r['miles']} mi ({time.monotonic() - t0:.0f}s)" if sol is not None else r["status"])
        # (iii) baseline model
        mo, x, y, teams, T, DR = new.baseline.build(inst)
        sv = cp_model.CpSolver(); sv.parameters.max_time_in_seconds = 30; sv.parameters.num_workers = WORKERS; sv.parameters.random_seed = 1
        t0 = time.monotonic(); st = sv.Solve(mo)
        if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            bsol, bday = new.baseline.extract(inst, sv, y, DR)
            ok = bsol[B11] == vidx and sum(1 for s in bsol.values() if s == vidx) == 1 and bday[B11] == S.r1["B"][1] \
                and new.wcg.check_full(inst, bsol, S.windows(bday))
            check("(iii) baseline 30 seconds: B11 = Volgograd, others do not use it, check_full", ok,
                  f"{sv.StatusName(st)} {new.wcg.cost(S, bsol, inst.dist):,.1f} mi ({time.monotonic() - t0:.0f}s)")
        else:
            print(f"  (the baseline found no solution in 30 seconds: {sv.StatusName(st)}; checked only when a solution is found)")
            check("(iii) baseline 30 seconds: not infeasible", st != cp_model.INFEASIBLE, sv.StatusName(st))
        # (iv) Lagrangian lower bound
        try:
            L, it = new.lagr_lb.lagrangian_lb(inst, pat, tl=1.0)
            check(f"(iv) lagrangian_lb #{pat} 1 second: finite", math.isfinite(L), f"{L:,.1f} ({it} it)")
        except Exception as e:                                             # noqa: BLE001
            check("(iv) lagrangian_lb runs without exceptions", False, repr(e))
    print("NG:", fails)
    return fails


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
