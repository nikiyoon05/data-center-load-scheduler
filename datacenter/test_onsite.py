import unittest

import numpy as np

import config
import onsite


class OnsiteTests(unittest.TestCase):
    def setUp(self):
        self.load = np.full(24, 80.0)
        self.price = np.concatenate([np.full(12, 20.0), np.full(12, 200.0)])  # cheap half, expensive half

    def test_grid_dependent_cost(self):
        self.assertAlmostEqual(onsite.grid_dependent(self.load, self.price)["energy_cost"], 80 * (12 * 20 + 12 * 200))

    def test_hybrid_uses_plant_only_when_grid_is_expensive(self):
        r = onsite.hybrid(self.load, self.price)
        dep = config.HYBRID_GEN_CAPACITY_MW * config.GEN_AVAILABILITY
        self.assertAlmostEqual(r["gen_mwh"], dep * 12)
        self.assertAlmostEqual(r["gen_mwh"] + r["grid_mwh"], self.load.sum())

    def test_hybrid_rejects_unservable_load(self):
        with self.assertRaises(ValueError):
            onsite.hybrid(np.full(4, 150.0), np.full(4, 50.0), gen_capacity_mw=10.0, grid_limit_mw=100.0)

    def test_islanded_capacity_scales_with_peak(self):
        low = onsite.islanded(np.full(24, 60.0))["capacity_mw"]
        high = onsite.islanded(np.full(24, 90.0))["capacity_mw"]
        self.assertAlmostEqual(high / low, 1.5)

    def test_lower_peak_lowers_islanded_capital_cost(self):
        flat = np.full(24, 80.0)
        peaky = flat.copy(); peaky[5] = 95.0; peaky[6] = 65.0  # same energy, higher peak
        self.assertLess(onsite.islanded(flat)["capital_cost"], onsite.islanded(peaky)["capital_cost"])


if __name__ == "__main__":
    unittest.main()
