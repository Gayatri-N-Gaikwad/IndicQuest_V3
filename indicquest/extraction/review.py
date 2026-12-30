"""Separate rejected chunks from accepted chunks that need a warning review."""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from indicquest.extraction.page_rules import common_word_share, has_contacts, is_classroom_task
from indicquest.schemas import Chunk

MIN_WORDS = 80
MIN_BOX_WORDS = 40
# A shorter box is kept only if it is complete, such as the definition of one term.
MIN_COMPLETE_BOX_WORDS = 20
MIN_COMMON_WORD_SHARE = 0.18
MAX_NUMBER_SHARE = 0.2
MIN_QUESTIONS = 3
PREVIEW_CHARACTERS = 300

_ODD_SYMBOL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffd\ue000-\uf8ffÜÀ¾¦]")
_REPEATED_WORDS = re.compile(r"\b(\w{3,}(?: \w+){1,5}) \1\b", re.IGNORECASE)
_LIST_START = re.compile(r"^[\s•▪➢*–-]*(?:\d|\()")
_OLD_FONT_TOKEN = re.compile(r"(?:Hkk|f['’]k|vfH|\{[A-Za-z]|\[[A-Za-z])", re.IGNORECASE)
_FORMULA_OPERATOR = r"[=×÷*/+\-−–]"
_BROKEN_OPERATOR_PAIR = re.compile(r"(?:[=×÷*/]\s*[=×÷*/]|[+\-−–*/×÷]\s*=)")
_FORMULA_EDGE = re.compile(r"(?:^\s*[×÷=]|[×÷=]\s*$)")
_ADMIN_SIGNALS = (
    re.compile(r"\bSl\.?\s*No\.?\b", re.IGNORECASE),
    re.compile(r"\bResponsible\s+Person\b", re.IGNORECASE),
    re.compile(r"\bAppellate\s+Authority\b", re.IGNORECASE),
    re.compile(r"\bprescribed\s+formats?\b", re.IGNORECASE),
    re.compile(r"\b(?:designation|duties|audit|application|applicant|inspection)\b", re.IGNORECASE),
    re.compile(r"\b(?:officer|form|responsibility|reporting)\b", re.IGNORECASE),
)


def _legacy_hindi(text: str) -> bool:
    """Flag at least two distinct tokens that resemble old-font Hindi encodings."""
    tokens = re.findall(r"\S+", text)
    return sum(bool(_OLD_FONT_TOKEN.search(token)) for token in tokens) >= 2


def _broken_formula(text: str) -> bool:
    """Detect adjacent operators or a formula whose relation operator lacks an operand."""
    if _BROKEN_OPERATOR_PAIR.search(text) or _FORMULA_EDGE.search(text):
        return True
    return bool(re.search(r"=\s*[×÷*/]", text))


def _administrative_form(text: str) -> bool:
    """Require multiple form-specific labels before rejecting administrative text."""
    return sum(bool(pattern.search(text)) for pattern in _ADMIN_SIGNALS) >= 3


def minimum_words_for(text: str, is_box: bool) -> int:
    """Return the shortest acceptable length for this text.

    A box may be short when it is made of whole statements. A fragment, a question or a
    classroom task may not.
    """
    if not is_box:
        return MIN_WORDS
    is_complete = (
        not text[:1].islower()
        and bool(re.search(r"[.!][\"'’”)\]]*$", text))
        and "?" not in text
        and not is_classroom_task(text)
        and common_word_share(text) >= MIN_COMMON_WORD_SHARE
    )
    return MIN_COMPLETE_BOX_WORDS if is_complete else MIN_BOX_WORDS


def find_reject_reasons(text: str, minimum_words: int = MIN_WORDS) -> list[str]:
    """Return hard rejection reasons; rejected text is retained for audit."""
    words = re.findall(r"[^\W\d_]+|\d+", text)
    if not words:
        return ["no words"]
    is_latin = sum(word.isascii() for word in words) > len(words) / 2
    number_share = sum(word.isdigit() for word in words) / len(words)
    return [
        reason
        for found, reason in (
            (len(text.split()) < minimum_words, f"under {minimum_words} words"),
            (bool(_ODD_SYMBOL.search(text)), "odd symbols"),
            (has_contacts(text), "contact details"),
            (
                is_latin and len(words) >= 40 and common_word_share(text) < MIN_COMMON_WORD_SHARE,
                "list or table",
            ),
            (number_share > MAX_NUMBER_SHARE, "many numbers"),
            (_legacy_hindi(text), "old-font Hindi"),
            (_administrative_form(text), "administrative form or duty list"),
        )
        if found
    ]


