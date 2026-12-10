"""Unit tests for Phase 3 data-quality checks."""

import unittest
import pandas as pd

from utils.data_quality import audit_frame


def valid_frame():
    return pd.DataFrame([{
        "country_name": "Ghana",
        "iso3": "GHA",
        "indicator_code": "TEST.1",
        "indicator_name": "Test percentage",
        "value": 12.5,
        "unit": "percent",
        "observation_date": "2024",
        "source": "Test source",
        "source_url": "https://example.org/data",
        "retrieved_at_utc": "2026-12-10T22:00:00+00:00",
    }])


class DataQualityTests(unittest.TestCase):
    def test_valid_observation_passes(self):
        result = audit_frame(valid_frame(), "test")
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["row_count"], 1)

    def test_duplicate_keys_fail(self):
        frame = pd.concat([valid_frame(), valid_frame()], ignore_index=True)
        result = audit_frame(frame, "test")
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("duplicate_observation_key", [x["code"] for x in result["issues"]])

    def test_invalid_month_fails(self):
        frame = valid_frame()
        frame.loc[0, "observation_date"] = "2024-13"
        result = audit_frame(frame, "test")
        self.assertIn("invalid_observation_period", [x["code"] for x in result["issues"]])

    def test_food_insecurity_above_100_fails(self):
        frame = valid_frame()
        frame.loc[0, "indicator_code"] = "SN.ITK.MSFI.ZS"
        frame.loc[0, "value"] = 101
        result = audit_frame(frame, "test")
        self.assertIn("indicator_value_out_of_range", [x["code"] for x in result["issues"]])

    def test_inflation_can_be_negative_or_above_100(self):
        frame = valid_frame()
        frame.loc[0, "indicator_code"] = "FP.CPI.TOTL.ZG"
        frame.loc[0, "value"] = -2.5
        result = audit_frame(frame, "test")
        self.assertEqual(result["status"], "PASS")

        frame.loc[0, "value"] = 125.0
        result = audit_frame(frame, "test")
        self.assertEqual(result["status"], "PASS")

    def test_negative_population_count_fails(self):
        frame = valid_frame()
        frame.loc[0, "unit"] = "persons"
        frame.loc[0, "value"] = -1
        result = audit_frame(frame, "test")
        self.assertIn("negative_population_value", [x["code"] for x in result["issues"]])

    def test_mixed_frequency_warns(self):
        frame = pd.concat([valid_frame(), valid_frame()], ignore_index=True)
        frame.loc[1, "observation_date"] = "2024-01"
        result = audit_frame(frame, "test")
        self.assertEqual(result["status"], "WARN")
        self.assertIn("mixed_period_frequency", [x["code"] for x in result["issues"]])


if __name__ == "__main__":
    unittest.main()
