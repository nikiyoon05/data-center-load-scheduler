"""Hybrid and islanded setups: schedule the flexible load and dispatch the on-site gas plant together.

Hybrid LP, variables per hour: s (flexible MW run), B (backlog MWh), g (plant output MW)
    grid import i = fixed + s - g,   0 <= i <= grid_limit        (no export)
    0 <= g <= plant_capacity * availability
    plus every flexibility rule from baseline.py / config.py (same as the grid-dependent LP)
    minimize  sum price * i + marginal_cost * g        (plant capital is added afterwards)

Islanded: there is no price signal and all energy comes from the plant.  Total energy is fixed by the
backlog rules, so fuel cost is constant and the only lever is the PEAK, which sets plant size.  The
best schedule is therefore the minimum-peak schedule (scheduler.min_peak); cost comes from onsite.islanded().
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

import config
import onsite
import scheduler
from baseline import FlexRules
from scheduler import Result, _bounds


def hybrid_lp(d: pd.DataFrame, price, plant_mw: float, grid_limit_mw: float, rules: FlexRules = FlexRules()):
    price = np.asarray(price, float)
    f, x, n, s_ub, b_lo, b_hi = _bounds(d, rules, rules.cap_mw)
    dep = plant_mw * config.GEN_AVAILABILITY
    mc = onsite.gen_marginal_cost()
    r = np.arange(n)
    nv = 3 * n
    # backlog balance: s_t + B_t - B_{t-1} = f_t
    A_eq = coo_matrix((np.concatenate([np.ones(n), np.ones(n), -np.ones(n - 1)]),
                       (np.concatenate([r, r, r[1:]]), np.concatenate([r, n + r, n + r[1:] - 1]))),
                      shape=(n, nv)).tocsr()
    # grid import limits:  s - g <= limit - x   and   -s + g <= x
    rows = np.concatenate([r, r, n + r, n + r])
    cols = np.concatenate([r, 2 * n + r, r, 2 * n + r])
    vals = np.concatenate([np.ones(n), -np.ones(n), -np.ones(n), np.ones(n)])
    A_ub = coo_matrix((vals, (rows, cols)), shape=(2 * n, nv)).tocsr()
    b_ub = np.concatenate([grid_limit_mw - x, x])
    bounds = ([(0.0, max(u, 0.0)) for u in s_ub]
              + [(lo, None if np.isinf(hi) else hi) for lo, hi in zip(b_lo, b_hi)]
              + [(0.0, dep)] * n)
    c = np.concatenate([price, np.zeros(n), mc - price])
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=f, bounds=bounds, method="highs")
    if res.status != 0:
        return None
    s, g = res.x[:n], res.x[2 * n:]
    return {"s": s, "g": g, "grid": x + s - g}


def hybrid_summary(d, price, s, g, plant_mw, stress, peak_idx):
    price = np.asarray(price, float)
    x = d["fixed_mw"].to_numpy()
    grid = x + s - g
    mc = onsite.gen_marginal_cost()
    energy = float((grid * price).sum() + (g * mc).sum())
    capital = plant_mw * 1000.0 * config.GEN_FIXED_USD_PER_KW_YEAR
    return {
        "energy_cost_usd": energy, "plant_capital_usd": capital, "total_cost_usd": energy + capital,
        "site_peak_mw": float((x + s).max()), "grid_peak_mw": float(grid.max()),
        "grid_draw_at_caiso_peak_mw": float(grid[peak_idx]), "grid_avg_top1pct_mw": float(grid[stress].mean()),
        "plant_mwh": float(g.sum()), "grid_mwh": float(grid.sum()),
        "co2_t": float(g.sum() * config.GEN_HEAT_RATE_MMBTU_PER_MWH * config.CO2_T_PER_MMBTU),
    }


def islanded_optimized(d, price, rules: FlexRules = FlexRules()) -> Result:
    return scheduler.min_peak(d, price, rules)
