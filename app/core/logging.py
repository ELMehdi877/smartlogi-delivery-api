import logging
import sys

from app.core.config import settings

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def setup_logging() -> None:
    """Configure le logger du package app (évite les doublons avec Uvicorn)."""
    app_logger = logging.getLogger("app")
    level = logging.DEBUG if settings.DEBUG else logging.INFO
    app_logger.setLevel(level)

    if app_logger.handlers:
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(fmt=LOG_FORMAT, datefmt=DATE_FORMAT))
    app_logger.addHandler(handler)
    app_logger.propagate = False
