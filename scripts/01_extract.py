"""CLI entry point for Stage 1: source extraction, cleaning, and chunking."""

from __future__ import annotations

import argparse
from pathlib import Path

from indicquest.config import load_pipeline_config, load_sources_config
from indicquest.logging_utils import get_logger, setup_logging

logger = get_logger(__name__)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the extraction stage.

    Args:
        argv: Optional argument list for programmatic invocation/testing.

    Returns:
        Parsed argparse Namespace.
    """
    parser = argparse.ArgumentParser(description="Stage 1: Extract and chunk raw sources.")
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
        help="Maximum number of sources to process (useful for testing).",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Skip sources/chunks already present in the output JSONL.",
    )
    return parser.parse_args(argv)


def run_extraction(config_path: Path, limit: int | None, resume: bool) -> None:
    """Execute Stage 1 extraction pipeline.

    Args:
        config_path: Path to pipeline.yaml.
        limit: Optional maximum number of sources to process.
        resume: Whether to skip already-processed source IDs.
    """
    config = load_pipeline_config(config_path)
    sources = load_sources_config(config.paths.sources_config)
    if limit is not None:
        sources = sources[:limit]
    logger.info(
        "Stage 1 initialized with %d sources (resume=%s, output=%s).",
        len(sources),
        resume,
        config.paths.chunks_file,
    )
    # TODO: Load processed source_ids if resume=True, extract, clean, chunk, and append_jsonl.
    raise NotImplementedError("Stage 1 extraction pipeline is not yet implemented.")


def main(argv: list[str] | None = None) -> int:
    """CLI main entry point.

    Args:
        argv: Optional CLI argument list.

    Returns:
        Process exit code.
    """
    setup_logging()
    args = parse_args(argv)
    run_extraction(args.config, args.limit, args.resume)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
