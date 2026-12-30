from __future__ import annotations

import pymupdf

from indicquest.extraction.layout import (
    BodyStyle,
    PdfBlock,
    PdfLine,
    PdfPage,
    find_body_style,
    mark_page_furniture,
    read_page,
    reading_order,
    remove_page_furniture,
    split_boxes,
)
from indicquest.extraction.text_repair import repair_text

STYLE = BodyStyle(frozenset({"Garamond"}), 11)


def block(
    text: str,
    top: float,
    left: float = 360,
    font: str = "Arial",
    size: float = 9,
    width: float = 190,
) -> PdfBlock:
    lines = [
        PdfLine(line, left, top + 12 * row, left + width, top + 12 * row + 10, font, size)
        for row, line in enumerate(text.split("\n"))
    ]
    return PdfBlock(lines)


def body(text: str, top: float, left: float = 60, width: float = 250) -> PdfBlock:
    return block(text, top, left, "Garamond", 11, width)


def page(*blocks: PdfBlock, number: int = 1) -> PdfPage:
    return PdfPage(number, 600, 800, list(blocks))


def texts(blocks: list[PdfBlock]) -> list[str]:
    return [item.text for item in blocks]


def box_texts(boxes: list[list[PdfBlock]]) -> list[list[str]]:
    return [texts(items) for items in boxes]


def read_pdf(pages: list[list[tuple[float, float, str]]]) -> list[PdfPage]:
    """Build a PDF from (x, y, text) entries per page and read it back."""
    with pymupdf.open() as pdf:
        for entries in pages:
            new_page = pdf.new_page(width=600, height=800)
            for x, y, text in entries:
                new_page.insert_text((x, y), text, fontname="helv", fontsize=11)
        return [read_page(item, number) for number, item in enumerate(pdf, start=1)]


def test_years_are_kept_and_page_numbers_removed() -> None:
    pages = read_pdf(
        [[(60, 300, "1848"), (60, 740, "57"), (60, 780, str(n + 10))] for n in range(3)]
    )
    mark_page_furniture(pages)
    remove_page_furniture(pages[0])
    assert texts(pages[0].blocks) == ["1848", "57"]


def test_roman_page_numbers_and_headers_with_numbers_are_removed() -> None:
    pages = read_pdf(
        [
            [(60, 60, f"Human Settlements  {17 + n}"), (60, 300, "Text"), (60, 780, roman)]
            for n, roman in enumerate(["iii", "iv", "v"])
        ]
    )
    mark_page_furniture(pages)
    for item in pages:
        remove_page_furniture(item)
    assert [texts(item.blocks) for item in pages] == [["Text"]] * 3


def test_symbol_bullets_become_readable() -> None:
    assert repair_text("\x07Museums") == "•Museums"
    assert repair_text("E\x07ight") == "Eight"
    assert repair_text("4.\x07Lectures") == "4. Lectures"


def test_a_line_on_one_page_is_not_a_header() -> None:
    pages = read_pdf([[(60, 60, "Indian Independence"), (60, 780, "1964")]])
    mark_page_furniture(pages)
    remove_page_furniture(pages[0])
    assert texts(pages[0].blocks) == ["Indian Independence", "1964"]


def test_heading_printed_several_times_is_read_once() -> None:
    shifts = (0, 0.4, 0.8)
    pages = read_pdf([[(60 + shift, 300, "Growth of Population") for shift in shifts]])
    assert texts(pages[0].blocks) == ["Growth of Population"]


def test_columns_are_read_one_after_the_other() -> None:
    blocks = [
        body("right top", 100, left=320),
        body("left bottom", 300),
        body("Title across the page", 50, width=480),
        body("left top", 100),
    ]
    ordered = texts(reading_order(blocks, 600))
    assert ordered == ["Title across the page", "left top", "left bottom", "right top"]


def test_body_style_is_the_most_used_font() -> None:
    pages = [page(body("running text " * 50, 100), block("note", 100), number=n) for n in range(9)]
    pages.append(page(block("a page with one long box " * 20, 100), number=10))
    assert find_body_style(pages) == STYLE


def test_boxes_are_separated_and_questions_removed() -> None:
    result = split_boxes(
        page(
            body("He strongly believed that the", 100),
            block("Source A", 80),
            block("Renan spoke in 1882.", 100),
            block("Discuss", 200),
            block("Summarise what Renan says.", 220),
            block("OTTOMAN EMPIRE", 50),
            block("Fig. 3 – The Fall of the Bastille", 400),
            body("colonies had to be developed.", 120),
        ),
        STYLE,
    )
    assert texts(result.body) == ["He strongly believed that the", "colonies had to be developed."]
    assert box_texts(result.boxes) == [["Source A", "Renan spoke in 1882."]]
    assert [(reason, item.text) for reason, item in result.removed] == [
        ("picture label", "OTTOMAN EMPIRE"),
        ("classroom question", "Discuss"),
        ("classroom question", "Summarise what Renan says."),
        ("caption", "Fig. 3 – The Fall of the Bastille"),
    ]


