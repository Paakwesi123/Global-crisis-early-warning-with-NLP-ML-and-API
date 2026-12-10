"""Non-destructive quality audit for normalized crisis indicator datasets.

The audit reports defects and coverage characteristics without changing source CSVs.
It deliberately distinguishes hard validation failures from review warnings.
"""

from __future__ import annotations

import math
import re
import pandas as pd

REQUIRED_COLUMNS = {
    "country_name", "iso3", "indicator_code", "indicator_name", "value",
    "unit", "observation_date", "source", "source_url", "retrieved_at_utc",
}
KEY_COLUMNS = ["iso3", "indicator_code", "observation_date"]
PERIOD_PATTERN = re.compile(r"^\d{4}(?:-(?:0[1-9]|1[0-2]))?$")
ISO3_PATTERN = re.compile(r"^[A-Z]{3}$")

# Bounds are defined by indicator semantics, not by the storage unit alone.
# Inflation is a rate of change: negative deflation and values above 100% are valid.
BOUNDED_PERCENT_INDICATORS = {"SN.ITK.MSFI.ZS": (0.0, 100.0)}


def _issue(code, severity, count, message, examples=None):
    item = {
        "code": code,
        "severity": severity,
        "count": int(count),
        "message": message,
    }
    if examples:
        item["examples"] = examples[:5]
    return item


