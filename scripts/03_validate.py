"""CLI entry point for Stage 3: automated validation of generated QA items."""

from __future__ import annotations

import argparse
from pathlib import Path

from indicquest.config import load_pipeline_config
from indicquest.logging_utils import get_logger, setup_logging

logger = get_logger(__name__)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the validation stage.

    Args:
        argv: Optional argument list for programmatic invocation/testing.

    Returns:
        Parsed argparse Namespace.
    """
    parser = argparse.ArgumentParser(description="Stage 3: Validate generated QA items.")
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
        help="Maximum number of QA items to validate (useful for testing).",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Skip qa_ids already present in the validated output JSONL.",
    )
    return parser.parse_args(argv)


def run_validation(config_path: Path, limit: int | None, resume: bool) -> None:
    """Execute Stage 3 validation pipeline.

    Args:
        config_path: Path to pipeline.yaml.
        limit: Optional maximum number of QA items to validate.
        resume: Whether to skip already-validated qa_ids.
    """
    config = load_pipeline_config(config_path)
    logger.info(
        "Stage 3 initialized (limit=%s, resume=%s, input=%s, output=%s).",
        limit,
        resume,
        config.paths.qa_file,
        config.paths.validated_file,
    )
    # TODO: Read qa_raw.jsonl, filter processed qa_ids if resume=True, validate, append_jsonl.
    raise NotImplementedError("Stage 3 validation pipeline is not yet implemented.")


def main(argv: list[str] | None = None) -> int:
    """CLI main entry point.

    Args:
        argv: Optional CLI argument list.

    Returns:
        Process exit code.
    """
    setup_logging()
    args = parse_args(argv)
    run_validation(args.config, args.limit, args.resume)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
