"""Servings per container with FDA rounding (21 CFR 101.9(b)(8)): fewer than 5 servings
→ nearest 0.5, 5 or more → nearest whole number; 'About' unless the division is exact.

Example:
    >>> parse_serving_size_g("2/3 cup (55g)")
    55.0
    >>> servings_per_container(600, 55)
    'About 11'
"""
from __future__ import annotations

import re

from .units import round_half_up

_PAREN_G = re.compile(r"\((\d+(?:[.,]\d+)?)\s*g\)", re.I)
_SIZE_G = re.compile(r"serving\s+size\D{0,40}?(\d+(?:[.,]\d+)?)\s*g(?![a-z])", re.I)
_SIZE_ANY = re.compile(r"serving\s+size\D{0,40}?(\d+(?:[.,]\d+)?)(?!\s*[a-z%])", re.I)
_COUNT = re.compile(r"(about\s+)?(\d+(?:[.,]\d+)?)\s+servings?\s+per\s+(?:container|package|pack)", re.I)
_COUNT_AFTER = re.compile(r"servings?\s+per\s+(?:container|package|pack)\D{0,10}?(about\s+)?(\d+(?:[.,]\d+)?)", re.I)


def _f(s: str) -> float:
    return float(s.replace(",", "."))


def parse_serving_size_g(nutrition_text: str, assume_grams: bool = False) -> float | None:
    """Serving size in grams. Needs an explicit 'g' unless assume_grams=True
    ('Serving size 85' → None, because the unit is unknown — we never guess)."""
    if nutrition_text is None:
        return None
    if not isinstance(nutrition_text, str):
        raise TypeError("nutrition_text must be a string")
    for rx in (_PAREN_G, _SIZE_G) + ((_SIZE_ANY,) if assume_grams else ()):
        m = rx.search(nutrition_text)
        if m:
            v = _f(m.group(1))
            return v if v > 0 else None
    return None


def unitless_serving_size(nutrition_text: str) -> float | None:
    """The number after 'Serving size' when it has NO unit (to show as a question option)."""
    if parse_serving_size_g(nutrition_text or ""):
        return None
    return parse_serving_size_g(nutrition_text or "", assume_grams=True)


def parse_servings_count(text: str) -> float | None:
    """'8 servings per container' → 8; 'Servings per container: About 9' → 9."""
    if not isinstance(text, str):
        return None
    m = _COUNT.search(text) or _COUNT_AFTER.search(text)
    return _f(m.group(2)) if m else None


def _fmt(n: float) -> str:
    return str(int(n)) if n == int(n) else f"{n:g}"


def servings_per_container(net_g: float, serving_g: float | None) -> str | None:
    """600 g / 55 g = 10.9 → 'About 11'. serving_g None → None; ≤ 0 → ValueError."""
    if serving_g is None or net_g is None:
        return None
    for v in (net_g, serving_g):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise TypeError("weights must be numbers")
    if serving_g <= 0 or net_g <= 0:
        raise ValueError("net weight and serving size must be > 0")
    raw = net_g / serving_g
    n = round_half_up(raw, 0) if raw >= 5 else round_half_up(raw * 2, 0) / 2
    if n == 0:
        n = 0.5
    exact = abs(raw - n) < 1e-9
    return _fmt(n) if exact else f"About {_fmt(n)}"


def replace_servings_count(text: str, new_count: str) -> str:
    """Put a new count into an existing line, keeping its wording and casing.
    ('8 servings per container', 'About 10') → 'About 10 servings per container'."""
    m = _COUNT.search(text)
    if m:
        start, end = m.start(), m.start(2) + len(m.group(2))
    else:
        m = _COUNT_AFTER.search(text)
        if not m:
            return text
        start, end = (m.start(1) if m.group(1) else m.start(2)), m.end(2)
    new = new_count.upper() if text.isupper() else new_count
    return text[:start] + new + text[end:]
