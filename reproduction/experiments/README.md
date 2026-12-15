# Index of the experiment folders

The folders are named after the date on which each experiment started
(`YYYY-MM-DD_name`). We kept these names, because the programs, cluster
submission files, and result files refer to each other by these paths, and
renaming them would break the reproduction. This page groups the folders by
their role in the paper. Each folder has a README.md with the research notes
kept during the work.

## Shared code and instances

| Folder | Role |
| --- | --- |
| `2026-09-29_system_pw/` | Instance of 2026WC (`instances/real.json`) and the enumeration of its candidates (`count_days.py`, Table 2) |
| `2026-10-13_wc2030/` | Instance of 2030WC (`instances/wc2030_64.json`, built by `build_2030.py` from `data/`); the enumeration and merging of candidates (`wcg.py`: `patterns`, `canon`, `representatives`); the LP bound of the ranking (`lp_lb.py`); the existing formulation (`baseline.py`: CP-SAT, `baseline_grb.py`: Gurobi) |
| `2026-10-16_solve_kernel/` | The venue subproblem used by DRS (`common.py`) |

## Main experiment: 2026WC and 2030WC, four hours (Fig. 3, Table S3)

| Folder | Role |
| --- | --- |
| `2026-11-11_rollgrow/` | **The DRS program (`system14.py`)**, its cluster submission files, and its results |
| `2026-10-26_timealloc/` | Cluster submission files and results of the existing formulation (`results/condor/base/`: CP-SAT, `results/condor/grb/`: Gurobi) |

## Instances with relocated venues, 30 minutes (Fig. 4, Table S4)

| Folder | Role |
| --- | --- |
| `2026-11-23_variants/` | 2026WC and its 50 instances with relocated venues: instance generation, instances, submission files, results |
| `2026-11-26_variants_2030/` | The same for 2030WC |

## Proof that 29,552.1 miles is optimal for 2026WC (Sect. 5.5)

All proofs run `2026-09-24/cegar_test/v2.py`. The six result folders together
close all 593 candidates (see "Proof of optimality" in `../README.md`).

| Folder | Role |
| --- | --- |
| `2026-09-24/` | The proof program (`cegar_test/v2.py`), its venue-assignment components (`lazy_pairs_test/`), and the optimal schedule of candidate #211 (`data/`) |
| `2026-09-08_venue_cuts/` | `audit.json`: the LP lower bound of every candidate of 2026WC, used to order the candidates in the proof |
| `2026-09-22_optimality_211/` | Step 1: candidate #211 solved to optimality, and the top candidates (28 closed) |
| `2026-09-24_lb_vs_proof/` | Step 2: a sample of 47 candidates, 600 s each (31 closed) |
| `2026-09-25_prove_all/` | Step 3: the remaining 534 candidates, 120 → 300 → 600 s (364 closed) |
| `2026-09-29_prove_rest/` | Step 4: the remaining 170, 1 hour each (116 closed) |
| `2026-10-07_prove_rest54/` | Step 5: the remaining 54, 4 hours each on the cluster (53 closed) |
| `2026-10-21_prove7/` | Step 6: the last candidate (#7) (1 closed) |

## LP lower bounds and values of the candidates (Sect. 5.3, Fig. S6)

| Folder | Role |
| --- | --- |
| `2026-09-25_htcondor_sweep/` | Every candidate of 2026WC solved 5 times for 180 s (`results/best_of_5.json`) |
