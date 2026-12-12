"""Temporal integrity diagnostics that preserve source observations.

The module reports reference-period age, retrieval age, annual gaps and
conservative within-country inflation review candidates. It never imputes, resamples, deletes or
rewrites source observations.
"""
from __future__ import annotations

import calendar
from datetime import date, datetime, timezone

import pandas as pd

from utils.indicator_catalog import INDICATOR_CATALOG

REQUIRED_COLUMNS = {
    "iso3", "indicator_code", "value", "observation_date",
    "retrieved_at_utc", "source", "source_url", "unit",
}
PERIOD_PATTERN = r"^\d{4}(?:-(?:0[1-9]|1[0-2]))?$"


def _period_end(value: str) -> date:
    if len(value) == 4:
        return date(int(value), 12, 31)
    year, month = map(int, value.split("-"))
    return date(year, month, calendar.monthrange(year, month)[1])


def _frequency(periods: pd.Series) -> str:
    values = periods.dropna().astype(str)
    if values.empty:
        return "unknown"
    lengths = set(values.str.len())
    if lengths == {4}:
        return "annual"
    if lengths == {7}:
        return "year-month"
    return "mixed_or_invalid"


def _inflation_mad_candidates(group: pd.DataFrame) -> pd.Series:
    """Flag unusual values within one country's own inflation history."""
    flags = pd.Series(False, index=group.index)
    numeric = pd.to_numeric(group["value"], errors="coerce")
    valid = numeric.dropna()
    if len(valid) < 5:
        return flags
    median = valid.median()
    mad = (valid - median).abs().median()
    if mad == 0 or pd.isna(mad):
        return flags
    modified_z = 0.6745 * (numeric - median) / mad
    return modified_z.abs().gt(3.5).fillna(False)


