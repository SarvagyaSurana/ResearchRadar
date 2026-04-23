"""
Demo Data Generator
--------------------
Creates realistic synthetic equity research PDFs so you can run and demo
the full pipeline without needing real documents.

Each generated PDF mimics the structure of a basic sell-side research note:
  - Header with company name, ticker, date
  - Analyst rating and price target
  - Key financials table (EPS, Revenue, P/E, Market Cap)
  - Short commentary paragraph
  - Intentional data quality issues in ~20% of records (for anomaly showcase)
"""

import random
import os
from pathlib import Path
from datetime import datetime, timedelta

from fpdf import FPDF


# ---------------------------------------------------------------------------
# Realistic fake data pools
# ---------------------------------------------------------------------------

COMPANIES = [
    ("Apple Inc.",           "AAPL",  "Technology"),
    ("Microsoft Corp.",      "MSFT",  "Technology"),
    ("JPMorgan Chase",       "JPM",   "Financials"),
    ("Goldman Sachs",        "GS",    "Financials"),
    ("ExxonMobil Corp.",     "XOM",   "Energy"),
    ("Tesla Inc.",           "TSLA",  "Consumer Disc."),
    ("Amazon.com Inc.",      "AMZN",  "Consumer Disc."),
    ("Johnson & Johnson",    "JNJ",   "Healthcare"),
    ("Pfizer Inc.",          "PFE",   "Healthcare"),
    ("Chevron Corp.",        "CVX",   "Energy"),
    ("Alphabet Inc.",        "GOOGL", "Technology"),
    ("Meta Platforms",       "META",  "Technology"),
    ("Berkshire Hathaway",   "BRK",   "Financials"),
    ("UnitedHealth Group",   "UNH",   "Healthcare"),
    ("Visa Inc.",            "V",     "Financials"),
    ("Nvidia Corp.",         "NVDA",  "Technology"),
    ("Procter & Gamble",     "PG",    "Consumer Staples"),
    ("Walmart Inc.",         "WMT",   "Consumer Staples"),
    ("Home Depot",           "HD",    "Consumer Disc."),
    ("Mastercard Inc.",      "MA",    "Financials"),
]

RATINGS   = ["Buy", "Strong Buy", "Hold", "Sell", "Outperform", "Neutral", "Underperform"]
ANALYSTS  = ["Sarah Mitchell", "David Chen", "Priya Nair", "James O'Brien",
             "Anika Patel", "Robert Schwartz", "Yuki Tanaka"]
BANKS     = ["Morgan Stanley", "Goldman Sachs Research", "JP Morgan Equity Research",
             "Deutsche Bank", "Citi Research", "UBS Global Research"]


def _random_date(start_year: int = 2022) -> str:
    start = datetime(start_year, 1, 1)
    delta = datetime.now() - start
    rand_date = start + timedelta(days=random.randint(0, delta.days))
    return rand_date.strftime("%B %d, %Y")


def _random_financials(ticker: str, inject_anomaly: bool = False) -> dict:
    """Generate plausible financial metrics. Inject outliers if flagged."""
    base = {
        "AAPL": (195, 6.5, 28, 3050),
        "MSFT": (380, 11.2, 34, 2800),
        "JPM":  (170, 16.8, 10, 490),
        "TSLA": (240, 3.5, 65, 760),
        "NVDA": (880, 26.0, 45, 2180),
    }
    b_price, b_eps, b_pe, b_mcap = base.get(ticker, (100, 5.0, 20, 500))

    jitter = lambda v, pct: round(v * (1 + random.uniform(-pct, pct)), 2)

    data = {
        "price_target": jitter(b_price, 0.15),
        "eps":          jitter(b_eps,   0.20),
        "pe_ratio":     jitter(b_pe,    0.10),
        "market_cap":   jitter(b_mcap,  0.05),
        "revenue":      round(random.uniform(20, 400), 1),
    }

    if inject_anomaly:
        # Spike one field to ~10x its value to trigger anomaly detection
        spike_field = random.choice(["price_target", "eps", "pe_ratio"])
        data[spike_field] = round(data[spike_field] * random.uniform(8, 12), 2)

    return data


