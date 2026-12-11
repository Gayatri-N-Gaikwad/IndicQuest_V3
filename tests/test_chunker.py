from __future__ import annotations

import pytest

from indicquest.config import ExtractionConfig
from indicquest.extraction.chunker import chunk_text, count_words


def test_count_words() -> None:
    assert count_words("one two three four") == 4
    assert count_words("   ") == 0


def test_chunk_text_stub_raises_not_implemented() -> None:
    cfg = ExtractionConfig(
        chunk_size_words=300,
        chunk_min_words=200,
        chunk_max_words=400,
        chunk_overlap_words=40,
        request_timeout_seconds=30,
    )
    with pytest.raises(NotImplementedError):
        chunk_text("Some cleaned text.", "src1", "economy", cfg)
