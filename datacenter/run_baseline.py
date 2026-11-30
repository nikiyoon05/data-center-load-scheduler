"""Generate baseline load for both scenarios: CSVs, summary table, plots.

Usage:  python3 datacenter/run_baseline.py
Writes to ./outputs/
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from load_model import HOURS_PER_YEAR, SCENARIOS, build_scenario, validate

OUT = Path(__file__).resolve().parent.parent / "outputs"
OUT.mkdir(exist_ok=True)

COLORS = {"fixed": "#355C7D", "flex": "#E08A1E"}


def plot_week(name, hourly, cfg, start="2025-01-13"):
    wk = hourly.loc[start : pd.Timestamp(start) + pd.Timedelta(days=7, hours=-1)]
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.stackplot(
        wk.index,
        wk["fixed_mw"],
        wk["flex_mw"],
        colors=[COLORS["fixed"], COLORS["flex"]],
        labels=["Fixed (latency-sensitive)", "Movable (arrives as batch jobs)"],
    )
    ax.axhline(cfg.cap_mw, color="crimson", ls="--", lw=1.2, label=f"{cfg.cap_mw:.0f} MW cap")
    ax.axhline(85, color="gray", ls=":", lw=1.2, label="85 MW cap")
    ax.set_ylim(0, 110)
    ax.set_ylabel("Facility draw (MW)")
    ax.set_title(f"{name.title()} data center: baseline week (run-as-arrived)")
    ax.legend(loc="lower right", ncol=2, fontsize=8)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(OUT / f"baseline_week_{name}.png", dpi=150)
    plt.close(fig)


def plot_profiles(results):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    for name, (hourly, cfg) in results.items():
        by_hod = hourly["baseline_mw"].groupby(hourly.index.hour).mean()
        axes[0].plot(by_hod.index, by_hod.values, label=name.title(), lw=2)
        dur = hourly["baseline_mw"].sort_values(ascending=False).to_numpy()
        axes[1].plot(range(len(dur)), dur, label=name.title(), lw=2)
    axes[0].set_title("Average day")
    axes[0].set_xlabel("Hour of day")
    axes[0].set_ylabel("MW")
    axes[1].set_title("Load duration curve")
    axes[1].set_xlabel("Hours (sorted)")
    for ax in axes:
        ax.axhline(100, color="crimson", ls="--", lw=1)
        ax.axhline(85, color="gray", ls=":", lw=1)
        ax.set_ylim(0, 110)
        ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "baseline_profiles.png", dpi=150)
    plt.close(fig)


def main():
    rows, results = [], {}
    for name, cfg in SCENARIOS.items():
        hourly, jobs = build_scenario(cfg, HOURS_PER_YEAR)
        stats = validate(hourly, jobs, cfg)
        hourly.to_csv(OUT / f"baseline_hourly_{name}.csv")
        jobs.to_csv(OUT / f"flex_jobs_{name}.csv", index=False)
        plot_week(name, hourly, cfg)
        results[name] = (hourly, cfg)
        rows.append({"scenario": name, **stats})
    plot_profiles(results)
    summary = pd.DataFrame(rows).set_index("scenario").round(3)
    summary.to_csv(OUT / "baseline_summary.csv")
    print(summary.T.to_string())


if __name__ == "__main__":
    main()
