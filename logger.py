from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from config import app_dir


def setup_logger() -> logging.Logger:
    logger = logging.getLogger("markdown_converter")
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    log_dir = app_dir() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    handler = RotatingFileHandler(
        log_dir / "app.log",
        maxBytes=1_000_000,
        backupCount=5,
        encoding="utf-8",
    )
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s - %(message)s")
    )

    logger.addHandler(handler)
    return logger
