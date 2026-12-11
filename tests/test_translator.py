from __future__ import annotations

import pytest

from indicquest.config import TranslationConfig
from indicquest.schemas import AnswerType, Difficulty, QAItem, TargetLanguage
from indicquest.translation.gemini_client import GeminiClient
from indicquest.translation.translator import build_translation_prompt, translate_items


def test_translator_stubs_raise_not_implemented() -> None:
    item = QAItem(
        qa_id="qa_1",
        chunk_id="c1",
        source_id="s1",
        domain="economy",
        question="What is the currency of India?",
        answer="Indian Rupee",
        supporting_quote="The Indian Rupee is the official currency.",
        difficulty=Difficulty.EASY,
        question_type="factual",
        answer_type=AnswerType.OTHER,
        model_name="gemma3:12b",
    )
    cfg = TranslationConfig(
        gemini_model="gemini-2.5-flash",
        target_languages=[TargetLanguage.HINDI],
        batch_size=5,
        requests_per_minute=15,
        max_retries=3,
        initial_backoff_seconds=2.0,
    )
    client = GeminiClient(api_key="dummy", model="gemini-2.5-flash", requests_per_minute=15)
    with pytest.raises(NotImplementedError):
        build_translation_prompt("Prompt {items_json}", [item], TargetLanguage.HINDI)
    with pytest.raises(NotImplementedError):
        translate_items([item], client, "Prompt", cfg)
