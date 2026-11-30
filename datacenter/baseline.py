"""Training-only baseline load (Case 1) and the flexibility rules the optimizer must respect.

The baseline is Ago's ``California_Training_Hourly_2025.xlsx``, stored as
``data/training_baseline_2025.csv`` (one row per UTC hour, 8,760 rows covering the
California-local year 2025).  Columns:

    time_utc, time_local        hour start (join CAISO data on time_utc)
    facility_mw                 total site draw if every job runs as scheduled (Case 1)
    fixed_mw                    part that cannot move
    flex_mw                     part eligible for deferral (20% of training draw above idle floor)
    training_it_mw, overhead_mw, pue, active_pods, limit_mw   provenance columns

``facility_mw == fixed_mw + flex_mw``.  Overhead is held fixed in the split, so shifting flex
power changes site power one-for-one (PUE is not re-applied to the shifted power).

Flexibility rules come from the team's compute-constraints doc (the "preemptible training" ladder)
rescaled to this baseline's flexible energy.  See ASSUMPTIONS.md section 4.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

import config

DATA = Path(__file__).resolve().parent.parent / "data"
HOURS_PER_YEAR = 8760
LOCAL_TZ = "America/Los_Angeles"


def load_baseline(path: Path | None = None) -> pd.DataFrame:
    d = pd.read_csv(path or DATA / "training_baseline_2025.csv", parse_dates=["time_utc"])
    d = d.set_index("time_utc")
    d.index = pd.DatetimeIndex(d.index, tz="UTC") if d.index.tz is None else d.index
    return d


def with_flex_share(base: pd.DataFrame, share: float = config.FLEX_SHARE,
                    idle_floor_mw: float = config.IDLE_FLOOR_MW) -> pd.DataFrame:
    """Recompute the fixed/flexible split for a different flexible share.

    Same definition as the spreadsheet:  flex = share * (training IT MW - idle floor).
    Facility power is unchanged, so ``fixed = facility - flex``.  share=0 gives no flexible work
    (must reproduce the baseline); share=config.FLEX_SHARE reproduces the spreadsheet exactly.
    """
    out = base.copy()
    out["flex_mw"] = share * (out["training_it_mw"] - idle_floor_mw).clip(lower=0.0)
    out["fixed_mw"] = out["facility_mw"] - out["flex_mw"]
    return out


@dataclass(frozen=True)
class FlexRules:
    """Defaults come from config.py; override per run, e.g. FlexRules(cap_mw=config.SMALL_CAP_MW)."""
    cap_mw: float = config.CAP_MW
    max_flex_multiple: float = config.MAX_FLEX_MULTIPLE
    daily_behind_frac: float = config.DAILY_BEHIND_FRAC
    weekly_behind_frac: float = config.WEEKLY_BEHIND_FRAC
    run_ahead_days: float = config.RUN_AHEAD_DAYS
    tol_mwh: float = 1e-6


def _period_ends(index_utc: pd.DatetimeIndex):
    local = index_utc.tz_convert(LOCAL_TZ)
    nxt = local + pd.Timedelta(hours=1)
    day_end = np.asarray(nxt.day != local.day)
    week_end = day_end & (np.asarray(local.dayofweek) == 6)
    month_end = np.asarray(nxt.month != local.month)
    month_end[-1] = True  # last hour of the year closes everything
    return day_end, week_end, month_end


def flex_ceiling_mw(base: pd.DataFrame, rules: FlexRules) -> float:
    return rules.max_flex_multiple * base["flex_mw"].mean()


def check_schedule(base: pd.DataFrame, flex_sched_mw, rules: FlexRules = FlexRules()) -> list[str]:
    """Return a list of broken rules (empty list = feasible).  ``flex_sched_mw`` is the scheduled
    flexible draw per hour (same index/order as ``base``); fixed load is taken from the baseline."""
    s = np.asarray(flex_sched_mw, dtype=float)
    f = base["flex_mw"].to_numpy()
    fixed = base["fixed_mw"].to_numpy()
    out = []
    if s.shape != f.shape:
        return ["schedule length does not match baseline"]
    if (s < -rules.tol_mwh).any():
        out.append("negative flexible draw")
    if (s > flex_ceiling_mw(base, rules) + 1e-9).any():
        out.append(f"flexible draw above {rules.max_flex_multiple}x average rate")
    if (fixed + s > rules.cap_mw + 1e-9).any():
        out.append(f"site draw above {rules.cap_mw:g} MW cap in {int(((fixed + s) > rules.cap_mw + 1e-9).sum())} hours")

    behind = np.cumsum(f) - np.cumsum(s)  # MWh of flex work owed vs. baseline
    day_energy = f.sum() / (len(f) / 24.0)
    week_energy = day_energy * 7
    day_end, week_end, month_end = _period_ends(base.index)
    if (behind[day_end] > rules.daily_behind_frac * day_energy + rules.tol_mwh).any():
        out.append("more than the allowed daily backlog at a local midnight")
    if (behind[week_end] > rules.weekly_behind_frac * week_energy + rules.tol_mwh).any():
        out.append("more than the allowed weekly backlog at a Sunday midnight")
    if (np.abs(behind[month_end]) > 1e-3).any():
        out.append("not fully caught up at a month end")
    if (-behind > rules.run_ahead_days * day_energy + rules.tol_mwh).any():
        out.append("running more than one day ahead of baseline")
    return out
