"""Small text helpers shared by the ai/ modules (no LLM).

Example:
    >>> split_sentences("Hi. We move to 600 g! Thanks")
    ['Hi.', 'We move to 600 g!', 'Thanks']
    >>> numbers_in("480 g → 1,5 kg")
    ['480', '1.5']
"""
from __future__ import annotations

import re

from ..parsing.search import normalize

_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"“'‘(])")
_NUM = re.compile(r"\d+(?:[.,]\d+)?")
WEIGHT = re.compile(r"\b(\d+(?:[.,]\d+)?)\s*(kg|g|oz|lbs?)\b", re.I)


def split_sentences(text: str) -> list[str]:
    """Sentences in order (1-based numbering is done by the caller). Keeps quotes intact."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    out = []
    for para in re.split(r"\n\s*\n|\r?\n", text):
        out += [s.strip() for s in _SENT.split(para.strip()) if s.strip()]
    return out


def numbers_in(text: str | None) -> list[str]:
    return [n.replace(",", ".").rstrip("0").rstrip(".") if "." in n.replace(",", ".") else n
            for n in _NUM.findall(text or "")]


def unknown_numbers(value: str | None, sources: list[str | None]) -> list[str]:
    """Numbers in `value` that appear in none of the `sources` (anti-invention check)."""
    known = {n for s in sources for n in numbers_in(s)}
    return [n for n in numbers_in(value) if n not in known]


def in_text(needle: str | None, haystack: str | None) -> bool:
    """Normalised substring test ('480 g' in '480g', curly == straight quotes, & == and)."""
    return bool(needle) and normalize(needle) in normalize(haystack or "")


def has_word(text: str, word: str) -> bool:
    return bool(re.search(rf"\b{re.escape(normalize(word))}\b", normalize(text)))


def overlaps(a, b, pad: float = 0.0) -> bool:
    """True if two BBoxes on the same page overlap."""
    return (a.page == b.page and a.x0 - pad < b.x1 and b.x0 - pad < a.x1
            and a.y0 - pad < b.y1 and b.y0 - pad < a.y1)
