"""Tests for Phase 5 temporal integrity diagnostics."""
import unittest
from datetime import datetime, timezone

import pandas as pd

from utils.temporal_validation import audit_temporal_frame


def frame(rows=None):
    base = {
        "iso3": "GHA",
        "indicator_code": "FP.CPI.TOTL.ZG",
        "value": 10.0,
        "observation_date": "2022",
        "retrieved_at_utc": "2026-12-10T12:00:00+00:00",
        "source": "World Bank",
        "source_url": "https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG",
        "unit": "percent",
    }
    return pd.DataFrame(rows or [base])


class TemporalValidationTests(unittest.TestCase):
    def setUp(self):
        self.as_of = datetime(2026, 12, 12, tzinfo=timezone.utc)

    def test_annual_gap_is_reported_without_imputation(self):
        data = frame([
            {**frame().iloc[0].to_dict(), "observation_date": "2020"},
            {**frame().iloc[0].to_dict(), "observation_date": "2022"},
        ])
        profiles, _, _ = audit_temporal_frame(data, "inflation", self.as_of)
        self.assertEqual(profiles[0]["missing_annual_periods"], "2021")
        self.assertEqual(profiles[0]["observation_count"], 2)

    def test_irregular_monthly_periods_do_not_create_gap_claims(self):
        base = frame().iloc[0].to_dict()
        data = frame([
            {**base, "indicator_code": "UNHCR_ASY", "observation_date": "2024-01"},
            {**base, "indicator_code": "UNHCR_ASY", "observation_date": "2024-06"},
        ])
        profiles, _, _ = audit_temporal_frame(data, "displacement", self.as_of)
        self.assertEqual(profiles[0]["observed_frequency"], "year-month")
        self.assertEqual(profiles[0]["annual_gap_count_within_observed_span"], 0)
        self.assertEqual(profiles[0]["missing_annual_periods"], "")

    def test_retrieval_age_is_distinct_from_reference_period_age(self):
        _, freshness, _ = audit_temporal_frame(frame(), "inflation", self.as_of)
        self.assertGreater(freshness[0]["retrieval_age_days"], 0)
        self.assertEqual(freshness[0]["latest_observation_period"], "2022")
        self.assertIsNotNone(freshness[0]["publication_lag_days_proxy"])

    def test_invalid_period_is_counted_not_repaired(self):
        data = frame()
        data.loc[0, "observation_date"] = "2024-13"
        profiles, _, _ = audit_temporal_frame(data, "inflation", self.as_of)
        self.assertEqual(profiles[0]["invalid_period_rows"], 1)
        self.assertEqual(profiles[0]["valid_period_count"], 0)

    def test_extreme_value_is_review_candidate_not_invalid(self):
        base = frame().iloc[0].to_dict()
        rows = [
            {**base, "iso3": f"C{i:02d}", "value": value}
            for i, value in enumerate([1, 2, 3, 4, 5, 6, 557.2])
        ]
        _, _, outliers = audit_temporal_frame(frame(rows), "inflation", self.as_of)
        self.assertTrue(any(row["value"] == 557.2 for row in outliers))
        self.assertTrue(all(row["review_status"] == "REVIEW_CANDIDATE_NOT_INVALID" for row in outliers))

    def test_missing_required_column_fails_clearly(self):
        with self.assertRaisesRegex(ValueError, "missing required columns"):
            audit_temporal_frame(frame().drop(columns=["source_url"]), "inflation", self.as_of)

    def test_naive_as_of_timestamp_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            audit_temporal_frame(frame(), "inflation", datetime(2026, 12, 12))


if __name__ == "__main__":
    unittest.main()
