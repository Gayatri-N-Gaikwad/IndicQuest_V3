"""Read PDF pages as text blocks and find their structure from the layout.

Nothing here depends on one book. The rules use only what a page shows: which font
carries most of the text, what repeats in the same place, and where the columns are.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from statistics import median
from typing import Any

import pymupdf

from indicquest.extraction.page_rules import (
    is_box_heading,
    is_caption,
    is_classroom_task,
    is_figure_label,
    is_number_table,
    is_only_questions,
    is_prompt_heading,
    is_table_title,
)
from indicquest.extraction.text_repair import repair_text

# Running headers and page numbers are looked for only in this share of the page height.
MARGIN = 0.15
# A header or page number must repeat on this many pages, at about the same height.
MIN_REPEATS = 3
SAME_HEIGHT = 8.0  # points
# A font also counts as body text if it is the main font on this share of the pages.
BODY_FONT_PAGE_SHARE = 0.15
# and on this many pages in a row. A chapter set in its own font does this; a box does not.
BODY_FONT_PAGES_IN_A_ROW = 3
# Sizes relative to the body text: smaller is a table or note, larger is a heading.
SMALLEST_BODY_SIZE = 0.9
SMALLEST_HEADING_SIZE = 1.1
# Smaller text is map and diagram labels, which do not form sentences.
SMALLEST_READABLE_SIZE = 8.0
# A box this short, with no heading, digit or punctuation, is a picture label.
MAX_LABEL_WORDS = 3
MAX_HEADING_WORDS = 15
# A page column is at least this share of the page width.
MIN_COLUMN_WIDTH = 0.25

_FONT_STYLE = re.compile(r"(?:Bold|Italic|Oblique|Light|Demi|Black|Heavy|Regular|Roman|MT|PS)+$")
_BOLD_FONT = re.compile(r"Bold|Demi|Black|Heavy")
_SENTENCE_END = re.compile(r"[.!?][\"'’”)\]]*$")
_GLOSSARY_ENTRY = re.compile(r"[^.–—]{1,60}\s[–—]\s")
_GLOSSARY_HEADINGS = {"new words", "glossary"}
_ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}


@dataclass(slots=True)
class PdfLine:
    """One printed line with its position in points."""

    text: str
    left: float = 0.0
    top: float = 0.0
    right: float = 0.0
    bottom: float = 0.0
    font: str = ""
    size: float = 0.0
    is_bold: bool = False
    is_furniture: bool = False  # running header, footer or page number


@dataclass(slots=True)
class PdfBlock:
    """Neighbouring lines that the PDF stores together."""

    lines: list[PdfLine]

    @property
    def text(self) -> str:
        """Return the block text with its original line breaks."""
        return "\n".join(line.text for line in self.lines)

    @property
    def left(self) -> float:
        """Return the left edge of the widest extent of the block."""
        return min(line.left for line in self.lines)

    @property
    def top(self) -> float:
        """Return the top edge."""
        return min(line.top for line in self.lines)

    @property
    def right(self) -> float:
        """Return the right edge."""
        return max(line.right for line in self.lines)

    @property
    def bottom(self) -> float:
        """Return the bottom edge."""
        return max(line.bottom for line in self.lines)

    @property
    def main_line(self) -> PdfLine:
        """Return a line in the font and size that carry most of the block text."""
        lengths: Counter[tuple[str, float]] = Counter()
        for line in self.lines:
            lengths[line.font, line.size] += len(line.text)
        style = lengths.most_common(1)[0][0]
        return next(line for line in self.lines if (line.font, line.size) == style)


@dataclass(slots=True)
class PdfPage:
    """Text blocks of one page."""

    number: int
    width: float
    height: float
    blocks: list[PdfBlock]


@dataclass(slots=True)
class PageText:
    """Text of one page, split into running text, boxes and text left out."""

    body: list[PdfBlock] = field(default_factory=list)
    boxes: list[list[PdfBlock]] = field(default_factory=list)
    removed: list[tuple[str, PdfBlock]] = field(default_factory=list)  # (reason, block)


@dataclass(frozen=True, slots=True)
class BodyStyle:
    """Font families and size of the running text."""

    fonts: frozenset[str]
    size: float


def read_page(page: pymupdf.Page, number: int) -> PdfPage:
    """Read a page, joining line fragments and dropping repeated overprinted letters.

    Args:
        page: Open PyMuPDF page.
        number: One-based page number in the file.

    Returns:
        The page with its nonempty blocks in the order in which the PDF stores them.
    """
    flags = pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES
    content: dict[str, Any] = page.get_text("rawdict", flags=flags)  # type: ignore[no-untyped-call]
    raw_blocks = [block["lines"] for block in content["blocks"] if block["type"] == 0]
    raw_lines = [line for lines in raw_blocks for line in lines]
    # Vertical text is map labels or edge tabs, unless the whole page is turned.
    vertical = sum(abs(line["dir"][1]) > 0.1 for line in raw_lines)
    keep_vertical = vertical > len(raw_lines) / 2
    seen: dict[tuple[str, int, int], list[tuple[float, float]]] = defaultdict(list)
    blocks = []
    for lines in raw_blocks:
        fragments = [
            chars
            for line in lines
            if keep_vertical or abs(line["dir"][1]) <= 0.1
            if (chars := _new_chars(line, seen))
        ]
        joined = [_make_line(chars) for chars in _join_fragments(fragments)]
        blocks += _split_block([line for line in joined if line.text.strip()])
    return PdfPage(number, page.rect.width, page.rect.height, blocks)


def find_body_style(pages: list[PdfPage]) -> BodyStyle:
    """Find the font families and size used for most of the text in the document."""
    by_font: Counter[str] = Counter()
    by_style: Counter[tuple[str, float]] = Counter()
    main_on_pages: Counter[str] = Counter()
    longest_run: Counter[str] = Counter()
    run_font, run_length = "", 0
    for page in pages:
        on_page: Counter[str] = Counter()
        for line in _lines(page):
            on_page[line.font] += len(line.text)
            by_style[line.font, line.size] += len(line.text)
        if on_page:
            by_font += on_page
            main_font = on_page.most_common(1)[0][0]
            main_on_pages[main_font] += 1
            run_length = run_length + 1 if main_font == run_font else 1
            run_font = main_font
            longest_run[main_font] = max(longest_run[main_font], run_length)
    if not by_font:
        return BodyStyle(frozenset(), 0.0)
    fonts = {by_font.most_common(1)[0][0]} | {
        font
        for font, count in main_on_pages.items()
        if count >= len(pages) * BODY_FONT_PAGE_SHARE
        and longest_run[font] >= BODY_FONT_PAGES_IN_A_ROW
    }
    sizes: Counter[float] = Counter()
    for (font, size), count in by_style.items():
        if font in fonts:
            sizes[size] += count
    body_size = sizes.most_common(1)[0][0]
    # Some books set the lesson text in several fonts. Boxes use another size.
    for font in main_on_pages:
        font_sizes = {size: n for (name, size), n in by_style.items() if name == font}
        if max(font_sizes, key=lambda size: font_sizes[size]) == body_size:
            fonts.add(font)
    return BodyStyle(frozenset(fonts), body_size)


def mark_page_furniture(pages: list[PdfPage]) -> None:
    """Mark running headers, footers and page numbers, which repeat in the same place.

    A lone number can also be a year or a table value. It counts as a page number only
    if its distance from the file position is the same on several pages.
    """
    headers: dict[str, list[tuple[int, PdfLine]]] = defaultdict(list)
    numbers: dict[int, list[tuple[int, PdfLine]]] = defaultdict(list)
    for page in pages:
        for line in _lines(page):
            margin = page.height * MARGIN
            if margin < line.bottom and line.top < page.height - margin:
                continue
            value = _page_number(line.text)
            if value is not None:
                numbers[value - page.number].append((page.number, line))
            if key := _header_key(line.text):
                headers[key].append((page.number, line))
    for group in numbers.values():
        if len({number for number, _ in group}) >= MIN_REPEATS:
            for _, line in group:
                line.is_furniture = True
    for group in headers.values():
        for _, line in group:
            same_place = {n for n, other in group if abs(other.top - line.top) <= SAME_HEIGHT}
            if len(same_place) >= MIN_REPEATS:
                line.is_furniture = True


def remove_page_furniture(page: PdfPage) -> None:
    """Remove the lines marked by mark_page_furniture."""
    for block in page.blocks:
        block.lines = [line for line in block.lines if not line.is_furniture]
    page.blocks = [block for block in page.blocks if block.lines]


def reading_order(blocks: list[PdfBlock], page_width: float) -> list[PdfBlock]:
    """Sort blocks from top to bottom, one column at a time.

    A block across both columns, such as a title, divides the page: the columns above
    it are read first.
    """
    gutter = _find_gutter(blocks, page_width)
    by_height = sorted(blocks, key=lambda block: (round(block.top / 3), block.left))
    if gutter is None:
        return by_height
    ordered: list[PdfBlock] = []
    left: list[PdfBlock] = []
    right: list[PdfBlock] = []
    for block in by_height:
        if block.right <= gutter:
            left.append(block)
        elif block.left >= gutter:
            right.append(block)
        else:
            ordered += [*left, *right, block]
            left, right = [], []
    return ordered + left + right


def split_boxes(page: PdfPage, style: BodyStyle) -> PageText:
    """Separate boxes from the running text, using the fonts and sizes of the document.

    Source extracts, information boxes, timelines and glossaries are returned as boxes.
    Classroom questions, captions, map labels and number tables are removed.

    Args:
        page: Page without running headers.
        style: Body text style of the whole document.

    Returns:
        Body and box blocks in reading order, and the removed blocks with the reason.
    """
    result = PageText()
    for block in page.blocks:
        # A caption too long to remove is a passage: remove only its "Fig. 4.3" line.
        if not is_caption(block.text):
            first = block.lines[0]
            first.text = re.sub(r"^Fig\. ?\d+(?:\.\d+)?[a-z]? ?[—–] ?(?=\S)", "", first.text)
        if len(block.lines) > 1 and is_figure_label(block.lines[0].text):
            if not is_caption(block.text):
                result.removed.append(("caption", PdfBlock([block.lines.pop(0)])))
    blocks = reading_order(page.blocks, page.width)
    smallest_body = _smallest_body_size(blocks, style)
    body_widths = [
        block.right - block.left
        for block in blocks
        if block.main_line.font in style.fonts
        and block.main_line.size >= smallest_body
        and len(block.lines) >= 3
    ]
    typical_width = median(body_widths) if body_widths else 0.0
    body_columns = [
        block
        for block in blocks
        if typical_width
        and block.main_line.font in style.fonts
        and block.right - block.left >= typical_width * 0.72
    ]
    headings = [
        block
        for index, block in enumerate(blocks)
        if _is_known_heading(block) or _is_layout_box_heading(block, blocks[index + 1 :], style)
    ]
    box: list[PdfBlock] = []
    box_has_heading = False
    prompt_active = False
    open_question = False  # The last removed question has no closing punctuation yet.

    def finish_box() -> None:
        nonlocal box, box_has_heading
        if box:
            result.boxes.append(box)
        box = []
        box_has_heading = False

    for index, block in enumerate(blocks):
        explicit_box_heading = _is_layout_box_heading(block, blocks[index + 1 :], style)
        if open_question and _ends_question(block.text):
            result.removed.append(("classroom question", block))
            open_question = False
            continue
        open_question = False
        if (
            box
            and _only_headings(box, style)
            and _is_display_title(block, style)
            and not _clear_box_gap(box[-1], block, style)
        ):
            # "Source 2" and a title on one or two lines open the same box.
            box.append(block)
            box_has_heading = True
            continue
        if explicit_box_heading:
            finish_box()
            box = [block]
            box_has_heading = True
            continue
        if is_prompt_heading(block.text):
            finish_box()
            result.removed.append(("classroom question", block))
            prompt_active = True
            continue

        if prompt_active:
            if is_classroom_task(block.text) or is_only_questions(block.text):
                result.removed.append(("classroom question", block))
                continue
            # A task prompt ends at the first ordinary paragraph or heading.
            prompt_active = False

        if is_classroom_task(block.text):
            result.removed.append(("classroom question", block))
            open_question = not _SENTENCE_END.search(block.text.rstrip())
            continue

        previous = blocks[index - 1] if index else None
        following = blocks[index + 1] if index + 1 < len(blocks) else None
        interrupted = _interrupts_body_sentence(block, previous, following, style, smallest_body)
        is_body = _is_body(block, blocks[index + 1 :], style, smallest_body)
        if _is_narrow_margin_box(block, typical_width, body_columns, style):
            is_body = False
        if interrupted:
            is_body = False
        above = _heading_above(block, headings)
        in_table = not is_body and _is_below_table_title(block, blocks, style)
        reason = _reason_to_remove(block, above, is_body)
        if reason or in_table:
            finish_box()
            result.removed.append((reason or "table", block))
        elif is_body and not _take_glossary(block, above) and not box_has_heading:
            finish_box()
            result.body.append(block)
        elif (
            is_body
            and box_has_heading
            and _only_headings(box, style)
            and _belongs_to_box_heading(box[-1], block, style)
        ):
            box.append(block)
        elif is_body:
            finish_box()
            result.body.append(block)
        else:
            if box and _clear_box_gap(box[-1], block, style):
                finish_box()
            box.append(block)
    finish_box()
    result.body = _drop_inserted_questions(reading_order(result.body, page.width), result)
    result.boxes = [reading_order(items, page.width) for items in result.boxes]
    return result


def _interrupts_body_sentence(
    block: PdfBlock,
    previous: PdfBlock | None,
    following: PdfBlock | None,
    style: BodyStyle,
    smallest_body: float,
) -> bool:
    """Identify a small, visually distinct block inserted into a body sentence."""
    if previous is None or following is None or is_box_heading(block.text):
        return False
    if previous.text.rstrip().endswith((".", "!", "?", ":")):
        return False
    next_text = following.text.lstrip()
    if not next_text or not next_text[0].islower():
        return False
    if len(block.text.split()) > 60 or block.main_line.is_bold or is_heading_size(block, style):
        return False
    same_body_column = abs(previous.left - following.left) <= style.size * 2
    visually_distinct = (
        block.main_line.font not in style.fonts
        or block.main_line.size < smallest_body
        or (same_body_column and abs(block.left - previous.left) > style.size * 2)
    )
    return visually_distinct and same_body_column


def _ends_question(text: str) -> bool:
    """Report whether a block is the second half of a question: "do you find convincing?"."""
    text = " ".join(text.split())
    return text[:1].islower() and is_only_questions(text)


def _only_headings(blocks: list[PdfBlock], style: BodyStyle) -> bool:
    """Report whether a box holds nothing but its label and title so far."""
    return all(is_box_heading(block.text) or _is_display_title(block, style) for block in blocks)


def _is_display_title(block: PdfBlock, style: BodyStyle) -> bool:
    """Report whether a block is a short title in a large font other than the body font."""
    return (
        block.main_line.font not in style.fonts
        and is_heading_size(block, style)
        and len(block.text.split()) <= MAX_HEADING_WORDS
        and not is_box_heading(block.text)
        and not is_prompt_heading(block.text)
        and not is_caption(block.text)
    )


def _belongs_to_box_heading(heading: PdfBlock, block: PdfBlock, style: BodyStyle) -> bool:
    """Keep the first nearby body-font paragraph with its explicit box heading."""
    vertical_gap = block.top - heading.bottom
    overlaps = block.left < heading.right and block.right > heading.left
    return -style.size <= vertical_gap <= style.size * 3 and overlaps


def _is_layout_box_heading(block: PdfBlock, following: list[PdfBlock], style: BodyStyle) -> bool:
    """Find a display heading over a boxed passage using its typography and alignment."""
    if is_box_heading(block.text):
        return True
    if (
        not following
        or block.main_line.font in style.fonts
        or not is_heading_size(block, style)
        or len(block.text.split()) > MAX_HEADING_WORDS
    ):
        return False
    next_block = following[0]
    gap = next_block.top - block.bottom
    overlaps = next_block.left < block.right and next_block.right > block.left
    if (
        next_block.main_line.font == block.main_line.font
        and next_block.main_line.size == block.main_line.size
        and -style.size <= gap <= style.size
        and overlaps
    ):
        # The title continues on the next line, so the text below that line decides.
        return _is_layout_box_heading(next_block, following[1:], style)
    return (
        -style.size <= gap <= style.size * 3
        and overlaps
        and next_block.main_line.font not in style.fonts
        and len(next_block.lines) >= 2
    )


def _clear_box_gap(previous: PdfBlock, block: PdfBlock, style: BodyStyle) -> bool:
    """Separate unheaded box passages when the printed layout has a clear gap."""
    return block.top - previous.bottom > max(2.5 * style.size, 20.0)


def _is_narrow_margin_box(
    block: PdfBlock,
    typical_width: float,
    body_columns: list[PdfBlock],
    style: BodyStyle,
) -> bool:
    """Use block width and horizontal separation to recognize narrow side boxes."""
    width = block.right - block.left
    if (
        not typical_width
        or len(block.lines) < 3
        or block.main_line.font not in style.fonts
        or width > typical_width * 0.62
    ):
        return False
    overlaps = [
        max(0.0, min(block.right, column.right) - max(block.left, column.left)) / width
        for column in body_columns
    ]
    return not overlaps or max(overlaps) < 0.15


def is_heading_size(block: PdfBlock, style: BodyStyle) -> bool:
    """Report whether a block is printed clearly larger than the body text."""
    return block.main_line.size >= style.size * SMALLEST_HEADING_SIZE


def _new_chars(
    line: dict[str, Any], seen: dict[tuple[str, int, int], list[tuple[float, float]]]
) -> list[dict[str, Any]]:
    """Return the characters of a raw line, without copies printed on top of others.

    Some books print a heading several times with a tiny shift to make it look bold.
    """
    kept = []
    for span in line["spans"]:
        limit = span["size"] * 0.1
        for char in span["chars"]:
            x, y = char["origin"]
            column, row = int(x // 4), int(y // 4)
            is_copy = any(
                abs(x - old_x) <= limit and abs(y - old_y) <= limit
                for i in (column - 1, column, column + 1)
                for j in (row - 1, row, row + 1)
                for old_x, old_y in seen.get((char["c"], i, j), ())
            )
            if not is_copy:
                seen[char["c"], column, row].append((x, y))
                kept.append({**char, "font": span["font"], "size": span["size"]})
    return kept if any(char["c"].strip() for char in kept) else []


def _join_fragments(fragments: list[list[dict[str, Any]]]) -> list[list[dict[str, Any]]]:
    """Join pieces of one printed line that the PDF stores as separate lines."""
    lines: list[list[dict[str, Any]]] = []
    for fragment in fragments:
        if lines and _is_same_line(lines[-1], fragment):
            lines[-1] = sorted(lines[-1] + fragment, key=lambda char: char["bbox"][0])
        else:
            lines.append(fragment)
    return lines


def _is_same_line(first: list[dict[str, Any]], second: list[dict[str, Any]]) -> bool:
    left_1, top_1, right_1, bottom_1 = _bounds(first)
    left_2, top_2, right_2, bottom_2 = _bounds(second)
    shared = min(bottom_1, bottom_2) - max(top_1, top_2)
    if shared < 0.6 * min(bottom_1 - top_1, bottom_2 - top_2):
        return False
    size = second[0]["size"]
    # List numbers and bullets stand further from their text than words do.
    is_marker = len("".join(char["c"] for char in first).strip()) <= 5
    largest_gap = size * (4 if is_marker and left_1 < left_2 else 1)
    return bool(max(left_1, left_2) - min(right_1, right_2) <= largest_gap)


def _bounds(chars: list[dict[str, Any]]) -> tuple[float, float, float, float]:
    boxes = [char["bbox"] for char in chars]
    return (
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    )


def _make_line(chars: list[dict[str, Any]]) -> PdfLine:
    pieces: list[str] = []
    previous_right = chars[0]["bbox"][0]
    for char in chars:
        gap = char["bbox"][0] - previous_right
        if gap > char["size"] * 0.2 and pieces and pieces[-1].strip() and char["c"].strip():
            pieces.append(" ")
        pieces.append(char["c"])
        previous_right = char["bbox"][2]
    styles = Counter((char["font"], char["size"]) for char in chars if char["c"].strip())
    font, size = styles.most_common(1)[0][0]
    left, top, right, bottom = _bounds(chars)
    return PdfLine(
        repair_text("".join(pieces)),
        left,
        top,
        right,
        bottom,
        font=_font_family(font),
        size=round(size * 2) / 2,
        is_bold=bool(_BOLD_FONT.search(font)),
    )


def _font_family(name: str) -> str:
    """Return the family of a font: "TimesNewRomanPS-BoldMT" gives "Times"."""
    family = re.split(r"[-,]", name.split("+")[-1], maxsplit=1)[0]
    if "Times" in family:
        return "Times"
    return _FONT_STYLE.sub("", family) or family


def _split_block(lines: list[PdfLine]) -> list[PdfBlock]:
    """Split a block that holds a known heading or runs on into another column."""
    blocks: list[PdfBlock] = []
    start_new = True
    for line in lines:
        is_heading = is_box_heading(line.text) or is_prompt_heading(line.text)
        if not start_new and not is_heading:
            block = blocks[-1]
            is_beside = line.left >= block.right or line.right <= block.left
            start_new = is_beside and line.top < block.lines[-1].top - line.size
        if start_new or is_heading:
            blocks.append(PdfBlock([line]))
        else:
            blocks[-1].lines.append(line)
        start_new = is_heading
    return blocks


def _lines(page: PdfPage) -> Iterable[PdfLine]:
    return (line for block in page.blocks for line in block.lines)


def _page_number(text: str) -> int | None:
    """Return the page number that a header line may hold.

    The number stands alone, or before or after the header: "16 India: People and Economy".
    """
    text = text.strip().strip("-–—|[]() ")
    match = re.fullmatch(r"(\d{1,4})(?:\s.{4,80})?|\D{4,80}\s(\d{1,4})", text)
    if match and not is_caption(text):
        return int(match[1] or match[2])
    if re.fullmatch(r"[ivxlc]{1,7}", text):
        values = [_ROMAN[letter] for letter in text] + [0]
        return sum(-a if a < b else a for a, b in zip(values, values[1:], strict=False))
    return None


def _header_key(text: str) -> str:
    """Return the text without numbers, so that a header matches on every page."""
    if is_caption(text) or is_box_heading(text) or is_prompt_heading(text) or len(text) > 100:
        return ""
    key = re.sub(r"[\W\d_]+", " ", text.casefold())
    key = re.sub(r"^ ?[ivxlc]+ | [ivxlc]+ ?$", " ", key).strip()
    return key if len(key) >= 4 else ""


def _find_gutter(blocks: list[PdfBlock], page_width: float) -> float | None:
    """Return the horizontal position between two text columns, if there are two."""
    best: tuple[int, float] | None = None
    total = sum(len(block.text) for block in blocks)
    for share in range(35, 66):
        position = page_width * share / 100
        left = [block for block in blocks if block.right <= position]
        right = [block for block in blocks if block.left >= position]
        if not all(
            any(block.right - block.left >= page_width * MIN_COLUMN_WIDTH for block in side)
            for side in (left, right)
        ):
            continue
        crossing = total - sum(len(block.text) for block in left + right)
        if best is None or crossing < best[0]:
            best = (crossing, position)
    return best[1] if best and best[0] <= total / 2 else None


def _smallest_body_size(blocks: list[PdfBlock], style: BodyStyle) -> float:
    """Return the smallest body size on a page; some chapters are set smaller overall."""
    sizes: Counter[float] = Counter()
    for block in blocks:
        for line in block.lines:
            sizes[line.size if line.font in style.fonts else 0.0] += len(line.text)
    size, count = sizes.most_common(1)[0] if sizes else (0.0, 0)
    main_size = size if size and count >= sizes.total() * 0.6 else style.size
    return min(main_size, style.size) * SMALLEST_BODY_SIZE


def _is_body(
    block: PdfBlock, following: list[PdfBlock], style: BodyStyle, smallest_body: float
) -> bool:
    """Report whether a block is running text or a heading above running text."""
    main = block.main_line
    if main.font in style.fonts:
        return main.size >= smallest_body
    is_short = len(block.text.split()) <= MAX_HEADING_WORDS
    if not is_short or not (main.is_bold or is_heading_size(block, style)):
        return False
    # A heading in a display font belongs to the block right below it.
    below = next(
        (
            other
            for other in following
            if other.top >= block.top and other.left < block.right and other.right > block.left
        ),
        None,
    )
    return below is not None and _is_body(below, [], style, smallest_body)


def _reason_to_remove(block: PdfBlock, heading: str | None, is_body: bool) -> str | None:
    """Return why a block is not evidence text, or None to keep it."""
    if is_caption(block.text):
        return "caption"
    if is_body:
        return None
    is_short = len(block.text.split()) <= MAX_LABEL_WORDS
    if block.main_line.size < SMALLEST_READABLE_SIZE or (
        heading is None and is_short and not re.search(r"[\d.,;:!?]", block.text)
    ):
        return "picture label"
    return "number table" if is_number_table(block.text) else None


def _is_below_table_title(block: PdfBlock, blocks: list[PdfBlock], style: BodyStyle) -> bool:
    """Report whether a block in small body type belongs to a table on the page."""
    return block.main_line.font in style.fonts and any(
        is_table_title(title.text)
        and title.top <= block.top
        and title.left < block.right
        and title.right > block.left
        for title in blocks
    )


def _drop_inserted_questions(body: list[PdfBlock], result: PageText) -> list[PdfBlock]:
    """Remove margin questions that would cut a sentence of the running text in two."""
    kept: list[PdfBlock] = []
    for index, block in enumerate(body):
        text = block.text.strip()
        is_cut = bool(kept) and not _SENTENCE_END.search(kept[-1].text.rstrip())
        is_task = is_classroom_task(text) and text[0].isupper()
        tolerance = max(8.0, block.main_line.size * 1.5)
        is_displaced = (
            bool(kept)
            and index + 1 < len(body)
            and abs(block.left - kept[-1].left) > tolerance
            and abs(kept[-1].left - body[index + 1].left) <= tolerance
        )
        if is_cut and is_task and is_displaced:
            result.removed.append(("classroom question", block))
        else:
            kept.append(block)
    return kept


def _take_glossary(block: PdfBlock, heading: str | None) -> bool:
    """Report whether a block in the body font is a glossary, and tidy it."""
    if (heading or "").casefold() not in _GLOSSARY_HEADINGS:
        return False
    if not _GLOSSARY_ENTRY.match(block.text):
        return False
    # Entries are printed without a full stop, which would join them to the next box.
    last = block.lines[-1]
    if not _SENTENCE_END.search(last.text.rstrip()):
        last.text = last.text.rstrip() + "."
    return True


def _is_known_heading(block: PdfBlock) -> bool:
    return is_box_heading(block.text) or is_prompt_heading(block.text)


def _heading_above(block: PdfBlock, headings: list[PdfBlock]) -> str | None:
    """Return the closest known heading above the block in the same column."""
    above = [
        heading
        for heading in headings
        if heading.top <= block.top and heading.left < block.right and heading.right > block.left
    ]
    if not above:
        return None
    return " ".join(max(above, key=lambda heading: heading.top).text.split())