def _make_pdf(company: str, ticker: str, sector: str, output_path: str,
              inject_anomaly: bool = False, missing_fields: bool = False) -> None:
    """Create a single research report PDF."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    bank    = random.choice(BANKS)
    analyst = random.choice(ANALYSTS)
    date    = _random_date()
    rating  = random.choice(RATINGS)
    fins    = _random_financials(ticker, inject_anomaly=inject_anomaly)

    # ---- Header ----
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, bank, ln=True, align="C")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, "Equity Research - Initiating Coverage", ln=True, align="C")
    pdf.ln(4)

    pdf.set_draw_color(0, 0, 0)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(5)

    # ---- Company block ----
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 8, f"{company} ({ticker})", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, f"Sector: {sector}", ln=True)
    pdf.cell(0, 6, f"Date: {date}", ln=True)
    pdf.cell(0, 6, f"Analyst: {analyst}", ln=True)
    pdf.ln(4)

    # ---- Rating box ----
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(60, 8, f"Rating: {rating}", border=1, ln=False)
    if not missing_fields:
        pdf.cell(80, 8, f"Price Target: ${fins['price_target']:.2f}", border=1, ln=True)
    else:
        pdf.cell(80, 8, "Price Target: N/A", border=1, ln=True)
    pdf.ln(5)

    # ---- Key financials table ----
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Key Financial Metrics", ln=True)
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(80, 7, "Metric", border=1)
    pdf.cell(60, 7, "Value", border=1, ln=True)

    pdf.set_font("Helvetica", "", 10)

    rows = [
        ("EPS (TTM)",                f"${fins['eps']:.2f}"),
        ("Revenue ($ Bn)",           f"${fins['revenue']:.1f}B"),
        ("P/E Ratio",                f"{fins['pe_ratio']:.1f}x"),
        ("Market Cap ($ Bn)",        f"${fins['market_cap']:.0f}B"),
    ]
    if missing_fields:
        rows[1] = ("Revenue ($ Bn)", "-")   # intentionally missing

    for label, value in rows:
        pdf.cell(80, 7, label, border=1)
        pdf.cell(60, 7, value, border=1, ln=True)
    pdf.ln(6)

    # ---- Investment thesis ----
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Investment Thesis", ln=True)
    pdf.set_font("Helvetica", "", 10)

    thesis_templates = [
        f"We initiate coverage of {company} ({ticker}) with a {rating} rating and a 12-month "
        f"price target of ${fins['price_target']:.2f}. The company demonstrates robust fundamentals "
        f"with EPS of ${fins['eps']:.2f} and a market capitalisation of ${fins['market_cap']:.0f}B. "
        f"Our analysis of the {sector} sector supports a constructive view.",

        f"{company} remains a compelling opportunity in the {sector} space. At current valuations, "
        f"the stock trades at {fins['pe_ratio']:.1f}x earnings, which we believe undervalues its "
        f"long-term growth potential. We set our price target at ${fins['price_target']:.2f} "
        f"and assign a {rating} recommendation.",

        f"Following our in-depth review of {company}'s ({ticker}) business model and competitive "
        f"positioning within {sector}, we are establishing a {rating} rating. Our target of "
        f"${fins['price_target']:.2f} is based on a discounted cash flow analysis and peer "
        f"multiple comparisons. Revenue of ${fins['revenue']:.1f}B supports our thesis.",
    ]

    pdf.multi_cell(0, 6, random.choice(thesis_templates))
    pdf.ln(4)

    # ---- Risk factors ----
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Key Risks", ln=True)
    pdf.set_font("Helvetica", "", 10)
    risks = [
        "- Macroeconomic headwinds and interest rate sensitivity",
        "- Regulatory changes affecting sector-wide profitability",
        "- Competitive pressure from emerging market entrants",
        "- FX volatility impacting international revenue streams",
    ]
    for risk in random.sample(risks, k=2):
        pdf.cell(0, 6, risk, ln=True)

    pdf.ln(8)
    pdf.set_font("Helvetica", "I", 8)
    pdf.cell(0, 5, "This report is for informational purposes only. Past performance is not indicative of future results.", ln=True)

    pdf.output(output_path)


def generate_demo_pdfs(output_dir: str, count: int = 15) -> list:
    """
    Generate `count` synthetic research PDFs in `output_dir`.

    About 20% of generated PDFs will have injected anomalies or missing fields
    to demonstrate the pipeline's data quality features.

    Args:
        output_dir: Directory to write PDF files into.
        count:      Number of PDFs to generate (default 15).

    Returns:
        List of generated file paths.
    """
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    companies  = random.sample(COMPANIES, min(count, len(COMPANIES)))
    # Pad with repeats if count > unique companies
    while len(companies) < count:
        companies.append(random.choice(COMPANIES))

    generated = []

    for i, (company, ticker, sector) in enumerate(companies[:count]):
        inject_anomaly = (i % 5 == 4)    # every 5th report has an anomaly
        missing_fields = (i % 7 == 6)    # every 7th report has missing fields

        filename = f"report_{str(i+1).zfill(3)}_{ticker}.pdf"
        filepath = str(Path(output_dir) / filename)

        _make_pdf(
            company=company,
            ticker=ticker,
            sector=sector,
            output_path=filepath,
            inject_anomaly=inject_anomaly,
            missing_fields=missing_fields,
        )
        print(f"  Created: {filename}  {'⚠ anomaly injected' if inject_anomaly else ''}  {'⚠ missing fields' if missing_fields else ''}")
        generated.append(filepath)

    print(f"\n✔ {len(generated)} demo PDFs generated in {output_dir}\n")
    return generated
