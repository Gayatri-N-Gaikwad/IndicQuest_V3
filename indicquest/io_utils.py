"""JSONL I/O helpers with append-safe writing and resume ID tracking."""

from __future__ import annotations

from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

ModelT = TypeVar("ModelT", bound=BaseModel)


def read_jsonl(path: Path, model_cls: type[ModelT]) -> list[ModelT]:
    """Read a JSONL file and deserialize each line into a Pydantic model.

    Args:
        path: Path to the input JSONL file.
        model_cls: Pydantic model class used to validate each line.

    Returns:
        List of validated model instances.
    """
    # TODO: Implement streaming JSONL parsing with malformed-line error reporting.
    raise NotImplementedError("read_jsonl is not yet implemented.")


def append_jsonl(path: Path, item: BaseModel) -> None:
    """Append a single Pydantic model record as a JSON line, flushing safely.

    Args:
        path: Path to the output JSONL file.
        item: Pydantic model instance to serialize and append.
    """
    # TODO: Ensure parent directory exists, serialize with model_dump_json(), and flush.
    raise NotImplementedError("append_jsonl is not yet implemented.")


def load_processed_ids(path: Path, id_field: str) -> set[str]:
    """Collect already-processed record IDs from an existing JSONL file for resume support.

    Args:
        path: Path to an existing stage output JSONL file.
        id_field: JSON key name representing the unique record ID.

    Returns:
        Set of IDs already present in the output file.
    """
    # TODO: Read existing JSONL lines (if file exists) and extract id_field values.
    raise NotImplementedError("load_processed_ids is not yet implemented.")
