# Proof that 29,552.1 is globally optimal (534 unverified schedules, 2026-09-25 onward)

- **Goal**: For schedule #211, 29,552.1 is already proved optimal (`../2026-09-22_optimality_211/`). If we add "objective ≤ 29,552.2" to each of the remaining 534 schedules and show **INFEASIBLE**, this proves that **29,552.1 is the optimal solution of the whole problem (593 schedules)**. If FEASIBLE appears instead, it is a new record
- **Run**:

```sh
cd "<repo>/experiments/2026-09-25_prove_all"
../../.venv/bin/python make_todo.py          # exclude the 59 proved schedules and sort by LB_k, highest first
nohup ./run.sh > results/run.log 2>&1 &      # staged 120 → 300 → 600 seconds, 10 workers
```

- **Result (run on home)** (9/25 21:18 to 9/29 10:55, 85.6 hours): of the 534 schedules, **INFEASIBLE proved for 364** (118 at 120 seconds / 160 at 300 seconds / 86 at 600 seconds), **170 remain open**, **0 new records**. Together with the 59 so far, **"cannot beat 29,552.1" is settled for 423 / 593 schedules**. For the 170 open ones, the lower bound at 600 seconds has median 27,446 (2,107 short of the target) and maximum 28,758 (#94). In the bottom two LB_k quantiles (118 schedules), 95 remain open. Detailed analysis in `../2026-09-29_lp_vs_sweep/`
- **Conclusion (run on home)**: The staged scheme worked for the upper part of LB_k, but the bottom two quantiles hardly close (170 open, against the estimate of around 191). The open ones lean toward the "promising schedules" with few competitors. Next: (1) change the stage design so that "120-second lower bound < 26,500 goes straight to a long time slot", (2) run the 170 open ones in 1 to 4 hour slots, highest 600-second lower bound first (estimated 182 hours in total, ×0.5 to 2), (3) add r1set-like cuts to the LP to raise LB_k itself
- **Result (restart on the cluster)**: (finished after pass 1) The home results had not been pushed to GitHub, so from another Mac the experiment looked not yet run. On that Mac, only 1 schedule was run on 9/25 (#27, INFEASIBLE in 38.6 seconds) and then it was stopped. **Restarted with the cluster version (`cluster/`) at 9/30 02:30**:
  Submitted 529 schedules to Sagittarius `~/sat_worker/prove_all/` (the 534 minus #27, done on that Mac, and #52, #109, #158, #369, closed in the 9/29 pilot) (cluster 19). Pass 1 is 300 seconds per schedule with 12 workers (a Mac mini is about 1/1.5 to 1/3 the speed of an M4, so this matches 120 seconds on that Mac), highest LB_k first. Those not closed go to the next stage with `python3 next_phase.py 1 900` → `python3 next_phase.py 2 3600`. Aggregation with `python3 next_phase.py --summary`. The first one, #333, was INFEASIBLE in 105 seconds
  **Summary on 10/7** (`python3 next_phase.py --summary`): **529 targets: 211 proved, 0 new records, 318 undecided, 0 not run**. cluster 19 finished all 529 jobs at 9/30 08:44 (only pass 1 at 300 seconds per schedule; passes 2 and 3 were not submitted). On 10/7 we checked in order to stop the duplicated work, but **no jobs were running, and nothing was stopped**. For the open ones, only the 54 left after combining with the home results are run, 4 hours each (cluster 25, `../2026-10-07_prove_rest54/`)
- **Conclusion (restart on the cluster)**: (running)
- **Note (at the 2026-10-07 merge)**: The same experiment ran separately on two machines. home finished all schedules on the home Mac on 9/25 to 29 but did not push, so from another Mac it looked not run, and it was restarted on the cluster on 9/30. Both results are real, so we keep both. For the combined count, see "Combining home and the cluster" in `../2026-09-29_prove_rest/README.md`

## Design

From the sample of 47 schedules (600 seconds) in `../2026-09-24_lb_vs_proof/`:

| | Value |
| --- | ---: |
| Share closed within 600 seconds | 31 / 47 (66%) |
| Within 120 seconds / within 300 seconds | 5 (11%) / 23 (49%) |
| Proof time of the closed ones | median 167 seconds, mean 213 seconds |
| Correlation with proof time (Spearman) | LB_k −0.57, r1set 120-second lower bound **−0.86**, 60-second upper bound −0.25 |

- **Order**: LB_k (column-generation LP lower bound, 28 seconds for 593 schedules), **highest first**. Schedules with higher LB_k close faster (upper half of the sample: 21/24, median 172 seconds; lower half: 10/23). LB_k is in `../2026-08-25_twostep/colgen/per_pattern.csv`
- **Stages**: 120 seconds for all → 300 seconds for those not closed → then 600 seconds. Cheaper than a flat 600 seconds (94 hours); estimated **about 68 hours**
- **Expectation**: **around 191 remain open** after 600 seconds. Close them with long time slots and a formulation with a stronger lower bound (e.g. a two-sided set version of r1set)
- **Model**: `../2026-09-24/cegar_test/v2.py --sym all --sym-kl --enc r1set --ub 29552.2` (the copy is only read; output goes to `results/runs/`)
- **Stop and resume**: finished tags are kept in `results/log.txt`, so after a stop, rerunning continues from where it left off

## Results per stage

| Stage | Time limit | Targets | Proved | Not closed |
| --- | ---: | ---: | ---: | ---: |
| 1 | 120 seconds | 534 | 118 | 416 |
| 2 | 300 seconds | 416 | 160 | 256 |
| 3 | 600 seconds | 256 | 86 | 170 |

The list of the 170 open ones (highest lower bound first, with estimates) is in `../2026-09-29_lp_vs_sweep/results/summary.md` §5.

## The 59 excluded schedules (already proved)

| Source | Count |
| --- | ---: |
| #211 (proved optimal) | 1 |
| Top 30 schedules (`../2026-09-22_optimality_211/`, 18 in pass 1 + 9 in pass 2) | 27 |
| LB_k-stratified sample of 47 (`../2026-09-24_lb_vs_proof/`) | 31 |

The 534 still unproved include #7, #51, #74 (the ones among the top 30 that did not close even in 3 hours).
