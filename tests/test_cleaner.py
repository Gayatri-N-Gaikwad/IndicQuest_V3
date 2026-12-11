from __future__ import annotations

import pytest

from indicquest.extraction.cleaner import clean_text, normalize_whitespace, strip_boilerplate


def test_cleaner_stubs_raise_not_implemented() -> None:
    with pytest.raises(NotImplementedError):
        normalize_whitespace("hello   world")
    with pytest.raises(NotImplementedError):
        strip_boilerplate("Page 1 of 10")
    with pytest.raises(NotImplementedError):
        clean_text("raw text")
