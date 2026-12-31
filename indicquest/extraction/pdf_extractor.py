"""Turn a PDF into located text: running text, boxes, and the text that is left out."""

from __future__ import annotations

import logging
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

import pymupdf

from indicquest.config import SourceEntry
from indicquest.extraction.layout import (
    BodyStyle,
    PdfBlock,
    PdfPage,
    find_body_style,
    is_heading_size,
    mark_page_furniture,
    read_page,
    reading_order,
    remove_page_furniture,
    split_boxes,
)
from indicquest.extraction.page_rules import (
    is_box_heading,
    is_broken_formula_line,
    is_exercise_heading,
    is_exercise_item,
    is_prompt_heading,
    page_problem,
)
from indicquest.extraction.text_repair import has_encoding_damage

logger = logging.getLogger(__name__)

# Added to the chapter title of passages built from source boxes, timelines and glossaries.
BOX_TITLE_SUFFIX = " (sources and boxes)"
# Chapter titles are at least this much larger than the body text.
MIN_TITLE_SIZE = 1.3
MAX_TITLE_WORDS = 15

_CHAPTER_MARKER = re.compile(
    r"(?:chapter|unit|theme|lesson)(?:[\s:–-]+[\w.-]+)?|"
    r"one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve",
    re.IGNORECASE,
)
_CHAPTER_WITH_TITLE = re.compile(r"chapter\s+[\w.-]+\s*[:–-]?\s+(.+)", re.IGNORECASE)
_SPLIT_WORD = re.compile(r"([^\W\d_]+)[-\u00ad][ \t]*\n[ \t]*([a-z]+)")
# "Mohenjo-" + "Daro": a hyphen before a capital letter belongs to the name.
_SPLIT_NAME = re.compile(r"(?<=[^\W\d_]-)[ \t]*\n[ \t]*(?=[A-Z])")
_NUMBER_WORDS = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty "
    "sixty seventy eighty ninety hundred".split()
)
# "9.3.1 Effects on trade" opens a new section, so it ends an exercise.
_SECTION_NUMBER = re.compile(r"\d{1,2}(?:\.\d{1,2})+\s+[A-Z]")
_TITLE_CASE_START = re.compile(r"^[A-Z][a-z]")


@dataclass(slots=True)
class RawDocument:
    """Located extracted text before cleaning and chunking."""

    source_id: str
    domain: str
    text: str
    page_start: int | None = None
    page_end: int | None = None
    section_title: str | None = None
    left_out: str | None = None  # Why this text must not be chunked; None for evidence text.
    box_id: str | None = None


