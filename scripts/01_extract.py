"""CLI entry point for Stage 1: source extraction, cleaning, and chunking."""

from __future__ import annotations

import argparse
from datetime import datetime
from itertools import groupby
from pathlib import Path

import httpx

from indicquest.config import load_pipeline_config, load_sources_config
from indicquest.extraction.chunker import chunk_text
from indicquest.extraction.cleaner import clean_text
from indicquest.extraction.loaders import load_source
from indicquest.extraction.review import (
    append_rejected_jsonl,
    find_reject_reasons,
    minimum_words_for,
    read_rejected_jsonl,
    write_left_out,
    write_review,
    write_source_summary,
)
from indicquest.io_utils import append_jsonl, read_jsonl
from indicquest.logging_utils import get_logger, setup_logging
from indicquest.schemas import Chunk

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
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Rename the existing output JSONL to a timestamped backup and start fresh.",
    )
    args = parser.parse_args(argv)
    if args.resume and args.overwrite:
        parser.error("Use either --resume or --overwrite, not both.")
    return args


def run_extraction(
    config_path: Path, limit: int | None, resume: bool, overwrite: bool = False
) -> dict[str, str]:
    """Execute Stage 1 extraction pipeline.

    Args:
        config_path: Path to pipeline.yaml.
        limit: Optional maximum number of sources to process.
        resume: Whether to skip already-processed source IDs.
        overwrite: Whether to back up the existing output and start fresh.

    Returns:
        Source IDs that could not be read, each with the reason. The others are saved.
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
    if len({source.id for source in sources}) != len(sources):
        raise ValueError("Source IDs must be unique.")
    chunks_file = Path(config.paths.chunks_file)
    rejected_file = chunks_file.with_name(f"{chunks_file.stem}_rejected.jsonl")
    if overwrite:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        for output in (chunks_file, rejected_file):
            if output.exists():
                backup = output.with_name(f"{output.stem}_backup_{timestamp}{output.suffix}")
                output.rename(backup)
                logger.info("Previous output saved as %s.", backup)
    elif not resume and (chunks_file.exists() or rejected_file.exists()):
        raise ValueError(
            "Stage 1 already contains output; use --overwrite to back up both JSONL files "
            "or --resume to continue."
        )
    existing = read_jsonl(config.paths.chunks_file, Chunk)
    existing_rejected = read_rejected_jsonl(rejected_file)
    seen = {chunk.chunk_id for chunk in existing}
    seen.update(chunk.chunk_id for _, chunk in existing_rejected)
    left_out: list[tuple[str, int | None, str, str]] = []
    failures: dict[str, str] = {}
    # Re-extract sources so partially completed sources can resume without data loss.
    # Resume is ID-based, not a source-version replacement policy.
    for source in sources:
        try:
            documents = load_source(
                source,
                config.paths.raw_dir,
                config.extraction.request_timeout_seconds,
            )
        # PyMuPDF reports a damaged PDF as a RuntimeError.
        except (ValueError, OSError, RuntimeError, httpx.HTTPError) as exc:
            failures[source.id] = " ".join(str(exc).split())
            logger.error("Skipped source %s: %s", source.id, exc)
            continue
        left_out += [
            (item.source_id, item.page_start, item.left_out, item.text)
            for item in documents
            if item.left_out
        ]
        documents = [item for item in documents if not item.left_out]
        pdf_pages = [document for document in documents if document.page_start is not None]
        # Chunk each PDF chapter separately so no chunk mixes two chapters and every
        # chunk carries its own chapter title.
        segments = (
            [
                list(pages)
                for _, pages in groupby(
                    documents, key=lambda item: (item.section_title, item.box_id)
                )
            ]
            if pdf_pages
            else [[document] for document in documents]
        )
        for segment in segments:
            document = segment[0]
            cleaned_pages = [(item.page_start, clean_text(item.text)) for item in segment]
            cleaned = clean_text("\n".join(item.text for item in segment))
            if not cleaned.strip():
                continue
            chunks = chunk_text(
                text=cleaned,
                source_id=document.source_id,
                domain=document.domain,
                config=config.extraction,
                page_start=segment[0].page_start,
                page_end=segment[-1].page_end,
                section_title=document.section_title,
                page_segments=[(page, text) for page, text in cleaned_pages if page is not None],
            )

            for chunk in chunks:
                if chunk.chunk_id not in seen:
                    minimum_words = minimum_words_for(chunk.text, bool(document.box_id))
                    reasons = find_reject_reasons(chunk.text, minimum_words=minimum_words)
                    if reasons:
                        append_rejected_jsonl(rejected_file, reasons, chunk)
                        existing_rejected.append((reasons, chunk))
                    else:
                        append_jsonl(config.paths.chunks_file, chunk)
                        existing.append(chunk)
                    seen.add(chunk.chunk_id)
        logger.info("Completed source %s; total unique chunks: %d", source.id, len(seen))
    _write_reports(
        chunks_file, left_out, existing, existing_rejected, [s.id for s in sources], failures
    )
    return failures


def _write_reports(
    chunks_file: Path,
    left_out: list[tuple[str, int | None, str, str]],
    accepted: list[Chunk],
    rejected: list[tuple[list[str], Chunk]],
    source_ids: list[str],
    failures: dict[str, str],
) -> None:
    """Write the chunks to check and the removed text next to the chunks file."""
    chunks = read_jsonl(chunks_file, Chunk)
    review_file = chunks_file.with_name(f"{chunks_file.stem}_review.csv")
    left_out_file = chunks_file.with_name(f"{chunks_file.stem}_left_out.csv")
    source_file = chunks_file.with_name(f"{chunks_file.stem}_sources.csv")
    flagged = write_review(review_file, chunks)
    write_left_out(left_out_file, left_out)
    write_source_summary(source_file, chunks, rejected, source_ids, failures)
    logger.info("%d of %d chunks need a look: %s", flagged, len(chunks), review_file)
    logger.info("Text that was left out, with the reason: %s", left_out_file)
    logger.info("Per-source accepted/rejected totals: %s", source_file)


def main(argv: list[str] | None = None) -> int:
    """CLI main entry point.

    Args:
        argv: Optional CLI argument list.

    Returns:
        Process exit code.
    """
    setup_logging()
    args = parse_args(argv)
    try:
        failures = run_extraction(args.config, args.limit, args.resume, args.overwrite)
    except (ValueError, OSError, httpx.HTTPError) as exc:
        logger.error("Extraction failed: %s", exc)
        return 1
    if failures:
        logger.error(
            "%d source(s) failed: %s. The others are saved. Fix the failed ones and run with "
            "--resume.",
            len(failures),
            ", ".join(failures),
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# """CLI entry point for Stage 1: source extraction, cleaning, and chunking."""

# from __future__ import annotations

# import argparse
# from pathlib import Path

# import httpx

# from indicquest.config import load_pipeline_config, load_sources_config
# from indicquest.extraction.chunker import chunk_text
# from indicquest.extraction.cleaner import clean_text
# from indicquest.extraction.loaders import load_source
# from indicquest.io_utils import append_jsonl, read_jsonl
# from indicquest.logging_utils import get_logger, setup_logging
# from indicquest.schemas import Chunk

# logger = get_logger(__name__)


# def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
#     """Parse CLI arguments for the extraction stage.

