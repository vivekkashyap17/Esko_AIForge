"""Will the new text fit where the old text was?

Compares rendered widths with standard Helvetica metrics (a good proxy for most
sans fonts), so 'WWW' vs 'iii' is judged fairly, not just by character count.

Example:
    >>> fit_check("Start tapping!", "Berry good mornings start with a splash of crunch",
    ...           BBox(page=0, x0=72, y0=520, x1=219, y1=575), 13.7)["fits"]
    False
"""
from __future__ import annotations

import pymupdf

from ..schemas import BBox

TOLERANCE = 1.05          # up to 5 % wider still counts as fitting (tracking/kerning slack)


def _width(text: str, size: float) -> float:
    return pymupdf.get_text_length(text, fontname="helv", fontsize=size)


def fit_check(old_text: str, new_text: str, bbox: BBox, font_size: float) -> dict:
    """Return {'ratio': len(new)/len(old), 'width_ratio', 'fits', 'suggested_font_size', 'note'}."""
    if not isinstance(old_text, str) or not old_text.strip():
        raise ValueError("old_text must be a non-empty string")
    if not isinstance(new_text, str):
        raise TypeError("new_text must be a string")
    if font_size is None or font_size <= 0:
        raise ValueError("font_size must be > 0")
    if bbox.x1 <= bbox.x0 or bbox.y1 <= bbox.y0:
        raise ValueError("bbox must have a positive width and height")
    old, new = old_text.strip(), new_text.strip()
    ratio = len(new) / len(old)
    width_ratio = _width(new, font_size) / max(1e-6, _width(old, font_size))
    fits = width_ratio <= TOLERANCE
    suggested = None if fits else round(font_size / width_ratio, 1)
    w, h = bbox.x1 - bbox.x0, bbox.y1 - bbox.y0
    diff = round(abs(width_ratio - 1) * 100)
    if diff == 0:
        size_word = "about as wide as"
    else:
        size_word = f"{diff}% {'wider' if width_ratio > 1 else 'narrower'} than"
    note = (f"New text is {len(new)} characters vs {len(old)} (length ratio {ratio:.2f}) and "
            f"{size_word} the old text at {font_size:.1f} pt. ")
    if fits:
        note += f"It should fit the same {w:.0f}×{h:.0f} pt area."
    else:
        note += (f"It may not fit the same {w:.0f}×{h:.0f} pt area: reflow the lines or reduce "
                 f"to about {suggested} pt (check legibility minimums).")
    return {"ratio": round(ratio, 2), "width_ratio": round(width_ratio, 2), "fits": fits,
            "suggested_font_size": suggested, "note": note}
