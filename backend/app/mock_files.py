"""Placeholder files for the P0 mock API (page PNGs, exports, demo PDF).

Temporary. P2 replaces `render_mock_page` with `parsing/render.py`, and P5
replaces `render_mock_export` / `mock_agency_email` with Narayan's `export/`.
Delete this module in P5.

Example:
    >>> from app.dev_mocks import mock_artwork, mock_brief
    >>> render_mock_export(mock_brief(), mock_artwork(), "pdf", "/tmp/brief.pdf")
    '/tmp/brief.pdf'
"""
from __future__ import annotations

from pathlib import Path

import pymupdf as fitz
from openpyxl import Workbook
from PIL import Image, ImageDraw, ImageFont

from .schemas import ArtworkModel, Brief

BRIEF_COLUMNS = ["Element", "Current value", "New value", "Location", "Reason", "Source"]
EXPORT_FORMATS = {"pdf", "xlsx", "annotated", "json", "email"}


def _font(px: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=max(8, px))
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def render_mock_page(artwork: ArtworkModel, page: int, out_path: str | Path) -> Path:
    """Draw panels + every text block at its bbox, so pins line up in the UI."""
    info = next(p for p in artwork.pages if p.page == page)
    scale = info.image_width / info.width
    img = Image.new("RGB", (info.image_width, info.image_height), "white")
    draw = ImageDraw.Draw(img)
    for name, box in artwork.panels.items():
        if box.page == page:
            draw.rectangle([box.x0 * scale, box.y0 * scale, box.x1 * scale - 1, box.y1 * scale - 1],
                           outline="#B0BEC5", width=3)
            draw.text((box.x0 * scale + 8, info.image_height - 40), name, fill="#90A4AE", font=_font(24))
    for b in artwork.blocks:
        if b.bbox.page == page:
            draw.text((b.bbox.x0 * scale, b.bbox.y0 * scale), b.text, fill=b.color,
                      font=_font(int(b.size * scale * 0.8)))
    for el in artwork.elements:
        if el.element_type == "image" and el.bbox.page == page:
            bb = [el.bbox.x0 * scale, el.bbox.y0 * scale, el.bbox.x1 * scale, el.bbox.y1 * scale]
            draw.rectangle(bb, fill="#FFE082", outline="#F9A825", width=3)
            draw.text((bb[0] + 6, bb[1] + 6), "[image]", fill="#6D4C41", font=_font(20))
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG")
    return out


def placeholder_pdf_bytes(text: str = "RevBrief AI placeholder artwork") -> bytes:
    doc = fitz.open()
    doc.new_page(width=612, height=792).insert_text((72, 72), text, fontsize=14)
    data = doc.tobytes()
    doc.close()
    return data


def _source_label(row) -> str:
    return {"email": "Requested in email", "inferred": "AI-inferred",
            "user_answer": "From your answer", "spec": "From spec sheet"}[row.source_type]


def _row_cells(row) -> list[str]:
    return [row.element, row.current_value or "—", row.new_value or "NEEDS INPUT",
            row.location_text, row.reason, f"{_source_label(row)} ({row.source_ref})"]


def _write_pdf(brief: Brief, out: Path) -> None:
    doc = fitz.open()
    page, y = doc.new_page(width=842, height=595), 50
    page.insert_text((40, y), f"Revision brief (MOCK) – {brief.product_name}", fontsize=14)
    for row in brief.rows:
        y += 18
        if y > 560:
            page, y = doc.new_page(width=842, height=595), 50
        page.insert_text((40, y), f"{row.id}  " + "  |  ".join(_row_cells(row))[:180], fontsize=7)
    doc.save(out)
    doc.close()


def _write_annotated(brief: Brief, artwork: ArtworkModel, out: Path) -> None:
    doc = fitz.open()
    for info in artwork.pages:
        page = doc.new_page(width=info.width, height=info.height)
        for b in artwork.blocks:
            if b.bbox.page == info.page:
                page.insert_text((b.bbox.x0, b.bbox.y1 - 2), b.text, fontsize=max(4, b.size * 0.7))
        for row in brief.rows:
            for bb in row.bboxes:
                if bb.page == info.page:
                    page.draw_rect(fitz.Rect(bb.x0, bb.y0, bb.x1, bb.y1), color=(0.78, 0.16, 0.16), width=1.5)
                    page.insert_text((bb.x0, max(10, bb.y0 - 3)), row.id, fontsize=9, color=(0.78, 0.16, 0.16))
    legend = doc.new_page(width=612, height=792)
    legend.insert_text((40, 50), "Legend (MOCK)", fontsize=14)
    for i, row in enumerate(brief.rows):
        legend.insert_text((40, 80 + i * 16), f"{row.id}: {row.element}", fontsize=9)
    doc.save(out)
    doc.close()


def _write_xlsx(brief: Brief, out: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Brief"
    ws.append(["#"] + BRIEF_COLUMNS + ["Status", "Confidence"])
    for row in brief.rows:
        ws.append([row.id] + _row_cells(row) + [row.status, row.confidence])
    qs = wb.create_sheet("Questions")
    qs.append(["#", "Question", "Why we ask", "Answer"])
    for q in brief.questions:
        qs.append([q.id, q.text, q.why, q.answer or ""])
    dnc = wb.create_sheet("Do not change")
    dnc.append(["#", "Element", "Current value", "Location", "Reason"])
    for d in brief.do_not_change:
        dnc.append([d.id, d.element, d.current_value, d.location_text, d.reason])
    ws_w = wb.create_sheet("Warnings")
    ws_w.append(["Warning"])
    for w in brief.warnings:
        ws_w.append([w])
    wb.save(out)


def render_mock_export(brief: Brief, artwork: ArtworkModel, fmt: str, out_path: str | Path) -> Path:
    """fmt = pdf | xlsx | annotated. Returns the written path."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "pdf":
        _write_pdf(brief, out)
    elif fmt == "xlsx":
        _write_xlsx(brief, out)
    elif fmt == "annotated":
        _write_annotated(brief, artwork, out)
    else:
        raise ValueError(f"unsupported mock export format: {fmt}")
    return out


def mock_agency_email(brief: Brief) -> str:
    lines = [f"Subject: Artwork revision brief – {brief.product_name}", "", "Hi team,", "",
             "Please update the artwork as follows (MOCK export):", ""]
    for row in brief.rows:
        if row.status == "rejected":
            continue
        lines.append(f"{row.id}. {row.element} ({row.location_text})")
        lines.append(f"    Change: {row.current_value or '—'}  →  {row.new_value or 'TBD – input pending'}")
    if brief.do_not_change:
        lines += ["", "Do NOT change:"] + [f"  - {d.element}: {d.current_value}" for d in brief.do_not_change]
    if brief.warnings:
        lines += ["", "Notes:"] + [f"  - {w}" for w in brief.warnings]
    lines += ["", "Thanks!"]
    return "\n".join(lines)
