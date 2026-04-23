"""
Stage 1: EXTRACT
----------------
Ingests raw PDF files from data/raw_pdfs/ and extracts text + tables.
Supports pdfplumber for structured extraction.
Falls back gracefully if a page is unreadable.
"""

import pdfplumber
import pandas as pd
import os
import logging
from pathlib import Path
from datetime import datetime

# Set up logger for this module
logger = logging.getLogger(__name__)


def extract_text_from_pdf(pdf_path: str) -> dict:
    """
    Extract raw text and basic metadata from a single PDF.

    Args:
        pdf_path: Path to the PDF file.

    Returns:
        A dict with keys: filename, num_pages, pages (list of page text), extracted_at
    """
    pdf_path = Path(pdf_path)

    if not pdf_path.exists():
        logger.error(f"File not found: {pdf_path}")
        return {}

    result = {
        "filename": pdf_path.name,
        "filepath": str(pdf_path),
        "num_pages": 0,
        "pages": [],
        "extracted_at": datetime.now().isoformat(),
        "extraction_errors": [],
    }

    try:
        with pdfplumber.open(pdf_path) as pdf:
            result["num_pages"] = len(pdf.pages)

            for i, page in enumerate(pdf.pages):
                try:
                    text = page.extract_text()
                    result["pages"].append({
                        "page_num": i + 1,
                        "text": text if text else "",
                        "char_count": len(text) if text else 0,
                    })
                except Exception as e:
                    # Log the bad page but keep going — never crash the full run
                    logger.warning(f"Could not extract page {i+1} of {pdf_path.name}: {e}")
                    result["extraction_errors"].append({"page": i + 1, "error": str(e)})
                    result["pages"].append({
                        "page_num": i + 1,
                        "text": "",
                        "char_count": 0,
                    })

    except Exception as e:
        logger.error(f"Failed to open PDF {pdf_path.name}: {e}")
        result["extraction_errors"].append({"page": "ALL", "error": str(e)})

    logger.info(
        f"Extracted {pdf_path.name}: {result['num_pages']} pages, "
        f"{len(result['extraction_errors'])} errors"
    )
    return result


def extract_tables_from_pdf(pdf_path: str) -> list[pd.DataFrame]:
    """
    Extract all tables from a PDF as a list of DataFrames.
    Each table detected by pdfplumber becomes one DataFrame.

    Args:
        pdf_path: Path to the PDF file.

    Returns:
        List of DataFrames (one per detected table).
    """
    pdf_path = Path(pdf_path)
    tables = []

    try:
        with pdfplumber.open(pdf_path) as pdf:
            for i, page in enumerate(pdf.pages):
                try:
                    page_tables = page.extract_tables()
                    for j, table in enumerate(page_tables):
                        if not table or len(table) < 2:
                            continue  # Skip empty or header-only tables

                        # Use first row as column headers
                        headers = table[0]
                        rows = table[1:]

                        # Clean up None headers
                        headers = [
                            str(h).strip() if h else f"col_{k}"
                            for k, h in enumerate(headers)
                        ]

                        df = pd.DataFrame(rows, columns=headers)
                        df["_source_file"] = pdf_path.name
                        df["_source_page"] = i + 1
                        df["_table_index"] = j
                        tables.append(df)

                except Exception as e:
                    logger.warning(f"Table extraction failed on page {i+1}: {e}")

    except Exception as e:
        logger.error(f"Could not open {pdf_path.name} for table extraction: {e}")

    logger.info(f"Found {len(tables)} tables in {pdf_path.name}")
    return tables


def batch_extract(input_dir: str) -> list[dict]:
    """
    Run extraction on ALL PDFs in a directory.

    Args:
        input_dir: Path to folder containing PDF files.

    Returns:
        List of extraction result dicts (one per PDF).
    """
    input_dir = Path(input_dir)
    pdf_files = sorted(input_dir.glob("*.pdf"))

    if not pdf_files:
        logger.warning(f"No PDF files found in {input_dir}")
        return []

    logger.info(f"Starting batch extraction: {len(pdf_files)} PDFs found in {input_dir}")
    results = []

    for pdf_file in pdf_files:
        logger.info(f"Processing: {pdf_file.name}")
        result = extract_text_from_pdf(str(pdf_file))
        if result:
            results.append(result)

    logger.info(f"Batch extraction complete: {len(results)}/{len(pdf_files)} PDFs processed successfully")
    return results
