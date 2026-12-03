"""Annotated artwork PDF (owner: Narayan, P4), drawn with PyMuPDF.

A copy of the artwork with, for every non-rejected row: a red box around each bbox and a
numbered red pin (row number, 'R7' → 7). Rows that still need input get an amber box.
Optional green dashed boxes for do-not-change items. One legend page is added at the end.
Everything is clamped inside the page. Coordinates: PDF points, origin top-left.

Example:
    >>> annotate_artwork("samples/artwork_480g.pdf", brief, "out/annotated.pdf")
    'out/annotated.pdf'
"""
from __future__ import annotations

import logging
from pathlib import Path

import pymupdf

from ..parsing.render import open_pdf
from ..schemas import BBox, Brief
from .common import (AMBER, GREEN, RED, active_rows, current_value_text, needs_input,
                     new_value_text, pdf_safe, pin_label, product_title)

log = logging.getLogger(__name__)
PIN_R = 9.0          # pin radius in points
PAD = 2.0            # box padding around the bbox


def _t(text: str | None) -> str:
    """pdf_safe + plain hyphens (the base-14 fonts in PyMuPDF draw en/em dashes badly)."""
    return pdf_safe(text).replace("–", "-").replace("—", "-")


def _rgb(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def clamp_rect(bbox: BBox, page_rect: pymupdf.Rect, pad: float = PAD) -> pymupdf.Rect | None:
    """bbox (+pad) clipped to the page; None when it lies completely outside or is empty."""
    r = pymupdf.Rect(bbox.x0 - pad, bbox.y0 - pad, bbox.x1 + pad, bbox.y1 + pad) & page_rect
    return None if r.is_empty or r.width < 1 or r.height < 1 else r


def pin_center(rect: pymupdf.Rect, page_rect: pymupdf.Rect, taken: list[pymupdf.Point],
               r: float = PIN_R) -> pymupdf.Point:
    """Pin at the top-left corner of the box, kept inside the page, nudged right if it
    would overlap a pin already placed."""
    x = min(max(rect.x0, page_rect.x0 + r), page_rect.x1 - r)
    y = min(max(rect.y0, page_rect.y0 + r), page_rect.y1 - r)
    for _ in range(40):
        if all(abs(x - p.x) >= 2 * r or abs(y - p.y) >= 2 * r for p in taken):
            break
        x += 2 * r + 1
        if x > page_rect.x1 - r:
            x, y = page_rect.x0 + r, min(y + 2 * r + 1, page_rect.y1 - r)
    return pymupdf.Point(x, y)


def _draw_pin(page: pymupdf.Page, c: pymupdf.Point, label: str, color: str, r: float = PIN_R) -> None:
    page.draw_circle(c, r, color=(1, 1, 1), fill=_rgb(color), width=1.2)
    text = _t(label)
    fs = r * (0.95 if len(text) < 3 else 0.72)
    w = pymupdf.get_text_length(text, fontname="hebo", fontsize=fs)
    page.insert_text((c.x - w / 2, c.y + fs * 0.36), text, fontsize=fs, fontname="hebo", color=(1, 1, 1))


def _annotate_rows(doc: pymupdf.Document, brief: Brief, n_pages: int) -> int:
    taken: dict[int, list[pymupdf.Point]] = {}
    drawn = 0
    for i, row in enumerate(active_rows(brief)):
        color = AMBER if needs_input(row) else RED
        for bb in row.bboxes:
            if not 0 <= bb.page < n_pages:
                continue
            page = doc[bb.page]
            rect = clamp_rect(bb, page.rect)
            if rect is None:
                continue
            page.draw_rect(rect, color=_rgb(color), width=1.5)
            c = pin_center(rect, page.rect, taken.setdefault(bb.page, []))
            taken[bb.page].append(c)
            _draw_pin(page, c, pin_label(row, i), color)
            drawn += 1
    return drawn


def _annotate_dnc(doc: pymupdf.Document, brief: Brief, n_pages: int) -> None:
    for d in brief.do_not_change:
        if not d.bbox or not 0 <= d.bbox.page < n_pages:
            continue
        page = doc[d.bbox.page]
        rect = clamp_rect(d.bbox, page.rect, pad=3)
        if rect is None:
            continue
        page.draw_rect(rect, color=_rgb(GREEN), width=1.0, dashes="[3 2] 0")
        y = rect.y1 + 7 if rect.y1 + 8 < page.rect.y1 else rect.y0 - 2
        page.insert_text((rect.x0, y), _t(d.id), fontsize=6.5, fontname="hebo", color=_rgb(GREEN))


def _short(text: str, n: int) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 3] + "..."


