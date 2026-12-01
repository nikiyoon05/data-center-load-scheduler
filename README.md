# ENERGY 176: Flexible AI Training Data Center in CAISO

How much can a flexible, training-only 100 MW data center in California save by scheduling its work around grid prices and stress,
and how small a grid connection could it accept? Hourly model, all of 2025 (8,760 hours).

**Start here:** [RESULTS.md](RESULTS.md) (findings) · [ASSUMPTIONS.md](ASSUMPTIONS.md) (every assumption and its source) ·
[datacenter/config.py](datacenter/config.py) (every tunable parameter).

> **"20% flexible" means two different things; read this before quoting a number.**
> The model's `FLEX_SHARE = 0.20` is 20% of the *active training draw above the 16 MW idle floor* (Ago's spreadsheet definition). That is
> **13.2% of the site's total energy** (about 11 MW of a 83 MW average). The team plan's "20% flexible" could instead mean 20% of *all* energy.
> That reading is almost exactly the `--flex 0.30` run (19.8% of energy), so results for it are already in the sensitivity tables.
> Flex share 10 / 20 / 30% = 6.6 / 13.2 / 19.8% of total energy. Ago should confirm which definition the poster uses.

## How it works, in short

```
 Ago's xlsx baseline ─┐                                  ┌─> Case 1 baseline (run as arrived)
 (hourly load, fixed  ├─> flexibility rules ─> LP ──────>├─> Case 2 lowest cost @ 100 MW
  + flexible part)    │   (backlog ladder)    scheduler  ├─> Case 3 lowest peak, then cheapest
 CAISO 2025 prices ───┘                                  └─> Case 4 smaller connection (85 MW)
 + demand (OASIS)                 hybrid / islanded: same LP plus an on-site gas plant
```

1. **Baseline load** (`data/training_baseline_2025.csv`): the hourly site draw if every job ran as it arrived. It is split into a *fixed*
   part and a *flexible* part (20% of active training draw above a 16 MW idle floor, about 11 MW on average). The load is **synthetic**.
2. **Grid data** (`data/caiso_2025_hourly.csv`): real 2025 CAISO day-ahead price at the NP15 hub and real system demand, from CAISO OASIS.
   The 88 highest-demand hours (top 1%) are the grid-stress hours.
3. **Scheduler** (`datacenter/scheduler.py`): a linear program decides how much flexible power to run each hour. Work can be deferred or run early, but it
   must obey a *backlog ladder*: at most half a day behind at each midnight, 10% of a week behind each Sunday, fully caught up each month end, at most one day
   ahead of baseline, at most 3× its average rate in any hour, and the site never above its cap. Total energy is conserved.
4. **Metrics:** annual wholesale energy cost, facility peak, draw at the CAISO peak hour, and average draw in the top-1% stress hours.
5. **Hybrid / islanded** (`datacenter/setups.py`, `onsite.py`): add a natural-gas plant. Hybrid dispatches plant and grid together; islanded has no grid, so
   only the peak (plant size) can be reduced.

## Solver

**HiGHS**, called through SciPy: `scipy.optimize.linprog(..., method="highs")` (SciPy 1.15.2). Every case is an exact sparse linear program with about
17,500 variables (flexible power and backlog for each of 8,760 hours). Lowest-peak is solved in two steps: minimize the peak, then minimize cost at that peak.
A full-year lowest-peak solve takes several minutes; a lowest-cost solve about two.

## Run it

Needs Python 3 with `numpy`, `pandas`, `scipy`, `matplotlib`. From the repo root:

```bash
python3 -m unittest discover -s datacenter        # 23 tests
python3 datacenter/cases.py                       # four cases, full year (about 8 min)  -> outputs/cases_year.csv
python3 datacenter/cases.py --week 2025-08-18     # one-week test run (seconds)
python3 datacenter/cases.py --flex 0.30           # different flexible share
python3 datacenter/cap_sweep.py --flex 0.20       # cost vs connection cap (also 0.10, 0.30)
python3 datacenter/run_setups.py --flex 0.20      # hybrid and islanded (about 25 min per share)
python3 datacenter/run_ahead_sweep.py             # sensitivity to the run-ahead rule
python3 datacenter/make_figures.py                # poster figures -> outputs/fig*.png
python3 datacenter/fetch_caiso.py                 # re-download CAISO data (needs internet, about 5 min)
```

## Where things are

| Path | What |
|---|---|
| `datacenter/config.py` | **All parameters** (cap, flexible share, rule limits, price node, gas plant economics) with source tags |
| `datacenter/baseline.py` | Loads the baseline; `with_flex_share()`; `check_schedule()` verifies any schedule against the rules |
| `datacenter/scheduler.py` | The LP (lowest cost, lowest peak) |
| `datacenter/cases.py` | Runs the four cases and computes the table metrics |
| `datacenter/setups.py`, `onsite.py` | Hybrid LP, islanded sizing, gas-plant cost accounting |
| `datacenter/cap_sweep.py`, `run_ahead_sweep.py` | Sensitivity runs |
| `datacenter/fetch_caiso.py` | Downloads CAISO data |
| `data/` | Baseline load and CAISO prices/demand (CSV) |
| `outputs/` | Result tables, hourly schedules and figures |
| `California_Training_Hourly_2025.xlsx` | Ago's original baseline spreadsheet (the CSV is a copy with corrected local time) |
| `ENERGY 176 — Compute Constraints (training-only, revised).docx` | Short description of the baseline and rules |

## Important caveats

* **The facility load is synthetic** (not measured) and the flexibility rules are assumptions, partly from a team doc. Results depend on them, especially the
  run-ahead rule (see RESULTS.md).
* **Cost is wholesale day-ahead energy only**: no retail tariff, demand charges, or real-time prices. The site does not move prices.
* **Gas-plant numbers** are public EIA/EPA figures for a generic US site; the discount rate, plant size and reserve margin are our own choices.
* Hours are UTC in the data files; `time_local` is Pacific. Join on `time_utc`.
