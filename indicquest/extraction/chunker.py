"""Paragraph-aware text chunking utilities for Stage 1."""

from __future__ import annotations

from indicquest.config import ExtractionConfig
from indicquest.schemas import Chunk


def count_words(text: str) -> int:
    """Count whitespace-delimited words in a passage.

    Args:
        text: Input text string.

    Returns:
        Number of words in the text.
    """
    # TODO: Refine tokenization if hyphenated/punctuation edge cases arise.
    return len(text.split())


def chunk_text(
    text: str,
    source_id: str,
    domain: str,
    config: ExtractionConfig,
    page_or_section: str | None = None,
) -> list[Chunk]:
    """Split cleaned text into overlapping ~200-400 word paragraph-aligned chunks.

    Args:
        text: Cleaned passage text.
        source_id: Parent source identifier.
        domain: Domain inherited from config/sources.yaml.
        config: Extraction configuration specifying target size and overlap.
        page_or_section: Optional PDF page number or web section label.

    Returns:
        List of validated Chunk models with deterministic chunk_id values.
    """
    # TODO: Split on paragraphs, pack into [chunk_min_words, chunk_max_words] with overlap.
    raise NotImplementedError("chunk_text is not yet implemented.")
