# 2026-11-11 Growing the time per run with each pass of the LP window (#53)

- **Goal**: Evaluate the method (type-A) decided on 11/11. Take all schedules whose LP lower bound is within 1% of the minimum, and run passes over them; in pass k, each run gets 100k seconds. At the end of each pass, reorder them by best value, best first (no schedule is dropped midway). The comparison is type-B with 100 seconds in every pass (the same as A in #52)
- **Run**: `condor/` (`run_grow.sh`, `grow.sub`, `jobs_g.txt`; the code is `g_code.tgz`, an archive of `condor/stage/`). On the cluster, `condor_submit grow.sub` in `~/sat_worker/g/`. Results are `results_g/{TA,TB}_<problem>_s<seed>.json` → collected into `results/condor/`
- **Status**: **Around 14:00 on 11/11, sagittarius cluster 148**, 9 jobs submitted . 7 machines are available (node08 excluded), so the 6 jobs for 64 and TA real s1 started at 14:01; TA real s2 and s3 start around 18:00 when real s1 ends. All expected to be done around 22:00
- **Result (as of 11/12 01:50; real s3 is still running and ends around 02:00)**:
  - real (4 hours): s1 29,851.4 (did not reach the optimum), s2 **29,552.3 (optimal, 12,234 seconds)**, s3 solved #211 three times at 100, 200, and 300 seconds and got 29,851.4 all three times (in the middle of pass 3; a 4th run of #211 will not come, so it is expected to end at 29,851.4) → **optimum reached 1/3** (round3 2/3, #52-B 3/3, #52-A 0/3)
  - wc2030_64 (8 hours): type-A 46,160.3 / 45,955.1 / 46,444.5 (mean 46,186.6; mean at 4 hours 46,270.2), type-B 46,299.9 / 45,959.5 / 46,230.0 (mean 46,163.1; all improvements within 4 hours)
  - Against the method of prior work (Gurobi 4 hours, mean 48,268.8): type-A 8 hours −4.3%, 4 hours −4.1%. Time at which the value went below Gurobi's 4-hour value for the same seed: real s1 282 seconds, s2 358 seconds; 64 s1 2,406 seconds, s2 308 seconds, s3 178 seconds
  - Passes: for real, 40 in pass 1, 40 in pass 2, 8 in pass 3, in 4 hours; for 64 type-A, 171 in pass 1 and 57 in pass 2, in 8 hours (as estimated)
  - Verification is True for all 8 runs
- **Conclusion (tentative)**: type-A reaches the optimum for 2026 in only 1/3. #211 does not get out of 29,851.4 even with longer runs (the same value at 100, 200, and 300 seconds in s3). For 2030, it is on par with or slightly worse than type-B (100 seconds every pass). **More runs help more than longer runs** (consistent with "improvement stops at 90 to 150 seconds" in #45)

## Method (`system14.py`: a copy of `../2026-11-06_lproll/system13.py` with `--roll-grow` added)

| | Window | Cap | One run in pass k | Drop midway | Reorder |
|---|---|---|---|---|---|
| type-A (main) | LP 1% | none | 100k seconds (no cap) | no | at the end of each pass, by best value, best first |
| type-B (comparison) | LP 1% | none | 100 seconds | no | same as above |

- type-A: `--roll-gap 1 --roll-tl1 100 --roll-grow 100`, type-B: `--roll-gap 1 --roll-tl1 100 --roll-tl2 100`
- Seed is `seed_base + 1000 × count + schedule`, with seed_base = (seed − 1) × 10000 (same as #52)

## Conditions

Cluster (12 workers, 6 cores per job). 2026 (real) for 4 hours, the 64-team 2030 instance (wc2030_64) for 8 hours, seeds 1 to 3.

| | real (4 hours) | wc2030_64 (8 hours) |
|---|---|---|
| type-A | 3 new runs | 3 new runs |
| type-B | reuse the 3 runs of A in #52 (0/3, all 3 at 29,851.4) | 3 new runs |

Compared against: #51 round3, #52 B, baselines (CP-SAT, Gurobi, 4 hours). For 64 at 8 hours there is no baseline, so we also compare the values at 4 hours.

## Prior estimate

- type-A real: pass 1 100 seconds × 40 = 4,000 seconds, pass 2 200 seconds × 40 = 8,000 seconds, ends in the middle of pass 3 at 300 seconds (top 7 to 8)
- type-A 64: pass 1 100 seconds × 171 = 17,100 seconds, ends in the middle of pass 2 at 200 seconds (about 58)
- type-B 64: pass 1 17,100 seconds, ends in the middle of pass 2 (about 116)
- Behavior from pass 3 on hardly shows within this budget (discussion on 11/11)

## Smoke test (go, 11/11)

- real: 1 second in pass 1, 2 seconds in pass 2 (`--roll-tl1 1 --roll-grow 1`), budget 120 seconds, 8 workers. Window of 40 schedules; confirmed that the time grows with each pass and that verification is True (`results/smoke_TA_real.*`)
