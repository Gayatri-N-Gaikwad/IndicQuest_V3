from pathlib import Path

import httpx
import pymupdf
import pytest

from indicquest.config import SourceEntry
from indicquest.extraction import loaders
from indicquest.schemas import SourceType


def source(location: str, kind: SourceType = SourceType.PDF) -> SourceEntry:
    return SourceEntry(
        id="s1", name="Example", url_or_path=location, type=kind, domain="geography", language="en"
    )


def pdf_bytes() -> bytes:
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((72, 72), "The institute was founded in 1964.")
        return pdf.tobytes()


def test_local_pdf(tmp_path: Path) -> None:
    path = tmp_path / "input.pdf"
    path.write_bytes(pdf_bytes())
    docs = loaders.load_source(source(str(path)), tmp_path / "raw", 10)
    assert "1964" in docs[0].text
    assert docs[0].source_id == "s1"
    assert docs[0].domain == "geography"
    assert docs[0].page_start == docs[0].page_end == 1
    assert len(list((tmp_path / "raw").glob("*.pdf"))) == 1
    assert len(list((tmp_path / "raw").glob("*_source.json"))) == 1


def test_pdf_url_without_extension_downloaded_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    calls = []

    def get(self, url):
        calls.append(url)
        return httpx.Response(
            200,
            content=pdf_bytes(),
            headers={"content-type": "application/octet-stream"},
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(httpx.Client, "get", get)
    docs = loaders.load_source(
        source("https://example.org/download?id=1", SourceType.WEB), tmp_path, 10
    )
    assert len(calls) == 1
    assert docs[0].page_start == 1
    assert "declared web but detected pdf" in caplog.text


def test_html_and_no_text(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    article = "The institute studies monsoons and rainfall across India. " * 30
    html = (
        f"<!doctype html><html><body><article><h1>Weather</h1><p>{article}</p>"
        "</article></body></html>"
    ).encode()
    monkeypatch.setattr(
        loaders, "_fetch", lambda *args: (html, "text/html", "https://example.org/weather")
    )
    docs = loaders.load_source(source("https://example.org/weather", SourceType.WEB), tmp_path, 10)
    assert "monsoons" in docs[0].text
    assert docs[0].page_start is None and docs[0].page_end is None
    monkeypatch.setattr(loaders.trafilatura, "extract", lambda *args, **kwargs: None)
    with pytest.raises(ValueError, match="No main HTML content"):
        loaders.load_source(source("https://example.org/weather"), tmp_path, 10)


def test_http_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def get(self, url):
        return httpx.Response(404, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.Client, "get", get)
    with pytest.raises(httpx.HTTPStatusError):
        loaders.load_source(source("https://example.org/missing"), tmp_path, 10)


def test_unsupported_and_empty_pdf(tmp_path: Path) -> None:
    path = tmp_path / "data.bin"
    path.write_bytes(b"unsupported data")
    with pytest.raises(ValueError, match="Unsupported"):
        loaders.load_source(source(str(path)), tmp_path / "raw", 10)
    with pymupdf.open() as pdf:
        pdf.new_page()
        path.write_bytes(pdf.tobytes())
    with pytest.raises(ValueError, match="OCR"):
        loaders.load_source(source(str(path)), tmp_path / "raw", 10)


def test_placeholder_rejected_before_download(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Placeholder URL"):
        loaders.load_source(source("https://example.gov.in/sample.pdf"), tmp_path, 10)


def test_connection_error_names_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args):
        raise httpx.ConnectError("getaddrinfo failed")

    monkeypatch.setattr(loaders, "_fetch", fail)
    with pytest.raises(ValueError, match="Cannot download source s1"):
        loaders.load_source(source("https://example.org/report"), tmp_path, 10)
