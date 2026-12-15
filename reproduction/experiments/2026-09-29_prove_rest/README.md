# Proving the 170 open schedules in a long time slot (2026-09-29 onward)

- **Goal**: For the 170 schedules that did not close even in 600 seconds in the full proof (`../2026-09-25_prove_all/`), add the upper bound 29,552.2 and show INFEASIBLE with 1 hour per schedule. If all close, 29,552.1 is the optimal solution of the whole problem. If FEASIBLE appears, it is a new record
- **Run**: `cd experiments/2026-09-29_prove_rest && nohup ./run.sh > results/run.log 2>&1 &` (started 9/29 13:09, PID 7494. TL=3600, 10 workers, seed 800. Order: highest lower bound at 600 seconds first, `results/todo.csv`. After a stop, rerunning continues from where it left off)
- **Result** (home, 9/29 13:09 to 10/4 09:35, about 116 hours): of the 170 schedules, **INFEASIBLE proved for 116**, **54 remain open** (UNKNOWN after 1 hour), **0 new records**. With the 423 from the full proof, **"cannot beat 29,552.1" is settled for 539 / 593 schedules on home alone**. For the 54 open ones, the lower bound after 1 hour is 26,882.7 to 27,946.9 (median 27,280.0, about 2,300 short of the target 29,552.2). The list is `results/remaining.txt`; per-schedule results are in `results/log.txt` and `results/runs/`
- **Conclusion**: The 1-hour slot closed 70% (116/170) of the schedules that did not close in 600 seconds. The remaining 54 still have lower bounds more than 2,000 short, and are hard to close just by giving more time → strengthen the lower bound (e.g. r1set-like cuts in the LP) or use slots of 4 hours or more

## Combining home and the cluster (at the 2026-10-07 merge)

- The same full proof ran separately on home (this experiment and the home run of `../2026-09-25_prove_all/`) and on the cluster (`../2026-09-25_prove_all/cluster/`, from 9/30)
- home alone: 539 / 593 (optimality of #211: 1 + top 30: 27 + sample: 31 + full sweep: 364 + this 1-hour slot: 116). The 463 / 593 in the 10/8 slides is an intermediate count from 9/30 2:00, when this 1-hour slot had reached 40 schedules
- The per-schedule results of the cluster restart (from 9/30) are not yet included in this count
- Of the 54 open on home, #52 and #109 were closed in the cluster's 9/29 pilot → **combined, at least 541 / 593; at most 52 remain open**
- The cluster's per-schedule results are on Sagittarius `~/sat_worker/prove_all/` and are not in the repository. Matching them against `results/remaining.txt` gives the exact combined count

## Design

- Order: `b_final` (the lower bound at 600 seconds in the full proof) in `../2026-09-29_lp_vs_sweep/results/joined.csv`, highest first. The r1set lower bound has a rank correlation of −0.86 to −0.9 with the proof time, so this is the easiest-to-close order
- Estimate (`../2026-09-29_lp_vs_sweep/README.md` §4): 182 hours in total (×0.5 to 2). Those not closed in the 1-hour slot go to the next slot
- The model is the same as in the full proof: `../2026-09-24/cegar_test/v2.py --sym all --sym-kl --enc r1set --ub 29552.2`
- First 5: #94 (b600 28,758), #218, #180, #193, #426. Last: #200, #52, #130 (lower bounds around 26,200 to 26,300)