def find_warnings(text: str) -> list[str]:
    """Return review warnings that do not prevent a chunk from being accepted."""
    words = re.findall(r"[^\W\d_]+|\d+", text)
    if not words:
        return []
    return [
        reason
        for found, reason in (
            (bool(_REPEATED_WORDS.search(text)), "repeated words"),
            (text.count("?") >= MIN_QUESTIONS, "several questions"),
            (len(text.split()) < MIN_BOX_WORDS, "short box"),
            (text[:1].islower() and not _LIST_START.match(text), "starts mid-sentence"),
        )
        if found
    ]


def find_problems(text: str) -> list[str]:
    """Compatibility helper returning rejection reasons and warnings together."""
    return find_reject_reasons(text) + find_warnings(text)


def append_rejected_jsonl(path: Path, reasons: list[str], chunk: Chunk) -> None:
    """Append a rejected chunk and its reasons without changing the Chunk schema."""
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"reasons": reasons, "chunk": chunk.model_dump(mode="json")}
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")


def read_rejected_jsonl(path: Path) -> list[tuple[list[str], Chunk]]:
    """Read and validate the rejection wrapper records and their nested chunks."""
    if not path.exists():
        return []
    records: list[tuple[list[str], Chunk]] = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                raw = json.loads(line)
                reasons = raw["reasons"]
                if not isinstance(reasons, list) or not all(isinstance(x, str) for x in reasons):
                    raise ValueError("reasons must be a list of strings")
                records.append((reasons, Chunk.model_validate(raw["chunk"])))
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{path}: invalid rejected record at line {line_number}") from exc
    return records


def write_review(path: Path, chunks: Iterable[Chunk]) -> int:
    """Write accepted chunks that have warning-level checks to a CSV file."""
    rows = [
        [
            chunk.source_id,
            chunk.page_start,
            chunk.page_end,
            chunk.section_title,
            "; ".join(warnings),
            chunk.text[:PREVIEW_CHARACTERS],
            chunk.chunk_id,
        ]
        for chunk in chunks
        if (warnings := find_warnings(chunk.text))
    ]
    _write_csv(
        path,
        ["source_id", "page_start", "page_end", "title", "warning", "text_start", "chunk_id"],
        rows,
    )
    return len(rows)


def write_source_summary(
    path: Path,
    accepted: Iterable[Chunk],
    rejected: Iterable[tuple[list[str], Chunk]],
    source_ids: Iterable[str],
    failures: Mapping[str, str] | None = None,
) -> None:
    """Write accepted/rejected totals and status for every configured source."""
    failures = failures or {}
    accepted_counts = Counter(chunk.source_id for chunk in accepted)
    rejected_counts = Counter(chunk.source_id for _, chunk in rejected)
    rows = []
    for source_id in sorted(set(source_ids) | set(accepted_counts) | set(rejected_counts)):
        accepted_total = accepted_counts[source_id]
        rejected_total = rejected_counts[source_id]
        total = accepted_total + rejected_total
        rate = accepted_total / total if total else 0.0
        status = "replace or review source" if total and rejected_total / total > 0.25 else "ok"
        if source_id in failures:
            status = f"failed: {failures[source_id]}"
        rows.append([source_id, total, accepted_total, rejected_total, f"{rate:.4f}", status])
    _write_csv(path, ["source_id", "total", "accepted", "rejected", "pass_rate", "status"], rows)


def write_left_out(path: Path, rows: list[tuple[str, int | None, str, str]]) -> None:
    """Write removed text, as (source ID, page, reason, text), to a CSV file."""
    _write_csv(path, ["source_id", "page", "reason", "text"], [list(row) for row in rows])


def _write_csv(path: Path, header: list[str], rows: Sequence[Sequence[object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)
