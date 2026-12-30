from pathlib import Path

import pytest

from indicquest.config import ExtractionConfig
from indicquest.extraction.chunker import chunk_text
from indicquest.io_utils import append_jsonl, load_processed_ids, read_jsonl
from indicquest.schemas import Chunk


def test_round_trip_and_ids(tmp_path: Path) -> None:
    cfg = ExtractionConfig(
        chunk_size_words=300,
        chunk_min_words=200,
        chunk_max_words=400,
        chunk_overlap_words=40,
        request_timeout_seconds=30,
    )
    chunk = chunk_text("Some source text.", "s1", "history", cfg)[0]
    path = tmp_path / "nested/chunks.jsonl"
    assert read_jsonl(path, Chunk) == []
    assert load_processed_ids(path, "chunk_id") == set()
    append_jsonl(path, chunk)
    assert read_jsonl(path, Chunk) == [chunk]
    assert load_processed_ids(path, "chunk_id") == {chunk.chunk_id}


def test_malformed_line_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "broken.jsonl"
    path.write_text("\nnot json\n", encoding="utf-8")
    with pytest.raises(ValueError, match="line 2"):
        read_jsonl(path, Chunk)
    with pytest.raises(ValueError, match="line 2"):
        load_processed_ids(path, "chunk_id")
