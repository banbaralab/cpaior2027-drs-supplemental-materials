# Supplementary Material for "Minimizing Team Travel Distance in the FIFA World Cup Group Stage: A Day–Venue Decomposition Approach" (CPAIOR 2027)

Wataru Kondo, Takehide Soh, and Mutsunori Banbara

**Quick links:** [Supplementary material (PDF)](supplement.pdf) · [How to use DRS (PDF)](how_to_use_DRS.pdf) · [Optimal schedule of the 2026 World Cup (figure)](#optimal-schedule-for-the-2026-fifa-world-cup-group-stage-295521-miles) ([image](optimal_schedule_2026WC.png))

## ➡️ [Supplementary material (PDF): `supplement.pdf`](supplement.pdf)

**Please read [`supplement.pdf`](supplement.pdf) first.** It is the supplementary
material referred to in the paper (Sects. S1–S7, Tables S1–S6, Figs. S1–S7). The
rest of this repository contains the code, instances, and results for reproducing
the experiments.

## ➡️ [How to use DRS (PDF): `how_to_use_DRS.pdf`](how_to_use_DRS.pdf)

DRS (Decompose, Rank, Solve) is the method of the paper. This guide covers its
installation, running it on the instances of the paper or on your own, the format of
an instance and how to edit it, and how to read the result (`reproduction/drs.py`).

## Optimal Schedule for the 2026 FIFA World Cup Group Stage (29,552.1 miles)

![Optimal schedule of the 2026 FIFA World Cup group stage](optimal_schedule_2026WC.png)

The schedule that the paper proves optimal (Sect. 5.5 of the paper; Fig. S7 of the supplement): 51.8% shorter
than the official schedule (61,324.3 miles) and 4.2% shorter than the best schedule reported before (30,860.7 miles).
Each cell is the match played at a venue on a day; A12 is the match between teams 1 and 2 of group A
(group labels of our instance file; A1, B1, and C1 are Mexico, Canada, and the United States).
The schedule is in `reproduction/experiments/2026-09-24/data/best_211_29552.json` and
`reproduction/src/wc26_schedule_cpsat_twostage.xlsx`; `cd reproduction/src && python verify.py` checks it.

## Contents

| Path | Contents |
| --- | --- |
| `supplement.pdf` | The supplementary material (a copy of `supplement/supplement.pdf`) |
| `how_to_use_DRS.pdf` | How to install and run DRS, write an instance, and read the result. Source: `guide/how_to_use_DRS.tex` |
| `optimal_schedule_2026WC.png` | The optimal schedule of 2026WC, drawn by `supplement/make_optimal_schedule.py` |
| `supplement/supplement.pdf` | A step-by-step explanation of the Decompose stage with the running example (Sect. S1), values of the parameters of 2026WC and 2030WC (Table S2), the total travel distances of all runs of the four-hour experiment (Table S3), the summary of the instances with relocated venues of 2026WC and 2030WC (Table S4), the LP lower bound and the best value of every candidate of 2026WC (Fig. S6), the details of 2030WC: venues, round-1 days, and fixed matches (Sect. S6), and the optimal schedule of 2026WC (Fig. S7). Source: `supplement/supplement.tex` |
| `reproduction/` | Code, instances, cluster submission files, and result files of all experiments in the paper. `reproduction/README.md` describes them in detail, and `reproduction/experiments/README.md` groups the experiment folders, named by their start dates, by their role in the paper |
| `running_example/` | The running example of the paper (Example 1, Fig. 1, Table 1): its definition and solver (`scripts/running_example.py`) and its candidates, LP bounds, and optimal values (`data/running_example.json`) |

## Correspondence to the paper

Instance names: `real` is 2026WC, `wc2030_64` is 2030WC, `var01`–`var50` are the instances of 2026WC with relocated venues, and `var30_01`–`var30_50` those of 2030WC.
Result-file prefixes: `TA` is DRS, `base` and `cpsat` are the existing formulation with CP-SAT, and `grb` is the existing formulation with Gurobi.

| Paper | Program | Result files (under `reproduction/experiments/`) |
| --- | --- | --- |
| Table 2 (sizes and numbers of candidates) | `2026-09-29_system_pw/count_days.py`, `2026-10-13_wc2030/wcg.py` | printed to the screen |
| Table S3, Fig. 3: DRS | `2026-11-11_rollgrow/system14.py` | `2026-11-11_rollgrow/results/condor/TA_{real,wc2030_64}_s{1,2,3}.json` |
| Table S3, Fig. 3: existing formulation (CP-SAT) | `2026-10-13_wc2030/baseline.py` | `2026-10-26_timealloc/results/condor/base/base_{real,wc2030_64}_s{1,2,3}.json` |
| Table S3, Fig. 3: existing formulation (Gurobi) | `2026-10-13_wc2030/baseline_grb.py` | `2026-10-26_timealloc/results/condor/grb/grb_{real,wc2030_64}_s{1,2,3}.json` |
| Table S4, Fig. 4(a): 2026WC with relocated venues | the three programs above; instances by `2026-11-23_variants/make_instances.py` | `2026-11-23_variants/results/condor/{TA,cpsat,grb}_{real,var01..var50}_s1.json` |
| Table S4, Fig. 4(b): 2030WC with relocated venues | the three programs above; instances by `2026-11-26_variants_2030/make_instances.py` | `2026-11-26_variants_2030/results/condor/{TA,cpsat,grb}_{wc2030_64,var30_01..var30_50}_s1.json` |
| Sect. 5.3: rank correlation between the LP lower bounds and the values of the candidates (Fig. S6) | `supplement/make_lb_vs_best.py` (data from `2026-09-24/cegar_test/v2.py`, 180 s × 5 seeds per candidate) | `2026-09-25_htcondor_sweep/results/best_of_5.json` |
| Sect. 5.5: optimality of 29,552.1 miles for 2026WC | `2026-09-24/cegar_test/v2.py` | six directories listed in `reproduction/README.md` (593 candidates in total) |

The instances are `2026-09-29_system_pw/instances/real.json` (2026WC) and
`2026-10-13_wc2030/instances/wc2030_64.json` (2030WC; created by
`2026-10-13_wc2030/build_2030.py` from `2026-10-13_wc2030/data/`).

## Checking the numbers of the paper

```bash
cd reproduction
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python check_results.py          # numbers of Tables S2 and S3 and the count of the optimality proof (593 / 593)
cd src && ../.venv/bin/python verify.py     # checks the optimal schedule of 2026WC (29,552.1 miles) independently of the solvers
```

`reproduction/figures/plot_curves.py` and `plot_profile.py` draw Fig. 3 and Fig. 4
from the result files. The running example is regenerated by
`python running_example/scripts/running_example.py --solve` (needs OR-Tools and SciPy).

## Environment

The experiments were run on a HTCondor cluster of Mac mini (2018) machines
(Intel Core i7-8700B, 6 cores and 12 threads, 64 GB of memory) with Python 3.13,
OR-Tools 9.15 (CP-SAT), Gurobi 13.0.2, and HiGHS (highspy 1.15.1, for the LP of the
ranking). Gurobi requires a license. Since the runs are parallel searches with time
limits, rerunning them does not reproduce the distances of the paper exactly.

## Notes

- The code and data of the existing study (Gutierrez et al., Optimization Letters 20(6), 2026,
  doi:10.1007/s11590-026-02320-x), on which the existing formulation is based, are not
  included here; please obtain them from its authors.
- In the shell scripts, the paths of the Python interpreter are replaced by the environment variable `PYTHON`, and the notification settings by `TELEGRAM_ENV` (no notification when unset).
- The README files in the experiment directories are the research notes kept during the work.