def audit_temporal_frame(
    frame: pd.DataFrame,
    dataset_name: str,
    as_of: datetime | None = None,
) -> tuple[list[dict], list[dict], list[dict]]:
    """Return country-indicator integrity, indicator freshness and outlier rows."""
    missing = sorted(REQUIRED_COLUMNS - set(frame.columns))
    if missing:
        raise ValueError(f"{dataset_name} missing required columns: {missing}")

    now = as_of or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("as_of must be timezone-aware.")
    now = now.astimezone(timezone.utc)
    data = frame.copy()
    data["iso3"] = data["iso3"].astype("string").str.strip().str.upper()
    data["indicator_code"] = data["indicator_code"].astype("string").str.strip()
    data["observation_date"] = data["observation_date"].astype("string").str.strip()
    data["value_numeric"] = pd.to_numeric(data["value"], errors="coerce")
    valid_period = data["observation_date"].str.fullmatch(PERIOD_PATTERN, na=False)
    data["period_valid"] = valid_period
    data["retrieved_dt"] = pd.to_datetime(
        data["retrieved_at_utc"], errors="coerce", utc=True
    )
    data["statistical_review_candidate"] = False
    # Do not pool countries or compare absolute displacement counts.
    inflation = data.loc[data["indicator_code"].eq("FP.CPI.TOTL.ZG")]
    for _, indices in inflation.groupby("iso3", dropna=False).groups.items():
        group = data.loc[indices]
        annual = group.loc[
            group["period_valid"]
            & group["observation_date"].str.fullmatch(r"\d{4}", na=False)
        ]
        if len(annual):
            data.loc[annual.index, "statistical_review_candidate"] = (
                _inflation_mad_candidates(annual)
            )

    country_indicator_rows = []
    for (indicator, iso3), group in data.groupby(
        ["indicator_code", "iso3"], dropna=False, sort=True
    ):
        valid = group.loc[group["period_valid"]].copy()
        periods = sorted(valid["observation_date"].dropna().astype(str).unique())
        frequency = _frequency(valid["observation_date"])
        annual_gaps = []
        if frequency == "annual" and periods:
            years = [int(item) for item in periods]
            annual_gaps = sorted(set(range(min(years), max(years) + 1)) - set(years))
        latest_period = periods[-1] if periods else ""
        latest_period_rows = group.loc[
            group["observation_date"].astype(str).eq(latest_period)
        ] if latest_period else group.iloc[0:0]
        retrievals = latest_period_rows["retrieved_dt"].dropna()
        latest_retrieval = retrievals.max() if not retrievals.empty else pd.NaT
        latest_end = _period_end(latest_period) if latest_period else None
        reference_age = (now.date() - latest_end).days if latest_end else None
        retrieval_age = (
            (now - latest_retrieval.to_pydatetime()).total_seconds() / 86400
            if pd.notna(latest_retrieval) else None
        )
        catalog = INDICATOR_CATALOG.get(str(indicator), {})
        country_indicator_rows.append({
            "dataset": dataset_name,
            "iso3": str(iso3) if pd.notna(iso3) else "",
            "indicator_code": str(indicator),
            "expected_frequency": catalog.get("expected_frequency", "unregistered"),
            "observed_frequency": frequency,
            "observation_count": int(len(group)),
            "valid_period_count": int(len(periods)),
            "first_observation_period": periods[0] if periods else "",
            "latest_observation_period": latest_period,
            "annual_gap_count_within_observed_span": len(annual_gaps),
            "missing_annual_periods": ",".join(map(str, annual_gaps)),
            "latest_reference_period_end_proxy": latest_end.isoformat() if latest_end else "",
            "reference_period_age_days_proxy": reference_age,
            "latest_retrieval_utc": latest_retrieval.isoformat() if pd.notna(latest_retrieval) else "",
            "retrieval_age_days": round(retrieval_age, 2) if retrieval_age is not None else None,
            "invalid_period_rows": int((~group["period_valid"]).sum()),
            "invalid_numeric_rows": int(group["value_numeric"].isna().sum()),
            "statistical_review_candidate_count": int(group["statistical_review_candidate"].sum()),
            "temporal_interpretation": catalog.get(
                "temporal_semantics", "No curated temporal interpretation."
            ),
        })

    freshness_rows = []
    for indicator, group in data.groupby("indicator_code", dropna=False, sort=True):
        valid = group.loc[group["period_valid"]]
        periods = sorted(valid["observation_date"].dropna().astype(str).unique())
        latest_period = periods[-1] if periods else ""
        latest_period_rows = group.loc[
            group["observation_date"].astype(str).eq(latest_period)
        ] if latest_period else group.iloc[0:0]
        retrievals = latest_period_rows["retrieved_dt"].dropna()
        latest_retrieval = retrievals.max() if not retrievals.empty else pd.NaT
        period_end = _period_end(latest_period) if latest_period else None
        retrieval_age = (
            (now - latest_retrieval.to_pydatetime()).total_seconds() / 86400
            if pd.notna(latest_retrieval) else None
        )
        lag_proxy = (
            (latest_retrieval.date() - period_end).days
            if pd.notna(latest_retrieval) and period_end else None
        )
        catalog = INDICATOR_CATALOG.get(str(indicator), {})
        freshness_rows.append({
            "dataset": dataset_name,
            "indicator_code": str(indicator),
            "expected_frequency": catalog.get("expected_frequency", "unregistered"),
            "observed_frequency": _frequency(valid["observation_date"]),
            "country_count": int(group["iso3"].nunique(dropna=True)),
            "observation_count": int(len(group)),
            "latest_observation_period": latest_period,
            "reference_period_end_proxy": period_end.isoformat() if period_end else "",
            "latest_retrieval_utc": latest_retrieval.isoformat() if pd.notna(latest_retrieval) else "",
            "retrieval_age_days": round(retrieval_age, 2) if retrieval_age is not None else None,
            "publication_lag_days_proxy": lag_proxy,
            "lag_interpretation": (
                "Approximation from period end to retrieval; not provider publication date."
            ),
            "source_values": " | ".join(sorted(group["source"].dropna().astype(str).unique())),
            "source_url_values": " | ".join(sorted(group["source_url"].dropna().astype(str).unique())),
        })

    outlier_rows = data.loc[data["statistical_review_candidate"]].copy()
    outlier_records = []
    for _, row in outlier_rows.iterrows():
        outlier_records.append({
            "dataset": dataset_name,
            "iso3": str(row["iso3"]),
            "indicator_code": str(row["indicator_code"]),
            "observation_date": str(row["observation_date"]),
            "value": row["value_numeric"],
            "unit": str(row["unit"]),
            "outlier_method": "within-country modified MAD z-score on annual inflation history; minimum 5 observations; threshold 3.5",
            "review_reason": "Unusual relative to this country’s observed inflation history; may be a genuine crisis and is not invalid by itself.",
            "review_status": "REVIEW_CANDIDATE_NOT_INVALID",
        })
    return country_indicator_rows, freshness_rows, outlier_records
