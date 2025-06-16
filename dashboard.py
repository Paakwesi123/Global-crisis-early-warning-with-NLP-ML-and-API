import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import os

# ========================
# Page Setup
# ========================
st.set_page_config(page_title="Global Crisis Dashboard", layout="wide")
st.title(" Global Crisis Early Warning Dashboard")
st.markdown("Live monitoring of global crisis indicators with risk scoring.")

# ========================
# Load Data
# ========================
data_path = "data/risk_scores.csv"
if not os.path.exists(data_path):
    st.error("No data found. Please run main.py first.")
    st.stop()

# Load CSV
df = pd.read_csv(data_path)

# ========================
# Filters
# ========================
st.sidebar.header("Filter Countries")
min_score, max_score = st.sidebar.slider("Select Risk Score Range", 0.0, 10.0, (0.0, 10.0), step=0.1)

df_filtered = df[(df['risk_score'] >= min_score) & (df['risk_score'] <= max_score)]

# ========================
# Display Table
# ========================
st.subheader(" Country-Level Crisis Indicators")
st.dataframe(df_filtered.sort_values("risk_score", ascending=False), height=400)

# ========================
# Plot Risk Distribution
# ========================
st.subheader(" Risk Score Distribution")
fig, ax = plt.subplots(figsize=(10, 4))
ax.hist(df['risk_score'], bins=20, color='tomato', edgecolor='black')
ax.set_title("Distribution of Global Crisis Risk Scores")
ax.set_xlabel("Risk Score")
ax.set_ylabel("Number of Countries")
st.pyplot(fig)

# ========================
# Top N Risky Countries
# ========================
st.subheader(" Top 10 Highest Risk Countries")
top_n = df.sort_values("risk_score", ascending=False).head(10)
st.table(top_n[['country', 'risk_score', 'inflation', 'food_insecurity', 'disease_alert']])
