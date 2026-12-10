"""Run the multi-source Phase 2 crisis-indicator ingestion pipeline."""

import json
import logging
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd

from ingestion.world_bank import (
    fetch_inflation_observations,
    fetch_food_insecurity_observations,
)
from ingestion.unhcr import fetch_displacement_observations
from utils.data_validation import validate_observations

ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
LOG_DIR = ROOT / "logs"


def save_dataset(records, filename):
    if not records:
        raise RuntimeError(f"No usable observations returned for {filename}.")
    validated = validate_observations(pd.DataFrame(records))
    output_file = PROCESSED_DIR / filename
    validated.to_csv(output_file, index=False, encoding="utf-8")
    logging.info(
        "Saved %s observations across %s countries to %s",
        len(validated), validated["iso3"].nunique(), output_file,
    )
    return {
        "file": f"data/processed/{filename}",
        "observation_count": int(len(validated)),
        "country_count": int(validated["iso3"].nunique()),
        "indicator_count": int(validated["indicator_code"].nunique()),
    }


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

    started_at = datetime.now(timezone.utc).isoformat()
    logging.info("Starting Phase 2 multi-source ingestion.")

    datasets = {}

    logging.info("Ingesting World Bank annual inflation.")
    datasets["inflation"] = save_dataset(
        fetch_inflation_observations(2015, 2025),
        "indicator_observations.csv",
    )

    logging.info("Ingesting FAO food-insecurity prevalence via World Bank WDI.")
    datasets["food_security"] = save_dataset(
        fetch_food_insecurity_observations(2015, 2025),
        "food_security_observations.csv",
    )

    logging.info("Ingesting UNHCR displacement population statistics.")
    datasets["displacement"] = save_dataset(
        fetch_displacement_observations(start_year=2015),
        "displacement_observations.csv",
    )

    metadata = {
        "pipeline": "Global Crisis Early Warning - Phase 2",
        "started_at_utc": started_at,
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "datasets": datasets,
        "limitations": [
            "Inflation and food-insecurity prevalence are annual indicators and are not real-time feeds.",
            "Food-insecurity observations are survey-derived estimates and may be unavailable for some country-years.",
            "UNHCR displacement observations may be monthly or annual depending on the reported series.",
            "UNHCR's public API is best-effort and is intended for research and occasional extraction, not high-availability production use.",
            "Conflict-event ingestion is not yet enabled; ACLED API access requires account credentials.",
            "No composite crisis-risk score or forecast is calculated in Phase 2.",
            "Missing observations are excluded and are never replaced with zero.",
        ],
    }

    metadata_file = PROCESSED_DIR / "phase2_source_metadata.json"
    metadata_file.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    logging.info("Phase 2 pipeline completed.")
    return metadata


if __name__ == "__main__":
    try:
        print(json.dumps(run_pipeline(), indent=2))
    except Exception:
        logging.exception("Phase 2 data pipeline failed.")
        raise
