"""Centralized logging configuration for IndicQuest V3."""

from __future__ import annotations

import logging


def setup_logging(level: int = logging.INFO) -> None:
    """Configure root logging format and level for pipeline CLI runs.

    Args:
        level: Standard Python logging level (e.g., logging.INFO, logging.DEBUG).
    """
    # TODO: Add optional structured JSON or file handler logging for long batch runs.
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def get_logger(name: str) -> logging.Logger:
    """Return a module-scoped logger instance.

    Args:
        name: Typically ``__name__`` of the calling module.

    Returns:
        Configured Logger instance.
    """
    return logging.getLogger(name)
