import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from did_regression import estimates, fitted_lines  # noqa: E402
from select_controls import choose_controls  # noqa: E402


def synthetic_panel(seed=0):
    """Florida-style panel: treated slope 10/yr before 2010; after 2010 a -30 level
    shift and a -5/yr slope change. Controls share the pre-trend, except state 45."""
    rng = np.random.default_rng(seed)
    rows = []
    for state, slope in [("12", 10), ("01", 10), ("37", 10), ("13", 10), ("45", 40)]:
        for county in range(12):
            base = rng.normal(100, 20)
            for year in range(2006, 2016):
                t = year - 2010
                y = base + slope * t
                if state == "12" and t >= 0:
                    y += -30 - 5 * t
                rows.append({"state_fips": state, "county_fips": f"{state}{county:03d}", "year": year,
                             "population": 200_000,
                             "shipments_per_capita": y + rng.normal(0, 1),
                             "overdose_deaths_per_100k": 10 + rng.normal(0, 1)})
    return pd.DataFrame(rows)


class DidRegressionTest(unittest.TestCase):
    def test_recovers_level_and_slope_change(self):
        panel = synthetic_panel()
        rows = {r["quantity"]: r for r in estimates(panel, "12", ("01", "37", "13"),
                                                    "shipments_per_capita", horizons=(2,))}
        self.assertAlmostEqual(rows["pre_trend_gap (b3)"]["estimate"], 0, delta=0.5)
        self.assertAlmostEqual(rows["level_change (b5)"]["estimate"], -30, delta=1.5)
        self.assertAlmostEqual(rows["slope_change (b7)"]["estimate"], -5, delta=0.5)
        # Two years after vs one year before: -30 - 5 * 2 = -40.
        self.assertAlmostEqual(rows["did_2y_after_vs_1y_before"]["estimate"], -40, delta=2)

    def test_fitted_lines_cover_both_groups_and_periods(self):
        lines = fitted_lines(synthetic_panel(), "12", ("01", "37", "13"), "shipments_per_capita")
        self.assertEqual(len(lines), 20)
        self.assertTrue((lines["lower"] <= lines["fit"]).all() and (lines["fit"] <= lines["upper"]).all())

    def test_control_selection_skips_state_with_different_trend(self):
        self.assertEqual(set(choose_controls(synthetic_panel(), "12")), {"01", "37", "13"})


if __name__ == "__main__":
    unittest.main()
