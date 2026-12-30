from indicquest.extraction.page_rules import is_broken_formula_line, is_only_questions
from indicquest.extraction.review import find_reject_reasons


def test_damaged_formula_line_is_detected_without_treating_dashes_as_formula() -> None:
    assert is_broken_formula_line("p –p g = ×100 p")
    assert is_broken_formula_line("p –p p")
    assert not is_broken_formula_line("The well-known settlement dates from 600 BCE.")
    assert not is_broken_formula_line("Growth = (income / population) × 100")


def test_complete_short_box_can_use_forty_word_floor() -> None:
    text = "A complete evidence box describes a settlement and its trade. " * 7
    assert len(text.split()) >= 40
    assert "under 40 words" not in find_reject_reasons(text, minimum_words=40)
    assert "under 80 words" in find_reject_reasons(text, minimum_words=80)


def test_administrative_signals_need_multiple_matches() -> None:
    prose = "The ministry published a report about regional museums. " * 8
    assert "administrative form or duty list" not in find_reject_reasons(prose)
    form = prose + " Sl. No. Responsible Person Appellate Authority prescribed formats."
    assert "administrative form or duty list" in find_reject_reasons(form)


def test_source_heading_with_inline_title_is_a_box_heading() -> None:
    from indicquest.extraction.page_rules import is_box_heading

    assert is_box_heading("Source 2 Capturing elephants")
    assert is_box_heading("Source 2")


def test_question_heading_does_not_turn_following_prose_into_a_task() -> None:
    text = (
        "7. Back to Basics\nHow Are Inscriptions Deciphered?\n"
        "So far, we have been studying excerpts from inscriptions. "
        "How do historians find out what is written on them?"
    )
    assert not is_only_questions(text)
