from __future__ import annotations

import hashlib

import pytest
from pydantic import ValidationError

from indicquest.schemas import (
    AnswerType,
    Chunk,
    Difficulty,
    QAItem,
    TargetLanguage,
    TranslatedItem,
)


def test_chunk_valid_round_trip() -> None:
    chunk = Chunk(
        chunk_id="src1_0001",
        source_id="src1",
        domain="economy",
        text="Reserve Bank of India published the annual monetary report.",
        page_start=1,
        page_end=1,
        section_title=None,
        word_count=9,
        text_hash=hashlib.sha256(
            b"Reserve Bank of India published the annual monetary report."
        ).hexdigest(),
    )
    restored = Chunk.model_validate_json(chunk.model_dump_json())
    assert restored == chunk


def test_chunk_rejects_zero_word_count() -> None:
    with pytest.raises(ValidationError, match="word_count"):
        Chunk(
            chunk_id="src1_0001",
            source_id="src1",
            domain="economy",
            text="Some text",
            word_count=0,
            text_hash=hashlib.sha256(b"Some text").hexdigest(),
        )


def test_qa_item_enums_and_strip() -> None:
    item = QAItem(
        qa_id="qa_001",
        chunk_id="src1_0001",
        source_id="src1",
        domain="polity",
        question="  Which institution sets repo rates? ",
        answer=" RBI ",
        supporting_quote="The RBI sets the repo rate.",
        difficulty=Difficulty.EASY,
        question_type="factual",
        answer_type=AnswerType.ORGANIZATION,
        model_name="gemma3:12b",
    )
    assert item.question == "Which institution sets repo rates?"
    assert item.answer == "RBI"
    assert item.difficulty is Difficulty.EASY
    assert item.answer_type is AnswerType.ORGANIZATION


def test_qa_item_rejects_invalid_difficulty() -> None:
    with pytest.raises(ValidationError):
        QAItem(
            qa_id="qa_001",
            chunk_id="src1_0001",
            source_id="src1",
            domain="polity",
            question="Who?",
            answer="RBI",
            supporting_quote="RBI.",
            difficulty="extreme",  # type: ignore[arg-type]
            question_type="factual",
            answer_type=AnswerType.ORGANIZATION,
            model_name="gemma3:12b",
        )


def test_translated_item_languages() -> None:
    translated = TranslatedItem(
        qa_id="qa_001",
        lang=TargetLanguage.HINDI,
        question="रेपो दर कौन तय करता है?",
        answer="आरबीआई",
        model_name="gemini-2.5-flash",
    )
    assert translated.lang is TargetLanguage.HINDI
    assert {lang.value for lang in TargetLanguage} == {"hi", "mr", "bn", "pa", "gu"}
