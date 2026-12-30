from __future__ import annotations

from pathlib import Path

import pytest

from indicquest.config import load_pipeline_config, load_prompt, load_sources_config


def test_load_pipeline_config_reads_yaml_and_env_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OLLAMA_MODEL", "gemma3:4b-custom")
    config = load_pipeline_config(Path("config/pipeline.yaml"))
    assert config.generation.ollama_model == "gemma3:4b-custom"
    assert len(config.translation.target_languages) == 5


def test_load_sources_config_has_three_examples() -> None:
    sources = load_sources_config(Path("config/sources.example.yaml"))
    assert len(sources) == 3
    assert {src.type.value for src in sources} == {"pdf", "web"}


def test_load_prompt_reads_template() -> None:
    prompt = load_prompt(Path("config/prompts/qa_generation.txt"))
    assert "{chunk_text}" in prompt
