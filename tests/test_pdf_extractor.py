from __future__ import annotations

from collections import Counter

import pymupdf
import pytest

from indicquest.config import SourceEntry
from indicquest.extraction.pdf_extractor import (
    RawDocument,
    _clean_leading_chapter_label,
    extract_pdf,
    join_split_words,
)
from indicquest.schemas import SourceType

SOURCE = SourceEntry(
    id="book", name="Book", url_or_path="x", type=SourceType.PDF, domain="history", language="en"
)
PROSE = "The city was planned by the people of the valley."

Entry = tuple[float, float, str, float, str]  # x, y, font, size, text


def make_pdf(pages: list[list[Entry]]) -> bytes:
    with pymupdf.open() as pdf:
        for entries in pages:
            page = pdf.new_page(width=600, height=800)
            for x, y, font, size, text in entries:
                page.insert_text((x, y), text, fontname=font, fontsize=size)
        return pdf.tobytes()


def body(y: float, text: str = PROSE) -> Entry:
    return (60, y, "helv", 11, text)


def kept(documents: list[RawDocument]) -> list[tuple[str, int | None, str | None]]:
    return [(d.text, d.page_start, d.section_title) for d in documents if not d.left_out]


def test_boxes_follow_the_text_of_the_whole_chapter() -> None:
    content = make_pdf(
        [
            [body(300), body(314), (350, 500, "cour", 9, f"Box {n} was signed in 1815.")]
            for n in (1, 2)
        ]
    )
    text = f"{PROSE}\n{PROSE}"
    assert kept(extract_pdf(content, SOURCE)) == [
        (text, 1, "Book"),
        (text, 2, "Book"),
        ("Box 1 was signed in 1815.", 1, "Book (sources and boxes)"),
        ("Box 2 was signed in 1815.", 2, "Book (sources and boxes)"),
    ]


def test_each_box_has_its_own_identifier() -> None:
    content = make_pdf(
        [
            [
                body(300),
                body(314),
                body(328),
                (350, 460, "helv", 9, "Source A"),
                (350, 478, "cour", 9, "The first account is about a treaty."),
                (350, 560, "helv", 9, "Source B"),
                (350, 578, "cour", 9, "The second account is about a tax."),
            ]
        ]
    )
    boxes = [d for d in extract_pdf(content, SOURCE) if d.box_id]
    assert len(boxes) == 2
    assert boxes[0].box_id != boxes[1].box_id
    assert boxes[0].text.startswith("Source A")
    assert boxes[1].text.startswith("Source B")


def test_unheaded_unfinished_box_continues_on_next_page() -> None:
    content = make_pdf(
        [
            [
                body(280),
                body(294),
                body(308),
                (350, 500, "cour", 9, "A source passage ends without its"),
            ],
            [
                body(280),
                body(294),
                body(308),
                (350, 500, "cour", 9, "final sentence, continuing here."),
            ],
        ]
    )
    boxes = [d for d in extract_pdf(content, SOURCE) if d.box_id]
    assert len(boxes) == 2
    assert boxes[0].box_id == boxes[1].box_id


def test_heading_or_completed_sentence_starts_a_new_box_on_next_page() -> None:
    content = make_pdf(
        [
            [body(280), body(294), body(308), (350, 500, "cour", 9, "A complete source passage.")],
            [
                body(280),
                body(294),
                body(308),
                (350, 480, "helv", 9, "Source B"),
                (350, 500, "cour", 9, "A different passage starts here."),
            ],
        ]
    )
    boxes = [d for d in extract_pdf(content, SOURCE) if d.box_id]
    assert len(boxes) == 2
    assert boxes[0].box_id != boxes[1].box_id


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("THEME TWOThinkers, Beliefs and Buildings", "Thinkers, Beliefs and Buildings"),
        ("THEME TWO Kinship, Caste and Class", "Kinship, Caste and Class"),
        ("CHAPTER2: Trade and Towns", "Trade and Towns"),
        ("UNIT IV Geography", "Geography"),
        ("LESSON THREEClimate and People", "Climate and People"),
        ("CHAPTER TWO", "CHAPTER TWO"),
        ("Two Cities", "Two Cities"),
        ("Chapter Introduction", "Chapter Introduction"),
    ],
)
def test_clean_leading_chapter_labels(title: str, expected: str) -> None:
    assert _clean_leading_chapter_label(title) == expected


def test_chapter_title_is_read_from_the_page() -> None:
    content = make_pdf(
        [
            [(60, 100, "helv", 14, f"Chapter {n}"), (60, 150, "helv", 21, title), body(300)]
            for n, title in enumerate(["Human Settlements", "Transport"], start=1)
        ]
    )
    documents = extract_pdf(content, SOURCE)
    assert kept(documents) == [(PROSE, 1, "Human Settlements"), (PROSE, 2, "Transport")]


def test_exercises_are_left_out_until_the_next_chapter() -> None:
    content = make_pdf(
        [
            [body(200), (60, 300, "helv", 14, "EXERCISES"), body(330, "1. Name two rivers.")],
            [body(200, "2. Which is the oldest city?")],
            [(60, 100, "helv", 14, "Chapter 2"), (60, 150, "helv", 21, "Transport"), body(300)],
        ]
    )
    documents = extract_pdf(content, SOURCE)
    assert kept(documents) == [(PROSE, 1, "Book"), (PROSE, 3, "Transport")]
    left_out = [(d.page_start, d.left_out, d.text) for d in documents if d.left_out]
    assert left_out == [
        (1, "exercise", "EXERCISES\n1. Name two rivers."),
        (2, "exercise", "2. Which is the oldest city?"),
    ]


def test_attached_structural_label_is_cleaned_without_source_rules() -> None:
    title = "THEME TWOThinkers, Beliefs and Buildings"
    content = make_pdf(
        [
            [body(300, "Cover page prose remains available.")],
            [(60, 120, "helv", 21, title), body(300)],
        ]
    )
    assert kept(extract_pdf(content, SOURCE)) == [
        ("Cover page prose remains available.", 1, "Book"),
        (PROSE, 2, "Thinkers, Beliefs and Buildings"),
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Popu-\nlation", "Population"),
        ("long-\ndistance", "long-distance"),
        ("back-\nground", "background"),
    ],
)
def test_split_words(text: str, expected: str) -> None:
    vocabulary = Counter({"distance": 1, "background": 1, "ground": 1})
    assert join_split_words(text, vocabulary) == expected


def test_word_divided_between_pages() -> None:
    content = make_pdf([[body(300, "It is the cul-")], [body(300, "ture of the city.")]])
    texts = [document.text for document in extract_pdf(content, SOURCE)]
    assert texts == ["It is the culture", "of the city."]
