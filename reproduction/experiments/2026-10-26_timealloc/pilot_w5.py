# -*- coding: utf-8 -*-
"""Pilot experiment for idea 4: on the same day schedule and the same 180 s, compare "10 workers x 1 run" with "5 workers x 2 runs at once (take the min)".
   ../../.venv/bin/python pilot_w5.py -> results/pilot_w5.jsonl (one line per run, kind = w10 / w5a / w5b). Resumable (finished pairs are skipped)"""
import json, multiprocessing as mp, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / ".." / "2026-10-16_solve_kernel"))
from common import Instance, run_s, value_at                              # noqa: E402

JOBS = [("wc2030_64", str(HERE / ".." / "2026-10-13_wc2030/instances/wc2030_64.json"), [154, 147]),
        ("real", str(HERE / ".." / "2026-09-29_system_pw/instances/real.json"), [211, 109])]
SEEDS = [1, 2, 3, 4, 5]
TL = 180.0
OUT = HERE / "results" / "pilot_w5.jsonl"


def one(args):
    path, p, workers, seed = args
    inst = Instance.load(path)
    r = run_s(inst, p, TL, workers, seed, model="group"); r.pop("sol_raw", None); r.pop("sol", None)
    r["at"] = {str(k): value_at(r["trajectory"], k) for k in (30, 60, 90, 120, 150, 180)}
    return r


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    done = set()
    if OUT.exists():
        for L in open(OUT):
            d = json.loads(L); done.add((d["instance"], d["pattern"], d["seed"], d["kind"]))
    ctx = mp.get_context("spawn")
    for name, path, pats in JOBS:
        for s in SEEDS:
            for p in pats:
                recs = []
                if (name, p, s, "w10") not in done:
                    t = time.strftime("%H:%M:%S"); r = one((path, p, 10, s)); r.update(instance=name, kind="w10", start=t); recs.append(r)
                if (name, p, s, "w5a") not in done:
                    t = time.strftime("%H:%M:%S")
                    with ctx.Pool(2) as pool:
                        ra, rb = pool.map(one, [(path, p, 5, s), (path, p, 5, s + 50)])
                    ra.update(instance=name, kind="w5a", start=t); rb.update(instance=name, kind="w5b", start=t); recs += [ra, rb]
                with open(OUT, "a") as fh:
                    for r in recs: fh.write(json.dumps(r, ensure_ascii=False) + "\n")
                by = {r["kind"]: r["objective"] for r in recs}
                print(f"{time.strftime('%H:%M:%S')} {name} #{p} seed {s}: w10 {by.get('w10')}  w5 {by.get('w5a')} / {by.get('w5b')}", flush=True)
    print("done", time.strftime("%H:%M:%S"), flush=True)
