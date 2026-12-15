# The last open schedule #7, with 24 hours × 4 seeds (2026-10-21 onward)

- **Goal**: Only #7 remains open in the full proof (`../2026-10-07_prove_rest54/`; "cannot beat 29,552.1" is settled for 592 / 593 schedules). If #7 gives INFEASIBLE under the upper bound 29,552.2, 29,552.1 is the optimal solution of the whole problem. We use the cluster as instructed by the first author (10/21: "Run it on the cluster until the last one is proved")
- **Background**: For #7, the lower bound was 26,999.7 in the home 1-hour slot and 27,492.7 (+493) in the cluster 4-hour slot (seed 700). About 2,060 short of the target 29,552.2. Use the same setting with more time, and run different seeds side by side (it is enough if any one of them closes)
- **Run** (on Sagittarius `~/sat_worker/prove_all/`. `cegar_test/v2.py` etc. are shared with the full proof):
  - Put `cluster/run_prove7.sh` (a copy of `run_prove.sh` with a seed argument added) and `cluster/prove7.sub` there and run `condor_submit prove7.sub`
  - S + r1set, `--sym all --sym-kl`, upper bound 29,552.2, 12 workers, 86,400 seconds (24 hours) per run, seeds 711, 712, 713, 714
  - **cluster 68, 4 jobs** (submitted 10/21 14:17, node02, node03, node05, banbaralabnomac-mini). The machines are shared, so we limited it to 4 of the 8. Results are `results_prove/ph5_p7_s<seed>.json` (stage number 5), transferred at the end, so by about 10/22 14:17 at the latest
- **Next step**: If even one run is INFEASIBLE, stop the other 3 with `condor_rm 68`, and write the global optimality into the README and the lineage notes. If all 4 are UNKNOWN, split #7 (e.g. case split on the R1 venue of one group) and close the parts in parallel
- **Result** (`results/ph5_p7_s<seed>.json`, fetched from Sagittarius with `ssh cat`): **all 4 INFEASIBLE** (closed without using up the 24-hour slot)

  | seed | node | status | time |
  | --- | --- | --- | ---: |
  | 711 | node02 | INFEASIBLE | 13,122 s (3.6 h) |
  | 712 | node03 | INFEASIBLE | 12,660 s (3.5 h) |
  | 713 | node05 | INFEASIBLE | 11,946 s (3.3 h) |
  | 714 | banbaralabnomac-mini | INFEASIBLE | 12,605 s (3.5 h) |

  - All 4 ended between 17:36 and 17:56, and `condor_rm` was not needed (cluster 68 had 0 jobs at 10/21 20:17). The 4-hour slot (seed 700) of #18 (`../2026-10-07_prove_rest54/`) did not close it not because it ran out of time just before closing at 3.3 to 3.6 hours, but because that run stayed at a lower bound of 27,492.7 even after 4 hours. The luck of the seed matters a lot
  - 28 symmetries and 217 zero-fixings (`n_sym`, `fixed_zero`) are the same as in #18. The upper bound 29,552.2 is 0.1 above the optimal value 29,552.1 of #211 (`miles`; `objective` is 29,552.3, a rounding difference)
- **Conclusion**:
  - **#7 also cannot beat 29,552.1**. With the 592 schedules up to #18, **all 593 / 593 schedules are closed, and 29,552.1 (#211) is confirmed as the optimal solution of the whole problem**. Optimality within #211 is in `../2026-09-29_optimality_all/` (OPTIMAL in 3.9 h)
  - The proof is the union of "INFEASIBLE under the upper bound 29,552.2 for each schedule", and relies on the fact that the 593 representatives modulo symmetry cover all schedules (`representatives()` in `../2026-09-17_venue_assign/count_days.py`). The paper should state these two points together
  - The full proof is now finished. No further cluster use
