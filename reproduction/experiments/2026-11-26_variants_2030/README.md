# 2030WC with relocated venues (2026-11-26)

- **Goal**: The same comparison as `../2026-11-23_variants/` (2026WC with relocated venues), on 2030WC. Fig. 4(b) and Table S4 of the supplement.
- **Instances**: `instances/wc2030_64.json` (2030WC) and `instances/var30_01.json` - `var30_50.json`, created by `make_instances.py`. The 20 venues in Europe and Africa are redrawn uniformly at random within latitude 28 to 44 and longitude -16 to 3; the 3 venues in South America are kept. Everything else, including the 360 candidate day schedules, is the same as in 2030WC.
- **Run**: 51 instances x 3 methods, one run each (seed 1), 30 minutes, on the HTCondor cluster of Mac mini (2018) machines, with the same programs and settings as `../2026-11-23_variants/`: `grb` is the existing formulation with Gurobi 13.0.2 (12 threads), `cpsat` the existing formulation with CP-SAT (12 workers), and `TA` DRS (12 workers).
- **Result files**: `results/condor/{grb,cpsat,TA}_{wc2030_64,var30_01..var30_50}_s1.json`. Every solution was verified (`"verified": true`).
- **Result**: DRS found the shortest solution on 50 of the 51 instances (on var30_49 it was 0.2% longer than CP-SAT). On average, DRS was 8.7% shorter than Gurobi, 5.1% shorter than CP-SAT, and 4.9% shorter than the better of the two on each instance. In 30 minutes, DRS solved 17 candidates on every instance (within its first pass).
