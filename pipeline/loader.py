"""
Stage 3: LOAD
--------------
Persists the clean DataFrame to three output targets:
  1. CSV  — for analyst/Excel consumption
  2. JSON — for downstream APIs or dashboards
  3. SQLite DB — for SQL querying and auditability

Also writes a run-level summary report.
"""

import sqlite3
import json
import logging
import os
from pathlib import Path
from datetime import datetime

import pandas as pd

logger = logging.getLogger(__name__)

# Output paths (relative to project root — overridable)
OUTPUT_DIR  = Path(__file__).resolve().parents[1] / "data" / "output"
DB_PATH     = OUTPUT_DIR / "research_radar.db"
CSV_PATH    = OUTPUT_DIR / "research_reports_clean.csv"
JSON_PATH   = OUTPUT_DIR / "research_reports_clean.json"
SUMMARY_PATH = OUTPUT_DIR / "pipeline_run_summary.txt"


def _ensure_output_dir():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Individual loaders
# ---------------------------------------------------------------------------

def save_to_csv(df: pd.DataFrame, path: Path = CSV_PATH) -> str:
    """Save DataFrame to CSV. Returns the path written."""
    _ensure_output_dir()
    df.to_csv(path, index=False)
    logger.info(f"CSV saved → {path}  ({len(df)} rows)")
    return str(path)


def save_to_json(df: pd.DataFrame, path: Path = JSON_PATH) -> str:
    """Save DataFrame to JSON (records orientation). Returns the path written."""
    _ensure_output_dir()

    # Convert non-serialisable types (Timestamps, Categoricals) before dumping
    df_copy = df.copy()
    for col in df_copy.select_dtypes(include=["datetime64[ns]", "datetimetz"]):
        df_copy[col] = df_copy[col].astype(str)
    for col in df_copy.select_dtypes(include=["category"]):
        df_copy[col] = df_copy[col].astype(str)

    df_copy.to_json(path, orient="records", indent=2, default_handler=str)
    logger.info(f"JSON saved → {path}  ({len(df)} rows)")
    return str(path)


def save_to_sqlite(df: pd.DataFrame, db_path: Path = DB_PATH) -> str:
    """
    Load DataFrame into a SQLite database.

    Creates (or replaces) two tables:
      - research_reports : the clean data
      - pipeline_runs    : audit log of each pipeline execution
    """
    _ensure_output_dir()

    df_copy = df.copy()
    # SQLite can't store Pandas Categorical or Timestamp natively
    for col in df_copy.select_dtypes(include=["datetime64[ns]", "datetimetz"]):
        df_copy[col] = df_copy[col].astype(str)
    for col in df_copy.select_dtypes(include=["category"]):
        df_copy[col] = df_copy[col].astype(str)
    for col in df_copy.select_dtypes(include=["bool"]):
        df_copy[col] = df_copy[col].astype(int)

    with sqlite3.connect(db_path) as conn:
        # Main data table
        df_copy.to_sql("research_reports", conn, if_exists="replace", index=False)

        # Audit / run log table
        run_record = pd.DataFrame([{
            "run_at":          datetime.now().isoformat(),
            "records_loaded":  len(df),
            "avg_quality":     round(float(df["quality_score"].mean()), 2) if "quality_score" in df.columns else None,
            "anomalies_found": int(df["_anomaly_count"].sum()) if "_anomaly_count" in df.columns else None,
        }])
        run_record.to_sql("pipeline_runs", conn, if_exists="append", index=False)

        logger.info(f"SQLite saved → {db_path}  (table: research_reports, {len(df)} rows)")

    return str(db_path)


# ---------------------------------------------------------------------------
# Summary Report
# ---------------------------------------------------------------------------

def write_summary_report(df: pd.DataFrame, paths: dict) -> str:
    """
    Write a plain-text summary of the pipeline run.
    Useful as a quick health check without opening any file.
    """
    _ensure_output_dir()

    lines = [
        "=" * 60,
        "  RESEARCHRADAR — PIPELINE RUN SUMMARY",
        f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "=" * 60,
        "",
        f"  Total reports processed : {len(df)}",
    ]

    if "quality_score" in df.columns:
        lines += [
            f"  Avg quality score       : {df['quality_score'].mean():.1f} / 100",
            f"  Good quality records    : {(df['quality_label'] == 'Good').sum()}",
            f"  Fair quality records    : {(df['quality_label'] == 'Fair').sum()}",
            f"  Poor quality records    : {(df['quality_label'] == 'Poor').sum()}",
        ]

    if "_anomaly_count" in df.columns:
        lines.append(f"  Records with anomalies  : {(df['_anomaly_count'] > 0).sum()}")

    if "rating" in df.columns:
        rating_counts = df["rating"].value_counts()
        lines += ["", "  Rating Distribution:", "  " + "-" * 30]
        for rating, count in rating_counts.items():
            lines.append(f"    {rating:<20} {count}")

    if "ticker" in df.columns:
        tickers = df[df["ticker"] != "UNKNOWN"]["ticker"].unique()
        lines += [
            "",
            f"  Unique tickers found    : {len(tickers)}",
            f"  Tickers: {', '.join(sorted(tickers)[:20])}",
        ]

    lines += [
        "",
        "  Output Files:",
        f"    CSV  : {paths.get('csv', 'N/A')}",
        f"    JSON : {paths.get('json', 'N/A')}",
        f"    DB   : {paths.get('db', 'N/A')}",
        "",
        "=" * 60,
    ]

    report_text = "\n".join(lines)

    with open(SUMMARY_PATH, "w") as f:
        f.write(report_text)

    print(report_text)   # Also print to console for visibility
    logger.info(f"Summary report → {SUMMARY_PATH}")
    return str(SUMMARY_PATH)


# ---------------------------------------------------------------------------
# Master Load Function
# ---------------------------------------------------------------------------

def load(df: pd.DataFrame) -> dict:
    """
    Run all three loaders and write the summary report.

    Args:
        df: Clean DataFrame from transformer.transform()

    Returns:
        Dict of output file paths.
    """
    if df.empty:
        logger.error("Cannot load — DataFrame is empty")
        return {}

    paths = {
        "csv":  save_to_csv(df),
        "json": save_to_json(df),
        "db":   save_to_sqlite(df),
    }
    write_summary_report(df, paths)
    return paths
