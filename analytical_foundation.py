"""Build a conservative analytical metadata layer from Phase 2 observations.

This script does not impute, aggregate, resample, merge or modify source datasets.
It profiles observed metadata and checks it against the curated indicator registry.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from utils.indicator_catalog import INDICATOR_CATALOG, GLOBAL_ANALYTICAL_GUARDRAILS

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data" / "processed"
DATASETS = {
    "inflation": DATA_DIR / "indicator_observations.csv",
    "food_security": DATA_DIR / "food_security_observations.csv",
    "displacement": DATA_DIR / "displacement_observations.csv",
}
OUTPUT_CATALOG = DATA_DIR / "phase4_indicator_catalog.csv"
OUTPUT_PROFILE = DATA_DIR / "phase4_observation_profile.csv"
OUTPUT_REPORT = DATA_DIR / "phase4_analytical_readiness.json"

REQUIRED_COLUMNS = {
    "iso3", "indicator_code", "indicator_name", "value", "unit",
    "observation_date", "source", "source_url", "retrieved_at_utc",
}


def build_indicator_catalog() -> pd.DataFrame:
    rows = []
    for code, definition in sorted(INDICATOR_CATALOG.items()):
        rows.append({"indicator_code": code, **definition})
    return pd.DataFrame(rows)


def profile_observations(frame: pd.DataFrame, dataset_name: str) -> dict:
    missing = sorted(REQUIRED_COLUMNS.difference(frame.columns))
    if missing:
        raise ValueError(f"{dataset_name} missing required columns: {missing}")
    data = frame.copy()
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    periods = data["observation_date"].astype("string").dropna()
    period_types = sorted({
        "annual" if len(str(period)) == 4 else "year-month"
        for period in periods
    })
    retrievals = pd.to_datetime(data["retrieved_at_utc"], errors="coerce", utc=True)
    return {
        "dataset": dataset_name,
        "observation_count": int(len(data)),
        "country_count": int(data["iso3"].nunique(dropna=True)),
        "indicator_count": int(data["indicator_code"].nunique(dropna=True)),
        "indicator_codes": sorted(data["indicator_code"].dropna().astype(str).unique().tolist()),
        "period_types_observed": ", ".join(period_types),
        "first_observation_period": str(periods.min()) if not periods.empty else "",
        "latest_observation_period": str(periods.max()) if not periods.empty else "",
        "unit_values": ", ".join(sorted(data["unit"].dropna().astype(str).unique().tolist())),
        "source_values": ", ".join(sorted(data["source"].dropna().astype(str).unique().tolist())),
        "source_url_count": int(data["source_url"].nunique(dropna=True)),
        "retrieval_timestamp_count": int(retrievals.nunique(dropna=True)),
        "earliest_retrieval_utc": (
            retrievals.min().isoformat() if retrievals.notna().any() else ""
        ),
        "latest_retrieval_utc": (
            retrievals.max().isoformat() if retrievals.notna().any() else ""
        ),
        "numeric_value_count": int(data["value"].notna().sum()),
        "minimum_observed_value": (
            float(data["value"].min()) if data["value"].notna().any() else None
        ),
        "maximum_observed_value": (
            float(data["value"].max()) if data["value"].notna().any() else None
        ),
    }


def build_readiness_report(catalog: pd.DataFrame, profiles: list[dict], missing_files: list[str]) -> dict:
    observed_codes = sorted({
        code for profile in profiles for code in profile["indicator_codes"]
    })
    registered_codes = set(catalog["indicator_code"])
    unknown_codes = sorted(set(observed_codes) - registered_codes)
    unused_codes = sorted(registered_codes - set(observed_codes))

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "stage": "Phase 4 - analytical metadata foundation",
        "source_data_modified": False,
        "missing_dataset_files": missing_files,
        "observed_indicator_count": len(observed_codes),
        "registered_indicator_count": len(registered_codes),
        "unregistered_observed_indicators": unknown_codes,
        "registered_indicators_without_observations": unused_codes,
        "dataset_profiles": profiles,
        "readiness_assessment": {
            "metadata_catalog": "READY_FOR_REVIEW" if not unknown_codes else "REVIEW_REQUIRED",
            "frequency_harmonization": "NOT_READY",
            "cross_domain_aggregation": "NOT_READY",
            "composite_risk_scoring": "NOT_AUTHORIZED",
            "forecasting": "NOT_AUTHORIZED",
        },
        "blocking_reasons": [
            "Economic and food-security indicators are annual, while displacement periods are source-reported and may be irregular.",
            "Displacement population categories have not been established as mutually exclusive; IDMC and UNHCR IDP series must remain separate.",
            "The current data foundation does not yet include conflict-event observations.",
            "Publication lags, reference-period semantics and country-level coverage need further source-specific review.",
            "No target crisis outcome or validated historical evaluation design has been defined.",
        ],
        "analytical_guardrails": GLOBAL_ANALYTICAL_GUARDRAILS,
    }


def run_analytical_foundation() -> dict:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    catalog = build_indicator_catalog()
    profiles = []
    missing_files = []

    for dataset_name, path in DATASETS.items():
        if not path.exists():
            missing_files.append(path.name)
            continue
        frame = pd.read_csv(
            path,
            dtype={"iso3": "string", "observation_date": "string"},
        )
        profiles.append(profile_observations(frame, dataset_name))

    catalog.to_csv(OUTPUT_CATALOG, index=False, encoding="utf-8")
    pd.DataFrame(profiles).to_csv(OUTPUT_PROFILE, index=False, encoding="utf-8")
    report = build_readiness_report(catalog, profiles, missing_files)
    OUTPUT_REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(json.dumps({
        "indicator_catalog_file": str(OUTPUT_CATALOG),
        "observation_profile_file": str(OUTPUT_PROFILE),
        "readiness_report_file": str(OUTPUT_REPORT),
        "registered_indicators": len(catalog),
        "observed_indicators": report["observed_indicator_count"],
        "unregistered_observed_indicators": report["unregistered_observed_indicators"],
        "missing_dataset_files": missing_files,
        "composite_risk_scoring": report["readiness_assessment"]["composite_risk_scoring"],
    }, indent=2))
    return report


if __name__ == "__main__":
    run_analytical_foundation()
