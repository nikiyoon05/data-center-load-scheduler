"""Summarize and plot the training baseline (Case 1).  Run from repo root: python3 datacenter/run_baseline.py"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from baseline import load_baseline

OUT = Path(__file__).resolve().parent.parent / "outputs"
OUT.mkdir(exist_ok=True)


def main():
    b = load_baseline()
    loc = b.index.tz_convert("America/Los_Angeles")
    f = b["facility_mw"]
    summary = pd.Series({
        "hours": len(b), "mean_mw": f.mean(), "peak_mw": f.max(), "min_mw": f.min(),
        "load_factor": f.mean() / f.max(), "flex_share_of_energy": b["flex_mw"].sum() / f.sum(),
        "mean_flex_mw": b["flex_mw"].mean(), "hours_over_85": int((f > 85).sum()), "hours_over_100": int((f > 100).sum()),
    }).round(3)
    summary.to_csv(OUT / "baseline_summary.csv", header=["training_2025"])
    print(summary.to_string())

    wk = b.iloc[24 * 229 : 24 * 236]  # a week in mid-August (local), the 2025 CAISO peak period
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.stackplot(wk.index.tz_convert("America/Los_Angeles"), wk["fixed_mw"], wk["flex_mw"],
                 colors=["#355C7D", "#E08A1E"], labels=["Fixed", "Flexible (eligible to defer)"])
    ax.axhline(100, color="crimson", ls="--", label="100 MW cap")
    ax.axhline(85, color="gray", ls=":", label="85 MW cap")
    ax.set_ylim(0, 110); ax.set_ylabel("Facility draw (MW)")
    ax.set_title("Training data center baseline, one week in August 2025 (Pacific time)")
    ax.legend(loc="lower right", ncol=2, fontsize=8); fig.autofmt_xdate(); fig.tight_layout()
    fig.savefig(OUT / "baseline_week_training.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 3.6))
    ax.plot(b.index.tz_convert("America/Los_Angeles"), f.rolling(24).mean(), lw=1)
    ax.axhline(85, color="gray", ls=":"); ax.axhline(100, color="crimson", ls="--")
    ax.set_ylim(0, 110); ax.set_ylabel("MW (24 h average)"); ax.set_title("Baseline facility draw, full year")
    fig.tight_layout(); fig.savefig(OUT / "baseline_year_training.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    main()
