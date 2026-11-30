"""Baseline hourly load model for a hypothetical 100 MW AI data center.

Two workload settings share the same machinery:

* ``inference`` - daytime-heavy, user-driven serving load. Movable work is
  offline/batch inference (evals, batch API, embeddings) that tends to arrive
  at the same time as the daily peak.
* ``training``  - a steady, always-on training fleet. Movable work is bursty
  (hyper-parameter sweeps, fine-tunes, checkpointable side runs).

Everything is in *facility* MW (cooling and overhead already included, i.e. a constant PUE is baked in), so the optimizer later only
needs to respect the 100 MW grid connection.

Outputs of :func:`build_scenario`:

``hourly``  DataFrame indexed by hour with
            ``fixed_mw``      latency-sensitive load that cannot move
            ``flex_mw``       movable load *as it arrives* (run-immediately baseline)
            ``baseline_mw``   fixed_mw + flex_mw
``jobs``    DataFrame, one row per hourly movable batch
            ``arrival``  hour index the job shows up and starts in the baseline
            ``duration_h`` hours it runs in the baseline
            ``energy_mwh`` facility energy it needs (conserved by any schedule)
            ``deadline`` last hour index in which it may still be running
            ``max_mw``   highest power the job can draw in any one hour

The timeline is the 8,760 hours of 2025 on a naive local-clock (no DST shifts),
so index 0 is 2025-01-01 00:00. CAISO data must be mapped onto the same index.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

HOURS_PER_YEAR = 8760


@dataclass(frozen=True)
class ScenarioConfig:
    name: str
    cap_mw: float = 100.0          # grid connection / max draw
    target_mean_mw: float = 72.0   # average facility draw, baseline
    flex_share: float = 0.20       # share of workload *energy* that can move
    deadline_h: int = 4            # a job may finish up to this many hours late
    seed: int = 176
    # shape of the fixed (inference-serving / training-fleet) load
    diurnal_amp: float = 0.0       # 0 = flat; 0.35 = +/-35% daily swing
    peak_hour: float = 15.0        # local hour of the daily fixed-load peak
    weekend_factor: float = 1.0
    noise_sd: float = 0.01
    # shape of movable-job arrivals
    arrival_diurnal_amp: float = 0.0
    arrival_peak_hour: float = 15.0
    batch_noise_sd: float = 0.25   # hour-to-hour lognormal noise in movable arrivals
    job_duration_h: tuple[int, ...] = (1, 2, 3)
    job_duration_p: tuple[float, ...] = (0.4, 0.4, 0.2)
    burstiness: float = 0.0        # >0 clusters arrivals (training sweeps)
    max_batch_ratio: float = 1.6   # cap on hourly movable arrivals vs. their average


INFERENCE = ScenarioConfig(
    name="inference",
    target_mean_mw=70.0,
    diurnal_amp=0.20,
    peak_hour=15.0,
    weekend_factor=0.88,
    noise_sd=0.015,
    arrival_diurnal_amp=0.3,       # batch/eval jobs pile up during the day
    arrival_peak_hour=14.0,
    batch_noise_sd=0.12,
    job_duration_h=(2, 3, 4),
    job_duration_p=(0.3, 0.4, 0.3),
    max_batch_ratio=1.4,
    burstiness=0.0,
)

TRAINING = ScenarioConfig(
    name="training",
    target_mean_mw=76.0,
    diurnal_amp=0.0,
    weekend_factor=1.0,
    noise_sd=0.012,
    arrival_diurnal_amp=0.1,
    arrival_peak_hour=11.0,
    batch_noise_sd=0.12,
    job_duration_h=(3, 4, 6),
    job_duration_p=(0.3, 0.4, 0.3),
    max_batch_ratio=1.5,
    burstiness=0.25,               # sweeps launch together
)

SCENARIOS = {"inference": INFERENCE, "training": TRAINING}


def _index(hours: int) -> pd.DatetimeIndex:
    return pd.date_range("2025-01-01", periods=hours, freq="h", name="hour")


def _diurnal(hod: np.ndarray, amp: float, peak_hour: float) -> np.ndarray:
    """Smooth daily shape with mean 1: 1 + amp * cos(2*pi*(h - peak)/24)."""
    return 1.0 + amp * np.cos(2 * np.pi * (hod - peak_hour) / 24.0)


def _fixed_profile(cfg: ScenarioConfig, idx: pd.DatetimeIndex, rng) -> np.ndarray:
    shape = _diurnal(idx.hour.to_numpy(), cfg.diurnal_amp, cfg.peak_hour)
    shape = shape * np.where(idx.dayofweek >= 5, cfg.weekend_factor, 1.0)
    shape = shape * (1.0 + cfg.noise_sd * rng.standard_normal(len(idx)))
    return shape  # relative; scaled later


def _make_jobs(cfg: ScenarioConfig, idx: pd.DatetimeIndex, flex_energy_mwh: float, rng):
    """One movable *batch* per hour: the pool of deferrable work that shows up in that hour.

    Arrival energy follows a daily shape x multiplicative noise (x a slow day-level
    burst factor for training sweeps), then is rescaled so the year's total movable
    energy is exactly ``flex_share`` of the workload.
    """
    n = len(idx)
    hod = idx.hour.to_numpy()
    w = _diurnal(hod, cfg.arrival_diurnal_amp, cfg.arrival_peak_hour)
    w = w * np.exp(cfg.batch_noise_sd * rng.standard_normal(n))
    if cfg.burstiness > 0:
        z = rng.standard_normal(n // 24 + 2)
        w = w * np.repeat(np.exp(cfg.burstiness * z - 0.5 * cfg.burstiness**2), 24)[:n]
    w = np.clip(w / w.mean(), 0.3, cfg.max_batch_ratio)  # no single-hour spike beyond this multiple of average
    # No new work arrives in the last few hours, so every batch fits inside the horizon
    # (otherwise truncated durations pile up into a fake end-of-year peak).
    w[n - max(cfg.job_duration_h) :] = 0.0
    energy = w / w.sum() * flex_energy_mwh  # conserves the exact movable total
    arrivals = np.arange(n)
    duration = rng.choice(cfg.job_duration_h, size=n, p=cfg.job_duration_p)
    jobs = pd.DataFrame(
        {
            "job_id": arrivals,
            "arrival": arrivals,
            "duration_h": duration,
            "energy_mwh": energy,
        }
    )
    jobs = jobs[jobs["energy_mwh"] > 0].reset_index(drop=True)
    jobs["deadline"] = np.minimum(jobs["arrival"] + jobs["duration_h"] - 1 + cfg.deadline_h, n - 1)
    # a batch can be sped up to at most 2x its baseline power in any one hour
    jobs["max_mw"] = 2.0 * jobs["energy_mwh"] / jobs["duration_h"]
    return jobs


def _jobs_to_baseline_mw(jobs: pd.DataFrame, n: int) -> np.ndarray:
    """Run-immediately profile: each job draws energy/duration for `duration` hours."""
    flex = np.zeros(n)
    for a, d, e in zip(jobs["arrival"], jobs["duration_h"], jobs["energy_mwh"]):
        flex[a : a + d] += e / d
    return flex


def build_scenario(cfg: ScenarioConfig, hours: int = HOURS_PER_YEAR):
    """Return ``(hourly, jobs)`` for a scenario. ``hours`` < 8760 gives a short slice
    (e.g. 168 for the one-week test run) with the same statistical shape."""
    rng = np.random.default_rng(cfg.seed)
    idx = _index(hours)

    shape = _fixed_profile(cfg, idx, rng)
    # Scale so total energy (fixed + flex) has the target mean and flex = flex_share.
    total_mwh = cfg.target_mean_mw * hours
    fixed_mwh = (1.0 - cfg.flex_share) * total_mwh
    fixed_mw = shape / shape.sum() * fixed_mwh
    flex_mwh = cfg.flex_share * total_mwh

    jobs = _make_jobs(cfg, idx, flex_mwh, rng)
    flex_mw = _jobs_to_baseline_mw(jobs, hours)

    hourly = pd.DataFrame(
        {"fixed_mw": fixed_mw, "flex_mw": flex_mw, "baseline_mw": fixed_mw + flex_mw},
        index=idx,
    )
    return hourly, jobs


def validate(hourly: pd.DataFrame, jobs: pd.DataFrame, cfg: ScenarioConfig) -> dict:
    """Return a dict of checks; raises AssertionError on any hard failure."""
    n = len(hourly)
    flex_energy_from_profile = hourly["flex_mw"].sum()
    flex_energy_from_jobs = jobs["energy_mwh"].sum()
    total = hourly["baseline_mw"].sum()
    out = {
        "hours": n,
        "mean_mw": hourly["baseline_mw"].mean(),
        "peak_mw": hourly["baseline_mw"].max(),
        "min_mw": hourly["baseline_mw"].min(),
        "load_factor": hourly["baseline_mw"].mean() / hourly["baseline_mw"].max(),
        "flex_share_actual": flex_energy_from_profile / total,
        "jobs": len(jobs),
        "hours_over_85": int((hourly["baseline_mw"] > 85).sum()),
        "hours_over_100": int((hourly["baseline_mw"] > cfg.cap_mw).sum()),
    }
    assert np.isclose(flex_energy_from_profile, flex_energy_from_jobs, rtol=1e-9), \
        "job energy must equal flex energy in the hourly profile"
    assert (jobs["deadline"] >= jobs["arrival"] + jobs["duration_h"] - 1).all(), \
        "deadline must be at or after the baseline finish hour"
    assert (jobs["energy_mwh"] > 0).all()
    assert (hourly["baseline_mw"] >= 0).all()
    assert out["hours_over_100"] == 0, "baseline must fit under the connection cap"
    return out


def with_flex_share(cfg: ScenarioConfig, share: float) -> ScenarioConfig:
    return replace(cfg, flex_share=share)
