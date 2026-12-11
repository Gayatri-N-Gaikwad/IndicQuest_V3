from __future__ import annotations

from pathlib import Path

import pytest

from indicquest.config import SourceEntry
from indicquest.extraction.loaders import RawDocument, load_pdf, load_source, load_web_page
from indicquest.schemas import SourceType


def test_raw_document_dataclass() -> None:
    doc = RawDocument(source_id="s1", domain="polity", text="Hello world", page_or_section="1")
    assert doc.source_id == "s1"


def test_loader_stubs_raise_not_implemented(tmp_path: Path) -> None:
    entry = SourceEntry(
        id="s1",
        name="Example",
        url_or_path="https://example.gov.in/doc.pdf",
        type=SourceType.PDF,
        domain="polity",
        language="en",
    )
    with pytest.raises(NotImplementedError):
        load_pdf(entry.url_or_path, tmp_path, 10)
    with pytest.raises(NotImplementedError):
        load_web_page("https://example.gov.in", 10)
    with pytest.raises(NotImplementedError):
        load_source(entry, tmp_path, 10)
