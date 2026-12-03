"""P2: extract_artwork / render_pages / textlines on the real sample and on tiny synthetic PDFs."""
from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from app.parsing.pdf_extract import SAMPLE_JSON, extract_artwork
from app.parsing.render import render_pages
from app.schemas import ArtworkModel


@pytest.fixture(scope="module")
def extracted(sample_pdf, tmp_path_factory):
    job_dir = tmp_path_factory.mktemp("job")
    return extract_artwork(str(sample_pdf), "t1", str(job_dir)), job_dir


def _pdf(tmp_path: Path, build) -> Path:
    doc = pymupdf.open()
    page = doc.new_page(width=400, height=300)
    build(doc, page)
    path = tmp_path / "t.pdf"
    doc.save(path)
    doc.close()
    return path


# ---------- real sample (P2 gate) ----------
def test_sample_blocks_are_valid(extracted):
    art, job_dir = extracted
    page = art.pages[0]
    assert len(art.blocks) > 50
    for b in art.blocks:
        assert b.text.strip()
        assert b.size > 0
        assert 0 <= b.bbox.x0 < b.bbox.x1 <= page.width + 1 and 0 <= b.bbox.y0 < b.bbox.y1 <= page.height + 1
    assert len({b.id for b in art.blocks}) == len(art.blocks)
    png = job_dir / "pages" / "0.png"
    assert png.exists() and png.read_bytes()[:4] == b"\x89PNG"
    assert page.image_url == "/api/jobs/t1/pages/0.png" and page.image_width > page.width


def test_sample_traps_are_handled(extracted):
    art, _ = extracted
    texts = [b.text for b in art.blocks]
    # dieline guide text (technical layer) is not artwork
    assert not any(t in ("Back panel", "Orientation", "Art orientation", "Copy free", "gl1") for t in texts)
    # hidden table under the US panel is dropped
    assert not any("Typical Values" in t or "per 100g" in t for t in texts)
    # arc text is rebuilt and not duplicated per panel copy
    assert texts.count("PACKED WITH GOODNESS") == 2          # one on back, one on front
    assert sum(1 for t in texts if t == "P") == 0
    # justified words joined into lines, mixed-size values joined
    assert "INGREDIENTS: Organic" in texts and "46kcal" in texts and "Calories 166" in texts
    assert texts.count("480g") == 1


def test_sample_panels_and_graphics(extracted):
    art, _ = extracted
    assert {"front", "back", "side_left", "side_right"} <= set(art.panels)
    assert art.panels["back"].x0 == pytest.approx(45.9, abs=1) and art.panels["front"].x1 == pytest.approx(1066.3, abs=1)
    weight = next(b for b in art.blocks if b.text == "480g")
    assert weight.panel == "back"
    nf = next(b for b in art.blocks if b.text == "Nutrition Facts")
    assert nf.panel == "side_left"
    assert [e.element_type for e in art.elements] == ["barcode"] and art.elements[0].panel == "back"


def test_sample_json_committed_and_current(extracted):
    art, _ = extracted
    assert SAMPLE_JSON.exists()
    saved = ArtworkModel.model_validate_json(SAMPLE_JSON.read_text(encoding="utf-8"))
    assert [(b.id, b.text) for b in saved.blocks] == [(b.id, b.text) for b in art.blocks]
    assert saved.panels.keys() == art.panels.keys()


# ---------- synthetic edge cases ----------
def test_hidden_technical_and_duplicate_text(tmp_path):
    def build(doc, page):
        guide = doc.add_ocg("Dimensions and text", on=True)
        page.insert_text((20, 40), "Visible line", fontsize=12)
        page.insert_text((20, 40), "Visible line", fontsize=12)                 # exact duplicate
        page.insert_text((20, 80), "Guide label", fontsize=12, oc=guide)
        page.insert_text((20, 120), "Hidden table", fontsize=12)
        page.draw_rect(pymupdf.Rect(10, 100, 200, 130), color=None, fill=(1, 1, 1))  # covers it
        page.insert_text((20, 160), "Invisible", fontsize=12, render_mode=3)
        page.insert_text((20, 200), "First", fontsize=10)
        page.insert_text((60, 200), "Second", fontsize=10)                       # same baseline
    art = extract_artwork(str(_pdf(tmp_path, build)), "s", str(tmp_path / "job"))
    assert [b.text for b in art.blocks] == ["Visible line", "First Second"]
    assert art.panels == {}                                                    # no dieline → no guess
    assert all(b.panel is None for b in art.blocks)


def test_empty_page_gives_no_blocks(tmp_path):
    art = extract_artwork(str(_pdf(tmp_path, lambda d, p: None)), "e", str(tmp_path / "job"))
    assert art.blocks == [] and len(art.pages) == 1


def test_bad_pdf_raises_value_error(tmp_path):
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"not a pdf at all")
    with pytest.raises(ValueError):
        extract_artwork(str(bad), "x", str(tmp_path / "job"))
    with pytest.raises(ValueError):
        render_pages(str(tmp_path / "missing.pdf"), str(tmp_path / "out"))


def test_render_pages_dpi(tmp_path):
    pdf = _pdf(tmp_path, lambda d, p: p.insert_text((20, 40), "x"))
    info = render_pages(str(pdf), str(tmp_path / "out"), dpi=72)[0]
    assert (info.image_width, info.image_height) == (400, 300) and info.image_url == "pages/0.png"
    with pytest.raises(ValueError):
        render_pages(str(pdf), str(tmp_path / "out"), dpi=0)


def test_bug05_open_pdf_error_has_no_path(tmp_path):
    bad = tmp_path / "broken.pdf"
    bad.write_bytes(b"%PDF-1.7 broken")
    with pytest.raises(ValueError) as err:
        extract_artwork(str(bad), "x", str(tmp_path / "job"))
    assert str(tmp_path) not in str(err.value) and "broken.pdf" not in str(err.value)