def test_questions_in_the_body_font_stop_at_the_next_statement() -> None:
    result = split_boxes(
        page(
            body("Can you tell?", 100),
            body("Which crops grow here?", 120),
            body("2) Capital : Huge investment is needed for industries.", 140),
            body("Is it true? Nobody knows.", 160),
        ),
        STYLE,
    )
    assert texts(result.body) == [
        "2) Capital : Huge investment is needed for industries.",
        "Is it true? Nobody knows.",
    ]


def test_prompt_question_is_removed_between_body_fragments() -> None:
    start = "It is possible that ancient canals which were dug by the people of this region had"
    result = split_boxes(
        page(
            body(start, 100),
            block("Discuss", 115, 60),
            body("Are there any differences between Maps 1 and 2?", 130),
            body("silted up long ago.", 140),
        ),
        STYLE,
    )
    assert texts(result.body) == [start, "silted up long ago."]


def test_timeline_years_stay_with_their_events() -> None:
    result = split_boxes(
        page(block("1905", 140), block("Slav nationalism gathers force.", 155)), STYLE
    )
    assert box_texts(result.boxes) == [["1905", "Slav nationalism gathers force."]]


def test_glossary_in_the_body_font_becomes_a_box() -> None:
    result = split_boxes(
        page(block("New words", 500), body("Suffrage – The right to vote", 520, left=360)), STYLE
    )
    assert result.body == []
    assert box_texts(result.boxes) == [["New words", "Suffrage – The right to vote."]]


def test_display_heading_goes_with_the_text_below_it() -> None:
    heading = block("Density of Population", 80, 60, "Rounded", 13)
    result = split_boxes(page(heading, body("Density is expressed per sq km.", 100)), STYLE)
    assert texts(result.body) == ["Density of Population", "Density is expressed per sq km."]


def test_table_below_its_title_is_removed() -> None:
    result = split_boxes(
        page(
            body("Table 1.1 : Decadal Growth", 80),
            block("1901\nMale workers", 100, 60, "Garamond", 8.5),
        ),
        STYLE,
    )
    assert [reason for reason, _ in result.removed] == ["caption", "table"]


def test_each_explicit_box_heading_starts_a_separate_box() -> None:
    result = split_boxes(
        page(
            block("Source A", 100),
            block("The first source records a treaty.", 112),
            block("Source B", 180),
            block("The second source describes a tax.", 192),
        ),
        STYLE,
    )
    assert box_texts(result.boxes) == [
        ["Source A", "The first source records a treaty."],
        ["Source B", "The second source describes a tax."],
    ]


def test_question_heading_keeps_the_prose_below_it() -> None:
    heading = block("How Are Inscriptions Deciphered?", 80, 60, "Rounded", 13)
    paragraph = body("Historians compare repeated names and formulae across inscriptions.", 104)
    result = split_boxes(page(heading, paragraph), STYLE)
    kept = " ".join(
        item.text for item in result.body + [b for group in result.boxes for b in group]
    )
    assert "How Are Inscriptions Deciphered?" in kept
    assert "Historians compare repeated names" in kept
    assert not result.removed


def test_prompt_removes_tasks_but_stops_before_normal_prose() -> None:
    result = split_boxes(
        page(
            block("Discuss", 80, 60),
            body("Discuss the implications of the evidence.", 100),
            block("Find out which records survive today.", 120, 60),
            body("The surviving records contain dates and names.", 160),
        ),
        STYLE,
    )
    body_text = " ".join(item.text for item in result.body)
    removed_text = " ".join(item.text for _, item in result.removed)
    assert "The surviving records contain dates and names." in body_text
    assert "Discuss the implications" not in body_text
    assert "Find out which records" not in body_text
    assert "Discuss the implications" in removed_text
    assert "Find out which records" in removed_text


def test_unheaded_task_is_removed_but_question_heading_is_kept() -> None:
    result = split_boxes(
        page(
            block("How Are Inscriptions Deciphered?", 80, 60, "Rounded", 13),
            body("Historians compare repeated names across inscriptions.", 104),
            body("Find out which records survive today.", 150),
            body("The records include names and dates.", 180),
        ),
        STYLE,
    )
    kept = " ".join(item.text for item in result.body)
    removed = " ".join(item.text for _, item in result.removed)
    assert "How Are Inscriptions Deciphered?" in kept
    assert "Historians compare repeated names" in kept
    assert "The records include names and dates." in kept
    assert "Find out which records" not in kept
    assert "Find out which records" in removed


def test_marked_question_task_is_removed_without_removing_following_prose() -> None:
    result = split_boxes(
        page(
            body("Ü Do some letters appear similar?", 100),
            body("The following paragraph explains how historians compare them.", 130),
        ),
        STYLE,
    )
    kept = " ".join(item.text for item in result.body)
    removed = " ".join(item.text for _, item in result.removed)
    assert "Do some letters" not in kept
    assert "historians compare them" in kept
    assert "Do some letters" in removed


def test_small_inserted_block_is_a_box_and_body_sentence_rejoins() -> None:
    start = body("The inscription which was found near the temple", 100)
    inserted = block("This is an explanatory note.", 112, 360, "Arial", 8)
    end = body("was copied by the survey team.", 124)
    result = split_boxes(page(start, inserted, end), STYLE)
    assert [item.text for item in result.body] == [start.text, end.text]
    assert box_texts(result.boxes) == [[inserted.text]]
