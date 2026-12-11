"""Cross-platform task runner mirroring the Makefile targets for Windows and POSIX."""

from __future__ import annotations

import argparse
import logging
import subprocess
import sys

logger = logging.getLogger(__name__)


def _run(command: list[str]) -> int:
    """Execute a subprocess command and return its exit code.

    Args:
        command: Command and argument list to execute.

    Returns:
        Exit status code from the subprocess.
    """
    logger.info("Running: %s", " ".join(command))
    completed = subprocess.run(command, check=False)
    return completed.returncode


def run_task(task: str, config_path: str) -> int:
    """Dispatch a named project task to the corresponding CLI command.

    Args:
        task: Name of the task to run.
        config_path: Path to the pipeline YAML configuration file.

    Returns:
        Exit status code (0 on success, non-zero on failure).
    """
    py = sys.executable
    commands: dict[str, list[list[str]]] = {
        "install": [[py, "-m", "pip", "install", "-e", ".[dev]"], ["pre-commit", "install"]],
        "lint": [["ruff", "check", "."], ["mypy", "indicquest", "scripts"]],
        "format": [["ruff", "format", "."], ["ruff", "check", "--fix", "."]],
        "test": [[py, "-m", "pytest"]],
        "extract": [[py, "scripts/01_extract.py", "--config", config_path, "--resume"]],
        "generate": [[py, "scripts/02_generate_qa.py", "--config", config_path, "--resume"]],
        "validate": [[py, "scripts/03_validate.py", "--config", config_path, "--resume"]],
        "translate": [[py, "scripts/04_translate.py", "--config", config_path, "--resume"]],
    }
    for cmd in commands[task]:
        code = _run(cmd)
        if code != 0:
            return code
    return 0


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments for the cross-platform task runner.

    Returns:
        Parsed argument namespace.
    """
    parser = argparse.ArgumentParser(description="Cross-platform task runner for IndicQuest V3.")
    parser.add_argument(
        "task",
        choices=[
            "install",
            "lint",
            "format",
            "test",
            "extract",
            "generate",
            "validate",
            "translate",
        ],
        help="Task target to execute.",
    )
    parser.add_argument(
        "--config",
        default="config/pipeline.yaml",
        help="Path to pipeline configuration YAML.",
    )
    return parser.parse_args()


def main() -> int:
    """Entry point for tasks.py.

    Returns:
        Exit code from the executed task.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    args = parse_args()
    return run_task(args.task, args.config)


if __name__ == "__main__":
    raise SystemExit(main())