def extract_pdf(content: bytes, source: SourceEntry) -> list[RawDocument]:
    """Extract the text of a PDF with rules that do not depend on the book.

    Args:
        content: PDF file.
        source: Source entry that supplies the ID, domain and default title.

    Returns:
        For each chapter its running text, one document per page, and then its boxes.
        Text that was left out follows at the end, with the reason in left_out.
    """
    pages = _read_pages(content, source.id)
    style = find_body_style(pages)
    logger.info("Source %s: body text is %s, %s pt.", source.id, sorted(style.fonts), style.size)
    mark_page_furniture(pages)
    vocabulary = _vocabulary(pages)
    chapters = _ChapterTracker(source, style)
    body: dict[int, list[RawDocument]] = {}
    boxes: dict[int, list[RawDocument]] = {}
    left_out: list[RawDocument] = []
    in_exercise = False
    next_box_number = 1
    previous_page_last_box: RawDocument | None = None
    previous_box_chapter: int | None = None

    for page in pages:

        def document(
            blocks: Iterable[PdfBlock],
            title: str,
            reason: str | None = None,
            number: int = page.number,
            box_id: str | None = None,
        ) -> RawDocument:
            text = join_split_words("\n".join(block.text for block in blocks), vocabulary)
            return RawDocument(
                source.id, source.domain, text, number, number, title, reason, box_id
            )

        chapter_changed = chapters.update(page)
        if chapter_changed:
            in_exercise = False
            previous_page_last_box = None
            previous_box_chapter = None
        remove_page_furniture(page)
        title = chapters.title
        formula_lines = _remove_broken_formula_lines(page)
        if reason := page_problem("\n".join(block.text for block in page.blocks)):
            left_out.append(document(page.blocks, title, reason))
            if formula_lines:
                left_out.append(document(formula_lines, title, "broken formula"))
            continue
        page.blocks, exercise, in_exercise = cut_exercises(page, style, in_exercise)
        parts = split_boxes(page, style)
        removed = (
            [("broken formula", block) for block in formula_lines]
            + [("exercise", block) for block in exercise]
            + parts.removed
        )
        for reason in dict.fromkeys(name for name, _ in removed):
            left_out.append(document([b for name, b in removed if name == reason], title, reason))
        if parts.body:
            body.setdefault(chapters.index, []).append(document(parts.body, title))
        if parts.boxes:
            page_box_documents: list[RawDocument] = []
            for box_index, box_blocks in enumerate(parts.boxes):
                has_heading = bool(box_blocks and is_box_heading(box_blocks[0].text))
                can_continue = (
                    box_index == 0
                    and previous_page_last_box is not None
                    and previous_page_last_box.page_end == page.number - 1
                    and previous_box_chapter == chapters.index
                    and not has_heading
                    and not _ends_sentence(previous_page_last_box.text)
                )
                if can_continue and previous_page_last_box is not None:
                    box_id = previous_page_last_box.box_id
                else:
                    box_id = f"box_{next_box_number:06d}"
                    next_box_number += 1
                page_box_documents.append(
                    document(box_blocks, title + BOX_TITLE_SUFFIX, box_id=box_id)
                )
            boxes.setdefault(chapters.index, []).extend(page_box_documents)
            previous_page_last_box = page_box_documents[-1]
            previous_box_chapter = chapters.index
        else:
            previous_page_last_box = None
            previous_box_chapter = None
    for documents in (*body.values(), *boxes.values()):
        _join_across_pages(documents, vocabulary)
    _log_left_out(source.id, left_out)
    # Each chapter's running text comes first and its boxes follow, so that the
    # extraction script, which groups by title, never joins the two.
    kept = [
        item
        for index in sorted(body.keys() | boxes.keys())
        for item in body.get(index, []) + boxes.get(index, [])
    ]
    return kept + left_out


def cut_exercises(
    page: PdfPage, style: BodyStyle, in_exercise: bool
) -> tuple[list[PdfBlock], list[PdfBlock], bool]:
    """Separate end-of-chapter questions from the teaching text of a page.

    An exercise starts at a heading such as "Exercises" and ends at the next large
    heading, at a new chapter, or on a page that is no longer mostly questions.

    Args:
        page: Page without running headers.
        style: Body text style of the document.
        in_exercise: Whether the previous page ended inside an exercise.

    Returns:
        Kept blocks, exercise blocks, and whether the page ends inside an exercise.
    """
    ordered = reading_order(page.blocks, page.width)
    if in_exercise:
        questions = sum(len(block.text) for block in ordered if is_exercise_item(block.text))
        in_exercise = questions >= sum(len(block.text) for block in ordered) / 2
    kept: list[PdfBlock] = []
    exercise: list[PdfBlock] = []
    for block in ordered:
        if is_exercise_heading(block.text):
            in_exercise = True
        elif in_exercise and _SECTION_NUMBER.match(block.text.strip()):
            in_exercise = False
        elif in_exercise and is_heading_size(block, style):
            in_exercise = is_prompt_heading(block.text) or is_exercise_item(block.text)
        (exercise if in_exercise else kept).append(block)
    return kept, exercise, in_exercise


