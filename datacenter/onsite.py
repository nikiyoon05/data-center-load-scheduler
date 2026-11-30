"""Cost accounting for the three power setups, given an hourly site load.

    grid_dependent   every MWh from the grid at the hourly price
    hybrid           on-site gas plant (config.HYBRID_GEN_CAPACITY_MW) plus a grid connection
    islanded         on-site gas plant only, sized to the peak plus a reserve margin

These functions *evaluate* a load schedule.  The scheduler (LP) will later choose the load shape
that minimizes the same costs.  All generation parameters are placeholders in config.py.
"""
from __future__ import annotations

import numpy as np

import config


def gen_marginal_cost() -> float:
    """$/MWh of on-site generation: fuel + variable O&M (fixed capital is charged separately)."""
    return config.GEN_HEAT_RATE_MMBTU_PER_MWH * config.GAS_PRICE_USD_PER_MMBTU + config.GEN_VAR_OM_USD_PER_MWH


def grid_dependent(load_mw, price):
    load, price = np.asarray(load_mw, float), np.asarray(price, float)
    return {"energy_cost": float((load * price).sum()), "grid_mwh": float(load.sum()), "gen_mwh": 0.0,
            "capital_cost": 0.0, "total_cost": float((load * price).sum()), "co2_t": 0.0}


def hybrid(load_mw, price, gen_capacity_mw=config.HYBRID_GEN_CAPACITY_MW,
           grid_limit_mw=config.HYBRID_GRID_LIMIT_MW):
    """Cheapest hourly split between plant and grid (merit order: no minimum output, no export).

    Run the plant, up to its dependable capacity, in hours when grid price exceeds its marginal cost;
    the grid covers the rest.  Raises if the load cannot be met."""
    load, price = np.asarray(load_mw, float), np.asarray(price, float)
    dep = gen_capacity_mw * config.GEN_AVAILABILITY
    mc = gen_marginal_cost()
    gen = np.where(price > mc, np.minimum(load, dep), 0.0)
    grid = load - gen
    # if the grid limit binds, the plant must cover the excess (up to dependable capacity)
    extra = np.maximum(grid - grid_limit_mw, 0.0)
    gen = gen + extra
    grid = load - gen
    if (gen > dep + 1e-9).any() or (grid < -1e-9).any():
        raise ValueError("load cannot be served: plant plus grid limit are too small in some hour")
    energy = float((grid * price).sum() + (gen * mc).sum())
    capital = gen_capacity_mw * 1000.0 * config.GEN_FIXED_USD_PER_KW_YEAR
    return {"energy_cost": energy, "grid_mwh": float(grid.sum()), "gen_mwh": float(gen.sum()),
            "capital_cost": capital, "total_cost": energy + capital,
            "co2_t": float(gen.sum() * config.GEN_HEAT_RATE_MMBTU_PER_MWH * config.CO2_T_PER_MMBTU)}


def islanded(load_mw):
    """Plant sized to peak x (1 + reserve) / availability; all energy from gas."""
    load = np.asarray(load_mw, float)
    cap = load.max() * (1 + config.ISLAND_RESERVE_MARGIN) / config.GEN_AVAILABILITY
    mc = gen_marginal_cost()
    energy = float(load.sum() * mc)
    capital = cap * 1000.0 * config.GEN_FIXED_USD_PER_KW_YEAR
    return {"energy_cost": energy, "grid_mwh": 0.0, "gen_mwh": float(load.sum()), "capacity_mw": float(cap),
            "capital_cost": capital, "total_cost": energy + capital,
            "co2_t": float(load.sum() * config.GEN_HEAT_RATE_MMBTU_PER_MWH * config.CO2_T_PER_MMBTU)}
