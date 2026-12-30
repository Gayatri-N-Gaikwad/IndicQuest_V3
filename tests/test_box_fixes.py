"""Regression tests for boxes, captions and characters damaged during extraction."""

from __future__ import annotations

from collections import Counter

import pytest

from indicquest.extraction.chunker import _sentence_spans
from indicquest.extraction.layout import find_body_style, split_boxes
from indicquest.extraction.page_rules import (
    is_classroom_task,
    is_figure_label,
    is_only_questions,
)
from indicquest.extraction.pdf_extractor import (
    _clean_leading_chapter_label,
    _ends_sentence,
    join_split_words,
)
from indicquest.extraction.review import find_reject_reasons, minimum_words_for
from tests.test_layout import STYLE, block, body, page, texts


def test_box_label_and_two_line_title_stay_with_the_extract() -> None:
    label = block("Source 2", 100, font="Garamond", size=9)
    first = block("Capturing elephants", 114, size=13)
    second = block("for the army", 128, size=13)
    extract = block("The text lays down rules.\nIt names the guards.", 142)

    result = split_boxes(page(label, first, second, extract), STYLE)

    assert [texts(box) for box in result.boxes] == [
        ["Source 2", "Capturing elephants", "for the army", extract.text]
    ]
    assert not result.removed


def test_first_line_of_a_short_two_line_title_is_not_a_picture_label() -> None:
    first = block("Terms for family", 100, size=13)
    second = block("and kin", 114, size=13)
    extract = block("Texts use the term kula.\nIt means a family.", 128)

    result = split_boxes(page(first, second, extract), STYLE)

    assert [texts(box) for box in result.boxes] == [["Terms for family", "and kin", extract.text]]


def test_lesson_text_below_a_box_is_not_added_to_it() -> None:
    title = block("Why kinfolk quarrelled", 100, left=60, size=13, width=250)
    extract = block("This is an excerpt.\nIt tells a story.", 114, left=60, width=250)
    lesson = body("Rules of marriage\nPeople from near", 150)
    following = body("and far met to buy goods.", 176)

    result = split_boxes(page(title, extract, lesson, following), STYLE)

    assert [texts(box) for box in result.boxes] == [[title.text, extract.text]]
    assert texts(result.body) == [lesson.text, following.text]


def test_two_labelled_boxes_stay_separate() -> None:
    blocks = [block("Source 1", 100), block("Source 2", 114), block("Some text.\nMore text.", 128)]

    result = split_boxes(page(*blocks), STYLE)

    assert [texts(box) for box in result.boxes] == [["Source 1"], ["Source 2", blocks[2].text]]


def test_long_caption_loses_only_its_figure_number() -> None:
    passage = "The Great Stupa\n" + "\n".join(["You will see the stupa on a hill."] * 10)
    result = split_boxes(page(block("Fig. 4.3\n" + passage, 100)), STYLE)

    assert [texts(box) for box in result.boxes] == [[passage]]
    assert [(reason, item.text) for reason, item in result.removed] == [("caption", "Fig. 4.3")]


def test_figure_reference_in_a_sentence_is_not_a_label() -> None:
    assert is_figure_label("Fig. 4.3")
    assert not is_figure_label("Fig. 4.3 shows the stupa")


@pytest.mark.parametrize("ending", ["food.”", "left.’", "love …", "plain."])
def test_sentence_endings_with_curly_quotes(ending: str) -> None:
    assert _ends_sentence(ending)


@pytest.mark.parametrize("dash", ["–", "—", ":", "-"])
def test_chapter_label_is_removed_with_any_dash(dash: str) -> None:
    assert _clean_leading_chapter_label(f"Chapter 3 {dash} Kinship") == "Kinship"


def test_question_ending_with_a_curly_quote() -> None:
    assert is_only_questions("What is “dharma?”")


