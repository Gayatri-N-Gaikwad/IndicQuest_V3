"""Manually test webpage extraction and chunking."""

import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import trafilatura

from indicquest.config import load_pipeline_config
from indicquest.extraction.chunker import chunk_text

ARTICLE_URL = "https://www.indianculture.gov.in/classical-dances-of-india"
SOURCE_ID = "official_article_01"
DOMAIN = "history"

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "data" / "web_preview"


def main() -> None:
    """Download one article, extract its text, and save chunks."""
    config = load_pipeline_config(PROJECT_ROOT / "config" / "pipeline.yaml")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with httpx.Client(
        follow_redirects=True,
        timeout=config.extraction.request_timeout_seconds,
    ) as client:
        response = client.get(ARTICLE_URL)
        response.raise_for_status()

    content_type = response.headers.get("content-type", "").lower()

    if "application/pdf" in content_type or response.content.startswith(b"%PDF-"):
        raise ValueError("This URL returns a PDF. Use the PDF extraction test.")

    if "html" not in content_type:
        raise ValueError(f"Expected HTML, received: {content_type}")

    # Preserve the original response bytes for inspection.
    (OUTPUT_DIR / f"{SOURCE_ID}.html").write_bytes(response.content)

    text = trafilatura.extract(
        response.content,
        url=str(response.url),
        include_comments=False,
        include_tables=True,
    )

    if not text or not text.strip():
        raise RuntimeError(
            "No main content extracted. Inspect the saved HTML and compare it with the browser."
        )

    metadata = trafilatura.extract_metadata(
        response.content,
        default_url=str(response.url),
    )

    (OUTPUT_DIR / f"{SOURCE_ID}_extracted.txt").write_text(
        text,
        encoding="utf-8",
    )

    source_record = {
        "source_id": SOURCE_ID,
        "requested_url": ARTICLE_URL,
        "final_url": str(response.url),
        "title": metadata.title if metadata else None,
        "domain": DOMAIN,
        "retrieved_at": datetime.now(UTC).isoformat(),
        "content_type": content_type,
    }

    (OUTPUT_DIR / f"{SOURCE_ID}_source.json").write_text(
        json.dumps(source_record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    chunks = chunk_text(
        text=text,
        source_id=SOURCE_ID,
        domain=DOMAIN,
        config=config.extraction,
        page_start=None,
        page_end=None,
        section_title=None,
    )

    chunks_path = OUTPUT_DIR / f"{SOURCE_ID}_chunks.json"

    chunks_path.write_text(
        json.dumps(
            [chunk.model_dump(mode="json") for chunk in chunks],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"Title: {source_record['title']}")
    print(f"Final URL: {response.url}")
    print(f"Extracted words: {len(text.split())}")
    print(f"Chunks produced: {len(chunks)}")
    print(f"Output folder: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
