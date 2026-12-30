from __future__ import annotations

import hashlib

import pytest

from indicquest.config import ExtractionConfig
from indicquest.extraction.chunker import chunk_text, count_words


@pytest.fixture
def config() -> ExtractionConfig:
    return ExtractionConfig(
        chunk_size_words=300,
        chunk_min_words=200,
        chunk_max_words=400,
        chunk_overlap_words=40,
        request_timeout_seconds=30,
    )


def test_count_words() -> None:
    assert count_words("one two three four") == 4
    assert count_words("   ") == 0


def test_empty_and_short_inputs(config: ExtractionConfig) -> None:
    assert chunk_text("   ", "src1", "history", config) == []
    chunk = chunk_text("  Some cleaned text.  ", "src1", "history", config)[0]
    assert chunk.text == "Some cleaned text."
    assert chunk.word_count == 3
    assert chunk.text_hash == hashlib.sha256(chunk.text.encode("utf-8")).hexdigest()
    assert chunk.created_at.tzinfo is not None


def sentences(count: int, words: int = 10) -> list[str]:
    """Build unique sentences with a fixed number of words."""
    return [
        " ".join([f"S{i}", *(f"w{i}x{w}" for w in range(words - 2)), "end."]) for i in range(count)
    ]


def test_sentence_boundaries_and_overlap(config: ExtractionConfig) -> None:
    source = sentences(75)
    chunks = chunk_text(" ".join(source), "src1", "history", config, page_start=12, page_end=12)
    assert len(chunks) > 1
    recovered = chunks[0].text.split()
    for previous, current in zip(chunks, chunks[1:], strict=False):
        assert previous.text.split()[-40:] == current.text.split()[:40]
        recovered.extend(current.text.split()[40:])
    assert recovered == " ".join(source).split()
    assert all(c.text.startswith("S") and c.text.endswith("end.") for c in chunks)
    assert all(200 <= c.word_count <= 400 for c in chunks)
    assert all(c.page_start == c.page_end == 12 for c in chunks)


def test_zero_overlap_repeats_nothing(config: ExtractionConfig) -> None:
    text = " ".join(sentences(75))
    config = config.model_copy(update={"chunk_overlap_words": 0})
    chunks = chunk_text(text, "src1", "history", config)
    assert [word for c in chunks for word in c.text.split()] == text.split()


def test_long_sentence_is_kept_whole(
    config: ExtractionConfig, caplog: pytest.LogCaptureFixture
) -> None:
    text = " ".join(f"word{i}" for i in range(570))
    assert [c.word_count for c in chunk_text(text, "src1", "history", config)] == [570]
    assert "570 words" in caplog.text


def test_short_tail_joins_previous_chunk(config: ExtractionConfig) -> None:
    chunks = chunk_text(" ".join(sentences(33)), "src1", "history", config)
    assert [c.word_count for c in chunks] == [330]


def test_short_tail_is_kept_when_it_does_not_fit(config: ExtractionConfig) -> None:
    source = [*sentences(1, 390), *sentences(1, 20)]
    chunks = chunk_text(" ".join(source), "src1", "history", config)
    assert [c.word_count for c in chunks] == [390, 20]


def test_abbreviation_does_not_end_a_sentence(config: ExtractionConfig) -> None:
    config = config.model_copy(
        update={"chunk_min_words": 1, "chunk_size_words": 1, "chunk_overlap_words": 0}
    )
    text = "Dust storms etc. that occur on Mars. They last for weeks."
    chunks = chunk_text(text, "src1", "science", config)
    assert [c.text for c in chunks] == [
        "Dust storms etc. that occur on Mars.",
        "They last for weeks.",
    ]


def test_page_ranges_follow_the_text(config: ExtractionConfig) -> None:
    source = sentences(60)
    pages = [(4, " ".join(source[:30])), (5, " \n "), (6, " ".join(source[30:]))]
    chunks = chunk_text("", "src1", "history", config, page_segments=pages)
    assert [(c.page_start, c.page_end) for c in chunks] == [(4, 4), (4, 6)]


def test_deterministic_ids_and_source_identity(config: ExtractionConfig) -> None:
    first = chunk_text("Same passage.", "src1", "history", config)[0]
    repeat = chunk_text("Same passage.", "src1", "history", config)[0]
    other = chunk_text("Same passage.", "src2", "history", config)[0]
    assert first.chunk_id == repeat.chunk_id
    assert first.text_hash == other.text_hash
    assert first.chunk_id != other.chunk_id


