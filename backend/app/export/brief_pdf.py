"""Brief → PDF report with reportlab (owner: Narayan, P4).

Landscape US Letter: title, product, date, status and counts; warnings box; artwork thumbnail
with numbered pins; the brief table (Element | Current value | New value | Location | Reason |
Source + status); rejected rows listed separately; do-not-change table; questions & answers.

Example:
    >>> render_brief_pdf(mock_brief(), mock_artwork(), "out/brief.pdf")
    'out/brief.pdf'
"""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (LongTable, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from ..schemas import ArtworkModel, Brief, BriefRow
from .common import (AMBER, AMBER_BG, GREEN, GREY, SOURCE_COLORS, SOURCE_LABELS, STATUS_LABELS,
                     active_rows, counts, current_value_text, location_text, needs_input,
                     new_value_text, pdf_safe, product_title)
from .thumbnail import ArtworkThumb

PAGE = landscape(letter)
MARGIN = 12 * mm
_SS = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=_SS["Title"], fontSize=18, leading=22, alignment=0, spaceAfter=2)
H2 = ParagraphStyle("h2", parent=_SS["Heading2"], fontSize=13, leading=16, spaceBefore=10, spaceAfter=4,
                    keepWithNext=1,
                    textColor=colors.HexColor("#263238"))
BODY = ParagraphStyle("body", parent=_SS["BodyText"], fontSize=9, leading=11.5)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=7.6, leading=9.4)
CELL_B = ParagraphStyle("cellb", parent=CELL, fontName="Helvetica-Bold")
HEAD = ParagraphStyle("head", parent=CELL_B, textColor=colors.white)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=8, leading=10, textColor=colors.HexColor("#546E7A"))


def P(text, style=CELL) -> Paragraph:
    """Paragraph with escaped, PDF-safe text; newlines kept."""
    return Paragraph(escape(pdf_safe(str(text))).replace("\n", "<br/>"), style)


def _grid(data: list[list], widths: list[float], extra: list | None = None, repeat: int = 1) -> LongTable:
    t = LongTable(data, colWidths=widths, repeatRows=repeat)
    style = [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(GREEN)),
             ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CFD8DC")),
             ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAFAFA")]),
             ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
    t.setStyle(TableStyle(style + (extra or [])))
    return t


def _widths(fracs: list[float]) -> list[float]:
    usable = PAGE[0] - 2 * MARGIN
    return [usable * f / sum(fracs) for f in fracs]


def _header(brief: Brief) -> list:
    n = counts(brief)
    status = "FINALIZED" if brief.finalized else "DRAFT – not finalized"
    facts = (f"Job {brief.job_id} · created {brief.created_at.strftime('%Y-%m-%d %H:%M UTC')} · {status}<br/>"
             f"<b>{n['rows']}</b> rows ({n['requested']} requested in email, {n['inferred']} AI-inferred, "
             f"{n['from_answers']} from answers, {n['from_spec']} from spec) · <b>{n['accepted']}</b> accepted, "
             f"{n['pending']} pending, {n['rejected']} rejected · <b>{n['needs_input']}</b> need input · "
             f"{n['open_questions']} open questions · {n['do_not_change']} do-not-change items")
    return [Paragraph(escape(pdf_safe(f"Revision brief – {product_title(brief)}")), H1),
            Paragraph(pdf_safe(facts), SMALL), Spacer(1, 6)]


def _warnings(brief: Brief) -> list:
    if not brief.warnings:
        return []
    body = [[P("Warnings – check before sending to print", CELL_B)]] + [[P(f"• {w}")] for w in brief.warnings]
    t = Table(body, colWidths=[PAGE[0] - 2 * MARGIN])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(AMBER_BG)),
                           ("BOX", (0, 0), (-1, -1), 1, colors.HexColor(AMBER)),
                           ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]))
    return [t, Spacer(1, 6)]


def _source_cell(r: BriefRow) -> Paragraph:
    fg, _ = SOURCE_COLORS.get(r.source_type, (GREY, "#FFFFFF"))
    label = escape(SOURCE_LABELS.get(r.source_type, r.source_type))
    return Paragraph(f'<font color="{fg}"><b>{label}</b></font><br/>{escape(pdf_safe(r.source_ref))}', CELL)


def _row_cells(r: BriefRow) -> list:
    new = new_value_text(r)
    status = STATUS_LABELS.get(r.status, r.status) + (f"\nNote: {r.user_note}" if r.user_note else "")
    conf = f"\n{r.confidence:.0%} confidence"
    return [P(r.id, CELL_B), P(r.element, CELL_B), P(current_value_text(r)),
            P(new, CELL_B if needs_input(r) else CELL), P(location_text(r)), P(r.reason),
            _source_cell(r), P(status + conf)]


