import requests
import pandas as pd
import random
import os


# World Bank API for Inflation

print("Fetching inflation data from World Bank...")
url = "http://api.worldbank.org/v2/country/all/indicator/FP.CPI.TOTL.ZG?format=json&date=2022"
response = requests.get(url)
data = response.json()

# Extract data from the second element of the response
records = []
if len(data) > 1:
    for entry in data[1]:
        country = entry['country']['value']
        inflation = entry['value']
        if inflation is not None:
            records.append({
                'country': country,
                'inflation': round(inflation, 2)
            })

# Convert to DataFrame
inflation_df = pd.DataFrame(records)


# Simulate Other Indicators

print("Simulating food insecurity and disease outbreak levels...")
random.seed(42)  # for reproducibility

inflation_df['food_insecurity'] = [random.randint(1, 10) for _ in range(len(inflation_df))]
inflation_df['disease_alert'] = [random.randint(0, 5) for _ in range(len(inflation_df))]  # 0 = no alert, 5 = critical


# Risk Score Calculation (0-10)

def compute_risk(row):
    score = 0
    score += min(row['inflation'] / 10, 3)  # cap inflation impact at 3
    score += row['food_insecurity'] * 0.4   # up to 4
    score += row['disease_alert'] * 0.6     # up to 3
    return round(min(score, 10), 2)

inflation_df['risk_score'] = inflation_df.apply(compute_risk, axis=1)


# Save to CSV

os.makedirs("data", exist_ok=True)
inflation_df.to_csv("data/risk_scores.csv", index=False)
print("Saved risk scores to data/risk_scores.csv")
