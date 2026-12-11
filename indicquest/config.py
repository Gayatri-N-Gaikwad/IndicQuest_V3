"""Configuration loading and validation for YAML configs and environment variables."""

from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field

from indicquest.schemas import SourceType, TargetLanguage


class PathsConfig(BaseModel):
    """Filesystem paths for configs, prompts, and stage artifacts."""

    sources_config: Path
    raw_dir: Path
    chunks_file: Path
    qa_file: Path
    validated_file: Path
    translated_file: Path
    qa_prompt_file: Path
    translation_prompt_file: Path


class ExtractionConfig(BaseModel):
    """Settings for Stage 1 (Extraction & Chunking)."""

    chunk_size_words: int = Field(..., ge=50)
    chunk_min_words: int = Field(..., ge=1)
    chunk_max_words: int = Field(..., ge=50)
    chunk_overlap_words: int = Field(..., ge=0)
    request_timeout_seconds: int = Field(..., ge=1)


class GenerationConfig(BaseModel):
    """Settings for Stage 2 (Local Ollama QA Generation)."""

    ollama_model: str = Field(..., min_length=1)
    batch_size: int = Field(..., ge=1)
    temperature: float = Field(..., ge=0.0, le=2.0)
    max_questions_per_chunk: int = Field(..., ge=1)
    timeout_seconds: int = Field(..., ge=1)


class ValidationConfig(BaseModel):
    """Settings for Stage 3 (Automated QA Validation)."""

    min_answer_words: int = Field(..., ge=1)
    max_answer_words: int = Field(..., ge=1)
    deduplicate_questions: bool = True


class TranslationConfig(BaseModel):
    """Settings for Stage 4 (Gemini API Translation)."""

    gemini_model: str = Field(..., min_length=1)
    target_languages: list[TargetLanguage]
    batch_size: int = Field(..., ge=1)
    requests_per_minute: int = Field(..., ge=1)
    max_retries: int = Field(..., ge=0)
    initial_backoff_seconds: float = Field(..., gt=0.0)


class EnvSettings(BaseModel):
    """Runtime settings sourced from environment variables."""

    gemini_api_key: str | None = None
    ollama_host: str = "http://localhost:11434"
    ollama_model_override: str | None = None


class PipelineConfig(BaseModel):
    """Top-level validated pipeline configuration."""

    paths: PathsConfig
    extraction: ExtractionConfig
    generation: GenerationConfig
    validation: ValidationConfig
    translation: TranslationConfig
    env: EnvSettings = Field(default_factory=EnvSettings)


class SourceEntry(BaseModel):
    """Single source definition from config/sources.yaml."""

    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    url_or_path: str = Field(..., min_length=1)
    type: SourceType
    domain: str = Field(..., min_length=1)
    language: str = Field(..., min_length=1)


def load_env_settings(dotenv_path: Path | None = None) -> EnvSettings:
    """Load environment variables from .env (if present) and process environment.

    Args:
        dotenv_path: Optional explicit path to a .env file.

    Returns:
        Validated EnvSettings instance.
    """
    load_dotenv(dotenv_path=dotenv_path)
    # TODO: Add strict validation when specific stages require GEMINI_API_KEY.
    return EnvSettings(
        gemini_api_key=os.getenv("GEMINI_API_KEY"),
        ollama_host=os.getenv("OLLAMA_HOST", "http://localhost:11434"),
        ollama_model_override=os.getenv("OLLAMA_MODEL"),
    )


def load_pipeline_config(config_path: Path) -> PipelineConfig:
    """Load and validate pipeline.yaml along with environment variable overrides.

    Args:
        config_path: Path to the pipeline YAML configuration file.

    Returns:
        Validated PipelineConfig object.
    """
    raw_data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    env_settings = load_env_settings()
    config = PipelineConfig.model_validate({**raw_data, "env": env_settings.model_dump()})
    if env_settings.ollama_model_override:
        config.generation.ollama_model = env_settings.ollama_model_override
    # TODO: Validate relative paths against project root and check prompt files exist.
    return config


def load_sources_config(sources_path: Path) -> list[SourceEntry]:
    """Load and validate data source entries from sources.yaml.

    Args:
        sources_path: Path to the sources YAML file.

    Returns:
        List of validated SourceEntry records.
    """
    raw_data = yaml.safe_load(sources_path.read_text(encoding="utf-8")) or {}
    entries = raw_data.get("sources", [])
    # TODO: Enforce unique source IDs and validate URL/path formatting.
    return [SourceEntry.model_validate(item) for item in entries]


def load_prompt(prompt_path: Path) -> str:
    """Read a prompt template file from disk.

    Args:
        prompt_path: Path to a text prompt template under config/prompts/.

    Returns:
        Raw prompt template string.
    """
    # TODO: Validate required template placeholders per prompt type.
    return prompt_path.read_text(encoding="utf-8")
