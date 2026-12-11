"""QA generation orchestration over extracted chunks."""

from __future__ import annotations

from typing import Any

from indicquest.config import GenerationConfig
from indicquest.generation.ollama_client import OllamaClient
from indicquest.schemas import Chunk, QAItem


def build_prompt(template: str, chunk: Chunk, max_questions: int) -> str:
    """Render the QA generation prompt template for a single chunk.

    Args:
        template: Prompt template loaded from config/prompts/qa_generation.txt.
        chunk: Input Chunk to generate questions from.
        max_questions: Maximum number of questions requested per chunk.

    Returns:
        Formatted prompt string.
    """
    # TODO: Format template safely without breaking literal JSON braces if any exist.
    raise NotImplementedError("build_prompt is not yet implemented.")


def parse_qa_response(
    raw_items: list[dict[str, Any]],
    chunk: Chunk,
    model_name: str,
) -> list[QAItem]:
    """Convert raw model JSON objects into validated QAItem instances.

    Args:
        raw_items: Parsed JSON dictionaries produced by the LLM.
        chunk: Source Chunk from which the items were generated.
        model_name: Ollama model identifier to record on each QAItem.

    Returns:
        List of validated QAItem models inheriting domain from chunk.
    """
    # TODO: Generate deterministic qa_id, inherit chunk.domain, and validate with QAItem.
    raise NotImplementedError("parse_qa_response is not yet implemented.")


def generate_qa_for_chunks(
    chunks: list[Chunk],
    client: OllamaClient,
    prompt_template: str,
    config: GenerationConfig,
) -> list[QAItem]:
    """Generate QAItems for a sequence of chunks.

    Args:
        chunks: Pending Chunk objects not yet processed.
        client: Configured OllamaClient instance.
        prompt_template: Prompt template text from config/prompts/.
        config: GenerationConfig controlling batching and temperature.

    Returns:
        List of generated QAItem records.
    """
    # TODO: Iterate chunks, invoke client.generate_json, parse items, and log failures.
    raise NotImplementedError("generate_qa_for_chunks is not yet implemented.")
