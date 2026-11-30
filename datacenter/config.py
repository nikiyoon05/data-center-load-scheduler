"""EVERY tunable parameter and assumption for the project lives in this file.

Change a number here and re-run; nothing else needs editing.  ASSUMPTIONS.md explains each one and
says whether it is given (deck / team plan), taken from Ago's spreadsheet, or a placeholder assumption.

Status tags used below:
    [PLAN]   given by the deck or team plan
    [XLSX]   comes from Ago's California_Training_Hourly_2025.xlsx
    [DOC]    comes from the team compute-constraints doc (training rules)
    [ASSUME] placeholder chosen by the AI coding assistant; NOT sourced, needs team review
"""
from datetime import datetime, timezone

# --------------------------------------------------------------------------- facility
CAP_MW = 100.0            # [PLAN] grid connection / maximum site draw
SMALL_CAP_MW = 85.0       # [PLAN] smaller connection tested in Case 4

# Flexible share.  The spreadsheet defines flexible power as
#     flex_mw = FLEX_SHARE * (training_it_mw - IDLE_FLOOR_MW)
# i.e. a share of the ACTIVE training draw above the idle floor, not a share of all energy.
# With the spreadsheet's 0.20 this is 13.2% of total site energy.  Sensitivity runs (0.0, 0.10,
# 0.20, 0.30) change only this number; see baseline.with_flex_share().
FLEX_SHARE = 0.20         # [XLSX] (the team plan's "20%" is read this way)
IDLE_FLOOR_MW = 16.0      # [XLSX] 8 pods x 2 MW idle IT draw

# --------------------------------------------------------------------------- flexibility rules
# Backlog ladder for deferrable training.  Each limit is a SHARE of the baseline's own flexible
# energy, so it scales automatically when FLEX_SHARE changes.  D = average daily flexible energy.
MAX_FLEX_MULTIPLE = 3.0   # [DOC] flexible draw in any hour <= this x its average rate
DAILY_BEHIND_FRAC = 0.5   # [DOC] at each Pacific midnight: backlog <= this x D (half a day)
WEEKLY_BEHIND_FRAC = 0.10 # [DOC] at each Sunday midnight: backlog <= this share of a week's flex energy
RUN_AHEAD_DAYS = 1.0      # [ASSUME, from DOC] never run more than this many days of flex energy ahead
# Month-end catch-up (backlog must be zero on the last hour of each Pacific month) is a fixed rule
# in baseline.check_schedule(); [ASSUME, from DOC].

# --------------------------------------------------------------------------- grid data (CAISO OASIS)
PRICE_NODE = "TH_NP15_GEN-APND"   # [ASSUME] NP15 trading hub, Northern California; SP15 = "TH_SP15_GEN-APND"
DEMAND_AREA = "CA ISO-TAC"        # [ASSUME] CAISO balancing-area load (gross, not net of wind/solar)
DATA_START = datetime(2025, 1, 1, 8, tzinfo=timezone.utc)   # = 2025-01-01 00:00 Pacific
DATA_END = datetime(2026, 1, 1, 8, tzinfo=timezone.utc)
STRESS_QUANTILE = 0.01    # [PLAN] "top 1% of CAISO demand hours" define grid stress

# --------------------------------------------------------------------------- on-site generation
# Technology: natural-gas reciprocating engines, a common choice for on-site data center power.
# Sources are listed in ASSUMPTIONS.md section 5b.  Tags: [SOURCED] taken from a cited source,
# [ASSUME] our own choice (no source found), [DERIVED] computed from other parameters here.
GEN_HEAT_RATE_MMBTU_PER_MWH = 8.295  # [SOURCED] EIA AEO2022 Table 8.2, internal combustion engine, 8,295 Btu/kWh (US fleet average 2025: 8,853)
GAS_PRICE_USD_PER_MMBTU = 4.33       # [SOURCED+DERIVED] EIA: CA gas to power plants, 2025 annual avg $4.44/Mcf, / 1.026 MMBtu/Mcf (EPA heat content). Monthly range $3.76-$5.44/Mcf. Flat all year here.
GEN_VAR_OM_USD_PER_MWH = 5.96        # [SOURCED] EIA AEO2022 Table 8.2, internal combustion engine
GEN_CAPITAL_USD_PER_KW = 2018.0      # [SOURCED] EIA AEO2022 Table 8.2, internal combustion engine, overnight capital cost (2021 dollars, generic US site)
GEN_FIXED_OM_USD_PER_KW_YEAR = 36.81 # [SOURCED] EIA AEO2022 Table 8.2, internal combustion engine
DISCOUNT_RATE = 0.08                 # [ASSUME] used to annualize capital cost
PLANT_LIFE_YEARS = 20                # [ASSUME]
_crf = DISCOUNT_RATE * (1 + DISCOUNT_RATE) ** PLANT_LIFE_YEARS / ((1 + DISCOUNT_RATE) ** PLANT_LIFE_YEARS - 1)
GEN_FIXED_USD_PER_KW_YEAR = GEN_CAPITAL_USD_PER_KW * _crf + GEN_FIXED_OM_USD_PER_KW_YEAR  # [DERIVED] ~ $242 per kW-year
GEN_MIN_OUTPUT_FRAC = 0.0            # [ASSUME] minimum stable output; 0 = ignore (keeps the model a pure LP)
GEN_AVAILABILITY = 0.90              # [SOURCED, secondary] thermal units "typically ~90% reliable" (Troutman); NERC fleet-wide equivalent forced outage rate was 9.2% in 2025
CO2_T_PER_MMBTU = 0.05306            # [SOURCED] EPA GHG Emission Factors Hub: natural gas 53.06 kg CO2 per MMBtu

# Hybrid: on-site plant plus a grid connection.  The grid connection may be smaller than CAP_MW.
HYBRID_GEN_CAPACITY_MW = 40.0        # [ASSUME] design choice (deck: plant "covers a steady base"); sweep this
HYBRID_GRID_LIMIT_MW = CAP_MW        # [ASSUME] grid import limit in the hybrid case
# Grid export (selling power back) is not allowed in any case: [ASSUME].

# Islanded: no grid.  Plant capacity = peak x (1 + margin) / availability.
ISLAND_RESERVE_MARGIN = 0.0          # [ASSUME] extra N+1 margin on top of the availability derate; no quantitative source found
