# Optimality proof for #211, and proof that other schedules cannot beat 29,552.1 (2026-09-22 to 09-24)

- **Goal**: (a) Prove that 29,552.1 is optimal for schedule #211. (b) Add "objective ≤ 29,552.2" to the other promising schedules and show INFEASIBLE, which proves "this schedule cannot beat the current record"
- **Run** (from this folder. `v2.py` is the same as `../2026-09-24/cegar_test/v2.py`):

```sh
# (a) Optimality proof: S (symmetry) + r1set encoding, 29,552.1 as a hint
../../.venv/bin/python v2.py --pattern 211 --sym all --sym-kl --enc r1set \
  --hint best_211_29552.json --workers 10 --seed 300 --tl 2592000 --log --out results/bound_211_r1set_long --tag bound_211

# (b) Other schedules: add the upper bound 29,552.2 (integer 295,522 = best − 1) and aim for INFEASIBLE
../../.venv/bin/python v2.py --pattern 402 --sym all --sym-kl --enc r1set \
  --ub 29552.2 --workers 10 --seed 400 --tl 3600 --log --out results/prove_others_ub29552 --tag prove_p402
```

- **Result**: **29,552.1 is optimal for #211** (OPTIMAL with both seeds). For **27 of the top 30 schedules**, we proved "no solution beats 29,552.1". Three schedules remain unproved: #7, #51, #74
- **Conclusion**: The lower level of the two-stage decomposition can be solved exactly in practical time for good schedules. A proof over all 593 schedules is a question of compute resources → the remaining 3 schedules in a long time slot, the bottom 562 schedules in a parallel environment

## (a) Optimality of #211

| seed | upper bound | lower bound (integer objective) | status | proof time |
| ---: | ---: | ---: | --- | ---: |
| 300 | 29,552.1 | 29,552.3 | **OPTIMAL** | 9,246 s (2 h 34 m) |
| 301 | 29,552.1 | 29,552.3 | **OPTIMAL** | 12,036 s (3 h 20 m) |

- Lower bound over time (seed 300): 1 h 27,341 → 2 h 27,467 → 2 h 10 m 27,505 → closed at 2 h 34 m. It closes suddenly at the end
- The upper bound was accepted from the hint at 8 seconds. The search does not need to find it again
- Distances are integers in units of 0.1 mile (`SCALE=10`). The rounding error is at most 96 pairs × 0.05 = ±4.8 miles. In the integer objective, upper bound = lower bound
- Check that the model is exact: `r1set` uses the fact that "the two teams of match A go to two different matches B0 and B1 in the next round" and subtracts d(A,B0)+d(A,B1), so it counts the travel of the 4 teams exactly. Symmetry breaking (same-round swap v0<v1, K/L order) only reduces equivalent solutions to one and does not change the optimal value. fix-host is implied by the window constraints
- The solution is `best_211_29552.json` (verified with `src/verify.py`; `src/wc26_schedule_cpsat_twostage.xlsx`)

## (b) Proof that other schedules cannot beat 29,552.1

Targets: the top 30 schedules (excluding #211) of `../2026-09-24/results/v2_sweep_60s/` (593 schedules × 60 seconds). Pass 1 used at most 1 hour per schedule; the 12 schedules that did not close were run in pass 2 for at most 3 hours.

**INFEASIBLE proved for 27 / 30.** The time needed varies widely, from 2 to 144 minutes.

| schedule | pass 1 (max 1h) | pass 2 (max 3h) |
| ---: | --- | --- |
| #9 | **proved** (2 min) | — |
| #145 | **proved** (5 min) | — |
| #110 | **proved** (6 min) | — |
| #22 | **proved** (6 min) | — |
| #310 | **proved** (8 min) | — |
| #307 | **proved** (9 min) | — |
| #139 | **proved** (10 min) | — |
| #248 | **proved** (15 min) | — |
| #353 | **proved** (18 min) | — |
| #415 | **proved** (22 min) | — |
| #308 | **proved** (26 min) | — |
| #402 | **proved** (33 min) | — |
| #314 | **proved** (33 min) | — |
| #291 | **proved** (34 min) | — |
| #409 | **proved** (35 min) | — |
| #143 | **proved** (41 min) | — |
| #198 | **proved** (42 min) | — |
| #293 | **proved** (47 min) | — |
| #74 | not closed | not closed |
| #99 | not closed | **proved** (75 min) |
| #46 | not closed | **proved** (45 min) |
| #249 | not closed | **proved** (116 min) |
| #147 | not closed | **proved** (84 min) |
| #51 | not closed | not closed |
| #199 | not closed | **proved** (143 min) |
| #210 | not closed | **proved** (144 min) |
| #144 | not closed | **proved** (108 min) |
| #21 | not closed | **proved** (79 min) |
| #7 | not closed | not closed |
| #363 | not closed | **proved** (51 min) |
The 3 unproved schedules (not closed even in 3 hours): #7 (lower bound 27,120), #74 (27,330), #51 (27,381). About 2,200 short of the target 29,552. Judging from #211 (27,505 at 2 h 10 m → closed 24 minutes later), 6 to 8 hours should be enough to close them.

## Files

| | Contents |
| --- | --- |
| `v2.py` | The model used (identical to `../2026-09-24/cegar_test/v2.py`). Uses `--enc r1set` and `--ub` |
| `best_211_29552.json` | The 29,552.1 solution (for the hint) |
| `results/bound_211_r1set_long/` | Results of (a). `bound_211.json` (seed 300), `bound_211_seed301.json`, and each `.cplog` |
| `results/prove_others_ub29552/` | (b) pass 1. `log.txt` has one line per schedule |
| `results/prove_others_round2/` | (b) pass 2 |
| `run_*.sh` | Scripts used for the runs (with Telegram notification) |

## Next

1. The 3 unproved schedules (#7, #51, #74) in a 6 to 12 hour slot
2. The bottom 562 schedules: 1 to 3 hours per schedule × 562, which is 1 to 2 months on one machine, or about 1 week with 10 in parallel. We need to discuss compute resources
3. If all 593 give INFEASIBLE, this proves that **29,552.1 is the optimal solution of the whole problem**
