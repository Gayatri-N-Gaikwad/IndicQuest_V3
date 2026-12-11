"""Text normalization and boilerplate removal utilities for Stage 1."""

from __future__ import annotations


def normalize_whitespace(text: str) -> str:
    """Collapse redundant whitespace, normalize line endings, and strip edges.

    Args:
        text: Raw extracted text.

    Returns:
        Whitespace-normalized string.
    """
    # TODO: Collapse multiple spaces/tabs and preserve paragraph breaks cleanly.
    raise NotImplementedError("normalize_whitespace is not yet implemented.")


def strip_boilerplate(text: str) -> str:
    """Remove recurring headers, footers, page numbers, and navigation artifacts.

    Args:
        text: Text with potential document boilerplate.

    Returns:
        Text with boilerplate patterns removed.
    """
    # TODO: Implement regex/heuristic filtering for headers, footers, and URLs.
    raise NotImplementedError("strip_boilerplate is not yet implemented.")


def clean_text(text: str) -> str:
    """Run the full text cleaning pipeline on raw extracted document text.

    Args:
        text: Raw document text.

    Returns:
        Cleaned text ready for chunking.
    """
    # TODO: Chain Unicode normalization, strip_boilerplate, and normalize_whitespace.
    raise NotImplementedError("clean_text is not yet implemented.")
