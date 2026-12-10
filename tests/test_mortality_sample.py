import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mortality_sample import complete_counties, coverage, large_counties, restrict_mortality  # noqa: E402


def panel():
    """12001 reports every year; 12003 is suppressed in 2008; 12005 reports every year but is small."""
    rows = []
    for county, population in (("12001", 200_000), ("12003", 150_000), ("12005", 50_000)):
        for year in range(2006, 2016):
            deaths = None if county == "12003" and year == 2008 else 20.0
            rows.append({"county_fips": county, "state_fips": "12", "state_name": "Florida",
                         "year": year, "population": population, "unintentional": deaths,
                         "overdose_deaths_per_100k": None if deaths is None else deaths / population * 1e5})
    return pd.DataFrame(rows)


class MortalitySampleTest(unittest.TestCase):
    def test_keeps_only_large_counties_reporting_every_year(self):
        self.assertEqual(list(complete_counties(panel())), ["12001"])

    def test_population_floor_uses_median_population(self):
        data = panel()
        data.loc[data.county_fips.eq("12005") & data.year.ge(2010), "population"] = 120_000
        self.assertEqual(list(large_counties(data)), ["12001", "12003", "12005"])

    def test_restriction_drops_partial_counties_without_imputing(self):
        restricted = restrict_mortality(panel())
        for county in ("12003", "12005"):
            excluded = restricted[restricted.county_fips.eq(county)]
            self.assertTrue(excluded.overdose_deaths_per_100k.isna().all())
        complete = restricted[restricted.county_fips.eq("12001")]
        self.assertTrue(complete.overdose_deaths_per_100k.eq(10).all())
        # Applying the restriction twice changes nothing.
        pd.testing.assert_frame_equal(restricted, restrict_mortality(restricted))

    def test_coverage_reports_population_share(self):
        row = coverage(panel(), ["12"]).iloc[0]
        self.assertEqual((row.counties, row.complete_counties), (3, 1))
        self.assertAlmostEqual(row.population_share, 0.5)


if __name__ == "__main__":
    unittest.main()
