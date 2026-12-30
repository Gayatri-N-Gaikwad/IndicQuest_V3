"""Pydantic v2 data schemas and enums shared across all IndicQuest V3 pipeline stages.

Warning:
    Any change to this file affects all four pipeline stages. Notify the team
    before modifying models or enum values.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator, model_validator


class SourceType(StrEnum):
    """Supported raw source document types."""

    PDF = "pdf"
    WEB = "web"


class Difficulty(StrEnum):
    """Question difficulty levels."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class AnswerType(StrEnum):
    """Semantic categories for extractive answers."""

    PERSON = "person"
    PLACE = "place"
    DATE = "date"
    NUMBER = "number"
    ORGANIZATION = "organization"
    OTHER = "other"


class TargetLanguage(StrEnum):
    """Supported target Indic languages (ISO 639-1 codes)."""

    HINDI = "hi"
    MARATHI = "mr"
    BENGALI = "bn"
    PUNJABI = "pa"
    GUJARATI = "gu"


# class Chunk(BaseModel):
#     """Extracted and normalized text chunk produced by Stage 1 (Extraction)."""

#     chunk_id: str = Field(..., min_length=1, description="Unique deterministic chunk identifier.")
#     source_id: str = Field(..., min_length=1, description="Parent source identifier.")
#     domain: str = Field(..., min_length=1, description="Domain inherited from source config.")
#     text: str = Field(..., min_length=1, description="Cleaned passage text.")
#     page_or_section: str | None = Field(
#         default=None,
#         description="Optional PDF page number or web section heading.",
#     )
#     word_count: int = Field(..., ge=1, description="Word count of the chunk text.")


class Chunk(BaseModel):
    """Cleaned source passage produced by the extraction stage."""

    chunk_id: str = Field(
        ...,
        min_length=1,
        description="Deterministic identifier assigned by the chunker.",
    )
    source_id: str = Field(..., min_length=1)
    domain: str = Field(..., min_length=1)
    text: str = Field(..., min_length=1)

    page_start: int | None = Field(
        default=None,
        ge=1,
        description="First PDF page, using one-based file positions.",
    )
    page_end: int | None = Field(
        default=None,
        ge=1,
        description="Last PDF page, using one-based file positions.",
    )
    section_title: str | None = None

    word_count: int = Field(..., ge=1)
    text_hash: str = Field(
        ...,
        pattern=r"^[0-9a-f]{64}$",
        description="SHA-256 of the exact UTF-8 chunk text.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="UTC creation time of this chunk record.",
    )

    @model_validator(mode="after")
    def validate_chunk(self) -> Chunk:
        """Check content measurements and PDF page references."""
        if self.word_count != len(self.text.split()):
            raise ValueError("word_count does not match text.")

        expected_hash = hashlib.sha256(self.text.encode("utf-8")).hexdigest()

        if self.text_hash != expected_hash:
            raise ValueError("text_hash does not match text.")

        if (self.page_start is None) != (self.page_end is None):
            raise ValueError("Provide both page_start and page_end, or neither.")

        if (
            self.page_start is not None
            and self.page_end is not None
            and self.page_end < self.page_start
        ):
            raise ValueError("page_end must be greater than or equal to page_start.")

        return self


class QAItem(BaseModel):
    """Generated (and subsequently validated) English QA item for Stages 2 and 3."""

    qa_id: str = Field(..., min_length=1, description="Unique QA item identifier.")
    chunk_id: str = Field(..., min_length=1, description="Originating chunk identifier.")
    source_id: str = Field(..., min_length=1, description="Originating source identifier.")
    domain: str = Field(..., min_length=1, description="Domain inherited from source config.")
    question: str = Field(..., min_length=1, description="Generated English question.")
    answer: str = Field(..., min_length=1, description="Extractive answer (1-3 words).")
    supporting_quote: str = Field(
        ...,
        min_length=1,
        description="Verbatim quote from the chunk supporting the answer.",
    )
    difficulty: Difficulty = Field(..., description="Assigned question difficulty.")
    question_type: str = Field(..., min_length=1, description="Question type label.")
    answer_type: AnswerType = Field(..., description="Semantic category of the answer.")
    model_name: str = Field(..., min_length=1, description="Model identifier used for generation.")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="UTC creation timestamp.",
    )

    @field_validator("question", "answer", "supporting_quote", "question_type", "model_name")
    @classmethod
    def _strip_and_require_non_empty(cls, value: str) -> str:
        """Strip whitespace and ensure required text fields are non-empty."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned


class TranslatedItem(BaseModel):
    """Translated QA item produced by Stage 4 (Translation)."""

    qa_id: str = Field(..., min_length=1, description="Source QAItem identifier.")
    lang: TargetLanguage = Field(..., description="Target Indic language code.")
    question: str = Field(..., min_length=1, description="Translated question text.")
    answer: str = Field(..., min_length=1, description="Translated answer text.")
    model_name: str = Field(..., min_length=1, description="Translation model identifier.")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="UTC creation timestamp.",
    )

    @field_validator("question", "answer", "model_name")
    @classmethod
    def _strip_and_require_non_empty(cls, value: str) -> str:
        """Strip whitespace and ensure required text fields are non-empty."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned
