import unittest

import numpy as np

import config
import onsite
import setups
from cases import load_inputs


class SetupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = load_inputs().iloc[24 * 229 : 24 * 236]
        cls.price = cls.d["lmp_dam_np15"].to_numpy()

    def test_hybrid_with_no_plant_equals_grid_only_cost(self):
        r = setups.hybrid_lp(self.d, self.price, 0.0, 100.0)
        self.assertIsNotNone(r)
        self.assertTrue(np.allclose(r["g"], 0.0))
        import scheduler
        c = scheduler.min_cost(self.d, self.price)
        self.assertAlmostEqual((r["grid"] * self.price).sum(), ((self.d["fixed_mw"].to_numpy() + c.flex_mw) * self.price).sum(), places=2)

    def test_hybrid_energy_balance_and_limits(self):
        r = setups.hybrid_lp(self.d, self.price, 40.0, 100.0)
        x = self.d["fixed_mw"].to_numpy()
        self.assertTrue(np.allclose(r["grid"] + r["g"], x + r["s"]))
        self.assertLessEqual(r["g"].max(), 40.0 * config.GEN_AVAILABILITY + 1e-6)
        self.assertGreaterEqual(r["grid"].min(), -1e-6)

    def test_plant_cannot_make_hybrid_costlier_than_no_plant_energy(self):
        a = setups.hybrid_lp(self.d, self.price, 0.0, 100.0)
        b = setups.hybrid_lp(self.d, self.price, 40.0, 100.0)
        mc = onsite.gen_marginal_cost()
        ea = (a["grid"] * self.price).sum()
        eb = (b["grid"] * self.price).sum() + mc * b["g"].sum()
        self.assertLessEqual(eb, ea + 1e-6)


if __name__ == "__main__":
    unittest.main()
