# ResearchRadar: Automated Financial ETL Pipeline 📊

An end-to-end Python data pipeline designed to ingest unstructured equity research PDFs, extract key financial metrics, evaluate data quality, and load the cleaned dataset into a SQLite database. 

This project was built to automate the manual data extraction process for research analysts, heavily utilizing **Pandas** and **NumPy** for data structuring, missing-value imputation, and anomaly detection.

## 🛠 Tech Stack
* **Language:** Python
* **Data Processing & Analytics:** Pandas, NumPy
* **Extraction:** pdfplumber, Regular Expressions (RegEx)
* **Storage:** SQLite, JSON, CSV

## ⚙️ Pipeline Architecture
1. **EXTRACT:** Ingests raw research PDFs and extracts unstructured text and tables, logging page-level errors without breaking the batch process.
2. **PARSE:** Utilizes finely-tuned RegEx patterns to extract core metrics: Ticker, Rating, Price Target, EPS, Revenue, P/E Ratio, and Market Cap.
3. **TRANSFORM:** 
   * **Coercion & Imputation:** Coerces types and safely handles missing values (e.g., median imputation for numeric fields).
   * **Anomaly Detection:** Flags statistical outliers using both **IQR bounds** and **Z-score** methodologies.
   * **Quality Scoring:** Dynamically assigns a data fidelity score (0-100) to each record based on completeness and anomaly flags.
4. **LOAD:** Persists the cleaned, structured DataFrame to a SQLite database (with an automated audit log of pipeline runs), alongside CSV and JSON formats for downstream consumption.

## 🚀 Pipeline Run Summary
*============================================================
  RESEARCHRADAR — PIPELINE RUN SUMMARY
  2026-04-24 00:41:12
============================================================

  Total reports processed : 36
  Avg quality score       : 69.0 / 100
  Good quality records    : 0
  Fair quality records    : 36
  Poor quality records    : 0
  Records with anomalies  : 7

  Rating Distribution:
  ------------------------------
    Underperform         8
    Hold                 8
    Strong Buy           5
    Outperform           5
    Neutral              4
    Sell                 3
    Buy                  3

  Unique tickers found    : 20
  Tickers: AAPL, AMZN, BRK, CVX, GOOGL, GS, HD, JNJ, JPM, MA, META, MSFT, NVDA, PFE, PG, TSLA, TTM, UNH, WMT, XOM

  Output Files:
    CSV  : C:\Users\Sarva\OneDrive\Desktop\ResearchRadar\data\output\research_reports_clean.csv
    JSON : C:\Users\Sarva\OneDrive\Desktop\ResearchRadar\data\output\research_reports_clean.json
    DB   : C:\Users\Sarva\OneDrive\Desktop\ResearchRadar\data\output\research_radar.db

============================================================*