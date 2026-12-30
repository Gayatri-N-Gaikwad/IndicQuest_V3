from __future__ import annotations

import hashlib

import pytest

from indicquest.config import GenerationConfig
from indicquest.generation.ollama_client import OllamaClient
from indicquest.generation.qa_generator import (
    build_prompt,
    generate_qa_for_chunks,
    parse_qa_response,
)
from indicquest.schemas import Chunk


def test_qa_generator_stubs_raise_not_implemented() -> None:
    chunk = Chunk(
        chunk_id="c1",
        source_id="s1",
        domain="economy",
        text="India's fiscal year runs from April to March.",
        word_count=8,
        text_hash=hashlib.sha256(b"India's fiscal year runs from April to March.").hexdigest(),
    )
    client = OllamaClient(host="http://localhost:11434", model="gemma3:12b")
    cfg = GenerationConfig(
        ollama_model="gemma3:12b",
        batch_size=4,
        temperature=0.2,
        max_questions_per_chunk=3,
        timeout_seconds=60,
    )
    with pytest.raises(NotImplementedError):
        build_prompt("Prompt: {chunk_text}", chunk, 3)
    with pytest.raises(NotImplementedError):
        parse_qa_response([], chunk, "gemma3:12b")
    with pytest.raises(NotImplementedError):
        generate_qa_for_chunks([chunk], client, "Prompt", cfg)
