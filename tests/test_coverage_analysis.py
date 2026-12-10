"""Tests for Phase 3 country and indicator coverage profiling."""

import unittest
import pandas as pd

from coverage_analysis import profile_dataset


class CoverageAnalysisTests(unittest.TestCase):
    def test_annual_gaps_are_reported_without_filling_them(self):
        frame = pd.DataFrame([
            {"iso3": "GHA", "country_name": "Ghana", "indicator_code": "TEST", "observation_date": "2020"},
            {"iso3": "GHA", "country_name": "Ghana", "indicator_code": "TEST", "observation_date": "2022"},
        ])
        countries, summaries = profile_dataset(frame, "test", {"GHA": "Ghana"})
        self.assertEqual(countries[0]["annual_gap_count"], 1)
        self.assertEqual(countries[0]["missing_annual_periods_within_span"], "2021")
        self.assertEqual(countries[0]["observed_period_count"], 2)
        self.assertEqual(summaries[0]["period_format"], "annual")

    def test_monthly_series_does_not_assume_monthly_completeness(self):
        frame = pd.DataFrame([
            {"iso3": "GHA", "country_name": "Ghana", "indicator_code": "TEST", "observation_date": "2020-12"},
            {"iso3": "GHA", "country_name": "Ghana", "indicator_code": "TEST", "observation_date": "2022-12"},
        ])
        countries, summaries = profile_dataset(frame, "test", {"GHA": "Ghana"})
        self.assertEqual(countries[0]["annual_gap_count"], 0)
        self.assertEqual(countries[0]["missing_annual_periods_within_span"], "")
        self.assertEqual(summaries[0]["period_format"], "year-month / mixed")

    def test_unknown_country_code_is_flagged_not_removed(self):
        frame = pd.DataFrame([
            {"iso3": "ZZZ", "country_name": "Unknown", "indicator_code": "TEST", "observation_date": "2024"},
        ])
        countries, _ = profile_dataset(frame, "test", {"GHA": "Ghana"})
        self.assertFalse(countries[0]["in_world_bank_registry"])
        self.assertEqual(countries[0]["iso3"], "ZZZ")


if __name__ == "__main__":
    unittest.main()