def _legend(doc: pymupdf.Document, brief: Brief, show_dnc: bool) -> None:
    first = doc[0].rect
    w, h = max(first.width, 595.0), max(first.height, 595.0)
    page = doc.new_page(-1, width=w, height=h)
    rows = active_rows(brief)
    dnc = brief.do_not_change if show_dnc else []
    lines = len(rows) * 2 + len(dnc) + 8
    lh = max(7.0, min(16.0, (h - 120) / max(lines, 1)))
    fs = lh * 0.7
    chars = int((w - 120) / (fs * 0.5))
    y = 50.0
    page.insert_text((40, y), _t(f"Annotation legend - {product_title(brief)}"), fontsize=18,
                     fontname="hebo")
    y += 22
    page.insert_text((40, y), _t("Red pin = change to make · Amber pin = change waiting for "
                                       "information (do not finalise) · Green dashed box = do NOT change"),
                     fontsize=10, fontname="helv", color=(0.3, 0.3, 0.3))
    y += 24
    for i, row in enumerate(rows):
        color = AMBER if needs_input(row) else RED
        _draw_pin(page, pymupdf.Point(52, y - fs * 0.35), pin_label(row, i), color, r=min(PIN_R, lh * 0.6))
        head = f"{row.id}  {row.element}  [{row.location_text or 'location unknown'}]"
        page.insert_text((70, y), _t(_short(head, chars)), fontsize=fs, fontname="hebo")
        y += lh
        body = f"{current_value_text(row)}  ->  {new_value_text(row)}"
        page.insert_text((70, y), _t(_short(body, chars)), fontsize=fs, fontname="helv")
        y += lh
    if dnc:
        y += lh * 0.5
        page.insert_text((40, y), "Do NOT change", fontsize=fs + 2, fontname="hebo", color=_rgb(GREEN))
        y += lh * 1.2
        for d in dnc:
            line = f"{d.id}  {d.element}: \"{d.current_value}\"  [{d.location_text}]"
            page.insert_text((52, y), _t(_short(line, chars)), fontsize=fs, fontname="helv",
                             color=_rgb(GREEN))
            y += lh
    if not rows:
        page.insert_text((40, y), "No changes in this brief.", fontsize=fs, fontname="helv")


def annotate_artwork(pdf_path: str, brief: Brief, out_path: str, show_do_not_change: bool = True) -> str:
    """Copy of the artwork with red boxes + numbered pins per row bbox, green dashed boxes for
    do-not-change (toggle), legend page at the end. Returns out_path.
    Raises ValueError (from open_pdf) for a missing / invalid / encrypted PDF."""
    doc = open_pdf(pdf_path)
    try:
        n_pages = doc.page_count
        for page in doc:
            if page.rotation:
                page.remove_rotation()      # draw in the same (visible) space the bboxes use
        if show_do_not_change:
            _annotate_dnc(doc, brief, n_pages)
        drawn = _annotate_rows(doc, brief, n_pages)
        _legend(doc, brief, show_do_not_change)
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        doc.set_metadata({"title": _t(f"Annotated artwork - {product_title(brief)}"),
                          "creator": "RevBrief AI"})
        doc.save(out, garbage=3, deflate=True)
        log.info("annotated %s: %d pins on %d pages", Path(pdf_path).name, drawn, n_pages)
    finally:
        doc.close()
    return str(out_path)
