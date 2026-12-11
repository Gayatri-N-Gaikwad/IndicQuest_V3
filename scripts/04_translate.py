"""CLI entry point for Stage 4: multilingual translation via Gemini API."""

from __future__ import annotations

import argparse
from pathlib import Path

from indicquest.config import load_pipeline_config, load_prompt
from indicquest.logging_utils import get_logger, setup_logging

logger = get_logger(__name__)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the translation stage.

    Args:
        argv: Optional argument list for programmatic invocation/testing.

    Returns:
        Parsed argparse Namespace.
    """
    parser = argparse.ArgumentParser(description="Stage 4: Translate validated QA items.")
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
        help="Maximum number of validated QA items to translate (useful for testing).",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Skip (qa_id, lang) pairs already present in translated output JSONL.",
    )
    return parser.parse_args(argv)


def run_translation(config_path: Path, limit: int | None, resume: bool) -> None:
    """Execute Stage 4 multilingual translation pipeline.

    Args:
        config_path: Path to pipeline.yaml.
        limit: Optional maximum number of validated QA items to translate.
        resume: Whether to skip already-translated (qa_id, lang) pairs.
    """
    config = load_pipeline_config(config_path)
    _prompt_template = load_prompt(config.paths.translation_prompt_file)
    logger.info(
        "Stage 4 initialized with model=%s, languages=%s (limit=%s, resume=%s).",
        config.translation.gemini_model,
        [lang.value for lang in config.translation.target_languages],
        limit,
        resume,
    )
    # TODO: Verify GEMINI_API_KEY, read qa_validated.jsonl, batch translate, append_jsonl.
    raise NotImplementedError("Stage 4 translation pipeline is not yet implemented.")


def main(argv: list[str] | None = None) -> int:
    """CLI main entry point.

    Args:
        argv: Optional CLI argument list.

    Returns:
        Process exit code.
    """
    setup_logging()
    args = parse_args(argv)
    run_translation(args.config, args.limit, args.resume)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
