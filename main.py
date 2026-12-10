"""Run the Phase 1 World Bank data-ingestion pipeline."""

import json
import logging
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd

from ingestion.world_bank import fetch_inflation_observations
from utils.data_validation import validate_observations

ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
LOG_DIR = ROOT / "logs"
OUTPUT_FILE = PROCESSED_DIR / "indicator_observations.csv"
METADATA_FILE = PROCESSED_DIR / "source_metadata.json"


def run_pipeline():
    for directory in (RAW_DIR, PROCESSED_DIR, LOG_DIR):
        directory.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(LOG_DIR / "ingestion.log", encoding="utf-8"),
        ],
        force=True,
    )

    logging.info("Starting World Bank inflation ingestion.")
    records = fetch_inflation_observations(start_year=2015, end_year=2025)
    if not records:
        raise RuntimeError("The World Bank API returned no usable observations.")

    observations = validate_observations(pd.DataFrame(records))
    observations.to_csv(OUTPUT_FILE, index=False, encoding="utf-8")

    metadata = {
        "pipeline": "Global Crisis Early Warning - Phase 1",
        "source": "World Bank",
        "indicator_code": "FP.CPI.TOTL.ZG",
        "indicator_name": "Inflation, consumer prices (annual %)",
        "source_url": "https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG",
        "period_requested": "2015-2025",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "observation_count": int(len(observations)),
        "country_count": int(observations["iso3"].nunique()),
        "data_file": "data/processed/indicator_observations.csv",
        "limitations": [
            "Annual data is not a real-time crisis feed.",
            "Missing values are excluded, not replaced with zero.",
            "This pipeline ingests inflation only; it does not calculate a composite crisis risk score.",
        ],
    }
    METADATA_FILE.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    logging.info(
        "Pipeline completed: %s observations across %s countries.",
        metadata["observation_count"], metadata["country_count"],
    )
    logging.info("Saved observations to %s", OUTPUT_FILE)
    return metadata


if __name__ == "__main__":
    try:
        summary = run_pipeline()
        print(json.dumps(summary, indent=2))
    except Exception:
        logging.exception("Data pipeline failed.")
        raise
