"""Country/indicator coverage profiling without imputing missing observations."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data" / "processed"
DATASETS = {
    "inflation": DATA_DIR / "indicator_observations.csv",
    "food_security": DATA_DIR / "food_security_observations.csv",
    "displacement": DATA_DIR / "displacement_observations.csv",
}
WORLD_BANK_COUNTRIES_URL = "https://api.worldbank.org/v2/country"


def fetch_world_bank_country_registry(session=None):
    """Fetch the World Bank's country/economy ISO3 registry (not aggregates)."""
    session = session or requests.Session()
    response = session.get(
        WORLD_BANK_COUNTRIES_URL,
        params={"format": "json", "per_page": 400},
        timeout=(10, 45),
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list) or len(payload) < 2 or not payload[1]:
        raise ValueError("World Bank country registry returned an unexpected response.")
    registry = {}
    for item in payload[1]:
        iso3 = str(item.get("id") or item.get("iso3Code") or "").strip().upper()
        region = item.get("region") or {}
        if (
            len(iso3) == 3 and iso3.isalpha()
            and str(region.get("id", "")).upper() != "NA"
            and str(region.get("value", "")).strip().lower() != "aggregates"
        ):
            registry[iso3] = item.get("name") or iso3
    if not registry:
        raise ValueError("World Bank country registry contained no usable country codes.")
    return registry


def profile_dataset(frame: pd.DataFrame, dataset_name: str, registry: dict):
    """Create per-country/indicator coverage rows and indicator summaries."""
    required = {"iso3", "indicator_code", "observation_date"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"{dataset_name} is missing columns: {sorted(missing)}")

    data = frame.copy()
    data["iso3"] = data["iso3"].astype("string").str.strip().str.upper()
    data["indicator_code"] = data["indicator_code"].astype("string").str.strip()
    data["observation_date"] = data["observation_date"].astype("string").str.strip()
    data = data.dropna(subset=["iso3", "indicator_code", "observation_date"])

    country_rows = []
    summary_rows = []
    for indicator, group in data.groupby("indicator_code", sort=True):
        periods = sorted(group["observation_date"].unique().tolist())
        is_annual = bool(periods) and all(
            len(period) == 4 and period.isdigit() for period in periods
        )
        for iso3, country_group in group.groupby("iso3", sort=True):
            observed = sorted(country_group["observation_date"].unique().tolist())
            gaps = []
            if is_annual and observed:
                years = [int(period) for period in observed]
                gaps = sorted(set(range(min(years), max(years) + 1)) - set(years))
            country_rows.append({
                "dataset": dataset_name,
                "indicator_code": str(indicator),
                "iso3": str(iso3),
                "country_name": (
                    str(country_group["country_name"].dropna().iloc[0])
                    if "country_name" in country_group and country_group["country_name"].notna().any()
                    else ""
                ),
                "in_world_bank_registry": str(iso3) in registry,
                "observed_period_count": len(observed),
                "first_observation": observed[0] if observed else "",
                "latest_observation": observed[-1] if observed else "",
                "missing_annual_periods_within_span": ",".join(map(str, gaps)),
                "annual_gap_count": len(gaps),
            })
        summary_rows.append({
            "dataset": dataset_name,
            "indicator_code": str(indicator),
            "country_count": int(group["iso3"].nunique()),
            "observation_count": int(len(group)),
            "distinct_period_count": len(periods),
            "first_period": periods[0] if periods else "",
            "latest_period": periods[-1] if periods else "",
            "period_format": "annual" if is_annual else "year-month / mixed",
            "countries_in_world_bank_registry": int(
                group["iso3"].nunique() - sum(
                    iso3 not in registry for iso3 in group["iso3"].unique()
                )
            ),
            "country_codes_not_in_world_bank_registry": ",".join(
                sorted(iso3 for iso3 in group["iso3"].unique() if iso3 not in registry)
            ),
        })
    return country_rows, summary_rows


def run_coverage_analysis():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    registry = fetch_world_bank_country_registry()
    all_country_rows, all_summary_rows = [], []
    missing_files = []
    for name, path in DATASETS.items():
        if not path.exists():
            missing_files.append(path.name)
            continue
        frame = pd.read_csv(path, dtype={"iso3": "string", "observation_date": "string"})
        country_rows, summary_rows = profile_dataset(frame, name, registry)
        all_country_rows.extend(country_rows)
        all_summary_rows.extend(summary_rows)

    country_path = DATA_DIR / "phase3_country_coverage.csv"
    summary_path = DATA_DIR / "phase3_indicator_coverage.csv"
    registry_report_path = DATA_DIR / "phase3_country_code_audit.json"
    pd.DataFrame(all_country_rows).to_csv(country_path, index=False)
    pd.DataFrame(all_summary_rows).to_csv(summary_path, index=False)

    observed_codes = sorted({row["iso3"] for row in all_country_rows})
    unknown_codes = sorted(code for code in observed_codes if code not in registry)
    registry_report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "registry_source": WORLD_BANK_COUNTRIES_URL,
        "registry_country_economy_count": len(registry),
        "observed_distinct_iso3_count": len(observed_codes),
        "codes_not_found_in_world_bank_registry": unknown_codes,
        "missing_dataset_files": missing_files,
        "interpretation": (
            "Codes not found are flagged for manual review, not deleted. "
            "The World Bank registry includes economies and territories and is "
            "not identical to a strict sovereign-state list. Monthly displacement "
            "periods are not assigned expected monthly completeness because UNHCR "
            "series may be annual snapshots or irregular updates."
        ),
    }
    registry_report_path.write_text(json.dumps(registry_report, indent=2), encoding="utf-8")
    print(json.dumps({
        "country_coverage_file": str(country_path),
        "indicator_coverage_file": str(summary_path),
        "country_code_audit_file": str(registry_report_path),
        "indicator_profiles": len(all_summary_rows),
        "unknown_country_codes": unknown_codes,
        "missing_dataset_files": missing_files,
    }, indent=2))
    return registry_report


if __name__ == "__main__":
    run_coverage_analysis()
