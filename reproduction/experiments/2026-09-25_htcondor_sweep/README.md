# Solving every candidate of 2026WC five times (2026-09-25)

- **Goal**: Obtain a good upper bound of every candidate day schedule of 2026WC, to examine how well the LP lower bound LB_k ranks the candidates.
- **Run**: Each of the 593 candidates was solved with `../2026-09-24/cegar_test/v2.py --sym all --sym-kl` (the S formulation of the venue assignment) for 180 seconds with 12 workers, once for each of the seeds 100 to 104 (2,965 jobs on the lab HTCondor cluster of Mac mini (2018) machines). The job script and the submit file are not included; each job ran `v2.py --pattern <p> --seed <s> --tl 180 --workers 12 --sym all --sym-kl`.
- **Result**: `results/best_of_5.json` gives, for each candidate, the objective value (in miles, with distances rounded to 0.1 mile) of each seed and the best of the five. All 2,965 runs found a feasible solution. No candidate gave a value below 29,552.1; candidate #211 was the only one to reach it. The Spearman rank correlation between LB_k and the best value is 0.47.
- The scatter plot in the supplement (Fig. S6) is drawn from this file and the ranking in `../2026-11-11_rollgrow/results/condor/TA_real_s1.json` by `supplement/make_lb_vs_best.py`.
