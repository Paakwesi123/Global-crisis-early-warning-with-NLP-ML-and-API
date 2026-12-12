"""Run Phase 5 temporal integrity diagnostics without modifying source data."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from utils.temporal_validation import audit_temporal_frame

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data" / "processed"
DATASETS = {
    "inflation": DATA_DIR / "indicator_observations.csv",
    "food_security": DATA_DIR / "food_security_observations.csv",
    "displacement": DATA_DIR / "displacement_observations.csv",
}


def run_temporal_validation() -> dict:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    country_rows, freshness_rows, outlier_rows = [], [], []
    missing_files, dataset_errors = [], []
    for name, path in DATASETS.items():
        if not path.exists():
            missing_files.append(path.name)
            continue
        try:
            frame = pd.read_csv(
                path,
                dtype={"iso3": "string", "observation_date": "string"},
            )
            country, freshness, outliers = audit_temporal_frame(frame, name)
            country_rows.extend(country)
            freshness_rows.extend(freshness)
            outlier_rows.extend(outliers)
        except (ValueError, pd.errors.ParserError) as exc:
            dataset_errors.append({"dataset": name, "error": str(exc)})

    country_path = DATA_DIR / "phase5_temporal_integrity.csv"
    freshness_path = DATA_DIR / "phase5_freshness_report.csv"
    outlier_path = DATA_DIR / "phase5_outlier_review.csv"
    report_path = DATA_DIR / "phase5_temporal_readiness.json"
    pd.DataFrame(country_rows).to_csv(country_path, index=False)
    pd.DataFrame(freshness_rows).to_csv(freshness_path, index=False)
    pd.DataFrame(outlier_rows).to_csv(outlier_path, index=False)

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "stage": "Phase 5 - temporal and analytical validation",
        "source_data_modified": False,
        "missing_dataset_files": missing_files,
        "dataset_errors": dataset_errors,
        "country_indicator_profiles": len(country_rows),
        "indicator_freshness_profiles": len(freshness_rows),
        "outlier_review_candidates": len(outlier_rows),
        "readiness_assessment": {
            "temporal_diagnostics": (
                "REVIEW_REQUIRED" if missing_files or dataset_errors else "GENERATED_FOR_REVIEW"
            ),
            "frequency_harmonization": "NOT_READY",
            "cross_domain_aggregation": "NOT_READY",
            "composite_risk_scoring": "NOT_AUTHORIZED",
            "forecasting": "NOT_AUTHORIZED",
        },
        "interpretation_limits": [
            "A retrieval timestamp is not the provider publication date.",
            "Annual reference-period end is used only as a transparent age proxy.",
            "The estimated publication lag is a proxy from reference-period end to retrieval, not a verified publication delay.",
            "Source-reported YYYY-MM displacement periods are not assumed to form a complete monthly series.",
            "Annual gaps are reported only for annual series and are not filled.",
            "Statistical review candidates are not invalid-data determinations.",
            "Only annual inflation receives within-country modified MAD screening, requiring at least five observations.",
            "Food insecurity prevalence and displacement counts are not statistically screened because pooled comparisons are unsuitable and their measurement semantics need further review.",
            "A flagged inflation value may represent a genuine crisis; statistical flags never authorize deletion or correction.",
            "No source observations are imputed, resampled, deleted or rewritten.",
        ],
        "blocking_reasons": [
            "Provider-specific release dates and reference-period definitions require documentation-level verification.",
            "Displacement reporting cadence and stock/flow semantics require series-specific review.",
            "Cross-domain temporal alignment and target outcome validation remain unresolved.",
        ],
    }
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    summary = {
        "temporal_integrity_file": str(country_path),
        "freshness_report_file": str(freshness_path),
        "outlier_review_file": str(outlier_path),
        "readiness_report_file": str(report_path),
        "country_indicator_profiles": len(country_rows),
        "indicator_freshness_profiles": len(freshness_rows),
        "outlier_review_candidates": len(outlier_rows),
        "missing_dataset_files": missing_files,
        "dataset_errors": dataset_errors,
        "composite_risk_scoring": report["readiness_assessment"]["composite_risk_scoring"],
    }
    print(json.dumps(summary, indent=2))
    return report


if __name__ == "__main__":
    run_temporal_validation()
