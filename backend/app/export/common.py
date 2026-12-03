"""Shared helpers for every export (owner: Narayan, P4): display text, labels, colours,
pin numbers and PDF-safe text. One place, so PDF / XLSX / annotated PDF / email agree.

Example:
    >>> pin_label(BriefRow(id="R12", ...))
    '12'
    >>> new_value_text(row_with_none)
    'NEEDS INPUT – to be confirmed'
"""
from __future__ import annotations

from ..schemas import Brief, BriefRow

SOURCE_LABELS = {"email": "Requested in email", "inferred": "AI-inferred",
                 "user_answer": "From your answer", "spec": "From spec sheet"}
STATUS_LABELS = {"pending": "Pending review", "accepted": "Accepted", "edited": "Edited",
                 "rejected": "Rejected"}
NEEDS_INPUT = "NEEDS INPUT – to be confirmed"
NEW_ELEMENT = "(new element)"
NOT_FOUND = "Not found on artwork"

# DESIGN.md §2 palette
RED, RED_BG = "#C62828", "#FDECEA"
AMBER, AMBER_BG = "#B26A00", "#FFF4E5"
GREEN = "#2E7D32"
GREY = "#757575"
SOURCE_COLORS = {"email": ("#1565C0", "#E3F2FD"), "inferred": ("#6A1B9A", "#F3E5F5"),
                 "user_answer": ("#00695C", "#E0F2F1"), "spec": ("#455A64", "#ECEFF1")}

_PDF_MAP = str.maketrans({"→": "->", "←": "<-", "⇒": "=>", "≈": "~", "≤": "<=", "≥": ">=",
                          "⚠": "!", "✓": "v", "✔": "v", "✗": "x", "…": "...", " ": " ",
                          " ": " ", "​": "", "−": "-", "‑": "-", "×": "x"})


def pdf_safe(text: str | None) -> str:
    """Text the base-14 PDF fonts can draw (WinAnsi / cp1252). Unknown chars → '?'."""
    t = (text or "").translate(_PDF_MAP)
    return t.encode("cp1252", errors="replace").decode("cp1252")


def pin_label(row: BriefRow, index: int = 0) -> str:
    """Pin number shown on the artwork: the row number ('R7' → '7'), else position+1."""
    digits = row.id[1:] if row.id[:1].upper() == "R" else ""
    return digits if digits.isdigit() else str(index + 1)


def current_value_text(row: BriefRow) -> str:
    return row.current_value if row.current_value is not None else NEW_ELEMENT


def new_value_text(row: BriefRow) -> str:
    return row.new_value if row.new_value is not None else NEEDS_INPUT


def needs_input(row: BriefRow) -> bool:
    return row.needs_input or row.new_value is None


def source_text(row: BriefRow) -> str:
    label = SOURCE_LABELS.get(row.source_type, row.source_type)
    return f"{label} – {row.source_ref}" if row.source_ref else label


def location_text(row: BriefRow) -> str:
    loc = row.location_text or (NOT_FOUND if not row.bboxes else "")
    return loc + ("" if row.verified_on_artwork else " (not verified on artwork)")


def active_rows(brief: Brief) -> list[BriefRow]:
    """Rows that go to the agency: everything not rejected, in brief order."""
    return [r for r in brief.rows if r.status != "rejected"]


def counts(brief: Brief) -> dict[str, int]:
    rows = brief.rows
    return {
        "rows": len(rows),
        "requested": sum(r.source_type == "email" for r in rows),
        "inferred": sum(r.source_type == "inferred" for r in rows),
        "from_answers": sum(r.source_type == "user_answer" for r in rows),
        "from_spec": sum(r.source_type == "spec" for r in rows),
        "needs_input": sum(needs_input(r) for r in active_rows(brief)),
        "accepted": sum(r.status in ("accepted", "edited") for r in rows),
        "rejected": sum(r.status == "rejected" for r in rows),
        "pending": sum(r.status == "pending" for r in rows),
        "open_questions": sum(q.answer is None for q in brief.questions),
        "do_not_change": len(brief.do_not_change),
    }


def product_title(brief: Brief) -> str:
    return brief.product_name or "Artwork revision"
