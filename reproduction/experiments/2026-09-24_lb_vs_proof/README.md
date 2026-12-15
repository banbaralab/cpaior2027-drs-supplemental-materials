# Does the LP lower bound LB_k predict how hard the "cannot beat 29,552.1" proof is? (2026-09-24 night to 09-25 morning)

- **Goal**: Estimate the cost of the global optimality proof (showing "no solution beats 29,552.1" for the remaining 562 schedules) and choose an ordering criterion. We measure how the column-generation LP lower bound LB_k (28 seconds for 593 schedules, `../2026-09-08_venue_cuts/audit.json`) relates to (a) the proof time and (b) the short-run CP-SAT r1set lower bound. We use the search logs of the 30 proved schedules and a sample of 47 schedules (600 seconds each), stratified by LB_k, from the 562 unverified schedules
- **Run**: `cd experiments/2026-09-24_lb_vs_proof && ../../.venv/bin/python sample.py && nohup ./run_sample.sh > results/run.log 2>&1 &` (PID 77310, started 9/24 23:39. Aggregation: `../../.venv/bin/python analyze.py` → `results/summary.md`)
- **Result** (sample of 47 × 600 seconds, 9/24 23:39 to 9/25 07:50): **INFEASIBLE proved for 31 / 47** (= that schedule cannot beat 29,552.1). **0 new records**. 5 within 120 seconds (11%), 23 within 300 seconds (49%), 31 within 600 seconds (66%). For the 31 closed ones, the proof time has median 167 seconds and mean 213 seconds. The lower half of LB_k (the promising side) closed 10/23, the upper half 21/24: the higher LB_k, the faster it closes. Rank correlations: LB_k −0.57, r1set lower bound at 30s −0.61, 60s −0.71, **120s −0.86**, 300s −0.82, upper bound at 60 seconds −0.25 (n=47, not-closed counted as 1200 seconds)
- **Conclusion**: The best criterion is **the r1set lower bound after 120 seconds** (−0.86). LB_k (28 seconds for 593 schedules) gives −0.57 and can serve as a free coarse filter. Proving all 562 with a staged scheme (120 seconds for all → 300 seconds for those not closed → 600 seconds) takes **about 68 hours** (94 hours with a flat 600 seconds), and **around 191 are still expected to remain open**. That is 3 days on one machine, 7 hours with 10 in parallel. → Go on to the full sweep. Close the remaining ones with long time slots and with a formulation that gives a stronger lower bound (e.g. a two-sided set version of r1set)

## Place in this study (how it serves the goals)

Goal (1) Beat the upper bound 29,552.1: each run in the sample also "searches for a feasible solution under the upper bound 29,552.2", so if a schedule that can beat it is in the sample, it shows up as FEASIBLE (if so, check it with `src/verify.py` and notify via Telegram).
Goal (2) Prove that 29,552.1 is globally optimal: we must show INFEASIBLE for each of the 562 schedules. If the proof time of one schedule can be read from LB_k, we can (i) clear the cheap ones first and narrow down the unproved ones, (ii) estimate the total compute time, and (iii) send only the schedules that do not close quickly to long time slots.

## Settings

| Item | Value | Reason |
| --- | --- | --- |
| Model | `../2026-09-24/cegar_test/v2.py --sym all --sym-kl --enc r1set --ub 29552.2` (a copy; writes outside via `--out`) | The exact setup used for 27/30 proofs in `../2026-09-22_optimality_211/`. seed 400, 10 workers |
| Sample | Sort the 562 unverified schedules by LB_k ascending; take 24 at equal spacing in round 1 and 23 in the gaps in round 2 (`results/sample.csv`) | Covers the whole range of LB_k evenly. Round 1 alone is already stratified |
| Time per schedule | 600 seconds | Among the top 30, 7/30 closed within 10 minutes. The lower bound over time is kept in `.cplog`, so we can also get the lower bound at 30 to 600 seconds |
