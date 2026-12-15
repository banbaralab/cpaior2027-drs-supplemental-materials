# -*- coding: utf-8 -*-
"""Rank schedules by a short-run CP-SAT lower bound (S configuration, r1set encoding by default, 1 worker). For measuring whether it is a stronger indicator than the column-generation LP.
The output is in a form eval_rank.py reads as is ({pattern: {"lb": lower bound, "ub": upper bound, "seconds": ..}}).

  ../../.venv/bin/python bound_rank.py --instance ../2026-10-04_past_cups/instances/wc2014.json --tl 10 --procs 8 --out results/rank/cp10_wc2014.json
  --patterns all | 0,1,2 | top:<LP json>:<count> (two-stage setup restricted to the top of the LP ranking)
"""
import argparse, json, time
from pathlib import Path
from wcg import Instance

_INST = {}


def _work(args):
    path, p, tl, enc, workers, seed = args
    inst = _INST.get(path)
    if inst is None:
        inst = _INST[path] = Instance.load(path)
    from model_s import solve_pattern
    r = solve_pattern(inst, p, tl, workers, seed, enc=enc)
    return p, {"lb": r["bound"], "ub": r["miles"], "status": r["status"], "seconds": r["seconds"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--instance", required=True); ap.add_argument("--patterns", default="all")
    ap.add_argument("--tl", type=float, default=10.0); ap.add_argument("--enc", default="r1set")
    ap.add_argument("--workers", type=int, default=1); ap.add_argument("--procs", type=int, default=8); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    inst = Instance.load(a.instance); n = len(inst.S.representatives())
    if a.patterns == "all": pats = list(range(n))
    elif a.patterns.startswith("top:"):
        _, f, k = a.patterns.split(":"); j = json.load(open(f)); r = j["results"] if "results" in j else j
        pats = sorted(r, key=lambda p: (r[p]["lb"], int(p)))[:int(k)]; pats = [int(p) for p in pats]
    else: pats = [int(x) for x in a.patterns.split(",")]
    jobs = [(a.instance, p, a.tl, a.enc, a.workers, a.seed) for p in pats]
    t0 = time.time(); out = {}
    try:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max_workers=a.procs) as ex:
            for p, r in ex.map(_work, jobs):
                out[p] = r; print(f"  #{p} lb={r['lb']:,.1f} ub={r['ub']} {r['status']} {r['seconds']}s", flush=True)
    except (PermissionError, OSError) as e:
        print(f"  ProcessPool unavailable ({e}) -> sequential", flush=True)
        for j in jobs:
            p, r = _work(j); out[p] = r
    res = {"instance": a.instance, "name": inst.name, "tl": a.tl, "enc": a.enc, "workers": a.workers, "procs": a.procs, "n": len(out),
           "seconds": round(time.time() - t0, 1), "results": {str(p): out[p] for p in sorted(out)}}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True); json.dump(res, open(a.out, "w"), ensure_ascii=False, indent=1)
    print(f"{inst.name}: {len(out)} schedules x {a.tl}s ({a.enc}, {a.workers} workers, {a.procs} parallel) {res['seconds']}s -> {a.out}")


if __name__ == "__main__":
    main()
