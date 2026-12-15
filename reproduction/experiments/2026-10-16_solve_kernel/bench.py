# -*- coding: utf-8 -*-
"""Compare worker configurations (A/B/C) and models (table / nosym / group) on the same day schedule, the same 180 s and the same 10 cores (F1, F3, F5).

  ../../.venv/bin/python bench.py --tag e1 --patterns 874,75 --configs A,B,C --models table --seeds 1,2,3
  ../../.venv/bin/python bench.py --tag e3 --patterns 874,75 --configs A --models table,nosym,group --seeds 11,12,13
  ../../.venv/bin/python bench.py --tag smoke --patterns 874 --configs B,C --tl 30 --seeds 1 --log

Runs are ordered so that, for each (seed, day schedule), configurations x models alternate. Each run appends one line to results/<tag>.jsonl (in case of interruption).
"""
import argparse, json, time
from pathlib import Path
from common import CONFIGS, INST_DIR, HERE, Instance, run_s, run_portfolio, value_at

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True); ap.add_argument("--instance", default="wc2030")
    ap.add_argument("--patterns", required=True); ap.add_argument("--configs", default="A"); ap.add_argument("--models", default="table")
    ap.add_argument("--seeds", default="1,2,3"); ap.add_argument("--tl", type=float, default=180); ap.add_argument("--log", action="store_true")
    ap.add_argument("--fix-from", default=None, help="(for cross-checking) fix all matches to the sol in this json")
    a = ap.parse_args()

    inst_path = INST_DIR / f"{a.instance}.json"; inst = Instance.load(str(inst_path))
    out = HERE / "results" / f"{a.tag}.jsonl"; out.parent.mkdir(exist_ok=True)
    pats = [int(x) for x in a.patterns.split(",")]; seeds = [int(x) for x in a.seeds.split(",")]
    cfgs = a.configs.split(","); models = a.models.split(",")

    fix = None
    if a.fix_from:
        from wcg import sol_from_json
        fix = sol_from_json(json.load(open(a.fix_from))["sol"])

    for seed in seeds:
        for p in pats:
            for c in cfgs:
                for mdl in models:
                    cf = CONFIGS[c]; t = time.strftime("%H:%M:%S")
                    log = str(HERE / "results" / f"{a.tag}_{p}_{c}_{mdl}_s{seed}.cpsat.log") if a.log and "procs" not in cf else None
                    if "procs" in cf:
                        r = run_portfolio(inst_path, p, a.tl, cf["procs"], cf["workers"], [10 * seed + i for i in range(cf["procs"])], cf["params"], model=mdl)
                    else:
                        r = run_s(inst, p, a.tl, 10, seed, params=cf["params"], ignore=cf["ignore"], model=mdl, fix=fix, logfile=log)
                        r.pop("sol_raw", None)
                    r.update(tag=a.tag, instance=a.instance, config=c, start=t,
                             at60=value_at(r["trajectory"], 60), at90=value_at(r["trajectory"], 90), at180=value_at(r["trajectory"], 180))
                    with open(out, "a") as fh: fh.write(json.dumps(r, ensure_ascii=False) + "\n")
                    print(f"{t} {a.tag} #{p} {c} {mdl} seed {seed}: {r['objective']} (60 s {r['at60']} / 90 s {r['at90']}, best at {r['time_to_best']} s)"
                          f" lower bound {r['bound']}  {r['status']}", flush=True)
    print("done", time.strftime("%H:%M:%S"), flush=True)


if __name__ == "__main__":
    main()
