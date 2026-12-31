"""Download sources once and extract PDF or HTML content."""

from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import trafilatura
from trafilatura.metadata import extract_metadata

from indicquest.config import SourceEntry
from indicquest.extraction.pdf_extractor import RawDocument, extract_pdf
from indicquest.schemas import SourceType

__all__ = ["RawDocument", "load_pdf", "load_source", "load_web_page"]

logger = logging.getLogger(__name__)


def _fetch(location: str, timeout_seconds: int) -> tuple[bytes, str, str]:
    parsed = urlsplit(location)
    if parsed.scheme.lower() in {"http", "https"}:
        if (parsed.hostname or "").lower() == "example.gov.in":
            raise ValueError(
                "Placeholder URL in source configuration. Replace example.gov.in "
                "with a real document/article URL or local PDF path in config/sources.yaml."
            )
        with httpx.Client(follow_redirects=True, timeout=timeout_seconds) as client:
            response = client.get(location)
            response.raise_for_status()
            return response.content, response.headers.get("content-type", ""), str(response.url)
    path = Path(location)
    return path.read_bytes(), "", str(path.resolve())


def _detect(content: bytes, content_type: str) -> SourceType:
    prefix = content[:1024].lstrip().lower()
    media_type = content_type.split(";", 1)[0].strip().lower()
    if content.lstrip().startswith(b"%PDF-"):
        return SourceType.PDF
    if media_type in {"text/html", "application/xhtml+xml"} or prefix.startswith(
        (b"<!doctype html", b"<html")
    ):
        return SourceType.WEB
    if media_type == "application/pdf":
        return SourceType.PDF  # The PDF parser will validate the actual bytes.
    raise ValueError(f"Unsupported source content type: {content_type or 'unknown'}")


def _extract(
    content: bytes, detected: SourceType, source: SourceEntry, final_location: str
) -> list[RawDocument]:
    if detected == SourceType.PDF:
        documents = extract_pdf(content, source)
        if all(document.left_out for document in documents):
            raise ValueError(f"Source {source.id} has no usable text; OCR may be needed.")
        return documents
    metadata = extract_metadata(content, default_url=final_location)
    text = trafilatura.extract(
        content, url=final_location, include_comments=False, include_tables=False
    )
    if not text or not text.strip():
        raise ValueError(f"No main HTML content extracted for {source.id}.")
    title = (metadata.title.strip() if metadata and metadata.title else "") or source.name
    title = re.split(r"\s*Home\s*[/|>].*$", title, maxsplit=1)[0].strip() or source.name
    if title.casefold() in {"accessibility options", "skip to main content", "home"}:
        title = source.name
    return [RawDocument(source.id, source.domain, _strip_web_clutter(text), section_title=title)]


def _strip_web_clutter(text: str) -> str:
    """Remove breadcrumb lines and image labels left at the end of the page."""
    lines = [
        line
        for line in text.splitlines()
        if not (len(line) <= 150 and re.match(r"^.{0,60}?Home\s*/", line))
    ]
    end = len(lines)
    while end and _is_trailing_label(lines[end - 1]):
        end -= 1
    return "\n".join(lines[:end] or lines)


def _is_trailing_label(line: str) -> bool:
    line = line.strip()
    if not line or line.endswith(":"):
        return True
    return len(line.split()) <= 10 and line[0] not in "-•" and line[-1] not in ".?!।)"