def join_split_words(text: str, vocabulary: Counter[str]) -> str:
    """Rejoin words divided at the end of a line, checking the spelling in the document.

    "Popu-" + "lation" becomes "Population", while "long-" + "distance" keeps its hyphen.

    Args:
        text: Text with its original line breaks.
        vocabulary: Lowercase words of the document that are not divided.
    """

    def join(match: re.Match[str]) -> str:
        first, second = match.groups()
        whole, hyphenated = f"{first}{second}", f"{first}-{second}"
        solid, split = vocabulary[whole.lower()], vocabulary[hyphenated.lower()]
        if solid or split:
            return whole if solid >= split else hyphenated
        return hyphenated if vocabulary[second.lower()] else whole

    return _SPLIT_NAME.sub("", _SPLIT_WORD.sub(join, text))


def _ends_sentence(text: str) -> bool:
    """Report whether the last nonempty line has a sentence-ending mark."""
    return bool(re.search(r"[.!?…][\"'’”)\]]*\s*$", text.rstrip()))


def _remove_broken_formula_lines(page: PdfPage) -> list[PdfBlock]:
    """Remove only damaged equation lines and keep neighboring text lines in place."""
    removed: list[PdfBlock] = []
    for block in page.blocks:
        kept = []
        for line in block.lines:
            if is_broken_formula_line(line.text):
                removed.append(PdfBlock([line]))
            else:
                kept.append(line)
        block.lines = kept
    page.blocks = [block for block in page.blocks if block.lines]
    return removed


def _join_across_pages(documents: list[RawDocument], vocabulary: Counter[str]) -> None:
    """Move the second half of a word divided between two pages to the first page."""
    for current, following in zip(documents, documents[1:], strict=False):
        if current.box_id != following.box_id:
            continue
        first, _, _ = current.text.rstrip().rpartition("-")
        ending = re.match(r"\s*([a-z]+)(\S*)\s*", following.text)
        if not first or not current.text.rstrip().endswith("-") or not ending:
            continue
        joined = join_split_words(f"{current.text.rstrip()}\n{ending[1]}", vocabulary)
        current.text = joined + ending[2]
        following.text = following.text[ending.end() :]


class _ChapterTracker:
    """Follow the current chapter title, read from the page itself."""

    def __init__(self, source: SourceEntry, style: BodyStyle) -> None:
        self.title = source.name
        self.index = -1
        self._source_id = source.id
        self._style = style

    def update(self, page: PdfPage) -> bool:
        """Remove chapter titles from the page and report whether a chapter starts here."""
        title = _take_printed_title(page, self._style)
        if title is None or title == self.title:
            return False
        self.title = _clean_leading_chapter_label(title)
        self.index += 1
        logger.info(
            "Source %s: chapter %r starts on page %d.", self._source_id, self.title, page.number
        )
        return True


def _read_pages(content: bytes, source_id: str) -> list[PdfPage]:
    """Read every page that has text and log the pages that need a look."""
    pages = []
    with pymupdf.open(stream=content, filetype="pdf") as pdf:  # type: ignore[no-untyped-call]
        for number, raw_page in enumerate(pdf, start=1):
            page = read_page(raw_page, number)
            if not page.blocks:
                logger.warning(
                    "Source %s page %d has no text; it is blank or needs OCR.", source_id, number
                )
                continue
            if has_encoding_damage("".join(block.text for block in page.blocks)):
                logger.warning(
                    "Source %s page %d still has damaged characters; review it.", source_id, number
                )
            pages.append(page)
    return pages


