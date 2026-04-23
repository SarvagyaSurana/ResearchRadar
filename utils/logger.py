"""
Centralised logging setup for ResearchRadar.
Logs to both the console (with colour-coded levels) and a rotating file.
"""

import logging
import os
from datetime import datetime
from pathlib import Path


def setup_logger(level: str = "INFO", log_dir: str = "logs") -> None:
    """
    Configure the root logger for the pipeline.

    Args:
        level:   Logging level string ("DEBUG", "INFO", "WARNING", "ERROR").
        log_dir: Directory where log files are written.
    """
    Path(log_dir).mkdir(parents=True, exist_ok=True)

    log_filename = Path(log_dir) / f"pipeline_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

    numeric_level = getattr(logging, level.upper(), logging.INFO)

    # Format: timestamp | level | module | message
    fmt = "%(asctime)s | %(levelname)-8s | %(name)-30s | %(message)s"
    datefmt = "%Y-%m-%d %H:%M:%S"

    logging.basicConfig(
        level=numeric_level,
        format=fmt,
        datefmt=datefmt,
        handlers=[
            logging.StreamHandler(),                              # console
            logging.FileHandler(log_filename, encoding="utf-8"), # file
        ],
    )

    # Silence noisy third-party loggers
    for noisy in ["pdfminer", "PIL", "urllib3"]:
        logging.getLogger(noisy).setLevel(logging.WARNING)

    logging.getLogger(__name__).info(f"Logger initialised → {log_filename}")
