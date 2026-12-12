# Global Crisis Early Warning System

A developing global crisis intelligence and early-warning platform. The project is being built in stages, with source provenance and validation established before composite risk scoring or predictive modelling.

## Current phase: Phase 2 — Multi-domain data foundation

The Phase 2 pipeline ingests three independently sourced datasets:

| Domain | Indicator | Provider | Frequency |
|---|---|---|---|
| Economic pressure | Consumer-price inflation (FP.CPI.TOTL.ZG) | World Bank | Annual |
| Food security | Moderate or severe food insecurity prevalence (SN.ITK.MSFI.ZS) | FAO via World Bank WDI | Annual |
| Displacement | Refugees under UNHCR mandate, internally displaced people, asylum-seekers | UNHCR Refugee Data Portal | Monthly or annual, as reported |

### Data handling

- Country identifiers use ISO3 codes.
- Every observation retains its indicator, unit, source, source URL, observation period and UTC retrieval timestamp.
- Missing observations are excluded, not converted to zero.
- The validator supports annual (YYYY) and monthly (YYYY-MM) observation periods.
- Each domain is written to a separate CSV file to avoid mixing incompatible frequencies or units.

### Important limitations

- Inflation and food-insecurity prevalence are annual indicators, not real-time crisis feeds.
- Food-insecurity prevalence is a survey-derived estimate; country-year coverage is incomplete and release timing varies.
- UNHCR population statistics are source-reported population observations. Do not assume every series is a stock or a flow without checking its series-specific documentation. The API is best-effort and intended for research and occasional extraction, not high-availability production use. The pipeline stores retrieved data locally.
- Conflict-event ingestion is not yet enabled. ACLED API access requires an account and credentials; credentials must be configured securely before that connector is activated.
- The project does not yet calculate a composite crisis-risk score or produce forecasts.

## Project structure

