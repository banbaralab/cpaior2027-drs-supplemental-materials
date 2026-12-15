# A hypothetical 2030 benchmark, and ranking by a column-generation LP (2026-10-13 onward)

- **Goal**: two instructions from the 10/8 group seminar. (1) 2026 alone is weak, so build a **hypothetical 2030** as a cross-year benchmark (co-hosted by Spain, Portugal, and Morocco, plus 3 matches in South America; 48 teams, and 64 teams to check scalability), and check with a short budget whether the proposed method (DRS) works. (2) **Improve the Lagrangian relaxation** that ranks the day schedules: replace the subgradient method (time-limited, unstable, 5–20 seconds each) by solving the Dantzig–Wolfe column-generation LP exactly with HiGHS (no Gurobi needed, deterministic, 0.05 seconds each), and measure the quality and speed of the ranking against past ground-truth data. Also make the x-axis of the figures linear, and align the method comparison at 2 hours
- **Runs**:
  - Venue data: `data/venues_2030.json` (20 in the bid book + 2 replacement applications − 2 withdrawals = 20, plus 3 in South America. Coordinates from Wikipedia, independently rechecked with Wikidata and OSM. History and sources in `data/venues_2030_research.json`)
  - Instance generation: `../../.venv/bin/python build_2030.py` -> `instances/wc2030.json` (48 teams, 20+3 venues), `wc2030_18.json` (without the 2 Spanish replacement venues), `wc2030_64.json` (64 teams, 16 groups)
  - Regression test (the same model as the old code on the existing 4 tournaments, plus synthetic tests of fixed matches and per-venue loads): `../../.venv/bin/python test_regression.py`
  - Validation of the column-generation LP (agreement with the Gurobi values for 2026, speed, ranks on past tournaments, price-and-branch): `../../.venv/bin/python test_lp_lb.py` -> `results/lp_lb_validation.json`
  - LP ranking of all day schedules: `../../.venv/bin/python lp_lb.py --instance instances/wc2030.json --patterns all --procs 8 --out results/rank/lp_wc2030.json`
  - Quality of the ranking (matching against the ground truth of the sweep): `../../.venv/bin/python eval_rank.py --inst wc2014 --score results/rank/lp_wc2014.json --key lb`
  - Short comparison (baseline vs DRS, 900 seconds each, 10 workers, in series): `nohup ./run_short.sh > results/short900/run.log 2>&1 &` -> `results/short900/`
  - **2-hour comparison** (one pair = baseline 2 hours -> DRS 2 hours; instance × seed pairs in priority order, in series, 10 workers, the M4 at home): `nohup ./run_2h.sh > results/long7200/run.log 2>&1 &` -> `results/long7200/`. Pair order: wc2030 s1 -> wc2030_64 s1 -> wc2030 s2 -> wc2030_64 s2 -> wc2030 s3 -> wc2030_64 s3 -> wc2030_18 s1 (7 pairs = 28 hours). A pair that cannot finish by the deadline 2026-10-15 09:00 is not started. Placing `results/long7200/STOP` stops from the next pair. The DRS settings are the same as in the 2-hour comparison on past tournaments (`../2026-10-04_past_cups/`) except topk 20 -> 30, no gap classes, `--rank lp`; for seed k, the baseline uses `--seed k` and DRS uses `--seed-base (k−1)×10000`. Aggregation: `analyze_short.py --dir results/long7200 --T 7200`
    - Started 10/14 02:05, PID 44928 (the instruction "run it until 9 tomorrow". Interpreted the deadline as 10/15 09:00. If it meant 10/14 09:00, the first pair ends around 06:05 and the second pair is running)
