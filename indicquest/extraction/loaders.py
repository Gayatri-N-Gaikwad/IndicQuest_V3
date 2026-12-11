"""Document loaders for PDF files (PyMuPDF) and government web pages (trafilatura)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from indicquest.config import SourceEntry


@dataclass(slots=True)
class RawDocument:
    """In-memory representation of extracted raw text before cleaning and chunking."""

    source_id: str
    domain: str
    text: str
    page_or_section: str | None = None


def load_pdf(url_or_path: str, raw_dir: Path, timeout_seconds: int) -> list[RawDocument]:
    """Download (if URL) and extract page-level text from a PDF using PyMuPDF.

    Args:
        url_or_path: Local path or remote URL to the PDF document.
        raw_dir: Directory where downloaded raw PDFs are cached.
        timeout_seconds: HTTP timeout when downloading remote PDFs.

    Returns:
        List of RawDocument segments (one per page or logical section).
    """
    # TODO: Download remote PDFs to raw_dir, open with fitz.open(), and extract text per page.
    raise NotImplementedError("load_pdf is not yet implemented.")


def load_web_page(url: str, timeout_seconds: int) -> list[RawDocument]:
    """Fetch and extract main article text from a web page using trafilatura.

    Args:
        url: Target web page URL.
        timeout_seconds: HTTP fetch timeout in seconds.

    Returns:
        List of RawDocument segments extracted from the page.
    """
    # TODO: Fetch HTML with trafilatura.fetch_url() and extract clean body text.
    raise NotImplementedError("load_web_page is not yet implemented.")


def load_source(
    source: SourceEntry,
    raw_dir: Path,
    timeout_seconds: int,
) -> list[RawDocument]:
    """Dispatch loading for a configured SourceEntry based on its source type.

    Args:
        source: Validated SourceEntry from config/sources.yaml.
        raw_dir: Directory for caching downloaded raw artifacts.
        timeout_seconds: Network timeout in seconds.

    Returns:
        List of RawDocument segments populated with source_id and domain.
    """
    # TODO: Route to load_pdf or load_web_page and attach source.id and source.domain.
    raise NotImplementedError("load_source is not yet implemented.")
