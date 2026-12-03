"""P4 (Narayan): brief → PDF (reportlab) + the _try_exports script."""
from __future__ import annotations

import re

import pytest

from app.dev_mocks import mock_artwork, mock_brief
from app.export import _try_exports
from app.export.brief_pdf import render_brief_pdf
from app.schemas import Brief


def pdf_text(path) -> tuple[int, str]:
    """(page count, text) read with pypdf (TEST.md P4); PyMuPDF if pypdf isn't installed."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        return len(reader.pages), "\n".join(p.extract_text() or "" for p in reader.pages)
    except ImportError:
        import pymupdf
        with pymupdf.open(str(path)) as doc:
            return doc.page_count, "\n".join(p.get_text() for p in doc)


@pytest.fixture(autouse=True)
def _data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))   # no stray page PNGs → schematic thumbnail


def _has_id(text: str, rid: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(rid)}(?![0-9])", text) is not None


def test_pdf_opens_and_contains_every_row_id(tmp_path):
    brief = mock_brief()
    out = render_brief_pdf(brief, mock_artwork(), str(tmp_path / "a" / "brief.pdf"))
    pages, text = pdf_text(out)
    assert pages >= 1
    for rid in [r.id for r in brief.rows] + [d.id for d in brief.do_not_change] + [q.id for q in brief.questions]:
        assert _has_id(text, rid), rid
    assert "Revision brief" in text and "Dancing Fish Berry Crunch Granola" in text
    assert "Do NOT change" in text and "Questions and answers" in text
    assert "NEEDS INPUT" in text
    assert "barcode pending from GS1" in text                 # warnings box


def test_pdf_with_real_artwork_thumbnail(tmp_path, sample_artwork, sample_pdf):
    brief = _try_exports.sample_brief(sample_artwork)
    out = render_brief_pdf(brief, sample_artwork, str(tmp_path / "brief.pdf"), pdf_path=str(sample_pdf))
    pages, text = pdf_text(out)
    for r in brief.rows:
        assert _has_id(text, r.id)
    import pymupdf
    with pymupdf.open(out) as doc:
        assert doc[0].get_images(), "thumbnail image expected on page 1"


def test_rejected_rows_listed_separately(tmp_path):
    brief = mock_brief()
    brief.rows[7].status = "rejected"
    brief.rows[7].user_note = "Copy stays, legal OK"
    _, text = pdf_text(render_brief_pdf(brief, mock_artwork(), str(tmp_path / "b.pdf")))
    assert "Rejected by the reviewer" in text and _has_id(text, brief.rows[7].id)
    assert "Copy stays, legal OK" in text


def test_odd_characters_and_empty_brief(tmp_path):
    brief = mock_brief()
    brief.rows[0].new_value = "600 g → ≈21 oz ⚠ <b>&amp; ✓ 日本"
    brief.product_name = "Crunch & <Co>"
    _, text = pdf_text(render_brief_pdf(brief, mock_artwork(), str(tmp_path / "c.pdf")))
    assert "600 g -> ~21 oz" in text and "Crunch & <Co>" in text
    pages, text = pdf_text(render_brief_pdf(Brief(job_id="e"), mock_artwork(), str(tmp_path / "e.pdf")))
    assert pages >= 1 and "No changes in this brief." in text


def test_try_exports_builds_all_outputs(tmp_path):
    results = _try_exports.main(str(tmp_path / "try"))
    assert set(results) == {"mock", "sample"}
    for files in results.values():
        assert set(files) == {"xlsx", "pdf", "annotated", "email"}
        for path in files.values():
            assert (tmp_path / "try").exists() and path and __import__("os").path.getsize(path) > 200
