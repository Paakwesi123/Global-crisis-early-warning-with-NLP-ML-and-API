"""Phase 2 multi-domain global crisis intelligence dashboard."""

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
DATASETS = {
    "Inflation": ROOT / "data" / "processed" / "indicator_observations.csv",
    "Food security": ROOT / "data" / "processed" / "food_security_observations.csv",
    "Displacement": ROOT / "data" / "processed" / "displacement_observations.csv",
}
REQUIRED = {
    "country_name", "iso3", "indicator_code", "indicator_name", "value",
    "unit", "observation_date", "source", "source_url", "retrieved_at_utc",
}

st.set_page_config(
    page_title="Global Crisis Early Warning System",
    page_icon="🌍",
    layout="wide",
)
st.title("Global Crisis Early Warning System")
st.caption("Phase 2 · Multi-domain global monitoring · Source-attributed observations")


@st.cache_data(show_spinner=False)
def load_dataset(path_string):
    frame = pd.read_csv(
        path_string,
        dtype={"iso3": str, "observation_date": str, "indicator_code": str},
    )
    missing = REQUIRED.difference(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {', '.join(sorted(missing))}")
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    frame["iso3"] = frame["iso3"].str.upper().str.strip()
    frame["observation_date"] = frame["observation_date"].str.strip()
    frame = frame.dropna(subset=["value", "iso3", "observation_date"])
    return frame


loaded = {}
errors = {}
for domain, path in DATASETS.items():
    if path.exists():
        try:
            loaded[domain] = load_dataset(str(path))
        except Exception as exc:
            errors[domain] = str(exc)
    else:
        errors[domain] = f"File not found: {path.name}"

if errors:
    with st.expander("Data availability and ingestion status", expanded=not loaded):
        for domain, message in errors.items():
            st.warning(f"{domain}: {message}")
        st.code("python main.py", language="powershell")

if not loaded:
    st.error("No valid processed datasets are available. Run the ingestion pipeline first.")
    st.stop()

all_data = pd.concat(
    [frame.assign(domain=domain) for domain, frame in loaded.items()],
    ignore_index=True,
)

# High-level coverage describes data availability, not crisis severity.
metric_columns = st.columns(4)
metric_columns[0].metric("Domains available", len(loaded))
metric_columns[1].metric("Unique countries", f"{all_data['iso3'].nunique():,}")
metric_columns[2].metric("Observations", f"{len(all_data):,}")
metric_columns[3].metric("Indicators", f"{all_data['indicator_code'].nunique():,}")

st.info(
    "This dashboard presents observed indicators, not a composite crisis-risk score. "
    "Annual and monthly series are kept at their reported frequencies. Missing observations "
    "remain missing and are never interpreted as zero."
)

st.subheader("Global indicator map")
map_left, map_right = st.columns([1, 2])
with map_left:
    map_domain = st.selectbox("Data domain", list(loaded.keys()))
map_frame = loaded[map_domain].copy()
map_indicators = (
    map_frame[["indicator_code", "indicator_name"]]
    .drop_duplicates()
    .sort_values(["indicator_name", "indicator_code"])
)
indicator_options = {
    f"{row.indicator_name} ({row.indicator_code})": row.indicator_code
    for row in map_indicators.itertuples(index=False)
}
with map_left:
    selected_indicator_label = st.selectbox(
        "Indicator", list(indicator_options.keys()), key="map_indicator"
    )
selected_indicator = indicator_options[selected_indicator_label]
indicator_frame = map_frame[map_frame["indicator_code"] == selected_indicator]
periods = sorted(indicator_frame["observation_date"].dropna().unique().tolist())
with map_left:
    selected_period = st.selectbox(
        "Observation period", periods, index=len(periods) - 1, key="map_period"
    )

map_data = indicator_frame[indicator_frame["observation_date"] == selected_period].copy()
map_data = map_data.drop_duplicates(subset=["iso3"], keep="last")
with map_right:
    if map_data.empty:
        st.warning("No country-level observations are available for this selection.")
    else:
        fig = px.choropleth(
            map_data,
            locations="iso3",
            color="value",
            hover_name="country_name",
            hover_data={
                "iso3": True,
                "value": ":,.2f",
                "unit": True,
                "observation_date": True,
                "source": True,
            },
            color_continuous_scale="YlOrRd",
            projection="orthographic",
            labels={"value": "Reported value"},
            title=f"{selected_indicator_label} · {selected_period}",
        )
        fig.update_geos(
            showcoastlines=True,
            coastlinecolor="#777777",
            showland=True,
            landcolor="#E8EAED",
            showocean=True,
            oceancolor="#F4F7FA",
            showcountries=True,
            countrycolor="#AAB2BD",
            bgcolor="rgba(0,0,0,0)",
        )
        fig.update_layout(
            height=520,
            margin={"l": 0, "r": 0, "t": 55, "b": 0},
            coloraxis_colorbar={"title": map_data["unit"].iloc[0]},
        )
        st.plotly_chart(fig, use_container_width=True)
        st.caption(
            f"{len(map_data):,} countries/territories with reported observations. "
            "Unshaded areas indicate no observation for this indicator and period, not zero."
        )

st.subheader("Domain explorer")
tabs = st.tabs(list(loaded.keys()))
for tab, (domain, frame) in zip(tabs, loaded.items()):
    with tab:
        domain_indicators = (
            frame[["indicator_code", "indicator_name", "unit"]]
            .drop_duplicates()
            .sort_values(["indicator_name", "indicator_code"])
        )
        selected_label = st.selectbox(
            f"{domain} indicator",
            [
                f"{row.indicator_name} ({row.indicator_code})"
                for row in domain_indicators.itertuples(index=False)
            ],
            key=f"{domain}_indicator",
        )
        selected_code = selected_label.rsplit("(", 1)[-1].rstrip(")")
        subset = frame[frame["indicator_code"] == selected_code].copy()
        countries = sorted(subset["country_name"].dropna().unique().tolist())
        if not countries:
            st.warning("No country observations are available for this indicator.")
            continue
        country = st.selectbox(
            "Country history", countries, key=f"{domain}_country"
        )
        country_history = subset[subset["country_name"] == country].sort_values(
            "observation_date"
        )
        latest_row = country_history.iloc[-1]
        a, b, c = st.columns(3)
        a.metric("Latest reported value", f"{latest_row['value']:,.2f} {latest_row['unit']}")
        b.metric("Observation period", str(latest_row["observation_date"]))
        c.metric("Countries covered", f"{subset['iso3'].nunique():,}")
        st.line_chart(
            country_history.set_index("observation_date")["value"],
            y_label=str(latest_row["unit"]),
        )
        st.caption(
            f"Source: {latest_row['source']} · "
            f"Retrieved (UTC): {latest_row['retrieved_at_utc']} · "
            f"Source reference: {latest_row['source_url']}"
        )
        latest_period = subset["observation_date"].max()
        latest_snapshot = subset[subset["observation_date"] == latest_period].copy()
        st.markdown(f"**Country comparison · {latest_period}**")
        st.dataframe(
            latest_snapshot.sort_values("value", ascending=False),
            use_container_width=True,
            hide_index=True,
        )

with st.expander("Methodology and interpretation"):
    st.markdown(
        """
        - **Inflation:** annual consumer-price inflation from the World Bank.
        - **Food security:** prevalence of moderate or severe food insecurity,
          survey-derived and distributed through World Bank WDI (FAO source).
        - **Displacement:** UNHCR population statistics, separated by population
          category and retained at the reporting frequency.
        - Values from different indicators and units are not added or directly
          compared. No risk score, alert threshold or forecast is calculated here.
        - Coverage gaps are visible as missing observations, not zero values.
        """
    )