```text
.
├── dashboard.py
├── main.py
├── ingestion/
│   ├── world_bank.py
│   └── unhcr.py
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
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Run the pipeline

```powershell
python main.py
```

Generated outputs:

- `data/processed/indicator_observations.csv` — annual inflation (retained for Phase 1 dashboard compatibility).
- `data/processed/food_security_observations.csv` — FAO FIES food-insecurity prevalence.
- `data/processed/displacement_observations.csv` — UNHCR population statistics.
- `data/processed/phase2_source_metadata.json` — dataset-level counts and source limitations.
- `logs/ingestion.log` — pipeline log.

## Launch the Phase 2 dashboard

```powershell
python -m pip install -r requirements.txt
python -m streamlit run dashboard_phase2.py
```

The Phase 2 dashboard provides an interactive orthographic globe and separate explorers for inflation, food security and displacement. The original `dashboard.py` is retained as the Phase 1 dashboard.

## Phase 3 — Data quality audit

Run the non-destructive audit after the Phase 2 ingestion pipeline:

```powershell
python quality_audit.py
```

The audit reads the three processed CSV files and writes:

- `data/processed/phase3_quality_report.json` — dataset-level findings and issue details.
- `data/processed/phase3_quality_summary.csv` — compact status and coverage summary.

It checks required fields, blank values, ISO3 identifier format, numeric finiteness, annual/monthly period syntax, duplicate country-indicator-period keys, source URLs, retrieval timestamps, percentage bounds and non-negative population counts. It also flags inconsistent indicator metadata, country-name variants and mixed reporting frequencies.

**The audit does not edit or repair source observations.** A FAIL indicates a validation defect; WARN indicates a condition requiring review. Mixed annual/monthly reporting in displacement data is reported as a warning rather than silently converted. Run the unit tests with:

```powershell
python -m unittest discover -s tests -v
```

## Normalized observation schema

| Field | Meaning |
|---|---|
| `country_name` | Source-reported country name |
| `iso3` | ISO3 country identifier |
| `indicator_code` | Stable source indicator/population code |
| `indicator_name` | Human-readable indicator name |
| `value` | Reported numeric observation |
| `unit` | Percent or persons |
| `observation_date` | Year (YYYY) or month (YYYY-MM) |
| `source` | Data provider |
| `source_url` | Source documentation |
| `retrieved_at_utc` | Retrieval timestamp |

## Roadmap

1. Establish and validate country/indicator ingestion.
2. Integrate sourced food-security and displacement datasets.
3. Add authenticated conflict-event data after API access is configured.
4. Build the multi-domain dashboard and geospatial layers.
5. Develop transparent indicator normalisation, risk scoring and alert logic.
6. Introduce anomaly detection and validated forecasting.
7. Add country intelligence profiles and reporting workflows.


## Phase 3 — Country and indicator coverage analysis

After the data-quality audit passes, run:

```powershell
python coverage_analysis.py
```

This produces:

- `data/processed/phase3_country_coverage.csv` — per-country, per-indicator observation counts, first/latest period and annual gaps within each country's observed span.
- `data/processed/phase3_indicator_coverage.csv` — indicator-level country and period coverage.
- `data/processed/phase3_country_code_audit.json` — comparison of observed identifiers with the World Bank country/economy registry.

The registry comparison flags unmatched codes for review; it never deletes observations. The World Bank registry includes economies and territories, so it must not be described as a strict sovereign-state list. Annual gaps are reported only for annual-formatted series. The UNHCR YYYY-MM records are not assumed to be complete monthly time series: reporting can consist of annual snapshots and irregular updates.

Run tests with:

```powershell
python -m unittest discover -s tests -v
```


## Phase 4 — Analytical metadata foundation

After the Phase 3 quality and coverage checks, run:

```powershell
python analytical_foundation.py
```

This creates three review outputs without modifying the ingested observations:

- `data/processed/phase4_indicator_catalog.csv` — curated definitions, units, expected frequency, temporal interpretation, population/measure, aggregation cautions and analytical use for all eight currently ingested indicators.
- `data/processed/phase4_observation_profile.csv` — observed row/country/indicator counts, period formats, source metadata, retrieval timestamps and numeric ranges by dataset.
- `data/processed/phase4_analytical_readiness.json` — unregistered indicators, missing files, blocking reasons and explicit readiness gates.

The catalog is a controlled project interpretation layer, not a replacement for provider documentation. UNHCR population categories remain separate. In particular, the UNHCR-attributed and IDMC-attributed IDP series must not be added together. No missing values are filled, no annual data is resampled to monthly frequency, and no cross-domain score or forecast is generated.

Run the test suite:

```powershell
python -m unittest discover -s tests -v
```

Phase 4 is a metadata and profiling milestone. A catalog marked ready for review does not mean the data is ready for composite scoring. Frequency harmonization, cross-domain aggregation, crisis outcome definition and historical validation remain explicit blockers.


## Phase 5 — Temporal and analytical validation

Run after Phase 2 ingestion and the Phase 3/4 audits:

```powershell
python temporal_validation.py
```

This creates four review artifacts in `data/processed/`:

- `phase5_temporal_integrity.csv` — per-country/per-indicator period coverage, annual gaps, invalid periods and retrieval age.
- `phase5_freshness_report.csv` — latest observed period, retrieval age and a clearly labelled reference-period-to-retrieval lag proxy.
- `phase5_outlier_review.csv` — conservative within-country annual-inflation MAD review candidates; food-insecurity prevalence and displacement counts are not pooled or statistically flagged.
- `phase5_temporal_readiness.json` — run status, interpretation limits and remaining analytical blockers.

The audit does not change source observations. It reports annual gaps only for annual series and does not infer missing monthly observations for source-reported irregular displacement series. Retrieval timestamps are not treated as provider publication dates. Period-end-based ages and lag values are explicitly labelled proxies. Within-country modified-MAD flags for annual inflation are review candidates, not invalid-data decisions; extreme values may represent genuine crises. No cross-country pooled outlier screening is applied.

Run tests:

```powershell
python -m unittest discover -s tests -v
```

Phase 5 diagnostics do not authorize frequency harmonization, cross-domain aggregation, composite scoring or forecasting. Those remain blocked pending source-specific release/reference-period documentation, displacement series semantics, a defined target outcome and historical validation.
