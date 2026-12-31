"""Preview PDF chunks and save at least 50 when enough source text exists."""

import json
from pathlib import Path

import pymupdf

from indicquest.config import load_pipeline_config
from indicquest.extraction.chunker import chunk_text
from indicquest.schemas import Chunk

PDF_PATH = Path(r"D:\Ollama\Documents\NCERT-Class-10-History.pdf")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = PROJECT_ROOT / "data" / "chunks" / f"{PDF_PATH.stem}_preview.json"
MIN_CHUNKS = 50


def main() -> None:
    """Process pages until the target is reached, retaining the entire last page."""
    config = load_pipeline_config(PROJECT_ROOT / "config/pipeline.yaml")
    collected: list[Chunk] = []
    with pymupdf.open(PDF_PATH) as pdf:  # type: ignore[no-untyped-call]
        print(f"PDF pages: {pdf.page_count}")
        for page_index in range(pdf.page_count):
            page_number = page_index + 1
            text = pdf.load_page(page_index).get_text()
            chunks = chunk_text(
                text=text,
                source_id="manual_pdf_test",
                domain="history",
                config=config.extraction,
                page_start=page_number,
                page_end=page_number,
            )
            for chunk in chunks:
                collected.append(chunk)
                print(f"\n--- CHUNK {len(collected)} ---")
                print(chunk.model_dump_json(indent=2))
            print(f"Page {page_number}: {len(chunks)} chunks; total {len(collected)}")
            if len(collected) >= MIN_CHUNKS:
                break

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8") as output:
        json.dump(
            [chunk.model_dump(mode="json") for chunk in collected],
            output,
            ensure_ascii=False,
            indent=2,
        )
    print(f"\nSaved {len(collected)} chunks to {OUTPUT_PATH}")
    if len(collected) < MIN_CHUNKS:
        print(f"PDF exhausted before reaching {MIN_CHUNKS} chunks; no content was fabricated.")


if __name__ == "__main__":
    main()
