"""Sentence-aware chunking utilities for Stage 1."""

from __future__ import annotations

import hashlib
import json
import logging
import re

from indicquest.config import ExtractionConfig
from indicquest.schemas import Chunk

logger = logging.getLogger(__name__)

# A sentence ends at . ! or ? plus closing quotes or brackets, unless the next word
# starts in lowercase ("dust storms etc. that are known to occur").
_SENTENCE = re.compile(r".*?(?:[.!?]+[\"'’”)\]]*(?=\s+[^\sa-z]|\s*$)|$)")

# These end with a full stop inside a sentence: "c. 600 BCE", "3000 B.C.", "R.E.M. Wheeler".
_ABBREVIATION = re.compile(
    r"(?:^|[\s(\[“‘\"'.])(?:[A-Z]|c|ca|cf|ed|eds|vs|viz|pp?|Dr|Mr|Mrs|Ms|Prof|Smt|Shri|Sri|St|"
    r"Lt|Col|Gen|Capt|Rev|No|Nos|Vol|Fig|Figs|fig|figs|i\.e|e\.g)\.$"
)
# A list number on its own ("2." or "iv.") belongs to the item after it.
_LIST_NUMBER = re.compile(r"\(?(?:\d{1,2}|[ivx]{1,4}|[a-h])[.)]+")


def count_words(text: str) -> int:
    """Count whitespace-separated words, as the Chunk schema does."""
    return len(text.split())


def _collapse_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _sentence_spans(text: str) -> list[tuple[str, int, int]]:
    """Return each sentence with its start and end offsets in whitespace-collapsed text."""
    spans: list[tuple[str, int, int]] = []
    for match in _SENTENCE.finditer(text):
        sentence = match.group().strip()
        if not sentence:
            continue
        left = match.start() + len(match.group()) - len(match.group().lstrip())
        right = left + len(sentence)
        if spans and _is_unfinished(spans[-1][0]):
            left = spans.pop()[1]
        spans.append((text[left:right], left, right))
    return spans


def _is_unfinished(sentence: str) -> bool:
    """Report whether the full stop belongs to an abbreviation or a list number."""
    return bool(_ABBREVIATION.search(sentence) or _LIST_NUMBER.fullmatch(sentence))


def _join_pages(page_segments: list[tuple[int, str]]) -> tuple[str, list[tuple[int, int, int]]]:
    """Join page texts and return (page, start, end) offsets into the joined text."""
    pieces: list[str] = []
    offsets = []
    cursor = 0
    for page, page_text in page_segments:
        piece = _collapse_whitespace(page_text)
        if not piece:
            continue
        if pieces:
            cursor += 1  # The space that joins this page to the previous one.
        offsets.append((page, cursor, cursor + len(piece)))
        pieces.append(piece)
        cursor += len(piece)
    return " ".join(pieces), offsets


def _pack_sentences(sizes: list[int], config: ExtractionConfig) -> list[tuple[int, int]]:
    """Group sentences into (start, end) ranges near the target size.

    Every sentence is placed in at least one range. A short remainder joins the
    previous range when the result fits the maximum; otherwise it stays on its own.

    Args:
        sizes: Word count of each sentence.
        config: Extraction settings with chunk size limits and overlap.

    Returns:
        Sentence index ranges, end-exclusive.
    """
    ranges: list[tuple[int, int]] = []
    start = 0
    while start < len(sizes):
        end = start
        total = 0
        while end < len(sizes) and total + sizes[end] <= config.chunk_max_words:
            shortfall = abs(total - config.chunk_size_words)
            if total >= config.chunk_min_words and shortfall <= abs(
                total + sizes[end] - config.chunk_size_words
            ):
                break
            total += sizes[end]
            end += 1
        if end == start:  # One unusually long sentence: keep it whole for review.
            logger.warning("A single sentence has %d words; review it.", sizes[end])
            end += 1
        ranges.append((start, end))
        if end >= len(sizes):
            break
        # Step back over whole sentences to carry the configured overlap.
        next_start = end
        carried = 0
        while (
            next_start > start + 1 and carried + sizes[next_start - 1] <= config.chunk_overlap_words
        ):
            next_start -= 1
            carried += sizes[next_start]
        start = next_start
    if len(ranges) > 1:
        (previous_start, _), (last_start, last_end) = ranges[-2:]
        is_short = sum(sizes[last_start:last_end]) < config.chunk_min_words
        if is_short and sum(sizes[previous_start:last_end]) <= config.chunk_max_words:
            ranges[-2:] = [(previous_start, last_end)]
    return ranges


