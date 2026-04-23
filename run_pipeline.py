"""
ResearchRadar — Main Pipeline Orchestrator
==========================================
Run this file to execute the full ETL pipeline end-to-end.

Usage:
    python run_pipeline.py                    # uses default data/raw_pdfs/ folder
    python run_pipeline.py --input /my/pdfs   # custom input directory
    python run_pipeline.py --demo             # generates sample PDFs and runs pipeline

Pipeline Stages:
    [1] EXTRACT  — PDF ingestion and text/table extraction
    [2] PARSE    — Regex-based structured field extraction
    [3] TRANSFORM — Type coercion, missing values, anomaly detection, quality scoring
    [4] LOAD     — CSV, JSON, SQLite output + summary report
"""

import argparse
import logging
import sys
import time
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pipeline.extractor   import batch_extract
from pipeline.parser      import parse_batch
from pipeline.transformer import transform
from pipeline.loader      import load
from utils.logger         import setup_logger
from utils.demo_data      import generate_demo_pdfs


def run_pipeline(input_dir: str) -> dict:
    """
    Execute all four ETL stages in sequence.

    Args:
        input_dir: Path to directory containing PDF files.

    Returns:
        Dict of output file paths from the load stage.
    """
    logger = logging.getLogger(__name__)
    total_start = time.time()

    print("\n" + "=" * 60)
    print("  RESEARCHRADAR ETL PIPELINE")
    print("=" * 60 + "\n")

    # ------------------------------------------------------------------ #
    # STAGE 1 — EXTRACT
    # ------------------------------------------------------------------ #
    print("▶  Stage 1/4 — EXTRACT: Reading PDFs...")
    t0 = time.time()
    extraction_results = batch_extract(input_dir)

    if not extraction_results:
        logger.error(f"No PDFs found or extracted from: {input_dir}")
        print(f"\n❌ No PDFs found in '{input_dir}'.")
        print("   Tip: Run with --demo to generate sample data.\n")
        sys.exit(1)

    print(f"   ✔ Extracted {len(extraction_results)} PDFs  ({time.time()-t0:.1f}s)\n")

    # ------------------------------------------------------------------ #
    # STAGE 2a — PARSE
    # ------------------------------------------------------------------ #
    print("▶  Stage 2/4 — PARSE: Extracting structured fields...")
    t0 = time.time()
    parsed_records = parse_batch(extraction_results)
    print(f"   ✔ Parsed {len(parsed_records)} records  ({time.time()-t0:.1f}s)\n")

    # ------------------------------------------------------------------ #
    # STAGE 2b–3 — TRANSFORM
    # ------------------------------------------------------------------ #
    print("▶  Stage 3/4 — TRANSFORM: Cleaning, typing, anomaly detection...")
    t0 = time.time()
    clean_df = transform(parsed_records)
    print(f"   ✔ Transformed {len(clean_df)} records  ({time.time()-t0:.1f}s)\n")

    # ------------------------------------------------------------------ #
    # STAGE 4 — LOAD
    # ------------------------------------------------------------------ #
    print("▶  Stage 4/4 — LOAD: Saving to CSV, JSON, SQLite...\n")
    t0 = time.time()
    output_paths = load(clean_df)
    print(f"\n   ✔ Loaded to {len(output_paths)} targets  ({time.time()-t0:.1f}s)")

    # ------------------------------------------------------------------ #
    # DONE
    # ------------------------------------------------------------------ #
    total_elapsed = time.time() - total_start
    print(f"\n✅ Pipeline complete in {total_elapsed:.1f}s\n")
    return output_paths


def main():
    parser = argparse.ArgumentParser(
        description="ResearchRadar: Automated Research PDF Data Extraction Pipeline"
    )
    parser.add_argument(
        "--input",
        type=str,
        default=str(Path(__file__).parent / "data" / "raw_pdfs"),
        help="Directory containing input PDF files (default: data/raw_pdfs/)",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Generate synthetic sample PDFs and run the pipeline on them",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity (default: INFO)",
    )
    args = parser.parse_args()

    # Configure logging
    log_dir = Path(__file__).parent / "logs"
    setup_logger(level=args.log_level, log_dir=str(log_dir))

    # Generate demo PDFs if requested
    if args.demo:
        demo_dir = Path(__file__).parent / "data" / "raw_pdfs"
        print(f"🔧 Generating demo PDFs in {demo_dir}...")
        generate_demo_pdfs(str(demo_dir), count=15)
        args.input = str(demo_dir)

    run_pipeline(args.input)


if __name__ == "__main__":
    main()
