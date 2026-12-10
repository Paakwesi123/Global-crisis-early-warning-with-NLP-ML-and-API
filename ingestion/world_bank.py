"""World Bank API ingestion for country-level annual CPI inflation."""

from datetime import datetime, timezone
import logging
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://api.worldbank.org/v2"
INDICATOR_CODE = "FP.CPI.TOTL.ZG"
INDICATOR_NAME = "Inflation, consumer prices (annual %)"
SOURCE_NAME = "World Bank"
SOURCE_URL = "https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG"


def build_session():
    retry = Retry(
        total=4,
        connect=4,
        read=4,
        backoff_factor=0.8,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    )
    adapter = HTTPAdapter(max_retries=retry)
    session = requests.Session()
    session.mount("https://", adapter)
    session.headers.update({"User-Agent": "GlobalCrisisEarlyWarning/1.0"})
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


def fetch_inflation_observations(start_year=2015, end_year=2025, session=None):
    """Fetch annual inflation observations, retaining only recognised countries."""
    if start_year > end_year:
        raise ValueError("start_year must be less than or equal to end_year.")

    session = session or build_session()
    country_registry = fetch_country_registry(session)
    url = f"{BASE_URL}/country/all/indicator/{INDICATOR_CODE}"
    params = {
        "format": "json",
        "per_page": 20000,
        "date": f"{start_year}:{end_year}",
    }

    first_page = _get_json(session, url, {**params, "page": 1})
    metadata = first_page[0] or {}
    pages = int(metadata.get("pages", 1))
    entries = list(first_page[1] or [])

    for page in range(2, pages + 1):
        payload = _get_json(session, url, {**params, "page": page})
        entries.extend(payload[1] or [])

    retrieved_at = datetime.now(timezone.utc).isoformat()
    records = []
    for entry in entries:
        country = entry.get("country") or {}
        iso3 = str(entry.get("countryiso3code") or country.get("id") or "").strip().upper()
        value = entry.get("value")
        year = entry.get("date")

        # Missing observations remain missing; aggregates are excluded.
        if iso3 not in country_registry or value is None or not year:
            continue

        records.append({
            "country_name": country_registry[iso3],
            "iso3": iso3,
            "indicator_code": INDICATOR_CODE,
            "indicator_name": INDICATOR_NAME,
            "value": float(value),
            "unit": "percent",
            "observation_date": str(year),
            "source": SOURCE_NAME,
            "source_url": SOURCE_URL,
            "retrieved_at_utc": retrieved_at,
        })

    if not records:
        sample = entries[0] if entries else None
        logging.error(
            "No observations matched the country registry. Registry size=%s; "
            "indicator rows=%s; first indicator row=%r",
            len(country_registry), len(entries), sample,
        )

    logging.info(
        "Retrieved %s inflation observations for %s recognised countries.",
        len(records), len({row["iso3"] for row in records}),
    )
    return records