def load_source(source: SourceEntry, raw_dir: Path, timeout_seconds: int) -> list[RawDocument]:
    """Detect actual content, cache original bytes and provenance, then extract.

    The configured type is an expectation; actual content controls routing.
    This processes one source only and does not crawl linked pages or run OCR.
    Documents with left_out set hold removed text for review and must not be chunked.
    """
    try:
        content, content_type, final_location = _fetch(source.url_or_path, timeout_seconds)
    except httpx.RequestError as exc:
        raise ValueError(
            f"Cannot download source {source.id} ({source.url_or_path}): {exc}. "
            "Check the URL, internet connection, DNS and proxy settings."
        ) from exc
    detected = _detect(content, content_type)
    if detected != source.type:
        logger.warning(
            "Source %s declared %s but detected %s; using detected type.",
            source.id,
            source.type,
            detected,
        )
    digest = hashlib.sha256(content).hexdigest()
    source_key = hashlib.sha256(source.id.encode("utf-8")).hexdigest()[:16]
    raw_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{source_key}_{digest}"
    original = raw_dir / f"{stem}.{'pdf' if detected == SourceType.PDF else 'html'}"
    original.write_bytes(content)
    metadata = {
        "source_id": source.id,
        "name": source.name,
        "requested_location": source.url_or_path,
        "final_location": final_location,
        "declared_type": source.type.value,
        "detected_type": detected.value,
        "domain": source.domain,
        "language": source.language,
        "retrieved_at": datetime.now(UTC).isoformat(),
        "content_type": content_type,
        "raw_content_hash": digest,
        "original_file": str(original),
    }
    (raw_dir / f"{stem}_source.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    documents = _extract(content, detected, source, final_location)
    logger.info(
        "Source %s: detected %s, extracted %d segments.", source.id, detected, len(documents)
    )
    return documents


def load_pdf(url_or_path: str, raw_dir: Path, timeout_seconds: int) -> list[RawDocument]:
    """Load a source expected to be a PDF; actual content controls routing."""
    source = SourceEntry(
        id=url_or_path,
        name=url_or_path,
        url_or_path=url_or_path,
        type=SourceType.PDF,
        domain="unspecified",
        language="und",
    )
    return load_source(source, raw_dir, timeout_seconds)


def load_web_page(url: str, timeout_seconds: int) -> list[RawDocument]:
    """Load a source expected to be HTML; use load_source for curated metadata."""
    source = SourceEntry(
        id=url, name=url, url_or_path=url, type=SourceType.WEB, domain="unspecified", language="und"
    )
    return load_source(source, Path("data/raw"), timeout_seconds)


# """Download sources once and extract PDF or HTML content."""

# from __future__ import annotations

# import hashlib
# import json
# import logging
# import re
# from dataclasses import dataclass
# from datetime import UTC, datetime
# from pathlib import Path
# from urllib.parse import urlsplit

# import httpx
# import pymupdf
# import trafilatura
# from trafilatura.metadata import extract_metadata

# from indicquest.config import SourceEntry
# from indicquest.extraction.source_rules import CHAPTERS, SKIP_PAGES
# from indicquest.extraction.text_repair import has_encoding_damage, repair_text
# from indicquest.schemas import SourceType

# logger = logging.getLogger(__name__)

# # Longer blocks that start like a caption or activity box are kept as body text.
# MAX_CLUTTER_BLOCK_WORDS = 60


# @dataclass(slots=True)
# class RawDocument:
#     """Located extracted text before cleaning and chunking."""

#     source_id: str
#     domain: str
#     text: str
#     page_start: int | None = None
#     page_end: int | None = None
#     section_title: str | None = None


# def _fetch(location: str, timeout_seconds: int) -> tuple[bytes, str, str]:
#     parsed = urlsplit(location)
#     if parsed.scheme.lower() in {"http", "https"}:
#         if (parsed.hostname or "").lower() == "example.gov.in":
#             raise ValueError(
#                 "Placeholder URL in source configuration. Replace example.gov.in "
#                 "with a real document/article URL or local PDF path in config/sources.yaml."
#             )
#         with httpx.Client(follow_redirects=True, timeout=timeout_seconds) as client:
#             response = client.get(location)
#             response.raise_for_status()
#             return response.content, response.headers.get("content-type", ""), str(response.url)
#     path = Path(location)
#     return path.read_bytes(), "", str(path.resolve())


# def _detect(content: bytes, content_type: str) -> SourceType:
#     prefix = content[:1024].lstrip().lower()
#     media_type = content_type.split(";", 1)[0].strip().lower()
#     if content.lstrip().startswith(b"%PDF-"):
#         return SourceType.PDF
#     if media_type in {"text/html", "application/xhtml+xml"} or prefix.startswith(
#         (b"<!doctype html", b"<html")
#     ):
#         return SourceType.WEB
#     if media_type == "application/pdf":
#         return SourceType.PDF  # The PDF parser will validate the actual bytes.
#     raise ValueError(f"Unsupported source content type: {content_type or 'unknown'}")


# def _extract(
#     content: bytes, detected: SourceType, source: SourceEntry, final_location: str
# ) -> list[RawDocument]:
#     if detected == SourceType.PDF:
#         documents = _extract_pdf(content, source)
#         if not documents:
#             raise ValueError(f"Source {source.id} has no selectable text; OCR may be needed.")
#         return documents
#     metadata = extract_metadata(content, default_url=final_location)
#     text = trafilatura.extract(
#         content, url=final_location, include_comments=False, include_tables=False
#     )
#     if not text or not text.strip():
#         raise ValueError(f"No main HTML content extracted for {source.id}.")
#     title = (metadata.title.strip() if metadata and metadata.title else "") or source.name
#     title = re.split(r"\s*Home\s*[/|>].*$", title, maxsplit=1)[0].strip() or source.name
#     if title.casefold() in {"accessibility options", "skip to main content", "home"}:
#         title = source.name
#     return [
#         RawDocument(source.id, source.domain, _strip_web_clutter(text), section_title=title)
#     ]


# def _extract_pdf(content: bytes, source: SourceEntry) -> list[RawDocument]:
#     skip = SKIP_PAGES.get(source.id, set())
#     chapters = CHAPTERS.get(source.id, [])
#     page_blocks: list[tuple[int, list[str]]] = []
#     skipped = []
#     with pymupdf.open(stream=content, filetype="pdf") as pdf:
#         for page_number, page in enumerate(pdf, start=1):
#             if page_number in skip:
#                 skipped.append(page_number)
#                 continue
#             # Blocks keep captions and boxes separate from the body text beside them.
#             blocks = [repair_text(b[4]) for b in page.get_text("blocks") if b[6] == 0]
#             blocks = [block for block in blocks if block.strip()]
#             if not blocks:
#                 logger.warning(
#                     "Source %s page %d has no text; check it, then add it to "
#                     "SKIP_PAGES or OCR it.",
#                     source.id,
#                     page_number,
#                 )
#                 continue
#             if has_encoding_damage("".join(blocks)):
#                 logger.warning(
#                     "Source %s page %d still has damaged characters; review it.",
#                     source.id,
#                     page_number,
#                 )
#             page_blocks.append((page_number, blocks))
#     if skipped:
#         logger.info("Source %s: skipped non-content pages %s.", source.id, skipped)

#     repeated_headers = _repeated_pdf_lines([(n, "\n".join(blocks)) for n, blocks in page_blocks])
#     documents = []
#     current_title = source.name
#     chapter_index = -1
#     pending_chapter_heading = False
#     for page_number, blocks in page_blocks:
#         if chapters:
#             blocks, found = _remove_chapter_lines(blocks, chapters)
#             # Only move forward one chapter at a time; a contents page names many.
#             if chapter_index + 1 in found and len(found) < 3:
#                 chapter_index += 1
#                 current_title = chapters[chapter_index][0]
#                 logger.info(
#                     "Source %s: chapter %r starts on page %d.",
#                     source.id,
#                     current_title,
#                     page_number,
#                 )
#         cleaned_lines = []
#         for block in blocks:
#             lines = [line for line in block.splitlines() if line.strip()]
#             if not lines:
#                 continue
#             first = " ".join(lines[0].split())
#             is_short = len(block.split()) <= MAX_CLUTTER_BLOCK_WORDS
#             if _is_figure_caption(first) and is_short:
#                 continue
#             if first.casefold() in {"activity", "discuss", "project"}:
#                 if is_short:
#                     continue
#                 lines = lines[1:]
#             for line in lines:
#                 candidate = " ".join(line.split())
#                 if candidate in repeated_headers or _is_pdf_page_number(candidate):
#                     continue
#                 if not chapters:
#                     if title := _chapter_title(candidate):
#                         current_title = title
#                         continue
#                     if re.fullmatch(r"Chapter\s+[\w.-]+", candidate, re.I):
#                         pending_chapter_heading = True
#                         continue
#                     if pending_chapter_heading:
#                         current_title = candidate
#                         pending_chapter_heading = False
#                 cleaned_lines.append(line)
#         if cleaned_lines:
#             documents.append(
#                 RawDocument(
#                     source.id,
#                     source.domain,
#                     "\n".join(cleaned_lines),
#                     page_number,
#                     page_number,
#                     current_title,
#                 )
#             )
#     if chapters and chapter_index + 1 < len(chapters):
#         logger.warning(
#             "Source %s: found only %d of %d chapters; check CHAPTERS in source_rules.py.",
#             source.id,
#             chapter_index + 1,
#             len(chapters),
#         )
#     return documents


# def _heading_key(text: str) -> str:
#     """Normalize a heading; drop a page number printed on the same line."""
#     text = " ".join(text.split())
#     text = re.sub(r"\s+\d{1,4}$|^\d{1,4}\s+", "", text)
#     return text.casefold()


# def _remove_chapter_lines(
#     blocks: list[str], chapters: list[tuple[str, tuple[str, ...]]]
# ) -> tuple[list[str], set[int]]:
#     """Remove standalone chapter titles (up to 4 lines long) and report which were found."""
#     lookup = {
#         _heading_key(form): index
#         for index, (title, other_forms) in enumerate(chapters)
#         for form in (title, *other_forms)
#     }
#     found: set[int] = set()
#     result = []
#     for block in blocks:
#         lines = [line for line in block.splitlines() if line.strip()]
#         kept = []
#         position = 0
#         while position < len(lines):
#             for size in range(min(4, len(lines) - position), 0, -1):
#                 key = _heading_key(" ".join(lines[position : position + size]))
#                 if key in lookup:
#                     found.add(lookup[key])
#                     position += size
#                     break
#             else:
#                 kept.append(lines[position])
#                 position += 1
#         if kept:
#             result.append("\n".join(kept))
#     return result, found


# def _strip_web_clutter(text: str) -> str:
#     """Remove breadcrumb lines and image labels left at the end of the page."""
#     lines = [
#         line
#         for line in text.splitlines()
#         if not (len(line) <= 150 and re.match(r"^.{0,60}?Home\s*/", line))
#     ]
#     end = len(lines)
#     while end and _is_trailing_label(lines[end - 1]):
#         end -= 1
#     return "\n".join(lines[:end] or lines)


# def _is_trailing_label(line: str) -> bool:
#     line = line.strip()
#     if not line or line.endswith(":"):
#         return True
#     return len(line.split()) <= 10 and line[0] not in "-•" and line[-1] not in ".?!।)"


# def _repeated_pdf_lines(page_texts: list[tuple[int, str]]) -> set[str]:
#     """Find short running headers/footers repeated at page edges."""
#     if len(page_texts) < 3:
#         return set()
#     counts: dict[str, int] = {}
#     for _, text in page_texts:
#         lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
#         for line in set(lines[:2] + lines[-2:]):
#             if len(line) <= 100:
#                 counts[line] = counts.get(line, 0) + 1
#     threshold = max(3, len(page_texts) // 5)
#     return {line for line, count in counts.items() if count >= threshold}


# def _is_pdf_page_number(line: str) -> bool:
#     return bool(re.fullmatch(r"(?:\d{1,4}|[ivxlcdm]{1,8})", line, re.I))


# def _is_figure_caption(line: str) -> bool:
#     # Case-sensitive on purpose: "fig. 8.1. The study is..." is body text.
#     return bool(re.match(r"^(?:P\.\s*)?(?:Fig(?:ure)?\s*\.?\s*\d+|Plate\s+\d+)\b", line))


# def _chapter_title(line: str) -> str | None:
#     match = re.match(r"^Chapter\s+[\w.-]+\s*[:\-]?\s*(.+)$", line, re.I)
#     title = match.group(1).strip() if match else ""
#     # Body text can also start with "Chapter 2. Here, for this data, we can see".
#     if not title or not title[0].isupper() or len(title.split()) > 12 or title[-1] in ".,;":
#         return None
#     return title


# def load_source(source: SourceEntry, raw_dir: Path, timeout_seconds: int) -> list[RawDocument]:
#     """Detect actual content, cache original bytes and provenance, then extract.

#     The configured type is an expectation; actual content controls routing.
#     This processes one source only and does not crawl linked pages or run OCR.
#     """
#     try:
#         content, content_type, final_location = _fetch(source.url_or_path, timeout_seconds)
#     except httpx.RequestError as exc:
#         raise ValueError(
#             f"Cannot download source {source.id} ({source.url_or_path}): {exc}. "
#             "Check the URL, internet connection, DNS and proxy settings."
#         ) from exc
#     detected = _detect(content, content_type)
#     if detected != source.type:
#         logger.warning(
#             "Source %s declared %s but detected %s; using detected type.",
#             source.id,
#             source.type,
#             detected,
#         )
#     digest = hashlib.sha256(content).hexdigest()
#     source_key = hashlib.sha256(source.id.encode("utf-8")).hexdigest()[:16]
#     raw_dir.mkdir(parents=True, exist_ok=True)
#     stem = f"{source_key}_{digest}"
#     original = raw_dir / f"{stem}.{'pdf' if detected == SourceType.PDF else 'html'}"
#     original.write_bytes(content)
#     metadata = {
#         "source_id": source.id,
#         "name": source.name,
#         "requested_location": source.url_or_path,
#         "final_location": final_location,
#         "declared_type": source.type.value,
#         "detected_type": detected.value,
#         "domain": source.domain,
#         "language": source.language,
#         "retrieved_at": datetime.now(UTC).isoformat(),
#         "content_type": content_type,
#         "raw_content_hash": digest,
#         "original_file": str(original),
#     }
#     (raw_dir / f"{stem}_source.json").write_text(
#         json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
#     )
#     documents = _extract(content, detected, source, final_location)
#     logger.info(
#         "Source %s: detected %s, extracted %d segments.", source.id, detected, len(documents)
#     )
#     return documents


# def load_pdf(url_or_path: str, raw_dir: Path, timeout_seconds: int) -> list[RawDocument]:
#     """Load a source expected to be a PDF; actual content controls routing."""
#     source = SourceEntry(
#         id=url_or_path,
#         name=url_or_path,
#         url_or_path=url_or_path,
#         type=SourceType.PDF,
#         domain="unspecified",
#         language="und",
#     )
#     return load_source(source, raw_dir, timeout_seconds)


# def load_web_page(url: str, timeout_seconds: int) -> list[RawDocument]:
#     """Load a source expected to be HTML; use load_source for curated metadata."""
#     source = SourceEntry(
#         id=url,
#         name=url,
#         url_or_path=url,
#         type=SourceType.WEB,
#         domain="unspecified",
#         language="und",
#     )
#     return load_source(source, Path("data/raw"), timeout_seconds)
