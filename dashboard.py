"""Streamlit view of validated country-level indicator observations."""

from pathlib import Path
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "data" / "processed" / "indicator_observations.csv"

st.set_page_config(page_title="Global Crisis Intelligence", layout="wide")
st.title("Global Crisis Early Warning System")
st.caption("Phase 1 · Economic indicator monitoring · World Bank annual observations")

if not DATA_FILE.exists():
    st.warning("No processed observations found. Run the data pipeline first:")
    st.code("python main.py", language="powershell")
    st.stop()

df = pd.read_csv(DATA_FILE, dtype={"iso3": str, "observation_date": str})
if df.empty:
    st.error("The observation dataset is empty. Run the pipeline again.")
    st.stop()

df["value"] = pd.to_numeric(df["value"], errors="coerce")
latest_year = df["observation_date"].max()
latest = df[df["observation_date"] == latest_year].copy()
latest = latest.sort_values("value", ascending=False)

c1, c2, c3 = st.columns(3)
c1.metric("Countries with observations", f"{latest['iso3'].nunique():,}")
c2.metric("Latest observation year", latest_year)
c3.metric("Indicator", "Annual inflation")

st.info(
    "This page currently displays annual consumer-price inflation only. "
    "It is an economic pressure indicator, not a complete crisis-risk score. "
    "Countries without a reported value are not assigned zero."
)

st.sidebar.header("Explore observations")
years = sorted(df["observation_date"].dropna().unique().tolist())
selected_year = st.sidebar.selectbox("Observation year", years, index=len(years) - 1)
country_options = sorted(df["country_name"].dropna().unique().tolist())
selected_countries = st.sidebar.multiselect(
    "Countries (leave blank for all)", country_options
)

view = df[df["observation_date"] == selected_year].copy()
if selected_countries:
    view = view[view["country_name"].isin(selected_countries)]

st.subheader(f"Country observations · {selected_year}")
st.dataframe(
    view.sort_values("value", ascending=False),
    use_container_width=True,
    hide_index=True,
)

st.subheader("Highest reported annual inflation")
top = latest.head(15).sort_values("value")
if not top.empty:
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(top["country_name"], top["value"])
    ax.set_xlabel("Annual inflation (%)")
    ax.set_ylabel("Country")
    ax.set_title(f"Top 15 reported observations · {latest_year}")
    st.pyplot(fig)
    plt.close(fig)

st.subheader("Observation history")
country_for_history = st.selectbox(
    "Select a country", country_options, key="history_country"
)
history = df[df["country_name"] == country_for_history].sort_values("observation_date")
if not history.empty:
    st.line_chart(history.set_index("observation_date")["value"])
    st.caption(
        f"Source: {history['source'].iloc[0]} · "
        f"Retrieved: {history['retrieved_at_utc'].iloc[-1]}"
    )
