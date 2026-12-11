"""CLI entry point for Stage 2: local Ollama QA generation."""

from __future__ import annotations

import argparse
from pathlib import Path

from indicquest.config import load_pipeline_config, load_prompt
from indicquest.logging_utils import get_logger, setup_logging

logger = get_logger(__name__)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the QA generation stage.

    Args:
        argv: Optional argument list for programmatic invocation/testing.

    Returns:
        Parsed argparse Namespace.
    """
    parser = argparse.ArgumentParser(description="Stage 2: Generate English QA pairs via Ollama.")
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
        help="Maximum number of chunks to process (useful for testing).",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Skip chunk_ids already present in the QA output JSONL.",
    )
    return parser.parse_args(argv)


def run_generation(config_path: Path, limit: int | None, resume: bool) -> None:
    """Execute Stage 2 QA generation pipeline.

    Args:
        config_path: Path to pipeline.yaml.
        limit: Optional maximum number of chunks to process.
        resume: Whether to skip chunks already processed in output JSONL.
    """
    config = load_pipeline_config(config_path)
    _prompt_template = load_prompt(config.paths.qa_prompt_file)
    logger.info(
        "Stage 2 initialized with model=%s (limit=%s, resume=%s, output=%s).",
        config.generation.ollama_model,
        limit,
        resume,
        config.paths.qa_file,
    )
    # TODO: Read chunks.jsonl, filter processed chunk_ids if resume=True, generate, append_jsonl.
    raise NotImplementedError("Stage 2 QA generation pipeline is not yet implemented.")


def main(argv: list[str] | None = None) -> int:
    """CLI main entry point.

    Args:
        argv: Optional CLI argument list.

    Returns:
        Process exit code.
    """
    setup_logging()
    args = parse_args(argv)
    run_generation(args.config, args.limit, args.resume)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
