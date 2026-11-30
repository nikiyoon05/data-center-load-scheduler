"""Sanity checks for the baseline load model.  Run:  python3 -m unittest -v   (from datacenter/)"""
import unittest

import numpy as np

from load_model import (
    HOURS_PER_YEAR,
    SCENARIOS,
    build_scenario,
    validate,
    with_flex_share,
)


class BaselineLoadTests(unittest.TestCase):
    def test_year_fits_under_cap_and_conserves_energy(self):
        for cfg in SCENARIOS.values():
            hourly, jobs = build_scenario(cfg)
            stats = validate(hourly, jobs, cfg)  # raises on failure
            self.assertEqual(stats["hours"], HOURS_PER_YEAR)
            self.assertAlmostEqual(stats["mean_mw"], cfg.target_mean_mw, places=6)
            self.assertAlmostEqual(stats["flex_share_actual"], cfg.flex_share, places=6)

    def test_deterministic_given_seed(self):
        cfg = SCENARIOS["inference"]
        a, _ = build_scenario(cfg)
        b, _ = build_scenario(cfg)
        self.assertTrue(np.array_equal(a.to_numpy(), b.to_numpy()))

    def test_zero_flexibility_has_no_movable_work(self):
        cfg = with_flex_share(SCENARIOS["training"], 0.0)
        hourly, jobs = build_scenario(cfg, hours=168)
        self.assertEqual(len(jobs), 0)
        self.assertTrue(np.allclose(hourly["flex_mw"], 0.0))
        self.assertTrue(np.allclose(hourly["baseline_mw"], hourly["fixed_mw"]))

    def test_one_week_slice(self):
        for cfg in SCENARIOS.values():
            hourly, jobs = build_scenario(cfg, hours=168)
            self.assertEqual(len(hourly), 168)
            self.assertTrue((jobs["deadline"] <= 167).all())
            self.assertTrue(
                (jobs["deadline"] - jobs["arrival"] >= jobs["duration_h"] - 1).all()
            )

    def test_inference_is_diurnal_training_is_flat(self):
        inf, _ = build_scenario(SCENARIOS["inference"])
        trn, _ = build_scenario(SCENARIOS["training"])
        swing = lambda h: h["fixed_mw"].groupby(h.index.hour).mean().pipe(lambda s: s.max() / s.min())
        self.assertGreater(swing(inf), 1.3)
        self.assertLess(swing(trn), 1.05)


if __name__ == "__main__":
    unittest.main()
