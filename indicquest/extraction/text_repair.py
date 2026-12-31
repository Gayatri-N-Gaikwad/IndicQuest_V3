"""Repair mis-encoded PDF text. Run on raw PyMuPDF page text, BEFORE cleaner.py.

Some fonts in the HSC Geography PDF store every character 29 codes too low
("Dense forests" is extracted as "'HQVH<0x03>IRUHVWV"). The space becomes
control character 0x03, which marks the affected lines.
"""

from __future__ import annotations

import re

SHIFT = 29
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_RUN = re.compile(r"[^ \t\r\n]*\x03[^ \t\r\n]*")
_BULLET = re.compile(r"(?m)^[ \t]*q[ \t]+(?=\S)")  # remaining lone 'q' bullets
_LIST_MARK = re.compile("[\x07\uf0a7\uf0b7\uf0d8\uf076\uf06c\uf0fc]")  # bullets from symbol fonts
_ORNAMENT = re.compile(r"\u00c0{2,}")  # decorative *** at chapter ends


def _decode(match: re.Match[str]) -> str:
    run = match.group(0)
    bullet = ""
    if run.startswith("q\x03"):  # 'q' is the bullet glyph and is not shifted
        bullet, run = "- ", run[2:]
    # Normal text next to a stray 0x03 (e.g. "q<0x03>Which") is not shifted.
    if "\x03" not in run and re.fullmatch(r"[A-Z]?[a-z]+", run):
        return bullet + run
    return bullet + "".join(chr(ord(c) + SHIFT) if ord(c) + SHIFT < 127 else c for c in run)


def repair_text(text: str) -> str:
    """Decode shifted text and replace bullets that come from symbol fonts."""
    text = re.sub(r"(?<=\d[.)])\s*\x07", " ", text)  # "1.<0x07>Title" already has a number
    text = re.sub(r"(?<=\w)\x07(?=\w)", "", text)  # a stray mark inside a word
    text = _LIST_MARK.sub("•", text)
    text = _RUN.sub(_decode, text)
    text = _BULLET.sub("- ", text)
    text = _ORNAMENT.sub("", text)
    return text.replace("Popula\x02on", "Population")


def has_encoding_damage(text: str) -> bool:
    """True if control characters remain: log the page and OCR or review it."""
    return bool(_CONTROL.search(text))