@pytest.mark.parametrize(
    "updates",
    [
        {"chunk_min_words": 350},
        {"chunk_max_words": 250},
        {"chunk_overlap_words": 200},
    ],
)
def test_invalid_sizes(config: ExtractionConfig, updates: dict[str, int]) -> None:
    with pytest.raises(ValueError):
        chunk_text("Some text", "src1", "history", config.model_copy(update=updates))


# from __future__ import annotations

# import hashlib

# import pytest

# from indicquest.config import ExtractionConfig
# from indicquest.extraction.chunker import chunk_text, count_words


# @pytest.fixture
# def config() -> ExtractionConfig:
#     return ExtractionConfig(
#         chunk_size_words=300,
#         chunk_min_words=200,
#         chunk_max_words=400,
#         chunk_overlap_words=40,
#         request_timeout_seconds=30,
#     )


# def test_count_words() -> None:
#     assert count_words("one two three four") == 4
#     assert count_words("   ") == 0


# def test_empty_and_short_inputs(config: ExtractionConfig) -> None:
#     assert chunk_text("   ", "src1", "history", config) == []
#     chunk = chunk_text("  Some cleaned text.  ", "src1", "history", config)[0]
#     assert chunk.text == "Some cleaned text."
#     assert chunk.word_count == 3
#     assert chunk.text_hash == hashlib.sha256(chunk.text.encode("utf-8")).hexdigest()
#     assert chunk.created_at.tzinfo is not None


# def test_paragraph_boundaries_and_overlap(config: ExtractionConfig) -> None:
#     paragraphs = [" ".join(f"p{p}w{w}" for w in range(150)) for p in range(5)]
#     text = "\n\n".join(paragraphs)
#     chunks = chunk_text(text, "src1", "history", config, page_start=12, page_end=12)
#     assert chunks[0].text == "\n\n".join(paragraphs[:2])
#     recovered = chunks[0].text.split()
#     for previous, current in zip(chunks, chunks[1:], strict=False):
#         assert previous.text.split()[-40:] == current.text.split()[:40]
#         recovered.extend(current.text.split()[40:])
#     assert recovered == text.split()
#     assert all(c.word_count <= 400 for c in chunks)
#     assert all(c.page_start == c.page_end == 12 for c in chunks)


# def test_oversized_paragraph_and_zero_overlap(config: ExtractionConfig) -> None:
#     text = " ".join(f"word{i}" for i in range(570))
#     chunks = chunk_text(text, "src1", "history", config)
#     assert [c.word_count for c in chunks] == [300, 310]
#     assert chunks[-1].text.split()[-1] == "word569"
#     config = config.model_copy(update={"chunk_overlap_words": 0})
#     chunks = chunk_text(text, "src1", "history", config)
#     assert [w for c in chunks for w in c.text.split()] == text.split()


# def test_short_tail_is_retained(config: ExtractionConfig) -> None:
#     text = " ".join(f"w{i}" for i in range(450))
#     paragraphs = text.split()
#     text = " ".join(paragraphs[:400]) + "\n\n" + " ".join(paragraphs[400:])
#     chunks = chunk_text(text, "src1", "history", config)
#     assert [c.word_count for c in chunks] == [400, 90]
#     assert chunks[-1].text.split()[-1] == "w449"


# def test_deterministic_ids_and_source_identity(config: ExtractionConfig) -> None:
#     first = chunk_text("Same passage.", "src1", "history", config)[0]
#     repeat = chunk_text("Same passage.", "src1", "history", config)[0]
#     other = chunk_text("Same passage.", "src2", "history", config)[0]
#     assert first.chunk_id == repeat.chunk_id
#     assert first.text_hash == other.text_hash
#     assert first.chunk_id != other.chunk_id


# @pytest.mark.parametrize(
#     "updates",
#     [
#         {"chunk_min_words": 350},
#         {"chunk_max_words": 250},
#         {"chunk_overlap_words": 200},
#     ],
# )
# def test_invalid_sizes(config: ExtractionConfig, updates: dict[str, int]) -> None:
#     with pytest.raises(ValueError):
#         chunk_text("Some text", "src1", "history", config.model_copy(update=updates))
