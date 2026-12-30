import runpy
from pathlib import Path

import httpx
import pymupdf
import pytest
import yaml

from indicquest.extraction.review import read_rejected_jsonl
from indicquest.io_utils import read_jsonl
from indicquest.schemas import Chunk


def test_mixed_sources_and_resume(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = Path(__file__).resolve().parents[1]
    runner = runpy.run_path(str(root / "scripts/01_extract.py"))["run_extraction"]
    pdf_path = tmp_path / "source.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((72, 72), "The institute was established in 1964.")
        pdf.save(pdf_path)
    sources = {
        "sources": [
            {
                "id": "pdf1",
                "name": "Book",
                "url_or_path": str(pdf_path),
                "type": "pdf",
                "domain": "history",
                "language": "en",
            },
            {
                "id": "web1",
                "name": "Weather",
                "url_or_path": "https://example.org/weather",
                "type": "web",
                "domain": "geography",
                "language": "en",
            },
        ]
    }
    sources_path = tmp_path / "sources.yaml"
    sources_path.write_text(yaml.safe_dump(sources), encoding="utf-8")
    config = yaml.safe_load((root / "config/pipeline.yaml").read_text(encoding="utf-8"))
    output = tmp_path / "chunks.jsonl"
    config["paths"].update(
        sources_config=str(sources_path), raw_dir=str(tmp_path / "raw"), chunks_file=str(output)
    )
    config_path = tmp_path / "pipeline.yaml"
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
    html = (
        "<html><body><article><p>"
        + "India has seasonal monsoon rainfall. " * 100
        + "</p></article></body></html>"
    ).encode()

    def get(self, url):
        return httpx.Response(
            200,
            content=html,
            headers={"content-type": "text/html"},
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(httpx.Client, "get", get)
    runner(config_path, None, True)
    chunks = read_jsonl(output, Chunk)
    assert {c.source_id for c in chunks} == {"web1"}
    assert {c.domain for c in chunks} == {"geography"}
    assert all(c.page_start is None for c in chunks if c.source_id == "web1")
    rejected_path = tmp_path / "chunks_rejected.jsonl"
    rejected = read_rejected_jsonl(rejected_path)
    assert [(chunk.source_id, reasons) for reasons, chunk in rejected] == [
        ("pdf1", ["under 80 words"])
    ]
    sources = (tmp_path / "chunks_sources.csv").read_text(encoding="utf-8-sig")
    assert "pdf1,1,0,1,0.0000,replace or review source" in sources
    before = output.read_bytes()
    runner(config_path, None, True)
    assert output.read_bytes() == before
    # Simulate a partial source write, then ensure resume restores missing chunks.
    lines = before.splitlines(keepends=True)
    output.write_bytes(b"".join(lines[:-1]))
    runner(config_path, None, True)
    restored = read_jsonl(output, Chunk)
    assert [c.model_dump(exclude={"created_at"}) for c in restored] == [
        c.model_dump(exclude={"created_at"}) for c in chunks
    ]
    with pytest.raises(ValueError, match="already contains"):
        runner(config_path, None, False)
    runner(config_path, None, False, True)
    assert list(tmp_path.glob("chunks_backup_*.jsonl"))
    assert list(tmp_path.glob("chunks_rejected_backup_*.jsonl"))


def test_failed_sources_are_skipped_and_reported(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    main = runpy.run_path(str(root / "scripts/01_extract.py"))["main"]
    damaged = tmp_path / "damaged.pdf"
    damaged.write_bytes(b"%PDF-1.7 this is not a real file")
    good = tmp_path / "good.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "The institute was established in 1964.")
        pdf.save(good)
    entry = {"name": "Book", "type": "pdf", "domain": "history", "language": "en"}
    locations = {"missing": tmp_path / "missing.pdf", "damaged": damaged, "good": good}
    sources_path = tmp_path / "sources.yaml"
    sources_path.write_text(
        yaml.safe_dump(
            {"sources": [{**entry, "id": k, "url_or_path": str(v)} for k, v in locations.items()]}
        ),
        encoding="utf-8",
    )
    config = yaml.safe_load((root / "config/pipeline.yaml").read_text(encoding="utf-8"))
    config["paths"].update(
        sources_config=str(sources_path),
        raw_dir=str(tmp_path / "raw"),
        chunks_file=str(tmp_path / "chunks.jsonl"),
    )
    config_path = tmp_path / "pipeline.yaml"
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")

    assert main(["--config", str(config_path)]) == 1

    report = (tmp_path / "chunks_sources.csv").read_text(encoding="utf-8-sig")
    assert "missing,0,0,0,0.0000,failed: " in report or 'missing,0,0,0,0.0000,"failed: ' in report
    assert "damaged,0,0,0,0.0000," in report and report.count("failed: ") == 2
    assert [c.source_id for _, c in read_rejected_jsonl(tmp_path / "chunks_rejected.jsonl")] == [
        "good"
    ]
