"""How much of the savings depends on the run-ahead rule (config.RUN_AHEAD_DAYS)?

    python3 datacenter/run_ahead_sweep.py       writes outputs/run_ahead_sensitivity.csv
Lowest-cost and lowest-peak schedules at 20% flexibility, for several run-ahead limits (in days of flexible energy).
"""
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import pandas as pd

import config
import scheduler
from baseline import FlexRules
from cases import load_inputs, metrics, stress_mask

OUT = Path(__file__).resolve().parent.parent / "outputs"
RUN_AHEAD = [0.0, 0.25, 0.5, 1.0]


def _one(args):
    kind, ra = args
    d = load_inputs()
    price = d["lmp_dam_np15"].to_numpy()
    rules = FlexRules(run_ahead_days=ra)
    r = scheduler.min_cost(d, price, rules) if kind == "min_cost" else scheduler.min_peak(d, price, rules)
    if not r.ok:
        return {"run_ahead_days": ra, "case": kind, "feasible": False}
    return {"run_ahead_days": ra, "case": kind, "feasible": True,
            **metrics(d, d["fixed_mw"].to_numpy() + r.flex_mw, stress_mask(d), d["caiso_demand_mw"].idxmax())}


if __name__ == "__main__":
    jobs = [(k, ra) for ra in RUN_AHEAD for k in ("min_cost", "min_peak")]
    with Pool(6) as p:
        rows = p.map(_one, jobs)
    df = pd.DataFrame(rows).sort_values(["case", "run_ahead_days"])
    df.round(2).to_csv(OUT / "run_ahead_sensitivity.csv", index=False)
    print(df.round(1).to_string())
