# 2026-10-16 Choosing how to solve the lower level (Solve): worker configuration, group-level outer LNS, group-level model

- **Goal**: The professor's instruction at the 10/15 seminar: "Improve the proposed side on 2030 with 48 teams. Is there a better constraint model after the decomposition?" The isolation study (`../2026-10-15_isolate/`) showed that the core issue is not schedules missed in screening but "the luck of each run (sd 250–470 for 180 s on the same day schedule)". So we compare ways to solve the lower level with the day schedule fixed, on the same schedules, with the same time, over several seeds, and decide the Solve stage of v5
- **Prior analysis** (10/16, 5 viewpoints; numbers from long7200, isolate, and CP-SAT logs)
  - 93% of the improvements come from LNS. Of the 7 full-search threads, 6 produce only 1 solution in 30 min. Improvement is a random event of "a rare breakthrough → polished in a few seconds"; after 1,000 s, all 6 runs have 0 updates
  - Adding one more 180 s run with another seed is better in expectation than doubling the time (−234 on #75, vs the gain of 180→360 s, which is 0 in 4 of 6 runs). 90 s is not enough (min of 90 runs at 90 s is 40,553 vs min at 180 s 40,316)
  - One 90 s screening run hardly predicts the final value (ρ 0.28 / 0.20 / −0.01 over the 13 schedules that entered the focus). #75 stayed in the focus because of the reserved slot for the LP top 2
  - `check_equiv.py`: the 4 best baseline solutions are feasible solutions of the S formulation (fixing all variables gives OPTIMAL in 0.01 s, with the same objective value). **The S formulation solves the same problem as the baseline; it does not lose because of the model's expressiveness.** Using the baseline solution as a hint improves by only 0–80; putting ub=40,300 on #874 gives no solution in 180 s (ub is counterproductive)
- **Experiments** (180 s and 10 workers each, on the 2 machines home and go. Yardsticks: baseline s3's 40,213.1 (#874) and DRS's best 40,315.5 (#75))
  - **F1 worker configuration** (home, `bench.py --tag e1`): A = default / B = `num_full_subsolvers=2` + `ignore_subsolvers=[core, default_lp, no_lp, quick_restart, reduced_costs]` (restricts full search to max_lp and quick_restart_no_lp, LNS 3 → 8 threads) / C = 5 processes × 2 workers `use_lns_only` (portfolio with independent seeds, best of 5). #874, #75 × seeds 1–3
  - **F2 group-level outer LNS** (go, `e2.py`): from a stalled solution (#874's 40,396.6, #75's 40,315.5), repeatedly solve subproblems that free only k groups and fix the rest. (a) k=4 × 10 runs × 20 s (OPTIMAL proves a local optimum) (b) k=6 × 8 runs × 30 s (c) free all groups that differ from the baseline solution, 300 s (d) on #75, 16 runs × 30 s
  - **F3 model** (go, `bench.py --tag e3`): table (current) / nosym (no symmetry ordering) / group (the professor's suggestion: write the objective with product Booleans on "the venue set of a group × round"; after presolve its size is about 40% of S). #874, #75 × seeds 11–13
  - **F5 follow-up test**: the winners of F1 and F3 on #1025 and #728, which were not used for tuning
  - **F4 allocation**: using the focus 180 s runs as the population, compare ways to distribute 24 runs (current / successive halving / focus on the LP top 2 / focus on the 1st in screening) by bootstrap (no solver runs)
- **Decision rule**: by the median of the 3 runs per schedule, a candidate must be at least 100 better than the control on both schedules, with the worst value not more than 200 worse. It is adopted for v5 if in F5 it is at least 50 better on at least 3 of the 4 schedules
- **Results** (10/16 22:51 to 10/17 00:35, home and go. Full tables in `results/summary.md`; values are objective values in units of 0.1 mile)

  **F3/F5 model (main result)**: the group-level model (group) beats the current one (table) on all 5 schedules. The spread almost disappears

  | Instance | Schedule | table: median (best to worst) | group: median (best to worst) | Median lower bound table → group |
  | --- | ---: | --- | --- | --- |
  | wc2030 | #874 | 40,482.1 (40,213.1 to 40,588.1, 6 runs) | **40,318.0** (40,213.1 to 40,318.0) | 38,104 → **39,562** |
  | wc2030 | #75 | 40,622.8 (40,315.5 to 41,001.7, 6 runs) | **40,315.5** (**40,297.3** to 40,315.5) | 37,806 → **38,980** |
  | wc2030 | #1025 (follow-up) | 40,973.6 (40,889.2 to 41,105.9) | **40,478.8** (40,444.0 to 40,518.3) | 38,012 → **39,253** |
  | wc2030 | #728 (follow-up) | 40,533.4 (40,212.5 to 41,755.6) | **40,506.4** (**40,165.9** to 40,564.7) | 38,086 → **39,267** |
  | wc2030_18 | #160 (follow-up) | 42,722.5 (41,504.7 to 43,216.5) | **41,008.9** (41,008.9 to 41,008.9) | 37,624 → **39,489** |

  - Median −27 to −1,714, worst value −316 to −2,208. Only #728 has a small median difference (−27), but its worst value is 1,191 better
  - **New records**: wc2030 **40,165.9** (#728, group, one 180 s run; better than the baseline's 2-hour 40,213.1 and DRS's 40,315.9), wc2030_18 **41,008.9** (#160, group, the same value in all 3 runs; better than the baseline's 42,898 and DRS's 41,372.9). Both pass check_full; recomputed cost is 40,166.5 / 41,009.4 miles
  - Removing the symmetry ordering (nosym) is worse on #75 (median +450) → keep the ordering

  **F1 worker configuration**: B (LNS-heavy) gave one run of 40,204.9 on #874, but on #75 it is equal to A (median 40,638.5 vs 40,622.8). C (5 processes × 2 workers) is equal to or worse than A on both schedules → keep the default A. B × group (F5, go) has median 40,287.1 on #874 (within noise of group/A's 40,318.0) and 40,315.5 on #75 (the same) → no extra gain

  **F2 group-level outer LNS**: 0 improvement. For #874's stalled solution 40,396.6, 10/10 with k=4 and 7/8 with k=6 end OPTIMAL in 1–28 s (proving a local optimum in that neighborhood). Freeing all 11 groups whose venues differ from the baseline solution and running 300 s still gives 40,396.6. #75's 40,315.5 also has 0 improvement with k=6 × 16 runs (11 runs OPTIMAL) → digging near the stalled solution does not escape it. We do not add outer LNS

  **F4 distribution of focus runs** (bootstrap of table 180 s runs, DRS's 13 focus schedules, `results/e4.md`): 90th percentiles are P0 current 40,420.9, P1 halving 40,579.4, P2 focus on the LP top 2 40,325.8, P3 focus on the 1st in screening 40,582.3. Halving is worse than the current method (the value of one run is noise, so it drops good schedules midway). P2 is best, but it rides on the coincidence that the LP 1st and 2nd are good on wc2030 (in the 18-venue version the LP 1st is 5th of 7), so we do not adopt it. With group the spread of one run almost disappears, so the differences between distributions should be even smaller

  **Confirmed**: with the S formulation (table) too, on #874, 2 of 6 runs reach the baseline's 40,213.1 in 180 s. The single 30-min run on 10/15 that did not reach it was just bad luck

- **Conclusion**
  - **The Solve stage of v5 changes the objective to the group level (product Booleans on venue sets).** The constraints (windows, load, fixings, venue limits, symmetry) are the same as in the S formulation, and the feasible set and the objective value at integer solutions are also the same (`results/check_group.jsonl`). Only the LP relaxation differs. In table, the 4 trips of each match pair can choose nearby venues almost independently (2 matches of the same group can be "half each at the same venue"). In group, the equality Σ_t p[s,t] = 2w_s keeps, even in the relaxation, the rule "the trips out of a used venue split into exactly 2 distinct destinations". As a result, the lower bound rises by 1,200–1,900, the number of variables after presolve is about 40%, and the value of a single 180 s run becomes stable
  - We do not add the worker configuration, outer LNS, no symmetry, or changes in distribution
  - This answers direction (2), "the constraint model after the decomposition", of the professor's 10/15 instruction. Since the lower bound rose, using group's LP relaxation also for the ranking (LP) of direction (1) may separate day schedules better (not verified)
  - → Next: v5 (replace solve_pattern in system.py with GroupModel) on wc2030, wc2030_64, wc2030_18, 2026 real, 2 hours × 3 seeds, compared with the baseline. Also see how many seconds 2026 #211 takes to reach 29,552.1

## Files

| | Contents |
| --- | --- |
| `check_equiv.py` → `results/check_equiv.json` | Whether the baseline solutions can be expressed in the S formulation, and the effect of hints and ub (prior analysis) |
| `common.py` | `run_s` (solve_pattern that accepts parameters, a model, and partial fixings), `run_portfolio` (configuration C), `GroupModel` (M1) |
| `bench.py` → `results/<tag>.jsonl` | Runs configuration × model × schedule × seed one at a time (F1, F3, F5) |
| `e2.py` → `results/e2.jsonl` | Group-level outer LNS (F2) |
| `results/check_group.jsonl` | Check that fixing #874's solution in M1 and nosym gives the same 40,396.6 as table |
| `results/smoke*.jsonl` | 30 s smoke tests (B's subsolver configuration, C's first solution at 7.9 s) |