def _vocabulary(pages: list[PdfPage]) -> Counter[str]:
    """Count the words of the document, leaving out words divided at a line end."""
    words: Counter[str] = Counter()
    ends_divided = False
    for page in pages:
        for block in page.blocks:
            text = re.sub(r"[^\W\d_]+[-\u00ad][ \t]*\n[ \t]*[^\W\d_]+", " ", block.text.lower())
            if ends_divided:
                text = re.sub(r"^\s*[^\W\d_]+", "", text)
            ends_divided = text.rstrip().endswith("-")
            words.update(re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", text))
    return words


def _take_printed_title(page: PdfPage, style: BodyStyle) -> str | None:
    """Return the title of a chapter that opens on this page, and remove it.

    The title stands on the same line as "Chapter 3", or it is the largest text on a
    page that has a large "Chapter 3", "Unit II" or "Theme One" label.
    """
    large = [block for block in page.blocks if is_heading_size(block, style)]
    for block in large:
        text = " ".join(block.text.split())
        cleaned = _clean_leading_chapter_label(text)
        if (
            cleaned != text
            and cleaned
            and len(cleaned.split()) <= MAX_TITLE_WORDS
            and not _is_bare_structural_label(cleaned)
        ):
            page.blocks.remove(block)
            return cleaned
        match = _CHAPTER_WITH_TITLE.fullmatch(text)
        if match and match[1][0].isupper() and len(match[1].split()) <= MAX_TITLE_WORDS:
            page.blocks.remove(block)
            return match[1]
    markers = [b for b in large if all(_CHAPTER_MARKER.fullmatch(x.text.strip()) for x in b.lines)]
    titles = [
        block
        for block in large
        if block not in markers
        and block.main_line.size >= style.size * MIN_TITLE_SIZE
        and len(block.text.split()) <= MAX_TITLE_WORDS
    ]
    if not markers or not titles:
        return None
    title = max(titles, key=lambda block: block.main_line.size)
    page.blocks = [b for b in page.blocks if b is not title and b not in markers]
    return " ".join(title.text.split())


def _clean_leading_chapter_label(title: str) -> str:
    """Remove a leading structural label only when a separate title remains."""
    original = " ".join(title.split()).strip()
    match = re.match(r"^(?:chapter|unit|lesson|theme)(.*)$", original, re.IGNORECASE)
    if not match:
        return original
    rest = match.group(1)
    rest = rest.lstrip(" \t:.-–—")
    if not rest:
        return original

    number_end = 0
    digit = re.match(r"\d+", rest)
    if digit:
        number_end = digit.end()
    else:
        for word in sorted(_NUMBER_WORDS, key=len, reverse=True):
            if rest[: len(word)].casefold() != word:
                continue
            tail = rest[len(word) :]
            separated = not tail or tail[0].isspace() or tail[0] in ":.-–—"
            attached_title = (
                bool(tail)
                and (rest[: len(word)].isupper() or rest[: len(word)].istitle())
                and bool(_TITLE_CASE_START.match(tail))
            )
            if separated or attached_title:
                number_end = len(word)
                break
        if not number_end:
            for end in range(1, min(8, len(rest)) + 1):
                if not re.fullmatch(r"[IVXLCDM]+", rest[:end], re.IGNORECASE):
                    continue
                tail = rest[end:]
                separated = not tail or tail[0].isspace() or tail[0] in ":.-–—"
                attached_title = (
                    bool(tail) and rest[:end].isupper() and bool(_TITLE_CASE_START.match(tail))
                )
                if separated or attached_title:
                    number_end = end
                    break
    if not number_end:
        return original
    remainder = rest[number_end:].lstrip(" \t:.-–—")
    return remainder or original


def _is_bare_structural_label(title: str) -> bool:
    """Check whether a candidate still contains only a label and its number."""
    number = r"(?:\d+|[IVXLCDM]+|" + "|".join(_NUMBER_WORDS) + r")"
    return bool(re.fullmatch(rf"(?:chapter|unit|lesson|theme)\s*{number}", title.strip(), re.I))


def _log_left_out(source_id: str, documents: list[RawDocument]) -> None:
    pages: dict[str, list[int]] = {}
    for document in documents:
        if document.page_start is not None:
            pages.setdefault(document.left_out or "", []).append(document.page_start)
    for reason, numbers in pages.items():
        logger.info(
            "Source %s: left out %s on %d page(s): %s.", source_id, reason, len(numbers), numbers
        )
