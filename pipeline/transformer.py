"""
Stage 2b: TRANSFORM & CLEAN
-----------------------------
This is the heart of the pipeline — where raw parsed strings become
a clean, typed, analytics-ready DataFrame.

Demonstrates:
  - DataFrame manipulation (Pandas)
  - Vectorised numeric operations (NumPy)
  - Missing value strategies
  - Outlier / anomaly detection using IQR and Z-score
  - Data quality scoring per record
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Type Coercion Helpers
# ---------------------------------------------------------------------------

def _coerce_numeric(series: pd.Series, col_name: str) -> pd.Series:
    """
    Convert a string series to float, stripping commas and currency symbols.
    Logs how many values failed to convert.
    """
    cleaned = (
        series
        .astype(str)
        .str.replace(r"[$,]", "", regex=True)   # strip $ and commas
        .str.strip()
        .replace({"None": np.nan, "nan": np.nan, "": np.nan})
    )
    numeric = pd.to_numeric(cleaned, errors="coerce")
    failed = numeric.isna().sum() - series.isna().sum()
    if failed > 0:
        logger.warning(f"[{col_name}] {failed} values could not be coerced to numeric → set to NaN")
    return numeric


def _coerce_dates(series: pd.Series) -> pd.Series:
    """Parse date strings to datetime objects. Invalid dates become NaT."""
    return pd.to_datetime(series, errors="coerce")


# ---------------------------------------------------------------------------
# Missing Value Handler
# ---------------------------------------------------------------------------

def handle_missing_values(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply a deliberate missing-value strategy per column type.

    Numeric columns  → fill with column median (robust to outliers)
    Date column      → leave as NaT (no sensible imputation)
    String columns   → fill with "UNKNOWN"

    Returns a copy of the DataFrame with a new column `_imputed_fields`
    showing which fields were filled in for each row.
    """
    df = df.copy()
    numeric_cols = ["price_target", "eps", "revenue", "pe_ratio", "market_cap"]
    string_cols  = ["ticker", "rating"]

    imputed_log = []

    for col in numeric_cols:
        if col not in df.columns:
            continue
        missing_mask = df[col].isna()
        if missing_mask.any():
            median_val = df[col].median()
            df.loc[missing_mask, col] = median_val
            count = missing_mask.sum()
            logger.info(f"[{col}] Filled {count} NaN(s) with median ({median_val:.2f})")
        imputed_log.append((col, missing_mask))

    for col in string_cols:
        if col not in df.columns:
            continue
        missing_mask = df[col].isna() | (df[col] == "")
        if missing_mask.any():
            df.loc[missing_mask, col] = "UNKNOWN"
            logger.info(f"[{col}] Filled {missing_mask.sum()} missing values with 'UNKNOWN'")
        imputed_log.append((col, missing_mask))

    # Record which fields were imputed per row
    df["_imputed_fields"] = ""
    for col, mask in imputed_log:
        df.loc[mask, "_imputed_fields"] += col + ";"

    return df


# ---------------------------------------------------------------------------
# Anomaly / Outlier Detection
# ---------------------------------------------------------------------------

def detect_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    """
    Flag statistical anomalies in numeric columns using two methods:

    1. IQR method  — flags values outside [Q1 - 1.5*IQR, Q3 + 1.5*IQR]
    2. Z-score     — flags values with |z| > 3

    Adds boolean columns: `_anomaly_<col>` for each numeric col checked.
    Adds summary column: `_anomaly_count` = total anomaly flags per row.
    """
    df = df.copy()
    numeric_cols = ["price_target", "eps", "revenue", "pe_ratio", "market_cap"]
    anomaly_cols = []

    for col in numeric_cols:
        if col not in df.columns or df[col].dropna().empty:
            continue

        col_data = df[col]

        # --- IQR ---
        q1 = col_data.quantile(0.25)
        q3 = col_data.quantile(0.75)
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        iqr_flag = (col_data < lower) | (col_data > upper)

        # --- Z-score (NumPy vectorised) ---
        mean  = col_data.mean()
        std   = col_data.std()
        if std > 0:
            z_scores = np.abs((col_data - mean) / std)
            z_flag   = z_scores > 3
        else:
            z_flag = pd.Series(False, index=df.index)

        # Combined: flag if EITHER method triggers
        combined_flag = iqr_flag | z_flag
        flag_col = f"_anomaly_{col}"
        df[flag_col] = combined_flag
        anomaly_cols.append(flag_col)

        if combined_flag.any():
            logger.warning(
                f"[{col}] {combined_flag.sum()} anomalies detected "
                f"(IQR bounds: [{lower:.2f}, {upper:.2f}])"
            )

    df["_anomaly_count"] = df[anomaly_cols].sum(axis=1).astype(int)
    return df


