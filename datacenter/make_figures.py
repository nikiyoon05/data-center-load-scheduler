"""Poster figures from the saved outputs.   python3 datacenter/make_figures.py   (run from repo root)

fig1_deferral_week.png    when deferred work gets done (hourly, one stress week)
fig2_savings_vs_flex.png  savings from scheduling vs flexible share
fig3_cost_vs_cap.png      annual cost vs connection cap
fig4_setups.png           grid-dependent vs hybrid vs islanded cost (if the runs exist)
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
NAVY, ORANGE, RED, GRAY = "#355C7D", "#E08A1E", "#C0392B", "#888888"


def fig1():
    s = pd.read_csv(OUT / "schedule_2_lowest_cost_year.csv", parse_dates=["time_utc"], index_col="time_utc")
    s.index = s.index.tz_convert("America/Los_Angeles")
    w = s.loc["2025-08-18":"2025-08-24"]
    fig, ax = plt.subplots(3, 1, figsize=(10, 7.5), sharex=True)
    ax[0].plot(w.index, w["lmp_dam_np15"], color=GRAY); ax[0].set_ylabel("Day-ahead price\n($/MWh)")
    ax[0].set_title("Lowest-cost schedule, week of 18 Aug 2025 (Pacific time)")
    ax[1].fill_between(w.index, w["flex_baseline_mw"], color=NAVY, alpha=.35, label="Flexible load if run as arrived")
    ax[1].plot(w.index, w["flex_scheduled_mw"], color=ORANGE, lw=1.6, label="Flexible load as scheduled")
    ax[1].set_ylabel("Flexible draw (MW)"); ax[1].legend(loc="upper right", fontsize=8)
    ax[2].plot(w.index, w["backlog_mwh"], color=RED); ax[2].axhline(0, color="k", lw=.6)
    ax[2].set_ylabel("Backlog (MWh)\n+ deferred, - run ahead")
    fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(OUT / "fig1_deferral_week.png", dpi=150); plt.close(fig)


def fig2():
    rows = []
    for share, f in [(0, None), (10, "cases_year_flex10.csv"), (20, "cases_year.csv"), (30, "cases_year_flex30.csv")]:
        if share == 0:
            rows.append((0, 0.0, 0.0)); continue
        p = OUT / f
        if not p.exists():
            continue
        t = pd.read_csv(p, index_col="case")
        base, best = t.loc["1_baseline", "annual_energy_cost_usd"], t.loc["2_lowest_cost", "annual_energy_cost_usd"]
        rows.append((share, (base - best) / 1e6, 100 * (base - best) / base))
    df = pd.DataFrame(rows, columns=["share", "savings_musd", "savings_pct"])
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(df["share"], df["savings_musd"], "o-", color=NAVY, lw=2)
    for _, r in df.iterrows():
        ax.annotate(f"${r.savings_musd:.2f}M\n({r.savings_pct:.1f}%)", (r.share, r.savings_musd), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8)
    ax.set_xlabel("Flexible share (% of active training draw above the idle floor)"); ax.set_ylabel("Annual savings vs baseline ($M)")
    ax.set_title("Savings from scheduling vs flexible share"); ax.set_ylim(0, max(df.savings_musd) * 1.3 + .1)
    fig.tight_layout(); fig.savefig(OUT / "fig2_savings_vs_flex.png", dpi=150); plt.close(fig)


def fig3():
    fig, ax = plt.subplots(figsize=(7, 4))
    for tag, label, c in [("flex10", "10% flexible", GRAY), ("flex20", "20% flexible", NAVY), ("flex30", "30% flexible", ORANGE)]:
        p = OUT / f"cap_sweep_{tag}.csv"
        if not p.exists():
            continue
        d = pd.read_csv(p, index_col="cap_mw")
        d = d[d["feasible"] == True]
        ax.plot(d.index, d["annual_energy_cost_usd"] / 1e6, "o-", color=c, label=label)
    ax.set_xlabel("Connection cap (MW)"); ax.set_ylabel("Annual energy cost ($M)")
    ax.set_title("Cost of accepting a smaller connection (infeasible caps omitted)"); ax.legend()
    fig.tight_layout(); fig.savefig(OUT / "fig3_cost_vs_cap.png", dpi=150); plt.close(fig)


def fig4():
    p = OUT / "setups_hybrid_flex20.csv"
    if not p.exists():
        return
    h = pd.read_csv(p)
    h = h[(h["feasible"] == True) & (h["grid_limit_mw"] == 100)]
    fig, ax = plt.subplots(figsize=(7, 4))
    for sch, c in [("baseline", GRAY), ("optimized", NAVY)]:
        d = h[h["schedule"] == sch]
        ax.plot(d["plant_mw"], d["total_cost_usd"] / 1e6, "o-", color=c, label=sch)
    ax.set_xlabel("On-site plant size (MW)"); ax.set_ylabel("Annual cost incl. plant capital ($M)")
    ax.set_title("Hybrid setup: total cost vs plant size (100 MW grid limit)"); ax.legend()
    fig.tight_layout(); fig.savefig(OUT / "fig4_setups.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    for f in (fig1, fig2, fig3, fig4):
        f()
