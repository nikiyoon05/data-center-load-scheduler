"""Cost vs. connection cap: minimum-cost schedule at a range of caps (grid-dependent setup).

    python3 datacenter/cap_sweep.py --flex 0.20      writes outputs/cap_sweep_flex20.csv
"""
import argparse
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

import config
import scheduler
from baseline import FlexRules
from cases import load_inputs, metrics, stress_mask

CAPS = [85.0, 86.0, 86.5, 87.0, 88.0, 90.0, 92.0, 95.0, 100.0]
OUT = Path(__file__).resolve().parent.parent / "outputs"


def _one(args):
    flex, cap = args
    d = load_inputs(flex)
    r = scheduler.min_cost(d, d["lmp_dam_np15"].to_numpy(), FlexRules(cap_mw=cap), cap_mw=cap)
    if not r.ok:
        return {"cap_mw": cap, "feasible": False}
    m = metrics(d, d["fixed_mw"].to_numpy() + r.flex_mw, stress_mask(d), d["caiso_demand_mw"].idxmax())
    return {"cap_mw": cap, "feasible": True, **m}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--flex", type=float, default=config.FLEX_SHARE)
    ap.add_argument("--procs", type=int, default=3)
    a = ap.parse_args()
    with Pool(a.procs) as p:
        rows = p.map(_one, [(a.flex, c) for c in CAPS])
    df = pd.DataFrame(rows).set_index("cap_mw")
    OUT.mkdir(exist_ok=True)
    df.round(3).to_csv(OUT / f"cap_sweep_flex{round(a.flex * 100)}.csv")
    print(df.round(1).to_string())
