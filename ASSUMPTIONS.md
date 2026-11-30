# Assumptions: Baseline Load, Flexibility Rules and Grid Data

**Status: the load is synthetic.** The facility's hourly baseline load comes from
`California_Training_Hourly_2025.xlsx` (Ago), which its own notes describe as a synthetic baseline:
"No facility telemetry or observed weather was used. All numerical parameters are scenario assumptions."
Nothing about the facility itself is measured. The grid data (prices, CAISO demand) is observed.
This file records every assumption so the team can review, cite or replace it.

An earlier version of this repo generated its own synthetic load. That generator was removed once the
spreadsheet was chosen as the single baseline. It remains in the first git commit if anyone needs it.

## 0. Where to change any parameter

**Every parameter lives in [`datacenter/config.py`](datacenter/config.py)**, each with a status tag
(`[PLAN]` given, `[XLSX]` from Ago's spreadsheet, `[DOC]` from the compute-constraints doc, `[ASSUME]` placeholder).
Edit the value there and re-run. The few things that are *not* parameters are listed at the end of this section.

| What | Parameter in `config.py` | Now | Used by |
|---|---|---|---|
| Grid connection | `CAP_MW` | 100 | `baseline.FlexRules`, scheduler |
| Smaller connection (Case 4) | `SMALL_CAP_MW` | 85 | scheduler |
| Flexible share ("20%") | `FLEX_SHARE` | 0.20 of active training draw (= 13.2% of all energy) | `baseline.with_flex_share()` |
| Idle floor | `IDLE_FLOOR_MW` | 16 MW | `baseline.with_flex_share()` |
| Hourly ceiling on flexible draw ("3x rate") | `MAX_FLEX_MULTIPLE` | 3.0 | `baseline.check_schedule()`, scheduler |
| Daily backlog | `DAILY_BEHIND_FRAC` | 0.5 of a day | same |
| Weekly backlog | `WEEKLY_BEHIND_FRAC` | 0.10 of a week | same |
| Run-ahead limit | `RUN_AHEAD_DAYS` | 1 day | same |
| Price location | `PRICE_NODE` | NP15 hub | `fetch_caiso.py` |
| Demand definition | `DEMAND_AREA` | `CA ISO-TAC` | `fetch_caiso.py` |
| Stress hours | `STRESS_QUANTILE` | top 1% | metrics (to build) |
| Gas plant economics | `GEN_*`, `GAS_PRICE_USD_PER_MMBTU`, `CO2_T_PER_MMBTU`, `DISCOUNT_RATE` | section 5b | `onsite.py` |
| Hybrid plant and grid limit | `HYBRID_GEN_CAPACITY_MW`, `HYBRID_GRID_LIMIT_MW` | 40 MW, 100 MW | `onsite.hybrid()` |
| Islanded reserve margin | `ISLAND_RESERVE_MARGIN` | 0% (plus a 10% availability derate) | `onsite.islanded()` |

**Flexible share, concretely.** The spreadsheet's flexible power is `FLEX_SHARE × (training IT MW − IDLE_FLOOR_MW)`
(checked against all 8,760 rows). To run the 10/20/30% sensitivity cases, call `baseline.with_flex_share(base, 0.10)` and so on;
facility power stays the same and only the fixed/flexible split changes. `with_flex_share(base, 0.0)` is the "0% reproduces baseline" check.
The 20% therefore applies to active training draw, not to all site energy. If the team means 20% of all energy, a different formula is needed.

**Not parameters (change the code):** the month-end full catch-up rule and the way caps are checked, both in `baseline.check_schedule()`;
the PUE and overhead profile, which are baked into the spreadsheet data (`data/training_baseline_2025.csv`) and can only be changed by regenerating it.

## 1. Scope

* **Training-only data center**, hypothetical, 100 MW grid connection, California, hourly, 2025 (8,760 hours).
  Inference is out of scope because it cannot be shifted.
* **Setups to compare:** grid-dependent, hybrid (on-site generation plus grid), fully islanded. The grid-dependent case needs
  only the data below. Hybrid and islanded use the placeholder on-site generation assumptions in section 5b.
* **Scheduling cases** (from the team plan): 1 Baseline, 2 Lowest cost at 100 MW, 3 Lowest peak, 4 Smaller connection (85 MW).

## 2. What is observed vs. assumed

| Item | Value | Status | Source |
|---|---|---|---|
| Connection limit | 100 MW; 85 MW alternative | Given | Deck, team plan |
| Hourly baseline facility load | avg 83.2 MW, peak 91.8 MW | **Assumed** (synthetic) | Ago's xlsx, section 3 |
| Flexible portion | 11.0 MW average, 13.2% of energy | **Assumed** | Ago's xlsx |
| Flexibility rules (backlog ladder) | section 4 | **Assumed**, partly cited | Team compute-constraints doc |
| CAISO day-ahead price | NP15 hub, 2025 | **Observed** | CAISO OASIS, PRC_LMP |
| CAISO system demand | hourly, 2025 | **Observed** | CAISO OASIS, SLD_FCST |
| On-site generation (hybrid, islanded) | gas plant, section 5b | **Assumed** (placeholders) | `config.py` |

## 3. Baseline load (from the spreadsheet)

Stored as `data/training_baseline_2025.csv`, one row per UTC hour, 2025-01-01 08:00 UTC to 2026-01-01 07:00 UTC
(= California local 2025-01-01 00:00 to 2025-12-31 23:00).

* **Facility:** eight equal compute groups ("pods"). Each has 2 MW idle IT draw and up to 8 MW more when training. All jobs are training.
* **Job cycles:** each pod alternates 24–240 hours of training with 1–8 hours idle (turnaround or maintenance). Durations are sampled uniformly and independently.
* **Power variation:** each run uses 83–98% of its incremental capacity, times a uniform 0.97–1.00 hourly factor.
* **Cooling and overhead:** PUE = 1.17 + seasonal cosine (amplitude 0.035, peak late July) + daily cosine (0.012, peak 4 pm Pacific) + persistent random variation.
  Facility MW = IT MW × PUE. In the data PUE ranges from 1.11 to 1.23.
* **Randomness:** seed 176 with a 720-hour warm-up, so this is one random draw.
* **Flexible portion:** 20% of active training draw above the 16 MW idle floor is eligible for deferral. `fixed_mw` is facility minus flexible.
  Overhead is held fixed in this split.
* **Resulting load:** average 83.2 MW, peak 91.8 MW, minimum 42.0 MW, load factor 0.91, above 85 MW in 3,863 hours, never above 100 MW.
* **Sources the spreadsheet cites** (qualitative support only, magnitudes are assumed): Meta's Llama 3 paper (training interruptions), US DOE
  on large data center power oscillations, and an Alibaba trace study on deferrable GPU workloads.

Things to know:
* The spreadsheet's "California start" column was a copy of the UTC column, so it was wrong. The CSV recomputes `time_local` from UTC. **Always join on `time_utc`.**
* The flexible share of energy is **13.2%, not the 20%** in the team plan, because 20% is applied only to draw above the idle floor. If the team means 20% of all energy, `flex_mw` must be recomputed.
* The load is nearly flat across the day. Daily shape is almost absent, so savings from shifting will come from price and stress patterns in CAISO data, not from the facility's own daily cycle.
* Shifting flexible power changes site power one-for-one. PUE is not recomputed for shifted power.

## 4. Flexibility rules

The plan's original rule was "up to four hours of deferral". The team's compute-constraints doc replaced it with a backlog ladder for preemptible
training. That doc is for a mixed 60% inference / 40% training site, so only its **training** rules are used here, rescaled to this baseline's flexible energy.
Where the spreadsheet is silent (it has no deadlines), the doc's values are used. They are implemented in `datacenter/baseline.py` (`FlexRules`, `check_schedule`).

| Rule | Value | Source |
|---|---|---|
| Fixed load | must run every hour as in the baseline | Spreadsheet |
| Hourly ceiling on flexible draw | 3× its average rate (about 33 MW) | Doc (ceiling was 3× average rate) |
| Daily backlog | at most half a day's flexible energy behind at each Pacific-time midnight | Doc (assumed, citing Google) |
| Weekly backlog | at most 10% of a week's flexible energy behind at each Sunday midnight | Doc (assumed, citing Meta Llama 3 reliability figures) |
| Monthly catch-up | fully caught up at the end of each Pacific-time month | Doc (**assumed**) |
| Run-ahead | never more than one day's flexible energy ahead of baseline | Doc (**assumed**). Cost savings barely depend on it ($1.11M with none, $1.17M with one day), but peak reduction does (90.6 MW vs 86.2 MW); see RESULTS.md section 4 |
| Year end | total flexible energy preserved | Plan |
| Site cap | fixed + flexible ≤ 100 MW (85 MW in Case 4) | Plan |

Notes:
* Each quota is a **fraction of the baseline's own flexible energy**, so they scale automatically with the flexible share.
* The doc's 24-hour deadline applies to batch inference only and is dropped.
* The doc's "30% / 20% / 10%" flexibility cases (flexible share of the site) do not map directly onto this baseline. Sensitivity runs should vary the flexible share
  of the spreadsheet baseline instead (for example 10%, 20% and 30% of energy), which the plan already calls for.
* The check `check_schedule()` returns the rules a schedule breaks, so any run can be verified, including that a "0% flexibility" run reproduces the baseline.

## 5. Grid data (observed)

Downloaded by `datacenter/fetch_caiso.py` into `data/caiso_2025_hourly.csv`, one row per UTC hour, same 8,760 hours as the baseline.

| Column | Meaning | OASIS query |
|---|---|---|
| `lmp_dam_np15` | Day-ahead locational marginal price, $/MWh, at `TH_NP15_GEN-APND` (NP15 trading hub, Northern California) | `PRC_LMP`, market `DAM`, LMP component only |
| `caiso_demand_mw` | Actual hourly integrated load for the `CA ISO-TAC` area, MW | `SLD_FCST`, market `ACTUAL` |

Checks run on the download (all passed): 8,760 rows, no missing values, hours identical to the baseline's `time_utc` index.
* Day-ahead price: mean $38.2/MWh, maximum $106.4/MWh, and 288 hours with negative prices (midday, when solar is abundant).
* CAISO demand: mean 25.7 GW, maximum 43.9 GW at 2025-08-21 18:00 Pacific. The top-1% threshold is 38.2 GW (88 hours).
  Those hours fall in July to September, mostly 4 to 7 pm Pacific.
* The facility's own draw is nearly flat while grid stress is concentrated in late-summer evenings, so most of the scheduling value should come from those hours.

Assumptions and choices:
* **Price location:** NP15 hub, chosen as a representative California wholesale price. It is not tied to a real site. SP15 would give different numbers. Ago can change the node in one line.
* **Day-ahead, not real-time:** day-ahead prices are hourly and complete. A real facility would also face real-time prices, imbalance and retail tariffs, which are not modeled.
* **Wholesale proxy:** cost is wholesale energy only, as the deck states. No demand charges, transmission fees, taxes or retail markups.
* **Demand definition:** `CA ISO-TAC` is the CAISO balancing area's load. It is gross demand, not net of solar and wind. The "top 1% of demand hours" will land in
  summer afternoons or evenings, but the tightest hour for the grid is usually the evening net-load peak. Ago should decide whether to use net load instead.
* **No price effect from the site:** a 100 MW load does not move prices in this model.

## 5b. Hybrid and islanded setups (on-site gas generation)

Technology: **natural-gas reciprocating engines**, a common choice for on-site data center power. Values live in `config.py` and are
evaluated by `datacenter/onsite.py`. Each row says whether the number is **sourced**, **derived**, or **assumed (no source found)**.

| Parameter (`config.py`) | Value | Status | Source and notes |
|---|---|---|---|
| `GEN_HEAT_RATE_MMBTU_PER_MWH` | 8.295 | Sourced | [EIA AEO2022 Table 8.2](https://www.eia.gov/outlooks/aeo/assumptions/pdf/table_8.2.pdf): internal combustion engine, 8,295 Btu/kWh, 21 MW plant. The 2025 US fleet average tested heat rate for gas engines is 8,853 ([EIA Electric Power Annual Table 8.2](https://www.eia.gov/electricity/annual/html/epa_08_02.html)); gas turbines 10,975. Fleet averages are for existing plants at full load. |
| `GAS_PRICE_USD_PER_MMBTU` | 4.33 | Sourced + derived | [EIA, California gas sold to electric power consumers](https://www.eia.gov/dnav/ng/hist/n3045ca3m.htm): 2025 annual average $4.44/Mcf (monthly range $3.76 in May to $5.44 in January). Divided by 1.026 MMBtu/Mcf ([EPA emission factors hub](https://www.epa.gov/system/files/documents/2024-02/ghg-emission-factors-hub-2024.pdf), heat content 0.001026 MMBtu/scf). This is a power-sector price, not a data-center contract price. Held flat all year; monthly prices exist and could be used. |
| `GEN_VAR_OM_USD_PER_MWH` | 5.96 | Sourced | EIA AEO2022 Table 8.2, internal combustion engine. |
| `GEN_CAPITAL_USD_PER_KW` | 2,018 | Sourced | EIA AEO2022 Table 8.2, internal combustion engine, overnight cost on a generic US site, before regional multipliers. About 2021 dollars; costs have risen since. The newer [EIA/Sargent & Lundy study (AEO2025)](https://www.eia.gov/analysis/studies/powerplants/capitalcost/pdf/capital_cost_AEO2025.pdf) has no reciprocating engine case; for aeroderivative turbines it gives $1,606/kW, 9,447 Btu/kWh, fixed O&M $9.56/kW-year, variable O&M $5.70/MWh (2023 dollars). |
| `GEN_FIXED_OM_USD_PER_KW_YEAR` | 36.81 | Sourced | EIA AEO2022 Table 8.2, internal combustion engine. |
| `DISCOUNT_RATE`, `PLANT_LIFE_YEARS` | 8%, 20 years | **Assumed** | Used to turn capital cost into an annual charge. No source; change them to match what Justin uses. |
| `GEN_FIXED_USD_PER_KW_YEAR` | about 242 | Derived | Capital × capital recovery factor (0.1019) + fixed O&M. Drives the islanded result. |
| Marginal cost of generation | about $41.9/MWh | Derived | 8.295 × $4.33 + $5.96. The plant runs in the hybrid case when the grid price is above this. |
| `GEN_AVAILABILITY` | 0.90 | Sourced (secondary) | [Troutman](https://troutman.com/insights/why-ai-data-centres-are-turning-to-off-grid-gas-solutions/): thermal units are typically about 90% reliable, so overbuilding is used for redundancy. NERC reports a fleet-wide conventional-generation forced outage rate of 9.2% for 2025 (via search summary; not checked against the report). Not engine-specific. |
| `CO2_T_PER_MMBTU` | 0.05306 | Sourced | [EPA GHG Emission Factors Hub](https://www.epa.gov/system/files/documents/2024-02/ghg-emission-factors-hub-2024.pdf): natural gas, 53.06 kg CO2 per MMBtu (higher heating value basis). |
| `HYBRID_GEN_CAPACITY_MW` | 40 | **Assumed** | A design choice, not a fact. The deck says the plant "covers a steady base"; 40 MW is about half the average load. Sweep it. |
| `HYBRID_GRID_LIMIT_MW` | 100 | **Assumed** | Can be lowered (for example 85) to test a smaller connection. |
| `ISLAND_RESERVE_MARGIN` | 0.0 | **Assumed** | No quantitative N+1 figure was found. Sizing is already peak ÷ 0.90, i.e. 11% overbuild. Sources note on-site gas plants rely on overbuilding for reliability ([Troutman](https://troutman.com/insights/why-ai-data-centres-are-turning-to-off-grid-gas-solutions/), [Power Engineering](https://www.power-eng.com/onsite-power/data-centers-btm-enverus-forecast/)) and that "off-grid" sites often still use the grid for reserve and voltage support ([Data Center Frontier](https://www.datacenterfrontier.com/energy/article/55409000/data-center-private-power-who-regulates-behind-the-meter-generation)). |
| Minimum output, start-up costs, ramp limits | none | **Assumed** | Keeps the model a linear program. Real engines have minimum loads and start costs. |
| Grid export | not allowed | **Assumed** | Simplification. |

What each setup measures (as in the deck):
* **Grid-dependent:** flexibility cuts energy cost and the grid peak. Cost is the sum of price times load.
* **Hybrid:** flexibility cuts grid purchases in costly or stressed hours. The plant runs when price is above its marginal cost. Its annualized fixed cost is charged every year.
* **Islanded:** no grid, so no price signal. Flexibility can only lower the peak, which shrinks the plant. Cost is fuel plus annualized capital.

Not modeled: start-up costs, ramp limits, emissions permits or limits, on-site storage or solar, carbon prices, gas pipeline capacity limits, grid interconnection fees, and backup rules.
Capital costs are generic US-site estimates and do not include California regional multipliers or permitting costs.

## 6. Known limitations

1. The baseline is synthetic and one random draw. It is not calibrated to a real facility.
2. Jobs are treated as perfectly divisible and instantly pausable within the quota rules. Real training jobs checkpoint and restart with overhead.
3. Sub-hourly power swings are ignored, as in the doc.
4. Cooling does not respond to shifted load. Shifting work to a hotter or cooler hour does not change PUE.
5. The baseline contains no weather, holiday or outage information beyond random pod idle periods.
6. Hybrid and islanded setups use placeholder generation assumptions (section 5b), which are not sourced.
7. 2025 is one year. Results are not forecasts for later years, when data center demand is expected to be much larger.

## 7. Open decisions for the team

- [ ] Flexible share: keep the spreadsheet's 13.2% or recompute to 20% of all energy? (Ago)
- [ ] Stress hours: gross demand or net load? (Ago)
- [ ] Price node: NP15 or SP15? (Ago/Justin)
- [ ] Backlog ladder values (daily, weekly, monthly, run-ahead): confirm or revise. (Ago)
- [ ] Review the sourced gas-plant numbers (section 5b), choose the discount rate and life, and decide the hybrid plant size. (Team)
- [ ] Whether the poster presents the 4-hour rule, the backlog ladder, or both. (Team)
