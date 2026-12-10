"""Data-quality checks for annual and monthly indicator observations."""

import math
import re
import pandas as pd

REQUIRED_COLUMNS = [
    "country_name", "iso3", "indicator_code", "indicator_name",
    "value", "unit", "observation_date", "source",
    "source_url", "retrieved_at_utc",
]


def validate_observations(frame):
    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")

    clean = frame.copy()
    clean["iso3"] = clean["iso3"].astype(str).str.upper().str.strip()
    invalid_codes = ~clean["iso3"].str.fullmatch(r"[A-Z]{3}")
    if invalid_codes.any():
        examples = clean.loc[invalid_codes, "iso3"].head(5).tolist()
        raise ValueError(f"Invalid ISO3 country codes found: {examples}")

    clean["value"] = pd.to_numeric(clean["value"], errors="coerce")
    if clean["value"].isna().any():
        raise ValueError("Observation values contain null or non-numeric values.")
    if not clean["value"].map(math.isfinite).all():
        raise ValueError("Observation values contain non-finite numbers.")

    clean["observation_date"] = clean["observation_date"].astype(str).str.strip()
    valid_periods = clean["observation_date"].map(
        lambda value: bool(re.fullmatch(r"\d{4}(?:-\d{2})?", value))
    )
    if not valid_periods.all():
        examples = clean.loc[~valid_periods, "observation_date"].head(5).tolist()
        raise ValueError(f"Invalid observation periods; expected YYYY or YYYY-MM: {examples}")

    monthly = clean["observation_date"].str.fullmatch(r"\d{4}-\d{2}")
    months = clean.loc[monthly, "observation_date"].str[-2:].astype(int)
    if not months.between(1, 12).all():
        raise ValueError("Monthly observation periods contain invalid month values.")

    key = ["iso3", "indicator_code", "observation_date"]
    duplicates = clean.duplicated(key, keep=False)
    if duplicates.any():
        examples = clean.loc[duplicates, key].head(5).to_dict("records")
        raise ValueError(f"Duplicate country-indicator-period records: {examples}")

    return clean.sort_values(
        ["iso3", "indicator_code", "observation_date"]
    ).reset_index(drop=True)