#     Args:
#         argv: Optional argument list for programmatic invocation/testing.

#     Returns:
#         Parsed argparse Namespace.
#     """
#     parser = argparse.ArgumentParser(description="Stage 1: Extract and chunk raw sources.")
#     parser.add_argument(
#         "--config",
#         type=Path,
#         default=Path("config/pipeline.yaml"),
#         help="Path to pipeline configuration YAML.",
#     )
#     parser.add_argument(
#         "--limit",
#         type=int,
#         default=None,
#         help="Maximum number of sources to process (useful for testing).",
#     )
#     parser.add_argument(
#         "--resume",
#         action="store_true",
#         help="Skip sources/chunks already present in the output JSONL.",
#     )
#     return parser.parse_args(argv)


# def run_extraction(config_path: Path, limit: int | None, resume: bool) -> None:
#     """Execute Stage 1 extraction pipeline.

#     Args:
#         config_path: Path to pipeline.yaml.
#         limit: Optional maximum number of sources to process.
#         resume: Whether to skip already-processed source IDs.
#     """
#     config = load_pipeline_config(config_path)
#     sources = load_sources_config(config.paths.sources_config)
#     if limit is not None:
#         sources = sources[:limit]
#     logger.info(
#         "Stage 1 initialized with %d sources (resume=%s, output=%s).",
#         len(sources),
#         resume,
#         config.paths.chunks_file,
#     )
#     if len({source.id for source in sources}) != len(sources):
#         raise ValueError("Source IDs must be unique.")
#     existing = read_jsonl(config.paths.chunks_file, Chunk)
#     if existing and not resume:
#         raise ValueError(
#             "Output already contains chunks; use --resume or choose a new output path."
#         )
#     seen = {chunk.chunk_id for chunk in existing}
#     # Re-extract sources so partially completed sources can resume without data loss.
#     # Resume is ID-based, not a source-version replacement policy.
#     for source in sources:
#         documents = load_source(
#             source,
#             config.paths.raw_dir,
#             config.extraction.request_timeout_seconds,
#         )

#         pdf_pages = [document for document in documents if document.page_start is not None]
#         segments = [documents] if pdf_pages else [[document] for document in documents]
#         for segment in segments:
#             document = segment[0]
#             cleaned_pages = [(item.page_start, clean_text(item.text)) for item in segment]
#             cleaned = clean_text("\n".join(item.text for item in segment))
#             if not cleaned.strip():
#                 continue
#             chunks = chunk_text(
#                 text=cleaned,
#                 source_id=document.source_id,
#                 domain=document.domain,
#                 config=config.extraction,
#                 page_start=segment[0].page_start,
#                 page_end=segment[-1].page_end,
#                 section_title=document.section_title,
#                 page_segments=[(page, text) for page, text in cleaned_pages if page is not None],
#             )

#             for chunk in chunks:
#                 if chunk.chunk_id not in seen:
#                     append_jsonl(config.paths.chunks_file, chunk)
#                     seen.add(chunk.chunk_id)
#         logger.info("Completed source %s; total unique chunks: %d", source.id, len(seen))


# def main(argv: list[str] | None = None) -> int:
#     """CLI main entry point.

#     Args:
#         argv: Optional CLI argument list.

#     Returns:
#         Process exit code.
#     """
#     setup_logging()
#     args = parse_args(argv)
#     try:
#         run_extraction(args.config, args.limit, args.resume)
#     except (ValueError, OSError, httpx.HTTPError) as exc:
#         logger.error("Extraction failed: %s", exc)
#         return 1
#     return 0


# if __name__ == "__main__":
#     raise SystemExit(main())
