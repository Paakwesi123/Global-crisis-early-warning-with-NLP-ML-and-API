
# Global Crisis Early Warning Dashboard

A real-time, data-driven dashboard that monitors key global crisis indicators — including inflation, food insecurity, and disease outbreaks — and calculates a composite **risk score** to help decision-makers and humanitarian agencies take proactive action.

This project leverages **open data**, **simulated crisis metrics**, and **visual analytics** to provide a country-level risk profile through an interactive Streamlit interface.


##  Features

-  Fetches **live inflation data** from the World Bank API
-  Simulates **food insecurity levels** (1–10 scale)
-  Simulates **disease outbreak alerts** (0–5 scale)
-  Computes a **composite risk score** from all indicators (0–10)
-  Displays risk score distribution and top-risk countries
-  Interactive **Streamlit dashboard** with filtering and charts


##  Tech Stack

| Tool         | Purpose                               |
|--------------|----------------------------------------|
| `Python`     | Core programming logic                 |
| `Pandas`     | Data manipulation and transformation   |
| `Requests`   | API access to World Bank data          |
| `Matplotlib` | Data visualization                     |
| `Streamlit`  | Live dashboard and interface            |



## Installation

### 1. Clone the repository

```bash
git clone https://github.com/your-username/Global-Crisis-Early-Warning.git
cd Global-Crisis-Early-Warning
````

### 2. Install dependencies

```bash
pip install -r requirements.txt
```


##  Usage

### Step 1: Fetch and process data

```bash
python main.py
```

This pulls live inflation data from the World Bank API and simulates other indicators. It generates:

* `data/risk_scores.csv`

### Step 2: Launch the dashboard

```bash
streamlit run dashboard.py
```

### What you’ll see:

*  Country-level risk table
*  Risk score histogram
*  Top 10 highest-risk countries
*  Sidebar filters for score ranges


##  Risk Score Logic

The risk score is calculated based on:

* **Inflation:** capped at 30%, contributing up to 3 points
* **Food Insecurity:** 1–10 scale, contributing up to 4 points
* **Disease Alert:** 0–5 scale, contributing up to 3 points

**Final Score = Inflation (max 3) + Food (×0.4) + Disease (×0.6)**
→ Capped between 0 and 10


##  Live Data Source

* [World Bank Open API](https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG) — annual inflation (%)

Other indicators are simulated for demo purposes but can be replaced with real APIs from WHO, FAO, or ACLED.


##  Example Output (`risk_scores.csv`)

| Country  | Inflation | Food Insecurity | Disease Alert | Risk Score |
| -------- | --------- | --------------- | ------------- | ---------- |
| Ghana    | 31.9      | 8               | 3             | 9.72       |
| France   | 5.1       | 2               | 1             | 3.18       |
| Ethiopia | 29.1      | 10              | 5             | 10.00      |


##  Future Improvements

*  Add real food/disease/conflict APIs (FAO, WHO, ACLED)
*  Integrate global **heat map visualization**
*  Train predictive model for next-month risk forecast
*  Auto-generate PDF reports per country


##  Author

**Andy Teye**
 Data Engineer | Web & App Developer | ML Enthusiast
 [teyeandy24@gmail.com](mailto:teyeandy24@gmail.com)



##  License

This project is open-source under the MIT License.


