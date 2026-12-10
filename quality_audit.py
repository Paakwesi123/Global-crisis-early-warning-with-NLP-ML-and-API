"""Run a read-only quality audit over the Phase 2 processed datasets."""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from utils.data_quality import audit_frame

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data" / "processed"
OUTPUT_JSON = DATA_DIR / "phase3_quality_report.json"
OUTPUT_CSV = DATA_DIR / "phase3_quality_summary.csv"

DATASETS = {
    "inflation": DATA_DIR / "indicator_observations.csv",
    "food_security": DATA_DIR / "food_security_observations.csv",
    "displacement": DATA_DIR / "displacement_observations.csv",
}


def run_quality_audit():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    report = {
        "audit": "Global Crisis Early Warning System - Phase 3 Data Quality",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_files_modified": False,
        "datasets": {},
        "overall_status": "PASS",
    }

    for name, path in DATASETS.items():
        if not path.exists():
            report["datasets"][name] = {
                "dataset": name,
                "status": "FAIL",
                "row_count": 0,
                "country_count": 0,
                "indicator_count": 0,
                "period_start": None,
                "period_end": None,
                "frequency_types": [],
                "issues": [{
                    "code": "dataset_file_missing",
                    "severity": "FAIL",
                    "count": 1,
                    "message": f"Required processed dataset not found: {path.name}",
                }],
            }
            continue

        try:
            frame = pd.read_csv(path, dtype={"iso3": "string", "observation_date": "string"})
            report["datasets"][name] = audit_frame(frame, name)
        except Exception as exc:
            report["datasets"][name] = {
                "dataset": name,
                "status": "FAIL",
                "row_count": 0,
                "country_count": 0,
                "indicator_count": 0,
                "period_start": None,
                "period_end": None,
                "frequency_types": [],
                "issues": [{
                    "code": "dataset_read_error",
                    "severity": "FAIL",
                    "count": 1,
                    "message": f"{type(exc).__name__}: {exc}",
                }],
            }

    statuses = [item["status"] for item in report["datasets"].values()]
    if "FAIL" in statuses:
        report["overall_status"] = "FAIL"
    elif "WARN" in statuses:
        report["overall_status"] = "WARN"

    OUTPUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")

    summary_rows = []
    for name, item in report["datasets"].items():
        summary_rows.append({
            "dataset": name,
            "status": item["status"],
            "observations": item["row_count"],
            "countries": item["country_count"],
            "indicators": item["indicator_count"],
            "period_start": item["period_start"],
            "period_end": item["period_end"],
            "frequency_types": ", ".join(item["frequency_types"]),
            "fail_issues": sum(x["severity"] == "FAIL" for x in item["issues"]),
            "warning_issues": sum(x["severity"] == "WARN" for x in item["issues"]),
        })
    pd.DataFrame(summary_rows).to_csv(OUTPUT_CSV, index=False, encoding="utf-8")

    logging.info("Phase 3 quality audit status: %s", report["overall_status"])
    logging.info("Quality report written to %s", OUTPUT_JSON)
    logging.info("Quality summary written to %s", OUTPUT_CSV)
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    run_quality_audit()
