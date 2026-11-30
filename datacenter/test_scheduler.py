import unittest

import numpy as np

import config
import scheduler
from baseline import FlexRules, check_schedule, with_flex_share
from cases import load_inputs


class SchedulerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = load_inputs()
        # one mid-August week (Pacific) keeps tests fast; the window end forces full catch-up
        cls.d = d.iloc[24 * 229 : 24 * 236]
        cls.price = cls.d["lmp_dam_np15"].to_numpy()

    def test_min_cost_is_feasible_and_not_costlier_than_baseline(self):
        r = scheduler.min_cost(self.d, self.price)
        self.assertTrue(r.ok)
        self.assertEqual(check_schedule(self.d, r.flex_mw), [])
        base_cost = (self.d["facility_mw"].to_numpy() * self.price).sum()
        self.assertLessEqual(((self.d["fixed_mw"].to_numpy() + r.flex_mw) * self.price).sum(), base_cost + 1e-6)

    def test_energy_is_conserved(self):
        r = scheduler.min_cost(self.d, self.price)
        self.assertAlmostEqual(r.flex_mw.sum(), self.d["flex_mw"].sum(), places=4)

    def test_zero_flex_reproduces_baseline(self):
        d0 = with_flex_share(self.d, 0.0)
        r = scheduler.min_cost(d0, self.price)
        self.assertTrue(r.ok)
        self.assertTrue(np.allclose(d0["fixed_mw"].to_numpy() + r.flex_mw, self.d["facility_mw"].to_numpy()))

    def test_min_peak_not_higher_than_min_cost_peak(self):
        p = scheduler.min_peak(self.d, self.price)
        c = scheduler.min_cost(self.d, self.price)
        self.assertTrue(p.ok)
        self.assertLessEqual(p.peak_mw, c.peak_mw + 1e-6)
        self.assertEqual(check_schedule(self.d, p.flex_mw), [])

    def test_smaller_cap_is_respected_or_reported_infeasible(self):
        r = scheduler.min_cost(self.d, self.price, cap_mw=config.SMALL_CAP_MW)
        if r.ok:
            self.assertLessEqual(r.peak_mw, config.SMALL_CAP_MW + 1e-6)
        else:
            self.assertIn("infeasible", r.status)

    def test_impossible_cap_is_infeasible(self):
        r = scheduler.min_cost(self.d, self.price, cap_mw=50.0)
        self.assertFalse(r.ok)


if __name__ == "__main__":
    unittest.main()
