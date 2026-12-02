"""P2: text-fit check."""
from __future__ import annotations

import pytest

from app.rules.text_fit import fit_check
from app.schemas import BBox

BOX = BBox(page=0, x0=0, y0=0, x1=150, y1=50)


def test_same_text_fits():
    r = fit_check("Hello world", "Hello world", BOX, 12)
    assert r["fits"] and r["ratio"] == 1.0 and r["width_ratio"] == 1.0 and "should fit" in r["note"]


def test_longer_text_does_not_fit_and_suggests_size():
    r = fit_check("Short line", "A much longer replacement line of copy", BOX, 12)
    assert not r["fits"] and r["ratio"] > 3 and r["suggested_font_size"] < 12
    assert "may not fit" in r["note"] and "characters" in r["note"]


def test_width_not_just_length():
    narrow, wide = "iiiiiiiiii", "WWWWWWWWWW"
    assert fit_check(wide, narrow, BOX, 10)["fits"]
    assert not fit_check(narrow, wide, BOX, 10)["fits"]


def test_tagline_note():
    old = "Start tapping, swishing & shaking your tail fins!"
    new = "Berry good mornings start with a splash of crunch"
    r = fit_check(old, new, BBox(page=0, x0=72, y0=526, x1=210, y1=573), 13.7)
    assert r["ratio"] == 1.0 and "49 characters vs 49" in r["note"]


@pytest.mark.parametrize("old,new,size,box", [
    ("", "x", 10, BOX), ("abc", "x", 0, BOX), ("abc", "x", 10, BBox(page=0, x0=5, y0=0, x1=5, y1=10)),
])
def test_bad_input(old, new, size, box):
    with pytest.raises(ValueError):
        fit_check(old, new, box, size)
    with pytest.raises(TypeError):
        fit_check("abc", None, BOX, 10)
