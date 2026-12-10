"""UNHCR official forced-displacement population statistics ingestion.

This connector uses the public UNHCR Refugee Data Portal API. The API is
best-effort and intended for research/occasional extraction, not as a
high-availability production backend. Cache the retrieved data locally.
"""

from datetime import datetime, timezone
import logging
import re
import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://api-data.unhcr.org/api/v0"
SERIES_CODE = "PopStatsOfficial"
POPULATION_TYPES = ("REF_UNHCR", "REF_UNRWA", "OIP", "ASY", "IDP_UNHCR", "IDP_IDMC")
POPULATION_LABELS = {
    "REF_UNHCR": "Refugees under UNHCR's mandate",
    "REF_UNRWA": "Palestine refugees under UNRWA's mandate",
    "OIP": "Other people in need of international protection",
    "ASY": "Asylum-seekers",
    "IDP_UNHCR": "Internally displaced people (UNHCR)",
    "IDP_IDMC": "Internally displaced people (IDMC)",
}
SOURCE_NAME = "UNHCR Refugee Data Portal"
SOURCE_URL = "https://refugeedata.unhcr.org/en/documentation/technical-reference/api/"


def build_session():
    retry = Retry(
        total=5,
        connect=5,
        read=5,
        backoff_factor=1.0,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
        respect_retry_after_header=True,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session = requests.Session()
    session.mount("https://", adapter)
    session.headers.update({"User-Agent": "GlobalCrisisEarlyWarning/2.0"})
    return session


def fetch_displacement_observations(start_year=2015, session=None):
    """Fetch official displacement population observations from UNHCR."""
    session = session or build_session()
    url = f"{BASE_URL}/data/{SERIES_CODE}"
    params = {
        "c[pop_type]": ",".join(POPULATION_TYPES),
        "time_period": f"ge:{start_year}",
        "dimensions": "default",
        "page_size": 100,
        "page": 1,
    }

    retrieved_at = datetime.now(timezone.utc).isoformat()
    records = []

    while True:
        response = session.get(url, params=params, timeout=(15, 60))
        response.raise_for_status()
        payload = response.json()

        if not isinstance(payload, dict) or "data" not in payload:
            raise ValueError("Unexpected response from the UNHCR Data API.")

        for entry in payload.get("data") or []:
            iso3 = str(entry.get("ref_area_adm0") or "").strip().upper()
            period = str(entry.get("time_period") or "").strip()
            pop_type = str(entry.get("pop_type") or "").strip()
            value = entry.get("obs_value")
            country_name = entry.get("ref_area_adm0_label")

            if not re.fullmatch(r"[A-Z]{3}", iso3):
                continue
            if not re.fullmatch(r"\d{4}(?:-(?:0[1-9]|1[0-2]))?", period):
                continue
            if int(period[:4]) < int(start_year):
                continue
            if pop_type not in POPULATION_TYPES or value is None or not country_name:
                continue

            try:
                numeric_value = float(value)
            except (TypeError, ValueError):
                continue

            records.append({
                "country_name": country_name,
                "iso3": iso3,
                "indicator_code": f"UNHCR_{pop_type}",
                "indicator_name": POPULATION_LABELS[pop_type],
                "value": numeric_value,
                "unit": "persons",
                "observation_date": period,
                "source": SOURCE_NAME,
                "source_url": SOURCE_URL,
                "retrieved_at_utc": retrieved_at,
            })

        pagination = payload.get("pagination") or {}
        if not pagination.get("has_next", False):
            break

        params["page"] += 1
        # UNHCR asks clients to pause between paginated requests.
        time.sleep(1)

    if not records:
        raise RuntimeError(
            "UNHCR returned no usable displacement observations. "
            "Check the API response and population-type filters."
        )

    logging.info(
        "Retrieved %s UNHCR displacement observations across %s countries.",
        len(records), len({row["iso3"] for row in records}),
    )
    return records
