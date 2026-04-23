"""
Stage 2a: PARSE (part of Transform)
-------------------------------------
Takes raw text extracted from PDFs and parses structured fields:
- Report title
- Date
- Ticker / company name
- Price target
- Analyst rating
- Key financial metrics (EPS, Revenue, PE ratio, etc.)

Uses regex patterns tuned for research report formats.
"""

import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Regex Patterns — centralised here so they're easy to update
# ---------------------------------------------------------------------------

PATTERNS = {
    # Dates in common research report formats: "January 15, 2024" or "15 Jan 2024" or "2024-01-15"
    "date": [
        r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b",
        r"\b(\d{4}-\d{2}-\d{2})\b",
        r"\b(\w+ \d{1,2},?\s{0,2}\d{4})\b",
    ],

    # Stock ticker: 1-5 uppercase letters, often in brackets or standalone
    "ticker": [
        r"\bTicker[:\s]+([A-Z]{1,5})\b",
        r"\bSymbol[:\s]+([A-Z]{1,5})\b",
        r"\(([A-Z]{2,5})\)",  # e.g. (AAPL)
        r"\b([A-Z]{2,5})\s*[-:]\s*(?:NYSE|NASDAQ|NSE|BSE)",
    ],

    # Price target
    "price_target": [
        r"(?:Price\s+Target|PT|Target\s+Price)[:\s]*\$?\s*([\d,]+\.?\d*)",
        r"(?:target of|target:)\s*\$?\s*([\d,]+\.?\d*)",
    ],

    # Analyst rating
    "rating": [
        r"\b(Strong Buy|Strong Sell|Outperform|Underperform|Overweight|Underweight|Buy|Sell|Hold|Neutral|Market Perform|Accumulate|Reduce)\b",
    ],

    # EPS
    "eps": [
        r"(?:EPS|Earnings Per Share)[:\s]*\$?\s*(-?[\d,]+\.?\d*)",
        r"(?:FY\d{2,4}\s+EPS)[:\s]*\$?\s*(-?[\d,]+\.?\d*)",
    ],

    # Revenue
    "revenue": [
        r"(?:Revenue|Net Revenue|Total Revenue)[:\s]*\$?\s*([\d,]+\.?\d*)\s*(?:bn|mn|B|M|billion|million)?",
        r"(?:Sales)[:\s]*\$?\s*([\d,]+\.?\d*)\s*(?:bn|mn|B|M|billion|million)?",
    ],

    # P/E ratio
    "pe_ratio": [
        r"(?:P/E|PE Ratio|Price.to.Earnings)[:\s]*([\d,]+\.?\d*)x?",
        r"(?:trading at)\s*([\d,]+\.?\d*)x\s+(?:P/E|earnings)",
    ],

    # Market cap
    "market_cap": [
        r"(?:Market Cap|Mkt Cap|Market Capitalization)[:\s]*\$?\s*([\d,]+\.?\d*)\s*(?:bn|mn|B|M|T|billion|million|trillion)?",
    ],
}


def _first_match(text: str, pattern_list: list) -> Optional[str]:
    """Try each pattern in the list; return the first captured group that matches."""
    for pattern in pattern_list:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return None


def parse_report_fields(text: str, filename: str = "") -> dict:
    """
    Parse a single report's full text into structured fields.

    Args:
        text:     Full concatenated text of the PDF.
        filename: Original filename (used to populate the source field).

    Returns:
        Dict of extracted fields. Missing fields are None.
    """
    if not text or not text.strip():
        logger.warning(f"Empty text received for parsing (source: {filename})")
        return _empty_record(filename)

    record = {
        "source_file":   filename,
        "date":          _first_match(text, PATTERNS["date"]),
        "ticker":        _first_match(text, PATTERNS["ticker"]),
        "price_target":  _first_match(text, PATTERNS["price_target"]),
        "rating":        _first_match(text, PATTERNS["rating"]),
        "eps":           _first_match(text, PATTERNS["eps"]),
        "revenue":       _first_match(text, PATTERNS["revenue"]),
        "pe_ratio":      _first_match(text, PATTERNS["pe_ratio"]),
        "market_cap":    _first_match(text, PATTERNS["market_cap"]),
        "text_length":   len(text),
    }

    # Count how many fields we actually found (excluding always-populated ones)
    optional_fields = ["date", "ticker", "price_target", "rating", "eps", "revenue", "pe_ratio", "market_cap"]
    record["fields_extracted"] = sum(1 for f in optional_fields if record[f] is not None)

    logger.debug(
        f"{filename}: extracted {record['fields_extracted']}/8 fields — "
        f"ticker={record['ticker']}, rating={record['rating']}, PT={record['price_target']}"
    )
    return record


def _empty_record(filename: str) -> dict:
    """Return a blank record with all fields as None."""
    return {
        "source_file":      filename,
        "date":             None,
        "ticker":           None,
        "price_target":     None,
        "rating":           None,
        "eps":              None,
        "revenue":          None,
        "pe_ratio":         None,
        "market_cap":       None,
        "text_length":      0,
        "fields_extracted": 0,
    }


def parse_batch(extraction_results: list) -> list[dict]:
    """
    Parse all extraction results from batch_extract().

    Args:
        extraction_results: List of dicts returned by extractor.batch_extract().

    Returns:
        List of parsed record dicts.
    """
    records = []
    for result in extraction_results:
        filename = result.get("filename", "unknown")
        pages = result.get("pages", [])

        # Concatenate all page text into one string for pattern matching
        full_text = "\n".join(p.get("text", "") for p in pages if p.get("text"))

        record = parse_report_fields(full_text, filename)
        records.append(record)

    logger.info(f"Parsed {len(records)} reports")
    return records
