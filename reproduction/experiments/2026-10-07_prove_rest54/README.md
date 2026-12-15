# The 54 open schedules on the cluster, 4 hours each (2026-10-07 onward)

- **Goal**: For the 54 schedules that did not close even in the 1-hour slot on home (`../2026-09-29_prove_rest/`), add the upper bound 29,552.2 and show INFEASIBLE. If all close, 29,552.1 is the optimal solution of the whole problem. If FEASIBLE appears, it is a new record (must be verified)
- **Background**: The cluster restart of the full proof (`../2026-09-25_prove_all/cluster/`, cluster 19, from 9/30, 529 schedules) repeated most of the schedules that home had already finished. To spend the Mac mini time only on the open ones, stop the rest of cluster 19 and narrow down to these 54
- **Run** (on Sagittarius `~/sat_worker/prove_all/`. `run_prove.sh`, `cegar_test/`, etc. are shared with the full proof):
  1. Check the cluster 19 results with `python3 next_phase.py --summary`, and remove from `todo_rest54.txt` any of the 54 that are already INFEASIBLE on the cluster side
  2. Stop the remaining jobs of cluster 19 (and of passes 2 and 3, if any) with `condor_rm`
  3. Put `cluster/prove_rest54.sub` and `cluster/todo_rest54.txt` in `~/sat_worker/prove_all/` on Sagittarius and run `condor_submit prove_rest54.sub`
  - 14,400 seconds (4 hours) per schedule, 12 workers, seed 700 (the home 1-hour slot used seed 800). Order: highest lower bound at 1 hour on home first (#396 27,946.9 → … → #130)
  - Results are `results_prove/ph4_p*.json` (stage number 4, to separate them from passes 1 to 3 of the full proof)
  - **Record of 10/7**:
    - Check before submission (23:30): `condor_q` shows 0 jobs of ours. `next_phase.py --summary` gives "529 targets: 211 proved, 0 new records, 318 undecided, 0 not run". `results_prove/` holds only the 529 `ph1` files (300 seconds each); no `ph2` or `ph3`. 0 solutions below 29,552.1
    - **Jobs stopped: none**. cluster 19 had **finished all 529 jobs at 9/30 08:44** (all JobStatus 4 in `condor_history`). Passes 2 and 3 of `next_phase.py` were never submitted. "Stop the rest of cluster 19" in the Background above was not needed (cluster 19 ended after one pass of the 5-minute slot)
    - **Schedules removed in step 1: none**. The overlap between the 211 INFEASIBLE on the cluster side and the 54 is 0 (the 54 did not close even in the 1-hour slot on home, so it is natural that they did not close in the 5-minute slot). `todo_rest54.txt` keeps all 54
    - **Submitted: cluster 25, 54 jobs** (around 10/7 23:36, `condor_submit prove_rest54.sub`). At 23:37, 8 running (one on each of 8 Mac minis: #396, #89, #190, #182, #5, #474, #376, #547), 46 waiting. With 8 machines, 7 rounds × 4 hours ≈ 28 hours; expected to end around 3 to 4 a.m. on 10/9
- **Result** (cluster 25, 54 jobs, all finished by 10/13. Results in `results/ph4_p*.json`, summary in `results/ph4_summary.json`): **INFEASIBLE proved for 53; only #7 remains open; 0 new records**
  - Time for the 53 closed ones: shortest 1,938 seconds (#370, 32 minutes), median 7,319 seconds (2.0 hours), longest 12,842 seconds (#200, 3.6 hours). None used the 4-hour slot up to its limit; those that closed did so within 3.6 hours
  - #7 (lower bound 26,999.7 in the home 1-hour slot) is UNKNOWN after 4 hours, lower bound 27,492.7 (+493). Still about 2,060 short of the target 29,552.2
  - Total of the full proof: 539 on home (`../2026-09-29_prove_rest/`) + these 53 = **"cannot beat 29,552.1" settled for 592 / 593 schedules** (#52 and #109 are among the 54, so they are not counted twice). The last one, #7, was also closed in `../2026-10-21_prove7/` (#40, 24-hour slot × 4 seeds, all 4 INFEASIBLE in 3.3 to 3.6 hours), giving 593 / 593
- **Conclusion**: The 4-hour slot closed 98% (53/54) of the 54 that did not close in the 1-hour slot on home. The earlier remark "hard to close just by giving more time" from the 1-hour slot was wrong; 4 hours with 12 workers on a Mac mini (equivalent to 1.3 to 2.7 hours on home) was enough. **Only #7 is left in the proof of global optimality of 29,552.1**. For #7 the lower bound rose only 493 from 1 to 4 hours, so close it with the same setting for 24 hours (occupying one machine, two runs with different seeds side by side), or by strengthening the lower bound (r1set-like cuts in the LP, or a decomposition that uses the structure of #7)

## Estimate

- A Mac mini is about 1/1.5 to 1/3 the speed of an M4, so 4 hours equals about 1.3 to 2.7 hours on home. At 1 hour on home, the lower bound is still about 2,300 short of the target, so not all are expected to close. Decide the next step (a longer slot or a stronger lower bound) from the number closed and the growth of the lower bound
- 54 schedules × 4 hours ÷ 7 Mac minis (1 job per machine) ≈ 31 hours
