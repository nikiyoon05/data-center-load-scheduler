# Results

All numbers are for a hypothetical 100 MW **training-only** data center in California, hour by hour for 2025, using the **synthetic** baseline load
in `data/training_baseline_2025.csv` and **real** 2025 CAISO day-ahead prices (NP15 hub) and demand. Cost is **wholesale energy only**.
Flexible share = 20% of active training draw above the idle floor (about 11 MW, **13.2% of all energy**) unless stated.
**Two readings of "20% flexible":** 20% of active draw above the idle floor (the model's default, 13.2% of all energy) or 20% of *all* site energy.
The second is almost exactly the 30% run below (19.8% of all energy). So 10 / 20 / 30% in these tables = 6.6 / 13.2 / 19.8% of total energy.
Read [ASSUMPTIONS.md](ASSUMPTIONS.md) before quoting any of this: the load and the flexibility rules are assumptions.

Source files for every table are in `outputs/` (named below). Re-running the scripts in the [README](README.md) regenerates them.

## 1. The four cases (grid-dependent, 20% flexible)

`outputs/cases_year.csv`

| | 1 Baseline | 2 Lowest cost (100 MW) | 3 Lowest peak, then cheapest | 4 Smaller connection (85 MW) |
|---|---|---|---|---|
| Annual energy cost | $27.83M | $26.66M | $27.45M | **infeasible** |
| Facility peak | 91.8 MW | 100.0 MW | 86.2 MW | n/a |
| Site draw at CAISO peak hour | 79.0 MW | 69.2 MW | 69.2 MW | n/a |
| Avg draw in top 1% CAISO demand hours (88 h) | 87.1 MW | 76.1 MW | 83.1 MW | n/a |

* CAISO peak hour: 2025-08-21 6 pm Pacific (43.9 GW). Top-1% hours fall in July to September, mostly 4 to 7 pm Pacific.
* All schedules pass the rule checker (`check_schedule`), conserve total energy, and stay under their cap. Setting flexibility to 0% reproduces the baseline exactly.

**Economic comparisons (Justin)**

| Question | Answer |
|---|---|
| Value of shifting work (Case 1 minus Case 2) | **$1.174M a year, 4.2%** of baseline cost |
| Cost of accepting 85 MW (Case 4 minus Case 2) | **Not computable: 85 MW is infeasible.** Per the plan, Case 3 gives the smallest feasible connection: **86.2 MW** |
| Cost of the 86.2 MW connection vs. Case 2 (Case 3 minus Case 2) | **$0.789M a year**; this is the annual connection discount a developer would need to break even on modeled energy cost |

## 2. Sensitivity: flexible share

`outputs/cases_year_flex10.csv`, `cases_year.csv`, `cases_year_flex30.csv`; figure `outputs/fig2_savings_vs_flex.png`

| Flexible share (% of energy) | Savings, Case 2 vs baseline | Lowest feasible peak (Case 3) | Draw at CAISO peak, Case 2 | 85 MW feasible? |
|---|---|---|---|---|
| 10% (6.6%) | $0.68M (2.4%) | 87.1 MW | 74.1 MW | No |
| 20% (13.2%) | $1.17M (4.2%) | 86.2 MW | 69.2 MW | No |
| 30% (19.8%) | $1.41M (5.1%) | 85.9 MW | 64.3 MW | No |

Savings show diminishing returns: the first 10% captures about half of the 30% savings. This is consistent with the deck's hypothesis that a small flexible share captures most of the value.
Even at 30% the smallest feasible connection is 85.9 MW.

## 3. Cost vs. connection cap

`outputs/cap_sweep_flex10.csv`, `_flex20.csv`, `_flex30.csv`; figure `outputs/fig3_cost_vs_cap.png`. The 20% table is below; the other shares are in the table after it.

| Cap | 85 | 86 | 86.5 | 87 | 88 | 90 | 92 | 95 | 100 |
|---|---|---|---|---|---|---|---|---|---|
| Annual cost ($M) | infeasible | infeasible | 27.42 | 27.37 | 27.29 | 27.15 | 27.03 | 26.87 | 26.66 |

Annual cost ($M) by flexible share and cap (blank = infeasible):

| Cap (MW) | 86 | 86.5 | 88 | 90 | 92 | 95 | 100 |
|---|---|---|---|---|---|---|---|
| 10% flexible | | | 27.43 | 27.34 | 27.27 | 27.19 | 27.16 |
| 20% flexible | | 27.42 | 27.29 | 27.15 | 27.03 | 26.87 | 26.66 |
| 30% flexible | 27.42 | 27.35 | 27.20 | 27.04 | 26.89 | 26.70 | 26.43 |

Extra cost versus the 100 MW case (20% flexible): $0.21M at 95 MW, $0.37M at 92 MW, $0.49M at 90 MW, $0.76M at 86.5 MW.
Even at a 92 MW cap (just above the baseline's own 91.8 MW peak) the schedule still saves about $0.8M versus the baseline.

## 4. How much depends on the run-ahead rule?

`outputs/run_ahead_sensitivity.csv`. The scheduler may run flexible work early, up to a set number of days of flexible energy ahead of baseline. That limit (1 day) is an assumption from the team doc.

| Run-ahead allowed | Savings (lowest cost) | Lowest feasible peak |
|---|---|---|
| 0 days (deferral only) | $1.11M (4.0%) | 90.6 MW |
| 0.25 days | $1.14M (4.1%) | 86.9 MW |
| 0.5 days | $1.16M (4.2%) | 86.4 MW |
| 1 day (default) | $1.17M (4.2%) | 86.2 MW |

**Cost savings are robust** (95% of them survive with no run-ahead). **Peak reduction is not**: without any run-ahead the peak only falls from 91.8 to 90.6 MW, so
the smaller-connection result depends on being allowed to run some work early.

## 5. Hybrid setup (gas plant plus grid, 20% flexible)

`outputs/setups_hybrid_flex20.csv`; figure `outputs/fig4_setups.png`. Grid limit 100 MW. Costs include the plant's annualized capital and fixed O&M (about $242 per kW-year).

| Plant size | Total cost, baseline | Total cost, optimized | Grid draw at CAISO peak (optimized) | Grid avg in stress hours (optimized) | CO2 (t/yr) |
|---|---|---|---|---|---|
| 0 MW (grid only) | $27.83M | $26.66M | 69.2 MW | 76.1 MW | 0 |
| 20 MW | $32.01M | $30.84M | 51.2 MW | 58.7 MW | 31,230 |
| 40 MW | $36.19M | $35.02M | 33.2 MW | 41.4 MW | 62,460 |
| 60 MW | $40.37M | $39.20M | 15.2 MW | 24.0 MW | 93,690 |
| 80 MW | $44.55M | $43.42M | 0.0 MW | 6.9 MW | 123,677 |

* **With these assumptions the plant does not pay for itself on energy cost.** Each 20 MW of plant cuts annual fuel-plus-grid cost by only about $0.67M but costs about $4.85M a year in capital.
  Gas at about $42/MWh is rarely cheaper than the grid, whose 2025 day-ahead price averaged $38/MWh. The plant's value here is **less grid draw in stress hours**, not savings.
  (Value from reliability, speed of connection or avoided grid upgrades is not modeled.)
* **A plant makes a smaller grid connection feasible.** With a 20 MW plant, an 85 MW grid limit works: optimized total cost is $31.54M versus $30.84M at a 100 MW limit, a $0.70M cost for the smaller connection.
  CO2 rises from 31,230 to 42,265 t because the plant runs more.
* Scheduling saves about $1.17M a year at every plant size (it works on the same flexible load).

## 5b. Hybrid at other flexible shares

`outputs/setups_hybrid_flex10.csv`, `_flex30.csv`. Total cost ($M, optimized schedule, plant plus grid):

| Flexible share | 0 MW plant | 20 MW plant, 100 MW grid | 20 MW plant, 85 MW grid | 40 MW plant, 100 MW grid | 40 MW plant, 85 MW grid |
|---|---|---|---|---|---|
| 10% | 27.16 | 31.33 | 31.73 | 35.51 | 35.91 |
| 20% | 26.66 | 30.84 | 31.54 | 35.02 | 35.72 |
| 30% | 26.43 | 30.61 | 31.40 | 34.79 | 35.58 |

The 85 MW grid limit stays infeasible with no plant at every share, and feasible with a 20 MW plant. Its extra cost over a 100 MW limit is $0.40M, $0.70M and $0.79M at 10%, 20% and 30%: the more flexible the site, the more it loses by being squeezed. The plant never pays for itself on energy cost at any share.

## 6. Islanded setup (no grid, 20% flexible)

`outputs/setups_islanded_flex20.csv`. Plant sized to peak ÷ 0.90 availability; no reserve margin beyond that.

| | Baseline | Optimized (lowest peak) |
|---|---|---|
| Plant capacity needed | 102.0 MW | 95.8 MW |
| Fuel and variable O&M | $30.51M | $30.51M |
| Plant capital and fixed O&M | $24.71M | $23.21M |
| **Total annual cost** | **$55.22M** | **$53.73M** (saves $1.49M, 2.7%) |
| CO2 | 320,697 t | 320,697 t |

Plant size needed by flexible share: 97.0 MW (10%), 95.8 MW (20%), 95.0 MW (30%) versus 102.0 MW baseline; total cost $53.97M, $53.73M, $53.65M versus $55.22M (`setups_islanded_flex10.csv`, `_flex30.csv`). With no grid price to chase, flexibility only shrinks the plant. Islanded cost is about twice the grid-dependent cost here, because fuel costs more than grid power on average and the whole plant must be paid for.
This excludes the cost of a grid interconnection, gas pipeline capacity, permits and reliability requirements, so it is not a like-for-like comparison.

## 7. What to take from this, and what not to

* Flexible scheduling is worth roughly **2 to 5% of energy cost** under the 2025 price pattern, with strongly diminishing returns above 20%.
* **Price and grid stress only partly line up.** The lowest-cost schedule cuts draw at the CAISO peak by about 10 MW, but it pushes the facility's own peak to the full 100 MW.
  The lowest-peak schedule at 30% flexible ends up drawing 85.9 MW at the CAISO peak hour, *more* than the baseline's 79.0 MW. Flattening a site's own peak does not protect the grid's peak hour.
* **A connection smaller than about 86 MW is infeasible** under these rules, even with 30% flexible work (86 MW is just feasible at 30%).
* **Limits of the evidence:** synthetic load; one year and one random draw; wholesale day-ahead price only (no demand charges, retail rates, or real-time prices); a site that does not move prices;
  generic gas-plant costs; hourly steps that ignore sub-hourly swings; and flexibility rules (backlog limits, 3× ceiling) that are our assumptions. The aggregate model also cannot say anything about local transmission upgrades.
