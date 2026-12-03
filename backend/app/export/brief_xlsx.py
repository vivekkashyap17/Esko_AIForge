"""Brief → Excel workbook (owner: Narayan, P4).

Sheets: "Brief" (6 brief columns + status, confidence, source type …), "Do not change",
"Questions and answers", "Warnings". Styled header, wrapped text, frozen header row,
auto-filter. Needs-input cells are amber, rejected rows grey + strike-through.
Text that starts with '=' is stored as text, never as a formula.

Example:
    >>> render_brief_xlsx(mock_brief(), "out/brief.xlsx")
    'out/brief.xlsx'
"""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from ..schemas import Brief
from .common import (AMBER_BG, GREEN, GREY, SOURCE_LABELS, STATUS_LABELS, current_value_text,
                     location_text, needs_input, new_value_text, product_title)

SHEETS = ("Brief", "Do not change", "Questions and answers", "Warnings")
BRIEF_COLUMNS = [("ID", 7), ("Element", 30), ("Current value", 40), ("New value", 40),
                 ("Location", 26), ("Reason", 44), ("Source", 34), ("Source type", 18),
                 ("Status", 15), ("Confidence", 11), ("Needs input", 11),
                 ("Verified on artwork", 11), ("User note", 28)]
REQUIRED_COLUMNS = ("Element", "Current value", "New value", "Location", "Reason", "Source")

_HEAD_FONT = Font(bold=True, color="FFFFFF")
_HEAD_FILL = PatternFill("solid", fgColor=GREEN.lstrip("#"))
_AMBER = PatternFill("solid", fgColor=AMBER_BG.lstrip("#"))
_WRAP = Alignment(wrap_text=True, vertical="top")
_THIN = Side(style="thin", color="D0D0D0")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


def _put(ws, row: int, col: int, value):
    cell = ws.cell(row=row, column=col, value=value)
    if isinstance(value, str) and value.startswith("="):
        cell.data_type = "s"           # user text, not a formula
    cell.alignment = _WRAP
    cell.border = _BORDER
    return cell


def _table(ws, columns: list[tuple[str, int]], rows: list[list]) -> None:
    for j, (name, width) in enumerate(columns, start=1):
        c = _put(ws, 1, j, name)
        c.font, c.fill = _HEAD_FONT, _HEAD_FILL
        ws.column_dimensions[get_column_letter(j)].width = width
    for i, values in enumerate(rows, start=2):
        for j, v in enumerate(values, start=1):
            _put(ws, i, j, v)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(columns))}{max(1, len(rows) + 1)}"


def _brief_sheet(ws, brief: Brief) -> None:
    rows = [[r.id, r.element, current_value_text(r), new_value_text(r), location_text(r), r.reason,
             r.source_ref, SOURCE_LABELS.get(r.source_type, r.source_type),
             STATUS_LABELS.get(r.status, r.status), r.confidence, "Yes" if needs_input(r) else "No",
             "Yes" if r.verified_on_artwork else "No", r.user_note or ""] for r in brief.rows]
    _table(ws, BRIEF_COLUMNS, rows)
    for i, r in enumerate(brief.rows, start=2):
        ws.cell(row=i, column=10).number_format = "0%"
        if needs_input(r):
            ws.cell(row=i, column=4).fill = _AMBER
            ws.cell(row=i, column=11).fill = _AMBER
        if r.status == "rejected":
            for j in range(1, len(BRIEF_COLUMNS) + 1):
                ws.cell(row=i, column=j).font = Font(color=GREY.lstrip("#"), strike=True)


def _dnc_sheet(ws, brief: Brief) -> None:
    cols = [("ID", 7), ("Element", 30), ("Current value (keep as is)", 50), ("Location", 28), ("Reason", 50)]
    _table(ws, cols, [[d.id, d.element, d.current_value, d.location_text, d.reason]
                      for d in brief.do_not_change])


def _qa_sheet(ws, brief: Brief) -> None:
    cols = [("ID", 7), ("Kind", 16), ("Question", 50), ("Answer", 36), ("Why we ask", 44),
            ("Options", 36), ("Blocking", 10), ("Related rows", 14)]
    _table(ws, cols, [[q.id, q.kind.replace("_", " "), q.text, q.answer or "(not answered yet)", q.why,
                       " | ".join(q.options), "Yes" if q.blocking else "No", ", ".join(q.related_row_ids)]
                      for q in brief.questions])
    for i, q in enumerate(brief.questions, start=2):
        if q.answer is None and q.blocking:
            ws.cell(row=i, column=4).fill = _AMBER


def _warnings_sheet(ws, brief: Brief) -> None:
    rows = [[i, w] for i, w in enumerate(brief.warnings, start=1)] or [["", "No warnings."]]
    _table(ws, [("#", 6), ("Warning", 110)], rows)
    ws.append([])
    meta = [("Product", product_title(brief)), ("Job", brief.job_id),
            ("Created", brief.created_at.strftime("%Y-%m-%d %H:%M UTC")),
            ("Status", "Finalized" if brief.finalized else "Draft – not finalized")]
    for k, v in meta:
        ws.append([k, v])


def render_brief_xlsx(brief: Brief, out_path: str) -> str:
    """Write the brief workbook to out_path (folders are created). Returns out_path."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = SHEETS[0]
    _brief_sheet(ws, brief)
    for name, fill in zip(SHEETS[1:], (_dnc_sheet, _qa_sheet, _warnings_sheet)):
        fill(wb.create_sheet(name), brief)
    wb.properties.title = f"Revision brief – {product_title(brief)}"
    wb.save(out)
    return str(out_path)
