"""Artwork thumbnail with numbered pins, as a reportlab Flowable (owner: Narayan, P4).

Background, first that works: the artwork PDF page rendered with PyMuPDF (`pdf_path`, or
`<DATA_DIR>/jobs/<job_id>/artwork.pdf`), then the page PNG `<DATA_DIR>/jobs/<job_id>/pages/<n>.png`,
else a schematic (panels + text-block outlines from the ArtworkModel). Pins are drawn on top
in the same colours as the annotated PDF.

Example:
    >>> ArtworkThumb(artwork, brief, width=700, page=0)   # use inside a reportlab story
"""
from __future__ import annotations

import io
import logging
from pathlib import Path

import pymupdf
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Flowable

from ..config import get_settings
from ..schemas import ArtworkModel, Brief
from .common import AMBER, GREEN, RED, active_rows, needs_input, pin_label

log = logging.getLogger(__name__)


def _page_image(artwork: ArtworkModel, page: int, pdf_path: str | None) -> ImageReader | None:
    job_dir = get_settings().jobs_dir / artwork.job_id
    for pdf in (pdf_path, job_dir / "artwork.pdf"):
        if pdf and Path(pdf).exists():
            try:
                with pymupdf.open(str(pdf)) as doc:
                    if page < doc.page_count:
                        pix = doc[page].get_pixmap(dpi=110)
                        return ImageReader(io.BytesIO(pix.tobytes("png")))
            except Exception as exc:  # broken file → try the next source
                log.warning("thumbnail: cannot render %s: %s", pdf, exc)
    png = job_dir / "pages" / f"{page}.png"
    return ImageReader(str(png)) if png.exists() else None


class ArtworkThumb(Flowable):
    """One artwork page scaled to `width` (max `max_height`) with row pins."""

    def __init__(self, artwork: ArtworkModel, brief: Brief, width: float, page: int = 0,
                 pdf_path: str | None = None, max_height: float = 330, caption: str = "") -> None:
        super().__init__()
        self.caption = caption
        self.cap_h = 30.0 if caption else 0.0
        info = next((p for p in artwork.pages if p.page == page), None)
        self.pw, self.ph = (info.width, info.height) if info else (612.0, 792.0)
        self.scale = min(width / self.pw, max_height / self.ph)
        self.width, self.height = self.pw * self.scale, self.ph * self.scale
        self.artwork, self.brief, self.page = artwork, brief, page
        self.image = _page_image(artwork, page, pdf_path)

    def wrap(self, avail_width: float, avail_height: float) -> tuple[float, float]:
        """Shrink to the space left on the page (min 160 pt of artwork), caption included."""
        room = avail_height - self.cap_h - 4
        if self.height > room >= 160:
            self.scale = room / self.ph
            self.width, self.height = self.pw * self.scale, self.ph * self.scale
        return max(self.width, avail_width if self.caption else 0), self.height + self.cap_h

    def _xy(self, x: float, y: float) -> tuple[float, float]:
        """PDF points, origin top-left → flowable coords, origin bottom-left."""
        return x * self.scale, self.height - y * self.scale

    def _rect(self, b, color, dash=None, width=1.0) -> None:
        c = self.canv
        x0, y1 = self._xy(max(b.x0, 0), max(b.y0, 0))
        x1, y0 = self._xy(min(b.x1, self.pw), min(b.y1, self.ph))
        if x1 - x0 <= 0 or y1 - y0 <= 0:
            return
        c.setStrokeColor(colors.HexColor(color))
        c.setLineWidth(width)
        if dash:
            c.setDash(list(dash), 0)
        c.rect(x0, y0, x1 - x0, y1 - y0, stroke=1, fill=0)
        c.setDash()

    def _schematic(self) -> None:
        c = self.canv
        c.setFillColor(colors.white)
        c.rect(0, 0, self.width, self.height, stroke=0, fill=1)
        for name, b in self.artwork.panels.items():
            if b.page == self.page:
                self._rect(b, "#B0BEC5", width=0.6)
                x, y = self._xy(b.x0 + 3, b.y0 + 9)
                c.setFillColor(colors.HexColor("#90A4AE"))
                c.setFont("Helvetica", 5)
                c.drawString(x, y, name.replace("_", " "))
        for blk in self.artwork.blocks:
            if blk.bbox.page == self.page:
                self._rect(blk.bbox, "#CFD8DC", width=0.4)

    def _pins(self) -> None:
        c, r = self.canv, 6.0
        taken: list[tuple[float, float]] = []
        for d in self.brief.do_not_change:
            if d.bbox and d.bbox.page == self.page:
                self._rect(d.bbox, GREEN, dash=(2, 1.5), width=0.6)
        for i, row in enumerate(active_rows(self.brief)):
            color = AMBER if needs_input(row) else RED
            for b in row.bboxes:
                if b.page != self.page:
                    continue
                self._rect(b, color, width=1.0)
                x, y = self._xy(b.x0, b.y0)
                x, y = min(max(x, r), self.width - r), min(max(y, r), self.height - r)
                while any(abs(x - tx) < 2 * r and abs(y - ty) < 2 * r for tx, ty in taken):
                    x = x + 2 * r + 1 if x + 3 * r < self.width else r
                taken.append((x, y))
                c.setFillColor(colors.HexColor(color))
                c.setStrokeColor(colors.white)
                c.setLineWidth(0.8)
                c.circle(x, y, r, stroke=1, fill=1)
                label = pin_label(row, i)
                c.setFillColor(colors.white)
                c.setFont("Helvetica-Bold", 6.5 if len(label) < 3 else 5)
                c.drawCentredString(x, y - 2.2, label)

    def draw(self) -> None:
        c = self.canv
        if self.caption:
            title, _, sub = self.caption.partition("\n")
            c.setFillColor(colors.HexColor("#263238"))
            c.setFont("Helvetica-Bold", 13)
            c.drawString(0, self.height + self.cap_h - 13, title)
            c.setFillColor(colors.HexColor("#546E7A"))
            c.setFont("Helvetica", 8)
            c.drawString(0, self.height + 6, sub)
        if self.image is not None:
            c.drawImage(self.image, 0, 0, self.width, self.height, preserveAspectRatio=False, mask="auto")
        else:
            self._schematic()
        c.setStrokeColor(colors.HexColor("#9E9E9E"))
        c.setLineWidth(0.5)
        c.rect(0, 0, self.width, self.height, stroke=1, fill=0)
        self._pins()
