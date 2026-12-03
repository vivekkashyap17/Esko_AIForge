"""P4 (Narayan): annotated artwork PDF (PyMuPDF)."""
from __future__ import annotations

import pymupdf
import pytest

from app.dev_mocks import mock_brief
from app.export import _try_exports
from app.export.annotate import annotate_artwork, clamp_rect, pin_center
from app.schemas import BBox

RED = (0xC6 / 255, 0x28 / 255, 0x28 / 255)
AMBER = (0xB2 / 255, 0x6A / 255, 0)
GREEN = (0x2E / 255, 0x7D / 255, 0x32 / 255)


def _close(a, b) -> bool:
    return a is not None and all(abs(x - y) < 0.02 for x, y in zip(a, b))


def _ours(page: pymupdf.Page, color) -> list[dict]:
    """Drawings in our pin/box colour (the sample artwork has none of these exact colours)."""
    return [d for d in page.get_drawings() if _close(d.get("fill"), color) or _close(d.get("color"), color)]


@pytest.fixture()
def annotated(tmp_path, sample_pdf):
    def make(brief, **kw):
        out = annotate_artwork(str(sample_pdf), brief, str(tmp_path / "x" / "annotated.pdf"), **kw)
        return pymupdf.open(out)
    return make


def test_page_count_is_original_plus_legend(annotated, sample_pdf):
    with pymupdf.open(str(sample_pdf)) as orig:
        n = orig.page_count
    doc = annotated(mock_brief())
    assert doc.page_count == n + 1


def test_pins_inside_page_bounds_even_for_bad_bboxes(annotated):
    brief = mock_brief()
    brief.rows[0].bboxes = [BBox(page=0, x0=-50, y0=-40, x1=30, y1=20)]          # off the top-left
    brief.rows[1].bboxes = [BBox(page=0, x0=1280, y0=1070, x1=1500, y1=1300)]    # off the bottom-right
    brief.rows[2].bboxes = [BBox(page=5, x0=1, y0=1, x1=2, y1=2)]                # page that doesn't exist
    doc = annotated(brief)
    page = doc[0]
    ours = _ours(page, RED) + _ours(page, AMBER)
    assert ours
    area = page.rect + (-1.5, -1.5, 1.5, 1.5)                                     # stroke width tolerance
    for d in ours:
        assert area.contains(d["rect"]), d["rect"]


def test_one_red_or_amber_pin_per_row_bbox(annotated):
    brief = mock_brief()
    doc = annotated(brief)
    expected = sum(len(r.bboxes) for r in brief.rows if r.status != "rejected")
    fills = [d for d in doc[0].get_drawings()
             if _close(d.get("fill"), RED) or _close(d.get("fill"), AMBER)]
    assert len(fills) == expected


def test_rejected_rows_not_pinned_and_not_in_legend(annotated):
    brief = mock_brief()
    for r in brief.rows[1:]:
        r.status = "rejected"
    doc = annotated(brief)
    fills = [d for d in doc[0].get_drawings() if _close(d.get("fill"), RED) or _close(d.get("fill"), AMBER)]
    assert len(fills) == len(brief.rows[0].bboxes)
    legend = doc[-1].get_text()
    assert "R1 " in legend and "R2 " not in legend


def test_legend_lists_rows_and_dnc(annotated):
    brief = mock_brief()
    legend = annotated(brief)[-1].get_text()
    assert "Annotation legend" in legend
    for r in brief.rows:
        assert f"{r.id} " in legend
    assert "Do NOT change" in legend and "D1 " in legend


def test_do_not_change_toggle(annotated):
    on = annotated(mock_brief())
    assert _ours(on[0], GREEN)
    on.close()
    off = annotated(mock_brief(), show_do_not_change=False)
    assert not _ours(off[0], GREEN)
    assert "Do NOT change" not in off[-1].get_text()


def test_real_sample_pins_on_real_text(annotated, sample_artwork):
    """Net-weight row (real bbox of '480g') gets a red box around exactly that place."""
    brief = _try_exports.sample_brief(sample_artwork)
    row = next(r for r in brief.rows if r.element_type == "net_weight")
    doc = annotated(brief)
    target = pymupdf.Rect(row.bboxes[0].x0, row.bboxes[0].y0, row.bboxes[0].x1, row.bboxes[0].y1)
    boxes = [d["rect"] for d in _ours(doc[0], RED) if d.get("fill") is None]
    assert any(b.contains(target) and b.get_area() < target.get_area() * 3 for b in boxes)


def test_pin_helpers():
    page = pymupdf.Rect(0, 0, 100, 100)
    assert clamp_rect(BBox(page=0, x0=200, y0=200, x1=300, y1=300), page) is None
    r = clamp_rect(BBox(page=0, x0=-10, y0=10, x1=20, y1=30), page)
    assert r.x0 == 0 and r.x1 == 22
    c1 = pin_center(pymupdf.Rect(0, 0, 10, 10), page, [])
    c2 = pin_center(pymupdf.Rect(0, 0, 10, 10), page, [c1])
    assert c1.x >= 9 and c1.y >= 9 and abs(c2.x - c1.x) >= 18


def test_invalid_pdf(tmp_path):
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"not a pdf")
    with pytest.raises(ValueError):
        annotate_artwork(str(bad), mock_brief(), str(tmp_path / "o.pdf"))
