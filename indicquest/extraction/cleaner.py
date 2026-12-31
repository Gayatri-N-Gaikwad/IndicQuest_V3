"""Conservative normalization without rewriting factual source content."""

from __future__ import annotations

import re
import unicodedata


def normalize_whitespace(text: str) -> str:
    """Normalize line endings and horizontal spaces while retaining paragraphs."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[^\S\n]+", " ", line).strip() for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def strip_boilerplate(text: str) -> str:
    """Remove recognizable navigation, PDF furniture and table debris."""
    kept = []
    for line in text.splitlines():
        normalized = " ".join(line.split())
        if not normalized:
            kept.append("")
            continue
        if re.fullmatch(r"Page\s+\d+\s+of\s+\d+", normalized, re.I):
            continue
        if re.fullmatch(r"Reprint \d{4}-\d{2}|Source", normalized):
            continue
        if re.match(r"^Home\s*(?:[/›>»|].*)+$", normalized, re.I):
            continue
        if normalized.casefold() in {"more details", "choose language", "useful links"}:
            continue
        # Tables are deliberately omitted from the evidence text. Trafilatura is
        # also called with include_tables=False, but this catches leftover rows.
        if normalized.startswith("|") or re.fullmatch(r"[|+\-:\s]+", normalized):
            continue
        # Figure captions are handled in loaders.py, where a whole caption is visible.
        # Dropping only its first line here would leave the rest as a broken sentence.
        # Keep lines that hold only a number: they can be years or table values. Page
        # numbers are removed earlier, by their position on the page (see layout.py).
        kept.append(line)
    text = "\n".join(kept)
    # Repair punctuation that extraction sometimes joins to the next sentence.
    text = re.sub(r"(?<=[.!?])(?=[A-Z\"“‘])", " ", text)
    # Repair known word-boundary loss from the ISRO HTML pages. Generic splitting
    # inside arbitrary lowercase words would damage names, so keep this explicit.
    text = re.sub(r"\blaunchedonboard\b", "launched onboard", text, flags=re.I)
    return text


def clean_text(text: str) -> str:
    """Normalize Unicode and spacing and remove narrowly identified boilerplate."""
    text = unicodedata.normalize("NFC", text)
    return normalize_whitespace(strip_boilerplate(text))


# """Conservative normalization without rewriting factual source content."""

# from __future__ import annotations

# import re
# import unicodedata


# def normalize_whitespace(text: str) -> str:
#     """Normalize line endings and horizontal spaces while retaining paragraphs."""
#     text = text.replace("\r\n", "\n").replace("\r", "\n")
#     lines = [re.sub(r"[^\S\n]+", " ", line).strip() for line in text.split("\n")]
#     return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


# def strip_boilerplate(text: str) -> str:
#     """Remove recognizable navigation, PDF furniture and table debris."""
#     kept = []
#     for line in text.splitlines():
#         normalized = " ".join(line.split())
#         if not normalized:
#             kept.append("")
#             continue
#         if re.fullmatch(r"Page\s+\d+\s+of\s+\d+", normalized, re.I):
#             continue
#         if re.match(r"^Home\s*(?:[/›>»|].*)+$", normalized, re.I):
#             continue
#         if normalized.casefold() in {"more details", "choose language", "useful links"}:
#             continue
#         # Tables are deliberately omitted from the evidence text. Trafilatura is
#         # also called with include_tables=False, but this catches leftover rows.
#         if normalized.startswith("|") or re.fullmatch(r"[|+\-:\s]+", normalized):
#             continue
#         # Figure captions are handled in loaders.py, where a whole caption is visible.
#         # Dropping only its first line here would leave the rest as a broken sentence.
#         # Keep lines that hold only a number: they can be years or table values. Page
#         # numbers are removed earlier, by their position on the page (see layout.py).
#         kept.append(line)
#     text = "\n".join(kept)
#     # Repair punctuation that extraction sometimes joins to the next sentence.
#     text = re.sub(r"(?<=[.!?])(?=[A-Z\"“‘])", " ", text)
#     # Repair known word-boundary loss from the ISRO HTML pages. Generic splitting
#     # inside arbitrary lowercase words would damage names, so keep this explicit.
#     text = re.sub(r"\blaunchedonboard\b", "launched onboard", text, flags=re.I)
#     return text


# def clean_text(text: str) -> str:
#     """Normalize Unicode and spacing and remove narrowly identified boilerplate."""
#     text = unicodedata.normalize("NFC", text)
#     return normalize_whitespace(strip_boilerplate(text))
