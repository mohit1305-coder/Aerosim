"""Structured logging configuration for AeroSim."""

import logging
import sys


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configure root application logger with consistent engineering format."""
    log_level = getattr(logging, level.upper(), logging.INFO)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    logger = logging.getLogger("aerosim")
    logger.setLevel(log_level)
    if not logger.handlers:
        logger.addHandler(handler)
    logger.propagate = False
    return logger


logger = configure_logging()
