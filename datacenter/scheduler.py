"""Linear-program scheduler for the flexible training load (grid-dependent setup).

Decision variables, one per hour t:
    s(t)   flexible power actually run (MW)
    B(t)   backlog in MWh of flexible work owed vs. the baseline, B(t) = B(t-1) + f(t) - s(t)

Rules (all from config.py, see baseline.py for definitions):
    0 <= s(t) <= min(ceiling, cap - fixed(t))        hourly ceiling and site cap
    -run_ahead_days*D <= B(t)                        never too far ahead of baseline
    B(t) <= 0.5 D at each Pacific midnight           daily backlog
    B(t) <= 0.10 * 7D at each Sunday midnight        weekly backlog
    B(t) = 0 at the last hour of each month and of the window    month-end catch-up, work conserved

Objectives:
    min_cost   minimize sum price(t) * (fixed(t) + s(t))
    min_peak   minimize K s.t. fixed(t) + s(t) <= K; then minimize cost among schedules with that peak
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

from baseline import FlexRules, _period_ends, flex_ceiling_mw


@dataclass
class Result:
    ok: bool
    status: str
    flex_mw: np.ndarray | None = None
    backlog_mwh: np.ndarray | None = None
    peak_mw: float | None = None


def _bounds(base: pd.DataFrame, rules: FlexRules, cap_mw: float):
    f = base["flex_mw"].to_numpy()
    x = base["fixed_mw"].to_numpy()
    n = len(f)
    D = f.sum() / (n / 24.0)
    day_end, week_end, month_end = _period_ends(base.index)
    s_ub = np.minimum(flex_ceiling_mw(base, rules), cap_mw - x)
    b_lo = np.full(n, -rules.run_ahead_days * D)
    b_hi = np.full(n, np.inf)
    b_hi[day_end] = rules.daily_behind_frac * D
    b_hi[week_end] = np.minimum(b_hi[week_end], rules.weekly_behind_frac * 7 * D)
    b_lo[month_end] = 0.0
    b_hi[month_end] = 0.0
    return f, x, n, s_ub, b_lo, b_hi


def _solve(base, price, rules, cap_mw, minimize_peak=False, peak_limit=None):
    f, x, n, s_ub, b_lo, b_hi = _bounds(base, rules, cap_mw)
    if peak_limit is not None:
        s_ub = np.minimum(s_ub, peak_limit - x)
    if (s_ub < -1e-9).any():
        return Result(False, "infeasible: fixed load alone exceeds the cap or peak limit")
    s_ub = np.maximum(s_ub, 0.0)

    nv = 2 * n + (1 if minimize_peak else 0)
    # equality: s_t + B_t - B_{t-1} = f_t
    r = np.arange(n)
    rows = np.concatenate([r, r, r[1:]])
    cols = np.concatenate([r, n + r, n + r[1:] - 1])
    vals = np.concatenate([np.ones(n), np.ones(n), -np.ones(n - 1)])
    A_eq = coo_matrix((vals, (rows, cols)), shape=(n, nv)).tocsr()

    bounds = [(0.0, u) for u in s_ub] + [(lo, None if np.isinf(hi) else hi) for lo, hi in zip(b_lo, b_hi)]
    if minimize_peak:
        bounds.append((0.0, cap_mw))
        c = np.zeros(nv)
        c[-1] = 1.0
        # fixed(t) + s(t) - K <= 0  ->  s_t - K <= -x_t
        A_ub = coo_matrix((np.concatenate([np.ones(n), -np.ones(n)]),
                           (np.concatenate([r, r]), np.concatenate([r, np.full(n, nv - 1)]))),
                          shape=(n, nv)).tocsr()
        res = linprog(c, A_ub=A_ub, b_ub=-x, A_eq=A_eq, b_eq=f, bounds=bounds, method="highs")
    else:
        c = np.zeros(nv)
        c[:n] = price
        res = linprog(c, A_eq=A_eq, b_eq=f, bounds=bounds, method="highs")
    if res.status != 0:
        return Result(False, "infeasible" if res.status == 2 else f"solver status {res.status}: {res.message}")
    s = res.x[:n]
    return Result(True, "optimal", flex_mw=s, backlog_mwh=res.x[n : 2 * n],
                  peak_mw=float((x + s).max()))


def baseline_schedule(base: pd.DataFrame) -> Result:
    f = base["flex_mw"].to_numpy()
    return Result(True, "run as arrived", flex_mw=f.copy(), backlog_mwh=np.zeros(len(f)),
                  peak_mw=float(base["facility_mw"].max()))


def min_cost(base, price, rules: FlexRules = FlexRules(), cap_mw: float | None = None) -> Result:
    return _solve(base, np.asarray(price, float), rules, rules.cap_mw if cap_mw is None else cap_mw)


def min_peak(base, price, rules: FlexRules = FlexRules(), cap_mw: float | None = None,
             rel_tol: float = 1e-7) -> Result:
    """Smallest feasible peak, then the cheapest schedule at that peak."""
    cap = rules.cap_mw if cap_mw is None else cap_mw
    first = _solve(base, np.asarray(price, float), rules, cap, minimize_peak=True)
    if not first.ok:
        return first
    k = first.peak_mw
    second = _solve(base, np.asarray(price, float), rules, cap, peak_limit=k * (1 + rel_tol) + 1e-9)
    if not second.ok:  # numerical corner: fall back to the peak-minimizing schedule
        return first
    return second