def test_hyphenated_name_is_joined_but_a_dash_is_not() -> None:
    assert join_split_words("at Mohenjo-\nDaro today", Counter()) == "at Mohenjo-Daro today"
    assert join_split_words("a city -\nDelhi", Counter()) == "a city -\nDelhi"


def test_euro_sign_is_not_an_odd_symbol() -> None:
    text = "The fund paid €5 to the artist for the work. " * 10
    assert "odd symbols" not in find_reject_reasons(text)
    assert "odd symbols" in find_reject_reasons(text + "Ü")


def test_title_line_above_a_one_line_introduction_is_kept() -> None:
    blocks = [
        block("Source 8", 100, font="Garamond", size=9),
        block("Prabhavati Gupta and the", 114, size=13),
        block("village of Danguna", 128, size=13),
        block("This is what she states:", 150),
    ]
    result = split_boxes(page(*blocks), STYLE)

    assert [texts(box) for box in result.boxes] == [[item.text for item in blocks]]


def _pages_led_by(fonts: str) -> list[str]:
    """Return the body fonts of a document whose pages are led by B (body) or X (other)."""
    pages = [
        page(body("lesson " * words, 100), block("extract " * 40, 300), number=n)
        for n, words in enumerate((60 if font == "B" else 20 for font in fonts), 1)
    ]
    return sorted(find_body_style(pages).fonts)


def test_box_font_on_scattered_pages_is_not_a_body_font() -> None:
    assert _pages_led_by("BBXXBBBXXBBBXBBB") == ["Garamond"]


def test_chapter_in_its_own_font_is_still_body_text() -> None:
    assert _pages_led_by("BBBBBBBBXXXXBBBB") == ["Arial", "Garamond"]


def test_information_after_an_instruction_is_kept() -> None:
    assert not is_classroom_task(
        "Find Girnar on Map 2. The Sudarshana lake was an artificial reservoir. "
        "We know about it from a rock inscription."
    )
    assert is_classroom_task("Compare the two pictures. What similarities do you notice?")
    assert is_classroom_task("Find out more about these.")
    assert is_classroom_task(
        "Read the excerpts from both texts (Sources 1 and 2). To what extent do you think "
        "these texts are useful in reconstructing a history of administration?"
    )


def test_question_split_over_two_blocks_is_removed_completely() -> None:
    first = block("Ü Which of the arguments advanced by the queen", 100, font="Garamond", size=10.5)
    second = block("do you find most convincing?", 114, font="Garamond", size=10.5)
    lesson = body("The queen spoke.\nThe king listened.", 150)

    result = split_boxes(page(first, second, lesson), STYLE)

    assert [item.text for _, item in result.removed] == [first.text, second.text]
    assert texts(result.body) == [lesson.text]


@pytest.mark.parametrize(
    "sentence",
    [
        "The text was written c. 600 BCE in the north.",
        "Finds date to 3,000 B. C. The dates vary.",
        "It was led by R. E. M. Wheeler in 1944.",
        "Then H.H. Cole became curator.",
        "See Fig. 4 and Dr. Rao on this.",
        "2. Agricultural Labourers form a group.",
    ],
)
def test_abbreviations_and_list_numbers_do_not_end_a_sentence(sentence: str) -> None:
    text = f"One. {sentence} Two."
    spans = _sentence_spans(text)
    assert [item[0] for item in spans] == ["One.", sentence, "Two."]
    assert all(text[left:right] == part for part, left, right in spans)


def test_ordinary_sentences_still_split() -> None:
    assert len(_sentence_spans("It was sold in 1947. The town grew etc. People left. Why?")) == 4


def test_short_box_is_kept_only_when_it_is_complete() -> None:
    definition = (
        "Patriliny means tracing descent from father to son, grandson and so on. Matriliny is "
        "the term used when descent is traced through the mother."
    )
    assert minimum_words_for(definition, True) == 20
    assert minimum_words_for(definition, False) == 80
    assert minimum_words_for(definition.rstrip("."), True) == 40
    assert minimum_words_for("Is it a territory? " + definition, True) == 40
