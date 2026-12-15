# -*- coding: utf-8 -*-
"""F2: "group-level outer LNS" from a stagnated solution. Free the venues of k groups only, fix the remaining matches to the venues of the incumbent, and solve that
subproblem with the S model (without symmetry ordering, since it interferes with partial fixing); if it improves, replace the incumbent and continue.

  ../../.venv/bin/python e2.py

  (a) #874 (solution 40,396.6 of one 30-min run on 10/15): k=4 random x 10 runs x 20 s. OPTIMAL with no change proves "locally optimal in that 4-group neighborhood"
  (b) #874: k=6 x 8 runs x 30 s
  (c) #874: free all groups whose venues differ from the baseline s3 solution (40,213.1), fix only the identical groups x 300 s x 1 run (the target lies in the neighborhood)
  (d) #75 (DRS best 40,315.5): the k that improved in (a)(b) (6 if none) x 16 runs x 30 s
Results go to results/e2.jsonl (one line per run) and results/e2_summary.json.
"""
import json, random, sys, time
from common import HERE, INST_DIR, Instance, run_s
from wcg import sol_from_json, parse_key, integer_cost, check_full
from check_equiv import pattern_of_days, map_to_representative

ISO = HERE / ".." / "2026-10-15_isolate" / "results"
BASE = HERE / ".." / "2026-10-13_wc2030" / "results" / "long7200"
OUT = HERE / "results" / "e2.jsonl"
inst = Instance.load(str(INST_DIR / "wc2030.json")); S = inst.S
WORKERS = 10


def obj(sol):
    return round(integer_cost(S, sol, inst.idist) / 10, 1)


def lns(stage, p, inc, k, n, tl, seed, free_fixed=None):
    """n runs starting from inc. If free_fixed is given, free those groups (1 run). Returns the final incumbent"""
    rnd = random.Random(seed); t0 = time.monotonic()
    wins = S.windows(S.day_map(S.representatives()[p]))
    for i in range(n):
        free = free_fixed if free_fixed else sorted(rnd.sample(S.groups, k))
        fix = {m: s for m, s in inc.items() if m[0] not in free}
        before = obj(inc)
        r = run_s(inst, p, tl, WORKERS, seed * 100 + i, model="nosym", fix=fix, hint=inc)
        new = r.pop("sol_raw")
        improved = new is not None and r["objective"] < before - 1e-6
        if improved:
            assert check_full(inst, new, wins), "subproblem solution does not pass check_full"
            inc = new
        rec = dict(stage=stage, pattern=p, k=len(free), free=free, i=i, tl=tl, seed=seed * 100 + i, before=before,
                   after=obj(inc), improved=improved, status=r["status"], solver_status=r["solver_status"], bound=r["bound"],
                   seconds=r["seconds"], time_to_best=r["time_to_best"], elapsed=round(time.monotonic() - t0, 1))
        with open(OUT, "a") as fh: fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"{time.strftime('%H:%M:%S')} {stage} #{p} k={len(free)} {''.join(free)}: {before} → {obj(inc)}  {r['status']}/{r['solver_status']}"
              f" lower bound {r['bound']}  {r['seconds']} s", flush=True)
    return inc


def main():
    OUT.parent.mkdir(exist_ok=True)
    s874 = sol_from_json(json.load(open(ISO / "wc2030_874.json"))["sol"]); s75 = sol_from_json(json.load(open(ISO / "wc2030_75.json"))["sol"])
    print(f"start #874 {obj(s874)} / #75 {obj(s75)}", flush=True)
    summ = {"start": {"874": obj(s874), "75": obj(s75)}}

    inc = lns("a", 874, s874, 4, 10, 20, 1)
    imp_a = obj(inc) < obj(s874) - 1e-6
    inc = lns("b", 874, inc, 6, 8, 30, 2)
    summ["after_ab_874"] = obj(inc)

    # (c) map the baseline s3 solution to the representative of #874, and free only the groups whose venues differ
    b = json.load(open(BASE / "baseline_wc2030_s3.json"))
    bsol = sol_from_json(b["sol"]); days = {parse_key(kk): int(d) for kk, d in b["days"].items()}
    p, bmap, _, _ = map_to_representative(S, pattern_of_days(S, days), bsol)
    assert p == 874, p
    diff = sorted({m[0] for m in S.matches if bmap[m] != s874[m]})
    print(f"groups whose venues differ between the baseline s3 solution (mapped value {obj(bmap)}) and the #874 incumbent: {''.join(diff)} ({len(diff)} groups)", flush=True)
    summ["c_free"] = diff; summ["c_target"] = obj(bmap)
    inc_c = lns("c", 874, s874, None, 1, 300, 3, free_fixed=diff)
    summ["c_result"] = obj(inc_c)

    k_d = 4 if imp_a else 6
    inc75 = lns("d", 75, s75, k_d, 16, 30, 4)
    summ["d_k"] = k_d; summ["d_result"] = obj(inc75)
    summ["imp_a"] = imp_a
    json.dump(summ, open(HERE / "results" / "e2_summary.json", "w"), ensure_ascii=False, indent=1)
    print("done", time.strftime("%H:%M:%S"), json.dumps(summ, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
