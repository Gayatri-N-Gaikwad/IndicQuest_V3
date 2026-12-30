from indicquest.extraction.cleaner import clean_text, normalize_whitespace, strip_boilerplate


def test_whitespace_and_paragraphs() -> None:
    assert normalize_whitespace(" A  B\r\n\r\n\r\nC\tD ") == "A B\n\nC D"


def test_cleaning_preserves_facts() -> None:
    assert (
        clean_text("Page 1 of 10\n1964\nCafe\u0301\nhttps://example.org")
        == "1964\nCaf\u00e9\nhttps://example.org"
    )
    assert strip_boilerplate("Page 1 of 10\nPage 1 explains history") == "Page 1 explains history"
