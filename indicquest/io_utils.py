"""Validated JSONL storage and resume helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, ValidationError

ModelT = TypeVar("ModelT", bound=BaseModel)


def read_jsonl(path: Path, model_cls: type[ModelT]) -> list[ModelT]:
    """Read validated records, reporting malformed data with its line number."""
    if not path.exists():
        return []
    records = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                records.append(model_cls.model_validate_json(line))
            except ValidationError as exc:
                raise ValueError(f"{path}: invalid record at line {line_number}") from exc
    return records


def append_jsonl(path: Path, item: BaseModel) -> None:
    """Append a serialized model, creating parent directories and flushing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        # A prior interrupted/manual write may leave a nonempty final line.
        # Separate it before appending so records can never become concatenated.
        if path.stat().st_size and path.read_bytes()[-1:] not in {b"\n", b"\r"}:
            handle.write("\n")
        handle.write(item.model_dump_json() + "\n")
        handle.flush()


def load_processed_ids(path: Path, id_field: str) -> set[str]:
    """Read record IDs and reject malformed lines instead of silently skipping."""
    if not path.exists():
        return set()
    ids: set[str] = set()
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                value = record[id_field]
                if not isinstance(value, str) or not value:
                    raise ValueError("Expected a nonempty string ID")
                ids.add(value)
            except (ValueError, KeyError, TypeError) as exc:
                raise ValueError(f"{path}: invalid {id_field} at line {line_number}") from exc
    return ids
