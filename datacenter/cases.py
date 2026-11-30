"""Run the four grid-dependent cases and compute the table metrics.

    python3 datacenter/cases.py                       full year (8,760 hours)
    python3 datacenter/cases.py --week 2025-08-18     one-week test starting that Pacific date

Cases: 1 Baseline | 2 Lowest cost (100 MW) | 3 Lowest peak, then cheapest | 4 Smaller connection (85 MW)
Writes outputs/cases_<tag>.csv (table) and outputs/schedule_<case>_<tag>.csv (hourly).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import config
import scheduler
from baseline import FlexRules, check_schedule, load_baseline, with_flex_share

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"


def load_inputs(flex_share: float = config.FLEX_SHARE) -> pd.DataFrame:
    base = with_flex_share(load_baseline(), flex_share)
    grid = pd.read_csv(ROOT / "data" / "caiso_2025_hourly.csv", parse_dates=["time_utc"]).set_index("time_utc")
    assert (grid.index == base.index).all(), "baseline and CAISO hours must match"
    return base.join(grid)


def stress_mask(d: pd.DataFrame, q: float = config.STRESS_QUANTILE) -> np.ndarray:
    return (d["caiso_demand_mw"] >= d["caiso_demand_mw"].quantile(1 - q)).to_numpy()


def metrics(d: pd.DataFrame, facility_mw: np.ndarray, stress: np.ndarray, peak_time=None) -> dict:
    # "CAISO peak" = the annual peak-demand hour when it is inside the window, else the window's own peak
    peak_hour = d.index.get_loc(peak_time) if peak_time is not None and peak_time in d.index else int(np.argmax(d["caiso_demand_mw"].to_numpy()))
    return {
        "annual_energy_cost_usd": float((facility_mw * d["lmp_dam_np15"].to_numpy()).sum()),
        "facility_peak_mw": float(facility_mw.max()),
        "site_draw_at_caiso_peak_mw": float(facility_mw[peak_hour]),
        "avg_draw_in_top1pct_hours_mw": float(facility_mw[stress].mean()),
        "energy_mwh": float(facility_mw.sum()),
    }


def run_cases(d: pd.DataFrame, rules: FlexRules = FlexRules(), stress=None, peak_time=None) -> tuple[pd.DataFrame, dict]:
    price = d["lmp_dam_np15"].to_numpy()
    stress = stress_mask(d) if stress is None else stress
    fixed = d["fixed_mw"].to_numpy()
    results = {
        "1_baseline": scheduler.baseline_schedule(d),
        "2_lowest_cost": scheduler.min_cost(d, price, rules),
        "3_lowest_peak": scheduler.min_peak(d, price, rules),
        "4_smaller_connection": scheduler.min_cost(d, price, rules, cap_mw=config.SMALL_CAP_MW),
    }
    rows = []
    for name, r in results.items():
        if not r.ok:
            rows.append({"case": name, "feasible": False, "note": r.status})
            continue
        broken = check_schedule(d, r.flex_mw, rules if name != "4_smaller_connection" else FlexRules(cap_mw=config.SMALL_CAP_MW))
        rows.append({"case": name, "feasible": True, "rules_broken": "; ".join(broken) or "none",
                     **metrics(d, fixed + r.flex_mw, stress, peak_time)})
    return pd.DataFrame(rows).set_index("case"), results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", help="Pacific start date (YYYY-MM-DD) for a one-week test run")
    ap.add_argument("--flex", type=float, default=config.FLEX_SHARE)
    a = ap.parse_args()
    d = load_inputs(a.flex)
    tag, stress, peak_time = ("year" if a.flex == config.FLEX_SHARE else f"year_flex{round(a.flex*100)}"), None, None
    if a.week:
        start = pd.Timestamp(a.week, tz="America/Los_Angeles").tz_convert("UTC")
        d_full = d
        d = d.loc[start : start + pd.Timedelta(hours=167)]
        assert len(d) == 168, "week window outside 2025"
        tag = f"week_{a.week}" + ("" if a.flex == config.FLEX_SHARE else f"_flex{round(a.flex*100)}")
        # stress hours and the CAISO peak are defined on the full year, then restricted to the window
        stress = pd.Series(stress_mask(d_full), index=d_full.index).loc[d.index].to_numpy()
        peak_time = d_full["caiso_demand_mw"].idxmax()
    OUT.mkdir(exist_ok=True)
    table, results = run_cases(d, stress=stress, peak_time=peak_time)
    table.round(3).to_csv(OUT / f"cases_{tag}.csv")
    pd.set_option("display.width", 200)
    print(table.round(1).T.to_string())
    for name, r in results.items():
        if r.ok:
            s = d[["lmp_dam_np15", "caiso_demand_mw", "fixed_mw", "flex_mw"]].copy()
            s = s.rename(columns={"flex_mw": "flex_baseline_mw"})
            s["flex_scheduled_mw"] = r.flex_mw
            s["facility_mw"] = s["fixed_mw"] + s["flex_scheduled_mw"]
            s["backlog_mwh"] = r.backlog_mwh
            s.to_csv(OUT / f"schedule_{name}_{tag}.csv")


if __name__ == "__main__":
    main()