def audit_frame(frame: pd.DataFrame, dataset_name: str) -> dict:
    """Return a JSON-safe quality report for one normalized dataset."""
    issues = []
    missing_columns = sorted(REQUIRED_COLUMNS.difference(frame.columns))
    if missing_columns:
        issues.append(_issue(
            "missing_required_columns", "FAIL", len(missing_columns),
            "Required schema columns are absent.", missing_columns,
        ))
        return {
            "dataset": dataset_name,
            "status": "FAIL",
            "row_count": int(len(frame)),
            "country_count": 0,
            "indicator_count": 0,
            "period_start": None,
            "period_end": None,
            "frequency_types": [],
            "issues": issues,
        }

    data = frame.copy()
    row_count = len(data)
    if row_count == 0:
        issues.append(_issue("empty_dataset", "FAIL", 1, "Dataset contains no observations."))

    text_columns = [
        "country_name", "iso3", "indicator_code", "indicator_name",
        "unit", "observation_date", "source", "source_url", "retrieved_at_utc",
    ]
    for column in text_columns:
        data[column] = data[column].astype("string").str.strip()
        blank = data[column].isna() | data[column].eq("")
        if blank.any():
            issues.append(_issue(
                f"blank_{column}", "FAIL", int(blank.sum()),
                f"{column} contains blank or missing values.",
            ))

    iso3 = data["iso3"].str.upper()
    bad_iso3 = ~iso3.str.fullmatch(ISO3_PATTERN, na=False)
    if bad_iso3.any():
        issues.append(_issue(
            "invalid_iso3_format", "FAIL", int(bad_iso3.sum()),
            "Country identifiers must be three uppercase ISO-style letters.",
            data.loc[bad_iso3, "iso3"].dropna().astype(str).unique().tolist(),
        ))

    values = pd.to_numeric(data["value"], errors="coerce")
    bad_numeric = values.isna() | ~values.map(lambda x: math.isfinite(x) if pd.notna(x) else False)
    if bad_numeric.any():
        issues.append(_issue(
            "invalid_numeric_value", "FAIL", int(bad_numeric.sum()),
            "Values must be finite numeric observations.",
        ))

    periods = data["observation_date"].astype("string")
    valid_period = periods.str.fullmatch(PERIOD_PATTERN, na=False)
    if (~valid_period).any():
        issues.append(_issue(
            "invalid_observation_period", "FAIL", int((~valid_period).sum()),
            "Periods must use YYYY or YYYY-MM with a valid month.",
            periods[~valid_period].dropna().unique().tolist(),
        ))

    duplicate_mask = data.duplicated(KEY_COLUMNS, keep=False)
    if duplicate_mask.any():
        duplicate_examples = (
            data.loc[duplicate_mask, KEY_COLUMNS]
            .head(5).astype(str).to_dict("records")
        )
        issues.append(_issue(
            "duplicate_observation_key", "FAIL", int(duplicate_mask.sum()),
            "Country-indicator-period keys are not unique.",
            duplicate_examples,
        ))

    bad_url = ~data["source_url"].str.match(r"^https?://", case=False, na=False)
    if bad_url.any():
        issues.append(_issue(
            "invalid_source_url", "FAIL", int(bad_url.sum()),
            "Source references must be absolute HTTP(S) URLs.",
        ))

    retrieved = pd.to_datetime(data["retrieved_at_utc"], errors="coerce", utc=True)
    bad_timestamp = retrieved.isna()
    if bad_timestamp.any():
        issues.append(_issue(
            "invalid_retrieval_timestamp", "FAIL", int(bad_timestamp.sum()),
            "Retrieval timestamps must be parseable UTC timestamps.",
        ))

    # Apply numeric bounds only where the indicator definition warrants them.
    # A unit label such as "percent" is not sufficient: inflation can be
    # negative during deflation and can exceed 100% during hyperinflation.
    for indicator_code, (lower_bound, upper_bound) in BOUNDED_PERCENT_INDICATORS.items():
        indicator_rows = data["indicator_code"].eq(indicator_code)
        outside_bounds = indicator_rows & (
            (values < lower_bound) | (values > upper_bound)
        )
        if outside_bounds.any():
            issues.append(_issue(
                "indicator_value_out_of_range", "FAIL", int(outside_bounds.sum()),
                f"{indicator_code} values must fall between {lower_bound:g} and {upper_bound:g}.",
                data.loc[outside_bounds, ["iso3", "observation_date", "value"]]
                .head(5).astype(str).to_dict("records"),
            ))
    normalized_units = data["unit"].astype("string").str.strip().str.lower()
    person_rows = normalized_units.isin(["persons", "person", "people"])
    negative_people = person_rows & (values < 0)
    if negative_people.any():
        issues.append(_issue(
            "negative_population_value", "FAIL", int(negative_people.sum()),
            "Population counts cannot be negative.",
        ))

    for column, code in [
        ("unit", "inconsistent_unit_per_indicator"),
        ("indicator_name", "inconsistent_name_per_indicator"),
        ("source", "inconsistent_source_per_indicator"),
    ]:
        counts = data.groupby("indicator_code", dropna=False)[column].nunique(dropna=True)
        affected = counts[counts > 1]
        if not affected.empty:
            issues.append(_issue(
                code, "WARN", len(affected),
                f"Some indicator codes map to multiple {column} values.",
                affected.index.astype(str).tolist(),
            ))

    name_counts = data.groupby("iso3", dropna=False)["country_name"].nunique(dropna=True)
    changed_names = name_counts[name_counts > 1]
    if not changed_names.empty:
        issues.append(_issue(
            "country_name_variants", "WARN", len(changed_names),
            "Some ISO3 identifiers map to multiple country-name strings.",
            changed_names.index.astype(str).tolist(),
        ))

    frequencies = set()
    for period in periods[valid_period].dropna():
        frequencies.add("monthly" if len(str(period)) == 7 else "annual")
    if len(frequencies) > 1:
        issues.append(_issue(
            "mixed_period_frequency", "WARN", len(frequencies),
            "Dataset contains both annual and monthly observations; keep analyses frequency-aware.",
            sorted(frequencies),
        ))

    # Report missing periods as coverage gaps, never as zero-valued observations.
    valid_data = data.loc[valid_period & ~bad_numeric].copy()
    period_start = str(periods[valid_period].min()) if valid_period.any() else None
    period_end = str(periods[valid_period].max()) if valid_period.any() else None
    expected_periods = {}
    for indicator, group in valid_data.groupby("indicator_code"):
        distinct = sorted(group["observation_date"].dropna().astype(str).unique().tolist())
        expected_periods[str(indicator)] = {
            "observed_period_count": len(distinct),
            "first_period": distinct[0] if distinct else None,
            "last_period": distinct[-1] if distinct else None,
        }

    fail_count = sum(issue["severity"] == "FAIL" for issue in issues)
    warn_count = sum(issue["severity"] == "WARN" for issue in issues)
    status = "FAIL" if fail_count else ("WARN" if warn_count else "PASS")

    return {
        "dataset": dataset_name,
        "status": status,
        "row_count": int(row_count),
        "country_count": int(data["iso3"].nunique(dropna=True)),
        "indicator_count": int(data["indicator_code"].nunique(dropna=True)),
        "period_start": period_start,
        "period_end": period_end,
        "frequency_types": sorted(frequencies),
        "indicator_coverage": expected_periods,
        "issues": issues,
    }
