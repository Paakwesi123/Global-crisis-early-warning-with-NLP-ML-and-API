# Global Crisis Early Warning System

A developing global crisis intelligence and early-warning platform. The project is being rebuilt in stages, with data provenance and validation established before composite risk scoring or predictive modelling.

## Phase 1: Data foundation

The first pipeline ingests annual consumer-price inflation data from the World Bank indicator **FP.CPI.TOTL.ZG**.

It:
- Uses the HTTPS World Bank API with request timeouts and retry handling.
- Builds a country registry and excludes World Bank aggregate entities.
- Uses ISO3 country identifiers rather than country display names as keys.
- Retrieves annual observations for 2015–2025, following API pagination.
- Preserves source, source URL, observation year, and UTC retrieval timestamp.
- Validates required fields, ISO3 codes, numeric values, annual dates, and duplicate records.
- Leaves unavailable observations missing rather than inventing values.

**Important:** inflation is an economic indicator, not a complete crisis-risk score. Food insecurity, disease, conflict, displacement, and other indicators will be integrated only when suitable sourced datasets are implemented. The current pipeline does not generate synthetic indicator values.

## Project structure

```text
.
├── dashboard.py
├── main.py
├── ingestion/
│   └── world_bank.py
├── utils/
│   └── data_validation.py
├── data/
│   ├── raw/
│   └── processed/
├── logs/
└── requirements.txt
```

## Setup (Windows PowerShell)

```powershell
git clone https://github.com/Paakwesi123/Global-crisis-early-warning-with-NLP-ML-and-API.git
cd Global-crisis-early-warning-with-NLP-ML-and-API
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Run the data pipeline

```powershell
python main.py
```

Generated outputs:
- `data/processed/indicator_observations.csv`
- `data/processed/source_metadata.json`
- `logs/ingestion.log`

## Launch the dashboard

```powershell
streamlit run dashboard.py
```

## Data schema

| Field | Meaning |
|---|---|
| `country_name` | World Bank country name |
| `iso3` | ISO3 country identifier |
| `indicator_code` | World Bank indicator code |
| `indicator_name` | Human-readable indicator |
| `value` | Reported observation |
| `unit` | Measurement unit |
| `observation_date` | Year the value describes |
| `source` | Data provider |
| `source_url` | Indicator documentation |
| `retrieved_at_utc` | Time this pipeline retrieved the value |

## Data limitations

- The selected inflation series is annual and may be published with a delay. It is not a live feed.
- A missing observation is not evidence of zero inflation or low risk.
- Cross-country comparisons must account for reporting periods and data quality.
- No composite crisis score or forecast is produced in this phase.

## Roadmap

1. Establish and test the country/indicator data foundation.
2. Add sourced food-security, health, conflict, and displacement datasets.
3. Develop transparent indicator normalisation and risk scoring.
4. Add geospatial analysis, alert logic, and country intelligence profiles.
5. Introduce anomaly detection and validated forecasting.
6. Add intelligence briefs and reporting workflows.

## Data source

World Bank Open Data: https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG
