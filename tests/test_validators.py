from __future__ import annotations

import pytest

from indicquest.config import ValidationConfig
from indicquest.schemas import AnswerType, Difficulty, QAItem
from indicquest.validation.validators import (
    check_answer_in_quote,
    check_answer_word_count,
    is_duplicate_question,
    validate_qa_batch,
    validate_qa_item,
)


def _sample_item() -> QAItem:
    return QAItem(
        qa_id="qa_1",
        chunk_id="c1",
        source_id="s1",
        domain="polity",
        question="Where is the Supreme Court located?",
        answer="New Delhi",
        supporting_quote="The Supreme Court is located in New Delhi.",
        difficulty=Difficulty.EASY,
        question_type="factual",
        answer_type=AnswerType.PLACE,
        model_name="gemma3:12b",
    )


def test_validator_stubs_raise_not_implemented() -> None:
    item = _sample_item()
    cfg = ValidationConfig(min_answer_words=1, max_answer_words=3, deduplicate_questions=True)
    seen: set[str] = set()
    with pytest.raises(NotImplementedError):
        check_answer_in_quote(item)
    with pytest.raises(NotImplementedError):
        check_answer_word_count(item)
    with pytest.raises(NotImplementedError):
        is_duplicate_question(item, seen)
    with pytest.raises(NotImplementedError):
        validate_qa_item(item, cfg, seen)
    with pytest.raises(NotImplementedError):
        validate_qa_batch([item], cfg)
