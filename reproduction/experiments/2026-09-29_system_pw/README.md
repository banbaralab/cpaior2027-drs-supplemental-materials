# Turn the proposed method into a system and compare it with the paper's formulation (CP-SAT) on parallel worlds (from 2026-09-29)

- **Goal**: An answer to the comment at the 9/24 seminar: "Knowing 211 in advance is cheating." (1) Make one system that does: input → decompose into 593 day schedules → rank them by a measure → solve from the top. (2) Build 10 "parallel worlds" with the same number of teams, venues, and days, but with different venue locations and host-country fixings. Compare with a baseline that solves the paper's formulation as it is with CP-SAT, under the same budget (2 hours, 12 workers). Also compare on the real data (real) under the same conditions
- **Measure (from the results of `../2026-09-29_sweep_vs_lp/`)**: minimum gap class (minimum Σ_team |gap1 − gap2|; 593 → 282 on the real data; the top 10 by 180 s best value are all in this class) → sort by the **Lagrangian lower bound**, smallest first (instead of Gurobi's column-generation LP lower bound LB_k; numpy only, 5 s per schedule, 99.4% of LB_k at 20 s) → solve the top 20 with the S formulation (venue-number model + symmetry breaking, table objective), 180 s per schedule × 2 passes
- **Runs**:
  - Instance generation: `../../.venv/bin/python pw.py` (`instances/real.json`, `pw01`–`pw10`; fixed random seed)
  - Check of the measure (real data): `../../.venv/bin/python validate_rank.py --tl 5 --procs 6` (→ `results/lagr_rank_real_5s.json`)
  - One instance: `python system.py --instance instances/real.json --budget 7200 --out results_pw/system_real.json`, `python baseline.py --instance instances/real.json --tl 7200 --out results_pw/baseline_real.json`
  - HTCondor (Sagittarius `~/sat_worker/system_pw/`): `condor_submit pw.sub` (11 instances × 2 methods = 22 jobs, 2 hours each). After collecting, `analyze_pw.py` produces `results/pw_summary.md` and `results/pw_curves.png`
- **Results**:
  - Check of the measure (real data, minimum gap class of 282 schedules, MacBook with 6 in parallel; `results/lagr_rank_real_{5,15}s.json`):

    | Seconds for the Lagrangian lower bound | Rank of #211 (within the class) | Rank correlation with LB_k | Correlation with the 180 s best value | 180 s top 10 in the top 20 | Time for 282 schedules |
    | ---: | ---: | ---: | ---: | ---: | ---: |
    | 5 s | 11 | +0.75 | +0.18 | 5 / 10 | 236 s |
    | **15 s** | **1** | **+0.90** | +0.43 | **7 / 10** | 706 s |
    | (reference) LB_k (Gurobi) | 20 | — | +0.47 (593 schedules) | 8 / 10 (in the top 28 of 593) | 28 s |

    With the 15 s Lagrangian lower bound, **#211 is 1st within the class**. The top 20 contain 7 of the 180 s top 10 (#211 1, #52 6, #74 13, #249 16, #402 17, #392 18, #364 20). On the cluster (Mac mini, about 1/3 as fast as the MacBook) we used 20 s per schedule
  - **real, on this Mac (M4), baseline and proposal v1 at the same time, 5 workers each × 2 hours** (`results/local/`, 9/29 06:45–08:45):

    | | Final value | Reached at | Notes |
    | --- | ---: | ---: | --- |
    | Baseline (paper's formulation with CP-SAT) | 31,711.2 | 1,041 s | No change for the next 6,159 s. Lower bound 11,386 |
    | **Proposal v1** | **29,552.1** (#211, optimum) | **2,352 s** | Ranking 857 s (#211 is 9th) → reached 54 s into the 9th schedule, #211. Went below the baseline's final value at 1,084 s |

    Improvement +6.8% ((31,711.2 − 29,552.1) / 31,711.2). Pass 2 also gives 29,552.1 on #211 in 26 s. The 180 s results of the top 20 range widely, 29,552–35,872, and bad schedules also got a flat 180 s → in v2 we changed to "screening 90 s → focus 300 s"
  - **real, proposal v2** (`results/local_v2/`, 08:51–10:51, 5 workers; the pw01 baseline was running at the same time): **29,552.1 at 1,458 s** (v1 2,353 s). Ranking 529 s (v1 857 s; with the two stages #211 is 11th); reached 27 s into #211, the 11th screened schedule. The focus (300 s × 7 schedules, with hints) only reproduces the best screening solution in 5 s; only #52 (32,650 → 31,417) and #364 (pass 3, 30,567 → 30,247) improved → in v3 we try "screening 60 s, focus without hints 180 s × 4+2 schedules" (from 10:52)
  - **real, proposal v3** (`results/local_v3/`, 10:52–12:52, 5 workers; screening 60 s, focus without hints 180 s × 4+2 schedules): 29,552.1 at **1,989 s** (v2 1,458 s). With 60 s screening #211 (13th) stopped at 30,782, but it entered the focus as 2nd in screening and reached the value 73 s into the first focus pass. It goes below the baseline's final value at 621 s (v1 1,084, v2 1,022), the fastest. The focus without hints reaches a different solution each time: #211 gives 29,552.1 in 2 of 7 passes, and #52 reaches its optimum 29,939.5 in pass 5 → no hints helps more, but 60 s screening is too short. Next we try **v4 = screening 90 s + focus without hints 180 s**

    | real (5 workers) | Ranking | Rank of #211 | Below baseline 31,711 | Reached 29,552.1 |
    | --- | ---: | ---: | ---: | ---: |
    | v1 (180 s × 20 × 2 passes) | 857 s | 9 | 1,084 s | 2,353 s |
    | **v2 (screening 90 s → focus 300 s, with hints)** | 529 s | 11 | 1,022 s | **1,458 s** |
    | v3 (screening 60 s → focus 180 s, no hints) | 529 s | 13 | **621 s** | 1,989 s |
    | **v4 (screening 90 s → focus 180 s, no hints)** | 528 s | 10 | 747 s | **1,401 s** |

  - **v4 on pw02 and pw03** (16:56–18:56, 5 workers each): pw03 gives 29,793.1 (#109, same as cluster v2; below the baseline at 826 s). **pw02 gives 30,304.2 (#143) and loses to both v2 on this Mac (29,729.2) and the baseline on this Mac (30,201.6)**. pw02 is a hard case where the good schedules (#51, #2) do not stand out in screening, and focus without hints at 180 s × 5 workers cannot dig deep enough. → The proposal also has a spread across seeds. We rerun v2 / v4 with another seed to see the spread (`--seed-base`)
  - **Rerun of pw02** (`results/local_seed7/`, `--seed-base 7`, 18:57–22:01, v2 and v4 at the same time, 5 workers each): **both v2 and v4 give 29,729.2 (#51)**. v2 reaches it during screening, v4 in focus pass 3. The previous v4 loss at 30,304 was the luck of the seed, not a weakness of the v4 design. Note: from 19:49 to 20:57 the Mac slept with the lid closed, and some runs in the focus stage were cut off after a few seconds (the program's clock does not advance during sleep, so the end also shifted to 22:01). The final value came after the sleep, and the check passes
  - **v4** (`results/local_v4/`, 14:55–16:55, real and pw01 at the same time, 5 workers each): real reaches 29,552.1 at **1,401 s**, the fastest of the 4 versions, and goes below the baseline at 747 s. pw01's final value is 31,060.4 (same as v2), but it goes below the baseline 31,197 at **879 s** (v2 2,415 s). → **We adopt v4** (on the cluster we also run v4 on all 11 instances)

  - **pw01_perm, this Mac, baseline vs proposal v2** (5 workers each × 2 hours): baseline 31,197.0 (6,735 s), proposal v2 **31,060.4** (#308, 2nd in the ranking). Improvement +0.44%. The proposal went below the baseline's final value at 2,415 s; the baseline never reached the proposal's final value. The focus (with hints) only reproduced the same value in all 3 passes and was wasted (a weakness of v2, as on real)
  - **pw02_perm, this Mac, baseline vs proposal v2** (5 workers each × 2 hours, 12:50–14:50): baseline 30,201.6 (64 min), proposal v2 **29,729.2** (#51). Improvement +1.6%; the proposal went below the baseline at 4,443 s. A better solution than the cluster proposal (29,952.3, #2); the best for pw02 is 29,729.2
  - **Baseline vs proposal v2 (cluster, 2 hours and 12 workers each, `results/cluster/`)**: on the first 4 instances **the proposal wins all, improvement +2.4% to +7.1% (mean +5.1%)**. The other 7 instances are still running

    | Instance | Baseline final value (reached) | Proposal final value (schedule) | Improvement | Time the proposal went below the baseline | Notes |
    | --- | ---: | ---: | ---: | ---: | --- |
    | real | 31,211.8 (41 min) | **29,552.1** (#211, optimum) | +5.3% | 827 s | Reached 29 s into #211, the 8th screened schedule |
    | pw01_perm | 33,435.6 (77 min) | **31,060.4** (#21) | +7.1% | 628 s | The baseline on this Mac gives 31,197 → the CP-SAT baseline moves by as much as 2,200 with the seed and the number of workers |
    | pw02_perm | 30,686.9 (73 min) | **29,952.3** (#2) | +2.4% | 5,105 s | Screening stopped at 32,067; it improved in the focus |
    | pw03_perm | 31,525.1 (111 min) | **29,793.1** (#109) | +5.5% | 828 s | |

    The ranking takes 400 s for all 4 (10 s × 282 → 30 s × 60, 12 in parallel). For all 4, the baseline does not reach the proposal's final value in 2 hours
  - **22 jobs done (17:36)**: **the proposal wins on all 11 instances, improvement +2.3% to +18.2% (mean +8.7%)**. The difference is large for random venues (rand) and changed host fixings (host) (+2.3% to +18.2%). On all 11, the baseline does not reach the proposal's final value in 2 hours. The proposal goes below the baseline's final value in 7–23 min (only pw02 takes 85 min). Table and figure: `results/pw_summary.md`, `results/pw_curves.png` (`analyze_pw.py --dir results/cluster`)

    | Instance | Baseline final value | Proposal v2 final value (schedule) | Improvement | Time the proposal went below the baseline |
    | --- | ---: | ---: | ---: | ---: |
    | real | 31,212.0 | 29,552.3 (#211) | +5.3% | 827 s |
    | pw01_perm | 33,436.0 | 31,060.5 (#21) | +7.1% | 628 s |
    | pw02_perm | 30,686.9 | 29,952.8 (#2) | +2.4% | 5,105 s |
    | pw03_perm | 31,525.3 | 29,793.3 (#109) | +5.5% | 828 s |
    | pw04_rand | 37,975.3 | 36,291.4 (#168) | +4.4% | 722 s |
    | pw05_rand | 47,919.3 | 41,914.0 (#307) | +12.5% | 476 s |
    | pw06_rand | 37,667.4 | 36,819.7 (#287) | +2.3% | 641 s |
    | pw07_rand | 49,904.4 | 40,817.8 (#22) | +18.2% | 410 s |
    | pw08_host | 44,427.5 | 39,160.8 (#305) | +11.9% | 449 s |
    | pw09_host | 41,682.9 | 38,339.1 (#38) | +8.0% | 1,378 s |
    | pw10_host | 43,950.7 | 36,252.5 (#20) | +17.5% | 516 s |

    Note: the baseline is 1 seed. The pw01 baseline moves by 2,200 (31,197 on this Mac with 5 workers, 33,436 on the cluster), so we wait for baseline seeds 2 and 3 (cluster 18) to give a spread. v4 (cluster 17) also runs on the same 11 instances
  - **Gurobi version of the baseline** (from 9/30 02:16, on this MacBook, 11 problems × 2 hours in series, `results/grb/`): `baseline_grb.py` solves the paper's formulation as an MIQP, exactly as in the official implementation (`../2026-08-06_monolithic/mip_4h.py`). The model after presolve is identical to the official one (17,480 rows, 18,971 columns, 64,979 nonzeros). The Gurobi license is for this Mac only (Academic Named-User), so it cannot run on the cluster. The number of threads is left to Gurobi (M4, 10 cores), so the conditions differ from the cluster CP-SAT baseline (12 workers). Stop: `touch results/grb/STOP`; resume: delete STOP and run `sh run_grb.sh` (finished problems are skipped)
    - **Intermediate results (stopped with STOP at 10:07, 4 problems)**: Gurobi is much stronger than the CP-SAT baseline. real 29,939.5 (v2 gives 29,552.3, +1.3%); pw01 31,060.4, pw02 29,953.2, pw03 29,793.1 (stopped at 6,692 s) are nearly equal to v2 (difference 0.1–0.4). However, v2 reaches the same value in 1,476–5,106 s, and Gurobi in 3,609–6,661 s (on real it does not reach it in 2 hours). Gurobi runs on the M4 (1.5–3 times faster than the Mac mini), so the conditions favor Gurobi. The lower bounds are 20,830–22,554, so optimality cannot be shown in 2 hours. The other 7 problems (pw04–pw10) were not run
  - **Comparison again with 3 baseline seeds (9/30 around 04:00, `results/cluster/`)**: baseline seeds 2 and 3 and v4 are all done. The CP-SAT baseline moves a lot with the seed (pw02: 30,687 / 35,322 / 35,102; pw07: 49,904 / 48,940 / 41,912). **Even against the best of the 3 baseline seeds, v2 wins all 11 problems, +0.4% to +13.8% (mean +4.7%)**; against the median, the mean is +9.9%. v4 has a mean of +5.2% against the best, but loses by 1.1% on pw02 (10 wins, 1 loss). Taking the better of v2 and v4 gives a mean of +6.0% and wins all

    | Instance | Baseline (seed 1 / 2 / 3) | Baseline best | Proposal v2 | vs best | Proposal v4 | vs best |
    | --- | --- | ---: | ---: | ---: | ---: | ---: |
    | real | 31,212 / 31,629 / 32,555 | 31,211.8 | 29,552.1 | +5.3% | 29,552.1 | +5.3% |
    | pw01_perm | 33,436 / 32,779 / 32,150 | 32,150.4 | 31,060.4 | +3.4% | 31,060.4 | +3.4% |
    | pw02_perm | 30,687 / 35,322 / 35,102 | 30,686.9 | 29,952.3 | +2.4% | 31,015.6 | −1.1% |
    | pw03_perm | 31,525 / 34,547 / 34,199 | 31,525.1 | 29,793.1 | +5.5% | 30,490.4 | +3.3% |
    | pw04_rand | 37,975 / 36,804 / 37,693 | 36,804.3 | 36,291.5 | +1.4% | 33,999.1 | +7.6% |
    | pw05_rand | 47,919 / 43,686 / 47,262 | 43,685.8 | 41,915.0 | +4.1% | 40,645.1 | +7.0% |
    | pw06_rand | 37,668 / 36,969 / 37,740 | 36,969.2 | 36,819.9 | +0.4% | 35,883.3 | +2.9% |
    | pw07_rand | 49,904 / 48,940 / 41,912 | 41,911.6 | 40,817.5 | +2.6% | 41,239.2 | +1.6% |
    | pw08_host | 44,428 / 42,937 / 44,183 | 42,937.1 | 39,160.6 | +8.8% | 39,659.8 | +7.6% |
    | pw09_host | 41,683 / 48,293 / 39,846 | 39,846.1 | 38,338.9 | +3.8% | 37,144.2 | +6.8% |
    | pw10_host | 43,951 / 43,424 / 42,034 | 42,034.1 | 36,252.1 | +13.8% | 36,552.7 | +13.0% |

  - **Gurobi version of the baseline (9/30 02:16–10:08, this MacBook, M4 with automatic threads, `results/grb/`)**: stopped after 4 problems (STOP). **Gurobi is much stronger than the CP-SAT baseline, and its final values are nearly the same as proposal v2**. However, proposal v2 (Mac mini, 12 workers) reaches the same value 1.2–3.6 times faster. Only on the real data is the proposal better (29,552.1 vs 29,939.5, +1.3%)

    | Instance | Gurobi 2 hours (reached) | Lower bound | Proposal v2 (reached) | Difference | Time to reach the same value |
    | --- | ---: | ---: | ---: | ---: | --- |
    | real | 29,939.5 (2,119 s, same as #52's optimum) | 20,830 | **29,552.1** (1,067 s) | proposal +1.3% | Gurobi does not reach 29,552.1 in 2 hours |
    | pw01_perm | 31,060.4 (6,661 s) | 21,829 | 31,060.4 (1,832 s) | same | proposal 3.6 times faster |
    | pw02_perm | 29,953.2 (6,171 s) | 21,105 | 29,952.3 (5,106 s) | same (0.9) | proposal 1.2 times faster |
    | pw03_perm | 29,793.1 (3,608 s, stopped at 6,692 s) | 22,554 | 29,793.1 (1,476 s) | same | proposal 2.4 times faster |

    Note: Gurobi runs on the M4 (1.5–3 times faster than the Mac mini), and the proposal on the Mac mini. The conditions favor Gurobi. pw04–pw10 were not run (resume: `rm results/grb/STOP && sh run_grb.sh`; the 4 finished problems are skipped)

- **Conclusion**: (running)

## How the parallel worlds are built (`pw.py`)

| Type | Count | What changes | What stays the same |
| --- | ---: | --- | --- |
| `perm` | 3 | Permute the coordinates of the 16 real venues among the venue names (the set of distances is the same; the host countries' fixed venues move to other places) | The fixed venue names (Mexico_City etc.) and the fixed days |
| `rand` | 4 | Place 16 points uniformly at random within North America (latitude 20–49, longitude −123 to −71) | The indices of the fixed venues (same as the real data: 0,1 / 3,4 / 6,5) and the fixed days |
| `host` | 3 | Keep the real coordinates; choose again at random the fixed venues (R1, R3 and R2) of the 3 host-country teams, as 6 distinct venues | Distances, fixed days |

The structure of the day schedules (the R1 days, the candidate days for R2/R3, the host countries' fixed days, the 593 representatives) is the same in all instances, so the decomposition into 593 and the gap classes can be used as they are.

## Files

| | Contents |
| --- | --- |
| `wc.py` | Structure (matches, pairs, windows, day schedules, gap classes) and instances (coordinates / distances / fixings). `count_days.py` is a copy from `../2026-09-24/lazy_pairs_test/` |
| `lagr_lb.py` | Lagrangian lower bound (the lower-bound part of `../2026-09-21_lagrangian/lagr.py`, adapted to instances) and parallel ranking |
| `model_s.py` | Lower-level solver with the S formulation (port of `../2026-09-24/cegar_test/v2.py`, table / r1set) |
| `system.py` | Proposed method: class → Lagrangian lower bound → solve the top K with S. Writes the trajectory of the best value (wall-clock) to JSON |
| `baseline_grb.py` `run_grb.sh` | Gurobi version of the baseline (MIQP as in the official implementation). Writes JSON at each improvement of the best solution; can be stopped with a STOP file |
| `baseline.py` | The paper's formulation (same constraints as `../2026-08-06_monolithic/cpsat_4h.py`), adapted to instances; writes the trajectory of the best value to JSON |
| `pw.py` → `instances/` | Generation of the parallel worlds |
| `validate_rank.py` | On the real data, compares the ranking by the Lagrangian lower bound with LB_k and the 180 s best value |
| `run_pw.sh` `pw.sub` `instances.txt` | For HTCondor (Sagittarius `~/sat_worker/system_pw/`) |
| `analyze_pw.py` → `results/pw_summary.md`, `results/pw_curves.png` | Aggregation of baseline vs proposal (final value, improvement, time to reach, area difference) |
