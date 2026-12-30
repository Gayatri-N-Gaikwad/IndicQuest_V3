import csv
from pathlib import Path

import pytest

from indicquest.extraction.review import (
    find_problems,
    find_reject_reasons,
    find_warnings,
    write_left_out,
)

PROSE = "The settlement is divided into two sections and it was planned by its people. " * 10


def test_good_text_is_not_flagged() -> None:
    assert find_problems(PROSE) == []


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("Too short.", "under 80 words"),
        (PROSE + "Ü Discuss", "odd symbols"),
        (PROSE + "Density of Population Density of Population", "repeated words"),
        (PROSE + "Why? Who? When?", "several questions"),
        ("Kala Kendra Patna Bihar 800001 2186000 " * 20, "list or table"),
        ("colonies had to be developed. " + PROSE, "starts mid-sentence"),
    ],
)
def test_problems(text: str, problem: str) -> None:
    assert problem in find_problems(text)


def test_repeated_words_and_questions_are_warnings_only() -> None:
    text = PROSE + "Density of Population Density of Population. Why? Who? When?"
    assert find_reject_reasons(text) == []
    assert find_warnings(text) == ["repeated words", "several questions"]


def test_old_font_hindi_requires_two_legacy_tokens() -> None:
    assert "old-font Hindi" in find_reject_reasons(PROSE + " Hkkjrh; f'k{kk vkSj vfHkys[k")
    assert "old-font Hindi" not in find_reject_reasons(PROSE + " (Hindi) (English)")


def test_administrative_form_requires_multiple_signals() -> None:
    text = PROSE + " Sl. No. Responsible Person Appellate Authority prescribed formats."
    assert "administrative form or duty list" in find_reject_reasons(text)
    assert "administrative form or duty list" not in find_reject_reasons(
        PROSE + " Responsible Person."
    )


def test_left_out_file_opens_in_excel(tmp_path: Path) -> None:
    path = tmp_path / "left_out.csv"
    write_left_out(path, [("s1", 3, "exercise", "1. Name, two\nrivers")])
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    with path.open(encoding="utf-8-sig", newline="") as file:
        assert list(csv.reader(file))[1] == ["s1", "3", "exercise", "1. Name, two\nrivers"]
