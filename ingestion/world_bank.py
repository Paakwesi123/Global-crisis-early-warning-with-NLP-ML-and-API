"""World Bank API ingestion for country-level annual indicators."""

from datetime import datetime, timezone
import logging

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://api.worldbank.org/v2"

INFLATION = {
    "code": "FP.CPI.TOTL.ZG",
    "name": "Inflation, consumer prices (annual %)",
    "unit": "percent",
    "source": "World Bank",
}
FOOD_INSECURITY = {
    "code": "SN.ITK.MSFI.ZS",
    "name": "Prevalence of moderate or severe food insecurity in the population (%)",
    "unit": "percent",
    "source": "FAO via World Bank World Development Indicators",
}


def build_session():
    retry = Retry(
        total=4,
        connect=4,
        read=4,
        backoff_factor=0.8,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
        respect_retry_after_header=True,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session = requests.Session()
    session.mount("https://", adapter)
    session.headers.update({"User-Agent": "GlobalCrisisEarlyWarning/2.0"})
    return session


def _get_json(session, url, params):
    response = session.get(url, params=params, timeout=(10, 45))
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list) or len(payload) < 2:
        raise ValueError(f"Unexpected World Bank API response from {response.url}")
    return payload


def fetch_country_registry(session=None):
    """Return ISO3 -> country name, excluding World Bank aggregate entities."""
    session = session or build_session()
    payload = _get_json(
        session,
        f"{BASE_URL}/country",
        {"format": "json", "per_page": 400},
    )
    countries = {}
    for item in payload[1] or []:
        iso3 = str(item.get("id") or item.get("iso3Code") or "").strip().upper()
        region_data = item.get("region") or {}
        region_id = str(region_data.get("id", "")).strip().upper()
        region_name = str(region_data.get("value", "")).strip().lower()
        name = item.get("name")
        is_aggregate = region_id == "NA" or region_name == "aggregates"
        if len(iso3) == 3 and iso3.isalpha() and not is_aggregate and name:
            countries[iso3] = name
    if not countries:
        raise ValueError("World Bank country registry returned no valid countries.")
    return countries


def fetch_world_bank_indicator(
    indicator_code,
    indicator_name,
    unit,
    source_name,
    start_year=2015,
    end_year=2025,
    session=None,
):
    """Fetch one annual World Bank indicator and preserve source provenance."""
    if start_year > end_year:
        raise ValueError("start_year must be less than or equal to end_year.")

    session = session or build_session()
    country_registry = fetch_country_registry(session)
    url = f"{BASE_URL}/country/all/indicator/{indicator_code}"
    params = {
        "format": "json",
        "per_page": 20000,
        "date": f"{start_year}:{end_year}",
    }

    first_page = _get_json(session, url, {**params, "page": 1})
    pages = int((first_page[0] or {}).get("pages", 1))
    entries = list(first_page[1] or [])
    for page in range(2, pages + 1):
        payload = _get_json(session, url, {**params, "page": page})
        entries.extend(payload[1] or [])

    retrieved_at = datetime.now(timezone.utc).isoformat()
    source_url = f"https://data.worldbank.org/indicator/{indicator_code}"
    records = []

    for entry in entries:
        country = entry.get("country") or {}
        iso3 = str(
            entry.get("countryiso3code") or country.get("id") or ""
        ).strip().upper()
        value = entry.get("value")
        year = entry.get("date")

        if iso3 not in country_registry or value is None or not year:
            continue

        records.append({
            "country_name": country_registry[iso3],
            "iso3": iso3,
            "indicator_code": indicator_code,
            "indicator_name": indicator_name,
            "value": float(value),
            "unit": unit,
            "observation_date": str(year),
            "source": source_name,
            "source_url": source_url,
            "retrieved_at_utc": retrieved_at,
        })

    if not records:
        sample = entries[0] if entries else None
        logging.error(
            "No %s observations matched the country registry. "
            "Registry size=%s; indicator rows=%s; first row=%r",
            indicator_code, len(country_registry), len(entries), sample,
        )

    logging.info(
        "Retrieved %s observations for %s (%s).",
        len(records), indicator_code,
        len({row["iso3"] for row in records}),
    )
    return records


def fetch_inflation_observations(start_year=2015, end_year=2025, session=None):
    """Backward-compatible Phase 1 entry point for inflation."""
    return fetch_world_bank_indicator(
        indicator_code=INFLATION["code"],
        indicator_name=INFLATION["name"],
        unit=INFLATION["unit"],
        source_name=INFLATION["source"],
        start_year=start_year,
        end_year=end_year,
        session=session,
    )


def fetch_food_insecurity_observations(start_year=2015, end_year=2025, session=None):
    """Fetch FAO FIES moderate/severe food insecurity prevalence via WDI."""
    return fetch_world_bank_indicator(
        indicator_code=FOOD_INSECURITY["code"],
        indicator_name=FOOD_INSECURITY["name"],
        unit=FOOD_INSECURITY["unit"],
        source_name=FOOD_INSECURITY["source"],
        start_year=start_year,
        end_year=end_year,
        session=session,
    )
