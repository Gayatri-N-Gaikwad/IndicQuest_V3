from __future__ import annotations

import logging

from indicquest.logging_utils import get_logger, setup_logging


def test_setup_and_get_logger() -> None:
    setup_logging(level=logging.DEBUG)
    logger = get_logger("indicquest.test")
    assert isinstance(logger, logging.Logger)
    assert logger.name == "indicquest.test"
