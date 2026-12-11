from __future__ import annotations

from pathlib import Path

import pytest

from indicquest.io_utils import append_jsonl, load_processed_ids, read_jsonl
from indicquest.schemas import Chunk


def test_io_utils_stubs_raise_not_implemented(tmp_path: Path) -> None:
    sample_file = tmp_path / "chunks.jsonl"
    chunk = Chunk(
        chunk_id="c1",
        source_id="s1",
        domain="economy",
        text="Sample passage.",
        word_count=2,
    )
    with pytest.raises(NotImplementedError):
        read_jsonl(sample_file, Chunk)
    with pytest.raises(NotImplementedError):
        append_jsonl(sample_file, chunk)
    with pytest.raises(NotImplementedError):
        load_processed_ids(sample_file, "chunk_id")
