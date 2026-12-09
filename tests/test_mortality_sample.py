import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mortality_sample import complete_counties, coverage, restrict_mortality  # noqa: E402


def panel():
    """County 12001 reports every year; 12003 is suppressed in 2008 (fewer than 10 deaths)."""
    rows = []
    for county, population in (("12001", 200_000), ("12003", 50_000)):
        for year in range(2006, 2016):
            deaths = None if county == "12003" and year == 2008 else 20.0
            rows.append({"county_fips": county, "state_fips": "12", "state_name": "Florida",
                         "year": year, "population": population, "unintentional": deaths,
                         "overdose_deaths_per_100k": None if deaths is None else deaths / population * 1e5})
    return pd.DataFrame(rows)


class MortalitySampleTest(unittest.TestCase):
    def test_keeps_only_counties_reporting_every_year(self):
        self.assertEqual(list(complete_counties(panel())), ["12001"])

    def test_restriction_drops_partial_counties_without_imputing(self):
        restricted = restrict_mortality(panel())
        partial = restricted[restricted.county_fips.eq("12003")]
        self.assertTrue(partial.overdose_deaths_per_100k.isna().all())
        complete = restricted[restricted.county_fips.eq("12001")]
        self.assertTrue(complete.overdose_deaths_per_100k.eq(10).all())
        # Applying the restriction twice changes nothing.
        pd.testing.assert_frame_equal(restricted, restrict_mortality(restricted))

    def test_coverage_reports_population_share(self):
        row = coverage(panel(), ["12"]).iloc[0]
        self.assertEqual((row.counties, row.complete_counties), (2, 1))
        self.assertAlmostEqual(row.population_share, 0.8)


if __name__ == "__main__":
    unittest.main()
