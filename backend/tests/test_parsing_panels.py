"""P2: panel detection from a synthetic dieline + location wording."""
from __future__ import annotations

from app.parsing.dieline import Dieline
from app.parsing.panels import describe_location, detect_panels, panel_of
from app.schemas import BBox, PageInfo

PAGE = PageInfo(page=0, width=1000, height=600, image_url="", image_width=1, image_height=1)


def _dl(labels=()):
    return Dieline(width=1000, height=600, v_folds=[30, 330, 500, 800], h_folds=[150, 450],
                   labels=list(labels))


def test_named_columns_and_flaps():
    p = detect_panels([], [PAGE], {0: _dl([("Back panel", 180, 300), ("Principal Display Panel", 650, 300),
                                           ("Left panel", 900, 300), ("Right panel", 415, 300)])})
    assert {"glue_flap", "back", "side_right", "front", "side_left"} <= set(p)
    assert (p["front"].x0, p["front"].x1, p["front"].y0, p["front"].y1) == (500, 800, 150, 450)
    assert "top_front" in p and "bottom_back" in p and "top_glue_flap" not in p


def test_unlabelled_columns_are_not_guessed():
    p = detect_panels([], [PAGE], {0: _dl()})
    assert "front" not in p and "panel_2" in p


def test_no_dieline_returns_empty():
    assert detect_panels([], [PAGE], None) == {}
    assert detect_panels([], [PAGE], {0: Dieline(width=1000, height=600)}) == {}


def test_panel_of_and_location_text():
    p = detect_panels([], [PAGE], {0: _dl([("Back panel", 180, 300)])})
    box = BBox(page=0, x0=40, y0=420, x1=80, y1=440)
    assert panel_of(box, p) == "back"
    assert describe_location(box, p) == "Back panel, bottom-left"
    assert describe_location(BBox(page=0, x0=600, y0=20, x1=620, y1=40), p).startswith("Top flap")
    assert describe_location(box, {}, 1000, 600) == "Page 1, bottom-left"
