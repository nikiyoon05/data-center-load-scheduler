"""Evaluate the hybrid and islanded setups, with and without flexible scheduling.

    python3 datacenter/run_setups.py [--flex 0.20]
Writes outputs/setups_hybrid_flexNN.csv and outputs/setups_islanded_flexNN.csv
"""
import argparse
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

import config
import onsite
import scheduler
import setups
from baseline import FlexRules
from cases import load_inputs, stress_mask

OUT = Path(__file__).resolve().parent.parent / "outputs"
PLANTS = [0.0, 20.0, 40.0, 60.0, 80.0]
LIMITS = [config.CAP_MW, config.SMALL_CAP_MW]


def _hybrid(args):
    flex, plant, limit = args
    d = load_inputs(flex)
    price = d["lmp_dam_np15"].to_numpy()
    stress = stress_mask(d)
    peak_idx = d.index.get_loc(d["caiso_demand_mw"].idxmax())
    out = []
    # baseline: run as arrived, plant dispatched in merit order (closed form)
    try:
        x = d["fixed_mw"].to_numpy(); f = d["flex_mw"].to_numpy()
        b = onsite.hybrid(x + f, price, plant, limit)
        mc = onsite.gen_marginal_cost()
        dep = plant * config.GEN_AVAILABILITY
        g = np.where(price > mc, np.minimum(x + f, dep), 0.0); g = g + np.maximum((x + f - g) - limit, 0.0)
        out.append({"schedule": "baseline", "plant_mw": plant, "grid_limit_mw": limit, "feasible": True,
                    **setups.hybrid_summary(d, price, f, g, plant, stress, peak_idx)})
    except ValueError:
        out.append({"schedule": "baseline", "plant_mw": plant, "grid_limit_mw": limit, "feasible": False})
    r = setups.hybrid_lp(d, price, plant, limit)
    if r is None:
        out.append({"schedule": "optimized", "plant_mw": plant, "grid_limit_mw": limit, "feasible": False})
    else:
        out.append({"schedule": "optimized", "plant_mw": plant, "grid_limit_mw": limit, "feasible": True,
                    **setups.hybrid_summary(d, price, r["s"], r["g"], plant, stress, peak_idx)})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--flex", type=float, default=config.FLEX_SHARE)
    ap.add_argument("--procs", type=int, default=3)
    a = ap.parse_args()
    tag = f"flex{round(a.flex * 100)}"
    OUT.mkdir(exist_ok=True)

    d = load_inputs(a.flex)
    price = d["lmp_dam_np15"].to_numpy()
    base_load = d["facility_mw"].to_numpy()
    iso = [{"schedule": "baseline", **onsite.islanded(base_load)}]
    r = setups.islanded_optimized(d, price)
    iso.append({"schedule": "optimized (min peak)", **onsite.islanded(d["fixed_mw"].to_numpy() + r.flex_mw)})
    pd.DataFrame(iso).set_index("schedule").round(2).to_csv(OUT / f"setups_islanded_{tag}.csv")
    print(pd.DataFrame(iso).set_index("schedule").round(1).T.to_string())

    with Pool(a.procs) as p:
        res = p.map(_hybrid, [(a.flex, pl, lim) for pl in PLANTS for lim in LIMITS])
    df = pd.DataFrame([row for chunk in res for row in chunk])
    df.round(2).to_csv(OUT / f"setups_hybrid_{tag}.csv", index=False)
    print(df.round(1).to_string())
