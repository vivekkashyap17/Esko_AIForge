"""Render PDF pages to PNG for the artwork viewer.

Example:
    >>> pages = render_pages("samples/artwork_480g.pdf", "/tmp/pages", dpi=150, job_id="abc")
    >>> pages[0].image_url, pages[0].image_width
    ('/api/jobs/abc/pages/0.png', 2692)
"""
from __future__ import annotations

import logging
from pathlib import Path

import pymupdf

from ..schemas import PageInfo

log = logging.getLogger(__name__)

MAX_PIXELS = 40_000_000          # keep huge dielines from exhausting memory


def open_pdf(pdf_path: str | Path) -> pymupdf.Document:
    """Open a PDF or raise ValueError with a friendly message."""
    try:
        doc = pymupdf.open(str(pdf_path))
    except Exception as exc:  # pymupdf raises several types; its message contains the file path
        log.warning("cannot open PDF %s: %s", pdf_path, exc)
        raise ValueError("The file is damaged or is not a real PDF") from exc
    if not doc.is_pdf:
        doc.close()
        raise ValueError("File is not a PDF")
    if doc.needs_pass:
        doc.close()
        raise ValueError("PDF is password-protected")
    if doc.page_count == 0:
        doc.close()
        raise ValueError("PDF has no pages")
    return doc


def render_pages(pdf_path: str, out_dir: str, dpi: int = 150, job_id: str | None = None) -> list[PageInfo]:
    """Write <out_dir>/<page>.png for every page and return PageInfo (sizes in points/pixels)."""
    if dpi <= 0:
        raise ValueError("dpi must be > 0")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    infos = []
    with open_pdf(pdf_path) as doc:
        for page in doc:
            w, h = page.rect.width, page.rect.height
            scale = dpi / 72
            if (w * scale) * (h * scale) > MAX_PIXELS:
                scale = (MAX_PIXELS / (w * h)) ** 0.5
            pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
            pix.save(str(out / f"{page.number}.png"))
            url = f"/api/jobs/{job_id}/pages/{page.number}.png" if job_id else f"pages/{page.number}.png"
            infos.append(PageInfo(page=page.number, width=w, height=h, image_url=url,
                                  image_width=pix.width, image_height=pix.height))
    return infos
