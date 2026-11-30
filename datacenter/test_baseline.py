"""Checks on the training baseline and flexibility rules.  Run:  python3 -m unittest -v  (from datacenter/)"""
import unittest

import numpy as np
import pandas as pd

from baseline import FlexRules, HOURS_PER_YEAR, check_schedule, load_baseline, with_flex_share


class BaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = load_baseline()

    def test_shape_and_timeline(self):
        b = self.b
        self.assertEqual(len(b), HOURS_PER_YEAR)
        self.assertTrue((np.diff(b.index.asi8) == 3_600_000_000_000).all())  # contiguous hourly UTC
        self.assertEqual(str(b.index[0]), "2025-01-01 08:00:00+00:00")
        self.assertEqual(b["time_local"].iloc[0], "2025-01-01 00:00")
        self.assertEqual(b["time_local"].iloc[-1], "2025-12-31 23:00")

    def test_components_add_up_and_fit_cap(self):
        b = self.b
        self.assertTrue(np.allclose(b["facility_mw"], b["fixed_mw"] + b["flex_mw"], atol=1e-6))
        self.assertLessEqual(b["facility_mw"].max(), 100.0)
        self.assertGreaterEqual(b["flex_mw"].min(), 0.0)

    def test_baseline_schedule_is_feasible(self):
        self.assertEqual(check_schedule(self.b, self.b["flex_mw"].to_numpy()), [])

    def test_dropping_all_flex_work_is_caught(self):
        self.assertTrue(check_schedule(self.b, np.zeros(len(self.b))))

    def test_deferring_too_long_is_caught(self):
        f = self.b["flex_mw"].to_numpy()
        s = np.roll(f, 72)  # three days late: breaks daily backlog and month-end catch-up near boundaries
        self.assertTrue(check_schedule(self.b, s))

    def test_cap_violation_is_caught(self):
        s = self.b["flex_mw"].to_numpy().copy()
        i = int(np.argmax(self.b["fixed_mw"].to_numpy()))
        s[i] = 25.0
        self.assertTrue(any("cap" in m for m in check_schedule(self.b, s, FlexRules(cap_mw=85.0))))

    def test_flex_share_recompute_matches_spreadsheet(self):
        r = with_flex_share(self.b)  # default share = spreadsheet's 0.20
        self.assertTrue(np.allclose(r["flex_mw"], self.b["flex_mw"], atol=1e-3))
        self.assertTrue(np.allclose(r["fixed_mw"] + r["flex_mw"], self.b["facility_mw"]))

    def test_zero_share_has_no_flex_and_same_facility(self):
        r = with_flex_share(self.b, 0.0)
        self.assertTrue(np.allclose(r["flex_mw"], 0.0))
        self.assertTrue(np.allclose(r["fixed_mw"], self.b["facility_mw"]))

    def test_larger_share_means_more_flex(self):
        self.assertGreater(with_flex_share(self.b, 0.3)["flex_mw"].sum(), self.b["flex_mw"].sum())


if __name__ == "__main__":
    unittest.main()
