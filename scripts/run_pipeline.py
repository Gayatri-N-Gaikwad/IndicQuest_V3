"""CLI entry point to orchestrate all four Phase 1 pipeline stages sequentially."""

from __future__ import annotations

import argparse
from pathlib import Path

from indicquest.logging_utils import get_logger, setup_logging

logger = get_logger(__name__)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the end-to-end pipeline runner.

    Args:
        argv: Optional argument list for programmatic invocation/testing.

    Returns:
        Parsed argparse Namespace.
    """
    parser = argparse.ArgumentParser(description="Run all IndicQuest V3 Phase 1 pipeline stages.")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/pipeline.yaml"),
        help="Path to pipeline configuration YAML.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of items per stage (useful for smoke tests).",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume each stage by skipping already-processed IDs.",
    )
    return parser.parse_args(argv)


def run_all(config_path: Path, limit: int | None, resume: bool) -> None:
    """Run extraction, QA generation, validation, and translation in sequence.

    Args:
        config_path: Path to pipeline.yaml.
        limit: Optional item limit forwarded to each stage.
        resume: Whether to enable resume mode on every stage.
    """
    logger.info(
        "Orchestrating full pipeline (config=%s, limit=%s, resume=%s).",
        config_path,
        limit,
        resume,
    )
    # TODO: Invoke run_extraction, run_generation, run_validation, and run_translation in order.
    raise NotImplementedError("Full pipeline orchestration is not yet implemented.")


def main(argv: list[str] | None = None) -> int:
    """CLI main entry point.

    Args:
        argv: Optional CLI argument list.

    Returns:
        Process exit code.
    """
    setup_logging()
    args = parse_args(argv)
    run_all(args.config, args.limit, args.resume)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