# ---------------------------------------------------------------------------
# Data Quality Scorer
# ---------------------------------------------------------------------------

def score_data_quality(df: pd.DataFrame) -> pd.DataFrame:
    """
    Assign each row a data quality score (0–100) based on:
      - % of key fields that are non-null and non-UNKNOWN  (60 pts)
      - No anomaly flags                                   (25 pts)
      - Text was extractable (text_length > 0)             (15 pts)
    """
    df = df.copy()
    key_fields = ["date", "ticker", "price_target", "rating", "eps", "revenue", "pe_ratio", "market_cap"]

    # How many key fields are present and meaningful?
    def field_score(row):
        present = 0
        for f in key_fields:
            val = row.get(f)
            if val is not None and str(val) not in ("UNKNOWN", "nan", "", "NaT"):
                present += 1
        return (present / len(key_fields)) * 60

    df["_quality_field_score"]   = df.apply(field_score, axis=1)

    anomaly_count                = df.get("_anomaly_count", pd.Series(0, index=df.index))
    df["_quality_anomaly_score"] = np.where(anomaly_count == 0, 25, np.maximum(0, 25 - anomaly_count * 5))

    text_ok                      = (df.get("text_length", 0) > 100).astype(int)
    df["_quality_text_score"]    = text_ok * 15

    df["quality_score"] = (
        df["_quality_field_score"]
        + df["_quality_anomaly_score"]
        + df["_quality_text_score"]
    ).round(1)

    # Label: Good / Fair / Poor
    df["quality_label"] = pd.cut(
        df["quality_score"],
        bins=[-1, 40, 70, 100],
        labels=["Poor", "Fair", "Good"],
    )

    logger.info(
        f"Quality distribution:\n{df['quality_label'].value_counts().to_string()}"
    )
    return df


# ---------------------------------------------------------------------------
# Master Transform Function
# ---------------------------------------------------------------------------

def transform(parsed_records: list) -> pd.DataFrame:
    """
    Full transform stage: takes raw parsed records → clean, typed, scored DataFrame.

    Steps:
        1. Build raw DataFrame
        2. Coerce types
        3. Handle missing values
        4. Detect anomalies
        5. Score data quality
        6. Add pipeline metadata

    Args:
        parsed_records: List of dicts from parser.parse_batch()

    Returns:
        Clean, enriched DataFrame ready for loading.
    """
    if not parsed_records:
        logger.error("No records to transform — returning empty DataFrame")
        return pd.DataFrame()

    df = pd.DataFrame(parsed_records)
    logger.info(f"Transform started: {len(df)} records, {len(df.columns)} raw columns")

    # --- 1. Coerce numeric columns ---
    for col in ["price_target", "eps", "revenue", "pe_ratio", "market_cap"]:
        if col in df.columns:
            df[col] = _coerce_numeric(df[col], col)

    # --- 2. Coerce date ---
    if "date" in df.columns:
        df["date"] = _coerce_dates(df["date"])

    # --- 3. Normalise rating to title case ---
    if "rating" in df.columns:
        df["rating"] = df["rating"].str.title()

    # --- 4. Handle missing values ---
    df = handle_missing_values(df)

    # --- 5. Detect anomalies ---
    df = detect_anomalies(df)

    # --- 6. Score data quality ---
    df = score_data_quality(df)

    # --- 7. Add pipeline run metadata ---
    df["_pipeline_run_at"] = datetime.now().isoformat()

    # --- 8. Sort by quality score descending ---
    df = df.sort_values("quality_score", ascending=False).reset_index(drop=True)

    logger.info(
        f"Transform complete: {len(df)} records. "
        f"Avg quality score: {df['quality_score'].mean():.1f}"
    )
    return df
