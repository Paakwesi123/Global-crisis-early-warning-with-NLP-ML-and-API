"""Tests for the Phase 4 analytical metadata foundation."""

import unittest
import pandas as pd

from analytical_foundation import (
    build_indicator_catalog,
    build_readiness_report,
    profile_observations,
)


def sample_frame():
    return pd.DataFrame([{
        "iso3": "GHA",
        "indicator_code": "FP.CPI.TOTL.ZG",
        "indicator_name": "Inflation, consumer prices (annual %)",
        "value": 22.1,
        "unit": "percent",
        "observation_date": "2024",
        "source": "World Bank",
        "source_url": "https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG",
        "retrieved_at_utc": "2026-12-10T22:00:00+00:00",
    }])


class AnalyticalFoundationTests(unittest.TestCase):
    def test_catalog_contains_all_eight_ingested_indicators(self):
        catalog = build_indicator_catalog()
        self.assertEqual(len(catalog), 8)
        self.assertIn("UNHCR_IDP_IDMC", set(catalog["indicator_code"]))

    def test_profile_preserves_annual_frequency_and_counts(self):
        profile = profile_observations(sample_frame(), "inflation")
        self.assertEqual(profile["observation_count"], 1)
        self.assertEqual(profile["country_count"], 1)
        self.assertEqual(profile["period_types_observed"], "annual")
        self.assertEqual(profile["minimum_observed_value"], 22.1)

    def test_unregistered_indicator_is_flagged(self):
        catalog = build_indicator_catalog()
        report = build_readiness_report(catalog, [{
            "indicator_codes": ["UNKNOWN.1"],
        }], [])
        self.assertEqual(report["unregistered_observed_indicators"], ["UNKNOWN.1"])
        self.assertEqual(
            report["readiness_assessment"]["composite_risk_scoring"],
            "NOT_AUTHORIZED",
        )

    def test_idmc_and_unhcr_idp_are_explicitly_separate(self):
        catalog = build_indicator_catalog().set_index("indicator_code")
        self.assertIn("IDMC", catalog.loc["UNHCR_IDP_IDMC", "aggregation_policy"])
        self.assertIn("UNHCR", catalog.loc["UNHCR_IDP_UNHCR", "aggregation_policy"])


if __name__ == "__main__":
    unittest.main()