def _brief_table(brief: Brief) -> list:
    rows = active_rows(brief)
    heads = ["#", "Element", "Current value", "New value", "Location", "Reason", "Source", "Status"]
    data = [[P(h, HEAD) for h in heads]] + [_row_cells(r) for r in rows]
    extra = [("BACKGROUND", (3, i), (3, i), colors.HexColor(AMBER_BG))
             for i, r in enumerate(rows, start=1) if needs_input(r)]
    extra += [("LINEBEFORE", (0, i), (0, i), 3, colors.HexColor(GREEN))
              for i, r in enumerate(rows, start=1) if r.status in ("accepted", "edited")]
    out = [Paragraph("Changes for the agency", H2)]
    if not rows:
        return out + [P("No changes in this brief.", BODY)]
    return out + [_grid(data, _widths([4, 13, 17, 17, 11, 17, 13, 9]), extra)]


def _rejected(brief: Brief) -> list:
    rej = [r for r in brief.rows if r.status == "rejected"]
    if not rej:
        return []
    data = [[P(h, HEAD) for h in ("#", "Element", "Current value", "Proposed value", "Note")]]
    data += [[P(r.id, CELL_B), P(r.element), P(current_value_text(r)), P(new_value_text(r)),
              P(r.user_note or "")] for r in rej]
    extra = [("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor(GREY))]
    return [Paragraph("Rejected by the reviewer (NOT for the agency)", H2),
            _grid(data, _widths([4, 18, 26, 26, 26]), extra)]


def _dnc(brief: Brief) -> list:
    out = [Paragraph("Do NOT change", H2)]
    if not brief.do_not_change:
        return out + [P("No do-not-change items listed.", BODY)]
    data = [[P(h, HEAD) for h in ("#", "Element", "Current value (keep as is)", "Location", "Why")]]
    data += [[P(d.id, CELL_B), P(d.element), P(d.current_value), P(d.location_text), P(d.reason)]
             for d in brief.do_not_change]
    return out + [_grid(data, _widths([4, 18, 30, 18, 30]))]


def _questions(brief: Brief) -> list:
    out = [Paragraph("Questions and answers", H2)]
    if not brief.questions:
        return out + [P("No questions.", BODY)]
    data = [[P(h, HEAD) for h in ("#", "Question", "Answer", "Why we ask", "Rows")]]
    for q in brief.questions:
        ans = q.answer or ("NOT ANSWERED – blocking" if q.blocking else "not answered")
        data.append([P(q.id, CELL_B), P(q.text), P(ans, CELL_B if q.answer is None else CELL), P(q.why),
                     P(", ".join(q.related_row_ids))])
    extra = [("BACKGROUND", (2, i), (2, i), colors.HexColor(AMBER_BG))
             for i, q in enumerate(brief.questions, start=1) if q.answer is None and q.blocking]
    return out + [_grid(data, _widths([4, 34, 22, 32, 8]), extra)]


def _thumbs(brief: Brief, artwork: ArtworkModel, pdf_path: str | None) -> list:
    pages = [p.page for p in artwork.pages] or [0]
    caption = pdf_safe("Where on the artwork\nNumbered pins match the row numbers in the table. Red = change, "
                       "amber = waiting for information, green dashed = do not change.")
    out: list = [Spacer(1, 6)]
    for p in pages[:4]:
        cap = caption if len(pages) == 1 else caption.replace("artwork\n", f"artwork (page {p + 1})\n", 1)
        out.append(ArtworkThumb(artwork, brief, PAGE[0] - 2 * MARGIN, page=p, pdf_path=pdf_path, caption=cap))
    return out


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor(GREY))
    canvas.drawString(MARGIN, 7 * mm, pdf_safe(f"RevBrief AI – revision brief – {doc.title}"))
    canvas.drawRightString(PAGE[0] - MARGIN, 7 * mm, f"Page {doc.page}")
    canvas.restoreState()


def render_brief_pdf(brief: Brief, artwork: ArtworkModel, out_path: str, pdf_path: str | None = None) -> str:
    """Write the brief PDF. `pdf_path` (optional) = the artwork PDF, for a real thumbnail."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    title = pdf_safe(product_title(brief))
    doc = SimpleDocTemplate(str(out), pagesize=PAGE, leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=MARGIN, bottomMargin=14 * mm, title=title,
                            author="RevBrief AI", subject="Artwork revision brief")
    story = (_header(brief) + _warnings(brief) + _thumbs(brief, artwork, pdf_path) + _brief_table(brief)
             + _rejected(brief) + _dnc(brief) + _questions(brief))
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return str(out_path)