def _chunk_id(
    source_id: str,
    page_start: int | None,
    page_end: int | None,
    section_title: str | None,
    chunk_index: int,
    text_hash: str,
) -> str:
    """Return a deterministic ID derived from the chunk's source, location and text."""
    identity = json.dumps(
        {
            "source_id": source_id,
            "page_start": page_start,
            "page_end": page_end,
            "section_title": section_title,
            "chunk_index": chunk_index,
            "text_hash": text_hash,
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def chunk_text(
    text: str,
    source_id: str,
    domain: str,
    config: ExtractionConfig,
    page_start: int | None = None,
    page_end: int | None = None,
    section_title: str | None = None,
    page_segments: list[tuple[int, str]] | None = None,
) -> list[Chunk]:
    """Pack complete sentences into target-sized chunks with sentence-safe overlap.

    No text is discarded: a passage shorter than the minimum becomes a short chunk.

    Args:
        text: Cleaned text; ignored when page_segments is given.
        source_id: Parent source identifier.
        domain: Domain inherited from the source.
        config: Extraction settings with chunk size limits and overlap.
        page_start: First page of the text, used when page_segments is not given.
        page_end: Last page of the text, used when page_segments is not given.
        section_title: Chapter or page title stored on each chunk.
        page_segments: Optional (page number, text) pairs for exact page ranges.

    Returns:
        Chunks in reading order, without exact duplicates.

    Raises:
        ValueError: If the chunk size settings contradict each other.
    """
    if not config.chunk_min_words <= config.chunk_size_words <= config.chunk_max_words:
        raise ValueError("Require chunk_min_words <= chunk_size_words <= chunk_max_words.")
    if not 0 <= config.chunk_overlap_words < config.chunk_min_words:
        raise ValueError("chunk_overlap_words must be in [0, chunk_min_words).")
    page_offsets: list[tuple[int, int, int]] = []
    if page_segments:
        text, page_offsets = _join_pages(page_segments)
    else:
        text = _collapse_whitespace(text)
    spans = _sentence_spans(text)
    ranges = _pack_sentences([count_words(sentence) for sentence, _, _ in spans], config)

    chunks: list[Chunk] = []
    seen_hashes: set[str] = set()
    for start, end in ranges:
        passage = " ".join(sentence for sentence, _, _ in spans[start:end])
        text_hash = hashlib.sha256(passage.encode("utf-8")).hexdigest()
        if text_hash in seen_hashes:
            continue
        seen_hashes.add(text_hash)
        first_page, last_page = page_start, page_end
        if page_offsets:
            left, right = spans[start][1], spans[end - 1][2]
            touched = [page for page, begin, stop in page_offsets if begin < right and stop > left]
            first_page, last_page = min(touched), max(touched)
        chunks.append(
            Chunk(
                chunk_id=_chunk_id(
                    source_id, first_page, last_page, section_title, len(chunks), text_hash
                ),
                source_id=source_id,
                domain=domain,
                text=passage,
                page_start=first_page,
                page_end=last_page,
                section_title=section_title,
                word_count=count_words(passage),
                text_hash=text_hash,
            )
        )
    return chunks


# """Sentence-aware chunking utilities for Stage 1."""

# from __future__ import annotations
# import hashlib
# import json
# import re
# from indicquest.config import ExtractionConfig
# from indicquest.schemas import Chunk

# _SENTENCE = re.compile(r".*?(?:[.!??]+(?:[\"'??\)\]]*)?(?=\s|$)|$)", re.S)


# def count_words(text: str) -> int:
#     return len(text.split())


# def split_sentences(text: str) -> list[str]:
#     """Normalize newlines and return nonempty sentence strings."""
#     normalized = text.replace("\r\n", "\n").replace("\r", "\n")
#     # Join physical single-line wraps, retaining paragraph boundaries as spaces too.
#     normalized = re.sub(r"\s+", " ", normalized).strip()
#     return [m.group().strip() for m in _SENTENCE.finditer(normalized) if m.group().strip()]


# def _sentence_spans(text: str) -> list[tuple[str, int, int]]:
#     """Return sentence text and offsets in normalized combined source text."""
#     normalized = re.sub(r"\s+", " ", text.replace("\r\n", "\n").replace("\r", "\n")).strip()
#     spans = []
#     start = 0
#     for match in re.finditer(r".*?(?:[.!?]+[\"'’”)]*(?=\s|$)|$)", normalized):
#         value = match.group().strip()
#         if value:
#             left = normalized.find(value, start)
#             right = left + len(value)
#             spans.append((value, left, right))
#             start = right
#     return spans


# def chunk_text(
#     text: str,
#     source_id: str,
#     domain: str,
#     config: ExtractionConfig,
#     page_start: int | None = None,
#     page_end: int | None = None,
#     section_title: str | None = None,
#     min_chunk_words: int = 80,
#     page_segments: list[tuple[int, str]] | None = None,
# ) -> list[Chunk]:
#     """Pack complete sentences into target-sized chunks with sentence-safe overlap."""
#     minimum, target, maximum, overlap = (
#         config.chunk_min_words,
#         config.chunk_size_words,
#         config.chunk_max_words,
#         config.chunk_overlap_words,
#     )
#     if not minimum <= target <= maximum:
#         raise ValueError("Require chunk_min_words <= chunk_size_words <= chunk_max_words.")
#     if overlap < 0 or overlap >= minimum:
#         raise ValueError("chunk_overlap_words must be in [0, chunk_min_words).")
#     page_offsets: list[tuple[int, int, int]] = []
#     if page_segments:
#         pieces = []
#         cursor = 0
#         for page, page_text in page_segments:
#             piece = re.sub(r"\s+", " ", page_text).strip()
#             if not piece:
#                 continue
#             if pieces:
#                 cursor += 1
#             begin = cursor
#             pieces.append(piece)
#             cursor += len(piece)
#             page_offsets.append((page, begin, cursor))
#         text = " ".join(pieces)
#     spans = _sentence_spans(text)
#     sentences = [sentence for sentence, _, _ in spans]
#     if not spans:
#         return []
#     sizes = [count_words(s) for s in sentences]
#     chunks: list[Chunk] = []
#     seen_hashes: set[str] = set()
#     start = 0
#     while start < len(sentences):
#         end = start
#         total = 0
#         while end < len(sentences) and total + sizes[end] <= maximum:
#             if total >= minimum and abs(total - target) <= abs(total + sizes[end] - target):
#                 break
#             total += sizes[end]
#             end += 1
#         if end == start:  # one unusually long sentence: preserve it whole for review
#             total = sizes[end]
#             end += 1
#         passage = " ".join(sentences[start:end])
#         actual_page_start, actual_page_end = page_start, page_end
#         if page_offsets:
#             chunk_left, chunk_right = spans[start][1], spans[end - 1][2]
#             touched = [
#                 page
#                 for page, left, right in page_offsets
#                 if left < chunk_right and right > chunk_left
#             ]
#             actual_page_start, actual_page_end = min(touched), max(touched)
#         words = count_words(passage)
#         digest = hashlib.sha256(passage.encode("utf-8")).hexdigest()
#         if words >= min_chunk_words and digest not in seen_hashes:
#             identity = json.dumps(
#                 {
#                     "source_id": source_id,
#                     "page_start": actual_page_start,
#                     "page_end": actual_page_end,
#                     "section_title": section_title,
#                     "chunk_index": len(chunks),
#                     "text_hash": digest,
#                 },
#                 sort_keys=True,
#                 ensure_ascii=False,
#                 separators=(",", ":"),
#             )
#             chunks.append(
#                 Chunk(
#                     chunk_id=hashlib.sha256(identity.encode()).hexdigest(),
#                     source_id=source_id,
#                     domain=domain,
#                     text=passage,
#                     page_start=actual_page_start,
#                     page_end=actual_page_end,
#                     section_title=section_title,
#                     word_count=words,
#                     text_hash=digest,
#                 )
#             )
#             seen_hashes.add(digest)
#         if end >= len(sentences):
#             break
#         # Advance to a sentence boundary near the desired word overlap.
#         next_start = end
#         carried = 0
#         while next_start > start + 1 and carried + sizes[next_start - 1] <= overlap:
#             next_start -= 1
#             carried += sizes[next_start]
#         start = next_start
#     return chunks
