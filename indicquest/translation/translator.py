"""Batch translation orchestration for validated English QA items."""

from __future__ import annotations

from indicquest.config import TranslationConfig
from indicquest.schemas import QAItem, TargetLanguage, TranslatedItem
from indicquest.translation.gemini_client import GeminiClient


def build_translation_prompt(
    template: str,
    items: list[QAItem],
    target_lang: TargetLanguage,
) -> str:
    """Render the translation prompt template for a batch of QAItems.

    Args:
        template: Prompt template from config/prompts/translation.txt.
        items: Batch of validated English QAItem objects.
        target_lang: Target Indic language enum value.

    Returns:
        Formatted prompt string containing serialized items.
    """
    # TODO: Map TargetLanguage to full language name and serialize qa_id/question/answer JSON.
    raise NotImplementedError("build_translation_prompt is not yet implemented.")


def translate_items(
    items: list[QAItem],
    client: GeminiClient,
    prompt_template: str,
    config: TranslationConfig,
) -> list[TranslatedItem]:
    """Translate validated QAItems into all configured target languages in batches.

    Args:
        items: Validated English QAItem records.
        client: Configured GeminiClient with rate limiting and backoff.
        prompt_template: Translation prompt template string.
        config: TranslationConfig specifying languages and batch size.

    Returns:
        List of TranslatedItem records across all target languages.
    """
    # TODO: Batch items per target language, call client.generate_json, and build TranslatedItem.
    raise NotImplementedError("translate_items is not yet implemented.")