- **Results**: (1) Built the hypothetical 2030 (48 teams: 23 venues, 1,148 day schedules; 64 teams: 360 day schedules. Both the S formulation and the baseline found feasible solutions; verification True). In the comparison at 900 seconds × 10 workers, DRS beats the baseline (the paper's formulation) by **+0.37% for 48 teams (goes below the baseline's final value at 137 seconds), and +6.86% for 64 teams (at 109 seconds)**.
  (2) The column-generation LP agrees with Gurobi's LB_k (difference 0.05 miles), takes **6 seconds** for 593 day schedules (the former Lagrangian took 5 minutes), and is deterministic. However, its ranking power is the same as the Lagrangian (correlation +0.47 on 2026, ≈ 0 on 2014 and 2018). Narrowing by gap classes has no effect on the 3 tournaments. The CP-SAT 10-second lower bound is worse than the LP.
  (3) **2 hours × 3 seeds** (10/14–15, home, §5): **DRS +6.48% for 64 teams** (46,535 vs 49,760. For all 3 seeds DRS goes below the baseline's 2-hour value within 76–109 seconds, and the curves do not cross). **For 48 teams, DRS is better for all 3 seeds at 15–30 minutes, but at 2 hours it wins 2 and loses 1** (mean +0.69%, 40,407 vs 40,689. The baseline's 40,213 on seed 3 is better than all 3 DRS runs). DRS spans 264 miles over 3 runs; the baseline varies by 911 miles. **On the 18-venue version (wc2030_18, seed 1), DRS +3.56%** (41,373 vs 42,898; goes below the baseline's 2-hour value at 172 seconds). However, DRS's final value came from the screening at 16 minutes, and none of the 25 focus runs improved it
- **Conclusion**: Replace the ranking by the column-generation LP (`system.py --rank lp` is the default; drop the gap classes). 2030 can be used as a benchmark across years, across continents, and with 64 teams, and **DRS works better on larger problems** (settled for 64 teams). For 48 teams, the 2-hour final value is on par with the baseline. **The day schedules of the baseline's winning solutions are ranked 229–1,034 by the LP and are not in DRS's screening** (missed by the screening; the same pattern as #110 in 2014), so before deciding the shape of v5, separate whether the cause is on the ranking side or in how the focus digs. The main claims of the paper are (a) speed (in 6 of 7 pairs, the baseline's 2-hour value is reached in 1.3–4 minutes, stable over 3 seeds) and (b) scale (64 teams). -> Next: the separation (solve the baseline's winning day schedules with S for 30 minutes) -> v5 -> the main runs on the cluster (2026 real + 10 pw instances, the past 7 tournaments, 2030 × 3 in one table; run the baseline for 4 hours and cut at 1 and 2 hours)

## 1. Column-generation LP (`lp_lb.py`): replacing the Lagrangian relaxation

The optimal value of the Lagrangian dual equals the value of the Dantzig–Wolfe master LP, so instead of approaching it by subgradients, we solve the LP exactly.

- Master: column = venue assignment of one group (6 matches), convexity Σ_{c∈g} z_c = 1, packing per window × venue Σ a_c(w,s) z_c ≤ 1, load lo_s ≤ Σ b_c(s) z_c ≤ hi_s (per venue).
  Pricing is a full enumeration per group (same as `solve_group` in `lagr_lb.py`) in numpy, adding the top 15 columns of each group. HiGHS reoptimizes from the basis with the primal simplex and no presolve
- **Agrees with Gurobi's LB_k on the 593 day schedules of 2026** (maximum difference 0.05 miles = rounding). Zero pairs with reversed order
- **Speed**: **6 seconds** for 593 day schedules with 8 in parallel (0.046 seconds each, alone). About 1/50 of the Lagrangian's 5 seconds × 593 ÷ 10 parallel ≈ 5 minutes. 2030 (23 venues, 1,148 day schedules) takes 63 seconds; 64 teams (5,887 day schedules) below
- **Deterministic**: the same day schedule always gets the same value. There are many ties (2018: 76 distinct values over 201 day schedules), so ties are ordered by number
- **Price-and-branch (integer solution over the generated columns) does not work**: the column pool has no combination that satisfies the loads and windows in integers, and even after adding columns, #211 gives 37,448 (27% worse than the known solution 29,552). Upper bounds are still obtained with the S formulation as before

## 2. Quality of the ranking (matching against the ground truth of the sweep, `eval_rank.py`)

Ground truth = the best value from solving all day schedules with the S formulation (2026: 593 day schedules × 180 seconds × 5 seeds; 2014 and 2018: 201 day schedules × 180 seconds × 1 seed). Rank 1 = best.

| Tournament | Measure | Rank of the best day schedule | Ranks of day schedules within +2% | Spearman | Number of the best top-3 in the top 20 / 30 | Time for 593 (201) |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| 2026 real | **Column-generation LP** (= Gurobi LB_k) | #211 **28** | 28, 135, 8 | **+0.47** | 1 / 2 | 6 s (8 parallel) |
| 2026 real | Lagrangian 5 s (within class, 9/29) | 11 (of 282) | — | +0.18 (best value) | — | 236 s (6 parallel) |
| wc2014 | **Column-generation LP** | #197 **91** | 91, 20, 19 | **−0.005** | 2 / 2 | 1.3 s |
| wc2014 | Lagrangian 5 s (10/5) | #197 32 | 32, 20, 27 | +0.07 | 1 / 2 | 105 s (10 parallel) |
| wc2018 | **Column-generation LP** | #43 **14** | 14, 62, 12 | **+0.08** | 2 / 2 | 1.6 s |
| wc2018 | Lagrangian 5 s (10/5) | #43 12 | 12, 50, 18 | +0.14 | 2 / 2 | 105 s |

- **The LP is an "exact and fast version" of the Lagrangian, with the same ranking power** (as theory says: optimal value of the Lagrangian dual = LP value). On 2026 it brings good day schedules to the top (+0.47), but **on 2014 and 2018 the correlation is almost 0**.
  On 2014 the LP's top 10 all tie at 17,622, and the best #197 is ranked 91. The lower bound is determined by "the same set of cheap venues for any day schedule", and differences between day schedules appear only as window conflicts, so the LP (a relaxation convexified per group) does not reflect them
- **Narrowing by gap classes (the method called "arbitrary" at the 10/8 seminar) can be dropped** (`eval_rank.py --class-filter`): on 2026, "narrow to the 282 in the class, then LP" only raises #211 slightly from rank 28 to 20 (Spearman drops from +0.47 to +0.38).
  On 2014 and 2018 the smallest class is only the official day schedule #0, so narrowing changes nothing (the best #197 and #43 are outside the class). On the 3 tournaments, "narrowing + LP" never clearly beats "LP only" -> the paper uses only the LP (Lagrangian)
- -> The ranking needs a stronger measure than the LP. A candidate is **a short-time CP-SAT lower bound** (with the 180 seconds × 12 workers lower bound on 2026, #211 is ranked 6, correlation +0.66). We measured **r1set 10 seconds × 1 worker** with `bound_rank.py` (8 parallel: 4.4 minutes for 201 day schedules, 12.7 minutes for 593) (`results/rank/cp10_*.json`):

  | Tournament | Rank of the best day schedule by the 10-second lower bound | Spearman | (Reference) rank by the 10-second upper bound | Rank by the LP |
  | --- | ---: | ---: | ---: | ---: |
  | 2026 real | #211 **212** | −0.02 | 213 | 28 |
  | wc2014 | #197 **20** | +0.05 | 199 | 91 |
  | wc2018 | #43 **164** | −0.02 | 56 | 14 |

  **The CP-SAT lower bound at 10 seconds × 1 worker is not a useful measure** (#197 rising to rank 20 on 2014 is by chance; on 2026 and 2018 it is much worse than the LP. At 10 seconds the lower bound is almost the initial value). 180 seconds × 12 workers works, but takes 30 hours for 593 day schedules.
  -> **Among cheap measures, the column-generation LP is the best**. Keep the current shape of DRS, which narrows to the LP's top 30–50 and then screens with the S formulation. Handle day schedules the LP cannot pick up, like #197 in 2014, by "widening the screening (topk)" (the time saved by the 6-second LP can go to the screening)

## 3. Design of the hypothetical 2030 (`build_2030.py`)

The 2030 match schedule and final venue list are not yet published (as of 2026-10-13). What is known: 48 teams, 12 groups (the 64-team proposal is undecided; FIFA has commissioned an independent study). Of the 20 venues in the bid book (Spain 11, Portugal 3, Morocco 6), Málaga and A Coruña withdrew, and Valencia and Vigo applied as replacements.
FIFA's proposed schedule: 3 matches in South America on 6/8–9 (Montevideo, Buenos Aires, Asunción; the first matches of the tournament), the opening ceremony on 6/13, the main hosts' opening matches on 6/13–14, the first matches of the other teams of the centenary groups on 6/15–16, matchday 2 of those groups on 6/21–22, the final on 7/21.

| Element | Assumption | Basis |
| --- | --- | --- |
| Venues | 20 (18 candidates + 2 applications) + 3 in South America = 23. `wc2030_18` drops the 2 applications: 18+3 | Bid book, RFEF applications (`data/venues_2030_research.json`) |
| Days | Day 1 = 6/8, 22 days (last day of R3 is 6/29. Fits a 7/21 final if the round of 32 starts on 7/1) | FIFA's proposed schedule |
| R1 | A (Spain) 2 matches on day 6 (opening), B and C (Portugal, Morocco) on days 7–8, D–F (centenary groups) 1 home match on days 1–2 + days 8–9, G–L on days 10–12 with 4 matches/day | The 2026 R1 (2 matches on day 1, 2+2 on days 2–3, then 4/day) shifted by 5 days, with the 3 centenary matches placed in front |
| R2 / R3 | Days 13–18 with 4 matches/day / days 19–22 with 6 matches/day, same group on the same day | Same rules as 2026 |
| Gaps | R1->R2 5–7 days, R2->R3 4–6 days. Only for the centenary groups R1->R2 5–14 days (12–14 days from the South American first match to matchday 2) | (6) of 2026; FIFA "widen the gaps of the teams concerned for travel" |
| Venue windows | 3 days (2 days during R3) | (5) of 2026 |
| Loads | 20 European/African venues [3, 4] (69 matches), 18 venues [3, 4], 64 teams [4, 5] (93 matches). The 3 South American venues exactly 1 | About as tight as [3, 5] in 2026 (mean 4.5) |
| Hosts | A1 Spain (Bernabéu, Camp Nou, Bernabéu), B1 Portugal (Luz, Dragão, Luz), C1 Morocco (Hassan II, Rabat, Hassan II). Venues and days of the 3 matches fixed | §4 of 2026 (2 main venues + 1 secondary) |
| Centenary | D1 Uruguay (Montevideo on day 1), E1 Argentina and F1 Paraguay (day 2). Only the first match has a fixed venue; the other 2 matches are in the main host countries | Approved by FIFA (venue names unconfirmed. For Paraguay, Olimpia's new stadium or Defensores del Chaco, about 5 km apart) |
| Teams | Anonymous except the 6 countries above | Distance-only problem |
| 64-team version | 16 groups, 24 days. Same period (R2 days 13–18, R3 days 19–24) with matches per day from 4 to 6 (R1: G–O on days 10–12 with 6/day, P on day 13. R2 4,6,6,6,6,4; R3 6,6,6,6,4,4), loads [4, 5] | 1.33 times the matches in the same period. The option of extending R2 to day 20 was rejected: 24 matches fall into the 3-day windows where R2 and R3 overlap, which is infeasible with 20 venues (the LP was infeasible for all day schedules) |

Number of day schedules (representatives): **wc2030: 1,148** (2026: 593. The 3 centenary groups cannot be swapped, and R2 has wider options), **wc2030_64: 360** (there are 3 swap classes of 3 groups each, so fewer representatives, but the lower level has 96 matches and 23 venues, 1.33 times 2026).
Travel from South America to Europe/Africa (6 teams × about 6,000 miles) adds about 35,000 miles as a fixed cost, so the LP values lie in a narrow band of 38,492–39,449 (2026: 25,107–27,551).

### Code extensions (`wcg.py` etc. On the existing 4 tournaments, exactly the same model as the old code)

| Place | Item | Form | Meaning |
| --- | --- | --- | --- |
| structure | `venue_load` | `{"<venue number>": [lo, hi]}` | Per-venue lower and upper load bounds. Venues not listed use `load`. `Structure.load_of(s)` |
| structure | `fixed` | `["D10", ...]` | Matches with a fixed venue other than the hosts'. The day is not fixed. Groups with fixed matches are not swapped with others |
| structure | `gap12_by_group` / `gap23_by_group` | `{g: [lo, hi]}` | Per-group override of the gaps (centenary groups) |
| instance | `fixed` | `{"D10": "<venue name>"}` | Venue of a fixed match. `Instance.fixed_idx()` = the hosts' fixed matches ∪ these |

Preprocessing: when a venue's upper load bound equals the number of matches fixed there (the 3 South American venues), no other match can use that venue (`Instance.allowed`).

## 4. Short comparison (baseline vs DRS, 900 seconds each, 10 workers, this Mac, `results/short900/`)

| Instance | Baseline (the paper's formulation with CP-SAT) | DRS (LP ranking -> screening 15 × 30 s -> focus 120 s) | Improvement | DRS goes below the baseline's final value | First solution baseline / DRS | DRS day schedule | Ranking | Baseline lower bound |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| wc2030 (48 teams, 1,148 day schedules) | 40,868.9 | **40,716.3** | +0.37% | **137 s** | 1 s / 86 s | #595 | 84 s | 35,182.1 |
| wc2030_64 (64 teams, 360 day schedules) | 50,327.2 | **46,872.9** | **+6.86%** | **109 s** | 2 s / 70 s | #296 | 66 s | 35,369.8 |

- **The gap widens on the 64-team version**: the baseline (the paper's formulation) with 96 matches and 23 venues reaches 50,327 after 900 seconds (lower bound 35,370, gap 30%); DRS goes below the baseline's final value at 109 seconds and reaches 46,873. The larger the problem, the more the decomposition "fix the day schedule and solve only the venues" helps (evidence of scalability)
- In 2030, travel from South America to Europe/Africa (for 6 teams, about 35,000 miles) is a fixed cost, so the denominator of the improvement rate is large. Measured on the "movable part" without the fixed cost (about 5,000–6,000 miles), DRS's +152 miles is about 3%. The optimum lies between the minimum LP lower bound 38,492 and DRS's 40,716 (a 5.8% gap)
- DRS takes 84 seconds to rank the 1,148 day schedules (0.42 seconds each; 8 times 2026 with 23 venues and 22 days), and its first solution is late at 86 seconds, but it goes below the baseline's 900-second value at 137 seconds
- 900 seconds is too short to conclude (screening 15 × 30 seconds = 450 seconds, one focus pass). The main runs are **2 hours × several seeds** on the cluster (10/8 seminar: align the method comparison at 2 hours)

## 5. 2-hour comparison (baseline vs DRS, 2 hours each × 3 seeds, 10 workers, this Mac, `results/long7200/`)

`run_2h.sh` (10/14 02:05 to 10/15 06:31, 7 pairs of baseline -> DRS in series). DRS = LP ranking (no gap classes) -> screening 30 × 90 seconds -> focus 5+2 × 180 seconds (no hints, passes repeated with the remaining time). For seed k, the baseline uses `--seed k` and DRS uses `--seed-base (k−1)×10000`. Aggregation: `analyze_short.py --dir results/long7200 --T 7200` (seed 1 only) and the tables below (all seeds, `plot_seeds.py` -> `curves_seeds.png`).

**wc2030 (48 teams, 1,148 day schedules)**

| Seed | Baseline 2 hours | DRS 2 hours | Difference | Time DRS goes below the baseline's final value | Baseline 15 min | DRS 15 min | Baseline lower bound |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 41,124.3 | **40,315.5** (#75, LP rank 1) | +1.97% | 235 s | 41,132.0 | 40,718.1 | 35,364.9 |
| 2 | 40,728.6 | **40,325.8** (#75) | +0.99% | 152 s | 40,728.6 | 40,610.9 | 35,182.1 |
| 3 | **40,213.1** | 40,579.4 (#635, LP rank 20) | −0.91% | — (the baseline goes below DRS at 1,876 s) | 40,930.5 | 40,654.7 | 35,182.1 |
| Mean | 40,688.7 | 40,406.9 | +0.69% | | 40,930.4 | 40,661.2 | |

**wc2030_64 (64 teams, 360 day schedules, 96 matches)**

| Seed | Baseline 2 hours | DRS 2 hours | Difference | Time DRS goes below the baseline's final value | Baseline 15 min | DRS 15 min | Baseline lower bound |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 49,931.3 | **46,552.8** (#297, LP rank 1) | +6.77% | 76 s | 51,259.5 | 47,124.6 | 35,369.8 |
| 2 | 49,455.9 | **46,194.0** (#307, LP rank 9) | +6.60% | 109 s | 49,455.9 | 46,194.0 | 35,638.2 |
| 3 | 49,891.8 | **46,859.0** (#307) | +6.08% | 93 s | 49,903.6 | 47,764.6 | 35,638.2 |
| Mean | 49,759.7 | **46,535.3** | **+6.48%** | | 50,206.3 | 47,027.7 | |

**wc2030_18 (48 teams, 18+3 venues, 1,148 day schedules, seed 1 only)**

| Seed | Baseline 2 hours | DRS 2 hours | Difference | Time DRS goes below the baseline's final value | Baseline 15 min | DRS 15 min | Baseline lower bound |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 42,898.2 | **41,372.9** (#160, LP rank 10) | +3.56% | 172 s | 44,095.7 | 41,843.4 | 35,129.5 |

- 18-venue version (10/15 04:31–06:31): DRS wins by 1,525 miles. At 30 minutes, baseline 43,388.5 vs DRS 41,372.2. The baseline stopped improving at 56 minutes (3,362 s) with a gap of 18.1%. With 2 fewer venues, total travel is 1,000–1,800 miles more than in the 23-venue version
- DRS's final value 41,372.9 **came from the 10th screening run (#160, 90 seconds) at 16 minutes (960 s)**, and none of the 25 later focus runs (46–120 minutes, 4 passes, 4 of them on #160) improved it (the 4 focus runs on #160 gave 41,688, 42,853, 43,581, 42,292). The good solution drawn in 90 seconds was not reproduced by the 180-second restarts -> supports hypothesis ②
- The day schedule of the baseline's best solution is #1021 (LP **rank 350**, LB 39,083.7), which is in neither the 30 screened nor the 7 focused (#75 #160 #255 #258 #705 #765 #775) (same pattern as hypothesis ①, but this time DRS wins). The LP band is 38,977.5 (rank 1) to 38,989.3 (rank 30) to 39,633.4 (rank 1,148), again narrow

- **Settled for 64 teams**: within 15 minutes, DRS goes 2,100–3,300 miles below the baseline's 2-hour value for every seed (the difference between the 2-hour values is 3,000–3,400). The baseline almost stops after 20 minutes, with a 28% gap to the lower bound. The curves (`results/long7200/curves_seeds.png`) do not cross for any of the 3 seeds
- **48 teams: "fast and stable, on par at 2 hours"**: at 15 minutes DRS is better for all 3 seeds (at 30 minutes seed 3 is a close 22-mile difference). The 3 DRS runs span 264 miles (40,316–40,579); the baseline varies by 911 miles (40,213–41,124). But at 2 hours it is 2 wins and 1 loss. On seed 3, the baseline drops in two steps at 17 and 32 minutes to 40,230 (going below DRS's final value at 31 minutes), reaches 40,213 at 57 minutes, and is better than all 3 DRS runs. The differences are −366 to +809 (mean +282, +0.69%), smaller than the baseline's seed variation of 911 -> on par
- **Two hypotheses for the cause** (10/15, checked by mapping the baseline's `days` to a representative with `Structure.canon`):
  - ① **Missed by the screening (ranking side)**: the day schedules of the baseline's best 2-hour solutions are s1 #728 (LP rank 728), s2 #1025 (rank 229), s3 #874 (**rank 1,034** / 1,148), and none are in DRS's 30 screened or 7 focused. The 40,213 of s3 cannot come from DRS however the focus is changed. Same pattern as #110 (rank 23) in 2014. In 2030 the LP band is narrow at 38,492–39,449 (38,566 at rank 30), so the LP may not distinguish day schedules. For 64 teams the baseline's day schedules are #171 (rank 21), #168 (rank 41), #174 (rank 20), and 2 of them were in the screening
  - ② **How the focus digs**: the focus runs 25–26 restarts of 180 seconds (no hints) (about 73 minutes), and only 1–2 runs improved (last improvements: s1 5,011 s, s2 6,125 s, s3 3,431 s). On s3, LP rank 1 #75 (the winner on s1 and s2) drew an outlier 41,438 in the 90-second screening, fell to 6th place for the focus, and the run ended on #635 (LP rank 20). On wc2030_18 none of the 25 focus runs improved the 90-second screening value (the 4 focus runs on #160 gave 41,688–43,581, not reaching the screening's 41,373), so 180-second restarts do not reproduce a good draw. Digging deeper may lower DRS's own value, but as long as ① exists, there is no guarantee of matching the baseline
- **Separation (next)**: solve #874, #728, #1025 (wc2030) and #1021 (wc2030_18) with the S formulation for 30 minutes each. If they reach the baseline's value in a few minutes, the cause is ① (-> widen the screening / another measure / ground-truth data for 2030); if not, ② (-> make the latter half of the focus one long continuous run on the top 1–2 day schedules). The main claims of the paper are (a) speed (in 6 of 7 pairs, the baseline's 2-hour value in 1.3–4 minutes; DRS's final values span 264 miles over 3 seeds) and (b) scale (+6.5% with 64 teams)
- Note: on 10/14 13:44 the Mac was closed and slept for about 25 minutes (while DRS was running on wc2030 s2). DRS's budget uses a monotonic clock that excludes sleep, so it effectively had 2 hours. Only the baseline on wc2030_64 s2 stopped at 6,903 seconds (4% short). The conclusions do not change. The baseline with seed 1 gave 40,869 at 900 seconds and 41,124 at 2 hours; parallel search varies between runs even with the same seed
- Figures: `results/long7200/curves_seeds.png` (convergence curves per seed, linear x-axis), `results/map_2030.png` (map of the 23 venues). The 10/15 group seminar slides are in `../../reports/2026-10-15/`

## Files

| | Contents |
| --- | --- |
| `wcg.py` `model_s.py` `baseline.py` `system.py` `lagr_lb.py` | The 5 files of `../2026-10-04_past_cups/` with fixed matches, per-venue loads, and per-group gaps added. `system.py` uses the column-generation LP with `--rank lp` (default) |
| `lp_lb.py` `test_lp_lb.py` | Column-generation LP lower bound (HiGHS) and its validation |
| `build_2030.py` `data/` `instances/` | Generation of the hypothetical 2030 |
| `eval_rank.py` | Matches a ranking measure against the ground truth of the sweep |
| `test_regression.py` | Agreement with the old code, and synthetic tests of the new features |
| `run_short.sh` -> `results/short900/` | Short comparison of baseline vs DRS |
| `run_2h.sh` -> `results/long7200/` | Baseline vs DRS, 2 hours × 3 seeds (§5). `plot_seeds.py` -> `curves_seeds.png` (curves per seed), `plot_map.py` -> `results/map_2030.png` (venue map) |
| `results/rank/` | LP ranking of all day schedules |
| `results/lp_lb_validation.json` | Numbers from the validation of the column-generation LP |
