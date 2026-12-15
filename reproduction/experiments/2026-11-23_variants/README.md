# 2026-11-23 Comparing 3 methods on 50 instances with changed coordinates (#58)

- **Goal**: Show that the proposed method generalizes. Build 50 instances by changing only the venue coordinates of the 2026WC (the real one), and compare the existing formulation (Gurobi and CP-SAT, monolithic model) with DRS type-A (decomposed model) under the same 30 minutes (as instructed at the meeting; 11/23 "Please run all of them")
- **Run**: `../../.venv/bin/python make_instances.py` (→ `instances/`, `condor/var_inst.tgz`) → `condor/submit_var.sh` (sends the files to `~/sat_worker/var/` on sagittarius; the driver `drive_var.sh` runs a check of 60 seconds × 3 jobs → if they pass, submits the main 153 jobs. Progress in `~/sat_worker/var/submit.log`). Results are `results_var/{grb,cpsat,TA}_<problem>_s1.json` → collected into `results/condor/`
- **Status**: Submitted at 04:53 on 11/23 (ran `condor/submit_var.sh`). The check, cluster 161, passed all 3 jobs (var01, 60 seconds: DRS 39,429.3, CP-SAT 50,871.6, Gurobi 66,434.8). Main run: 51 Gurobi jobs in cluster 162; 102 CP-SAT and DRS jobs in cluster 163. All 153 jobs finished (no holds, no failures). Collected into `results/condor/` at 21:00 on 11/23
- **Result**: 153 jobs, all verified. DRS is the shortest of the 3 methods on **49** of 51 instances (losses: var37, +0.1% vs Gurobi; var38, +1.0% vs CP-SAT). Means: Gurobi 42,262.4, CP-SAT 40,495.0, DRS 35,861.8. DRS is on average 14.7% shorter than Gurobi, 11.2% shorter than CP-SAT, and 10.0% shorter than the better of the two per instance. Figure: `results/var_scatter.pdf` (`plot_var.py`); per-instance table: `results/summary.md` (`summary.py`)
- **Conclusion**: Even with changed coordinates, DRS is shorter than the existing formulation on almost all instances in 30 minutes. The result is not specific to the 2026WC. However, 30 minutes is short for the existing formulation. In the 4-hour 2026WC experiments (#46, #53, mean of 3 runs), the gap to Gurobi is 9.5% at 30 minutes and 3.5% after 4 hours, so use this with the explicit statement "comparison at 30 minutes" (comparing only the single 2026WC run of this experiment gives 20.5%, but only Gurobi's first run is bad at 30 minutes). 1 run per instance (one seed). Written as a table in Sect. 6.4 of the Japanese version of the paper (11/23)

## Conditions

- Instances: `real` (the 2026WC itself) + `var01` to `var50`. Each var places the 16 venues again by uniform random sampling within North America (latitude 20 to 49, longitude −123 to −71) (seeds 5801 to 5850). The number of teams, groups, number of matches, schedule rules, and the indices of the hosts' fixed venues are kept as in the real one. Built the same way as the 9/29 "parallel world" (rand in `../2026-09-29_system_pw/pw.py`)
- Methods (code and settings are the same as in the 4-hour and 16-hour experiments #46, #53, #57; only the time is 30 minutes)
  - grb: the existing formulation with Gurobi 13.0.2, 12 threads
  - cpsat: the existing formulation with CP-SAT (OR-Tools 9.15), 12 workers
  - TA: DRS type-A (LP 1% window, 100k seconds per run in pass k, 12 workers, 6 processes)
- 1 run per instance (seed 1), 30 minutes (1,800 seconds). Cluster (Mac mini 2018, 1 job per node, node08 excluded)
- Number of runs: 51 instances × 3 methods = 153 runs, 76.5 node-hours. About 13 hours on 6 to 7 machines
- Gurobi WLS allows at most 5 concurrent sessions, so Gurobi runs only on the 3 machines node01 to 03 (`var_grb.sub`, with raised priority so they go first). CP-SAT and DRS run on free machines (`var_cp.sub`)

## Decisions (points not settled at the meeting)

- How to change the coordinates: place them again by uniform random sampling (shuffling or small shifts were also options, but we chose the form that changes the map the most)
- The real one (real) is also included in the 30-minute set (only 3 runs; drop it from the table if not needed)
- One seed (we gave priority to increasing the number of instances to 50)

## Results (total travel distance after 30 minutes, collected 11/23)

| | Gurobi | CP-SAT | DRS |
|---|---:|---:|---:|
| Mean (51 instances) | 42,262.4 | 40,495.0 | 35,861.8 |
| Mean (50 instances with changed coordinates) | 42,351.0 | 40,592.8 | 35,977.2 |
| 2026WC (real) | 37,831.5 | 35,606.3 | 30,091.8 |
| Number of instances where it was shortest (51 instances) | 1 | 1 | 49 |

| Compared with DRS | DRS shorter | Mean gap | Median | Range |
|---|---:|---:|---:|---|
| Gurobi | 50 / 51 | −14.7% | −16.0% | −27.7% to +0.1% |
| CP-SAT | 50 / 51 | −11.2% | −11.8% | −21.3% to +1.0% |
| Better of the two | 49 / 51 | −10.0% | −10.7% | −21.0% to +1.0% |

- Values are `miles` for Gurobi and CP-SAT, and `best.miles` for DRS (all `verified: true`). Gurobi is TIME_LIMIT for all 51, CP-SAT is FEASIBLE for all 51 (no instance was proved optimal in 30 minutes)
- The 2 instances DRS lost: var37 (Gurobi 40,350.5, DRS 40,396.6, +0.1%), var38 (CP-SAT 26,422.4, DRS 26,695.2, +1.0%)
- Instances where DRS is at least 5% shorter than the better one: 40; at least 10%: 27
- Between the existing formulations, CP-SAT is shorter than Gurobi on 39 instances (CP-SAT is better at 30 minutes; at 4 hours on the 2026WC and 2030WC, Gurobi was better)
- DRS's best schedules are 32 different ones over the 51 instances (most frequent: #21 on 5 instances; #139, #7, #104 on 3 each). No instance has #211, the schedule of the 2026WC optimal solution, as its best. When the map changes, the good schedules change too
- Figure (for the 11/25 group seminar): `plot_var_bars.py` → `results/var_bars.pdf`, `.png` (the values of the 3 methods per instance, and the gap to the better existing formulation)
- Figure: `plot_var.py` → `results/var_scatter.pdf`, `.png` (x-axis: existing formulation, y-axis: DRS. Points below the diagonal are instances where DRS is shorter. Dotted lines mark 10% and 20% shorter). English version: `plot_var.py en` → `var_scatter_en.pdf`

## Caveats when reading

- 30 minutes is short for the existing formulation. For 2026WC seed 1, Gurobi gives 37,831.5 at 30 minutes and 30,565.4 at 1 hour (the same trajectory as the 4-hour run of #46). Comparing the 30-minute point of the three 4-hour runs (#46, #53): Gurobi 37,831.5, 30,687.1, 31,218.9 (mean 33,245.8), CP-SAT mean 33,179.6, DRS 30,092.0 in all 3 runs (rounded value); the gap is 9.5% to Gurobi and 9.3% to CP-SAT. Only Gurobi's first run is bad at 30 minutes, so treat "20.5%" as a single-run value and use the 3-run mean of 9.5% for comparisons. The gap after 4 hours is 3.5% (Gurobi 30,823.8, DRS 29,751.4), so the gap of around 15% in this experiment shows "reaching good solutions in a short time", not the gap when running to 4 hours
- 1 run per instance, so per-instance gaps include seed variation. Read the overall trend (49 of 51 instances)
