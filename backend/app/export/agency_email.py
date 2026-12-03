"""Copy-ready plain-text email to the design agency (owner: Narayan, P4).

Lists every non-rejected row (numbers match the pins on the annotated artwork), values still
waiting for information, open questions, the do-not-change list and the warnings (internal
"Spec sheet …" housekeeping warnings are left out: they are for the brand team, not the agency).
No internal data (confidence, evidence) and no invented values: unknown = "TO BE CONFIRMED".

Example:
    >>> print(render_agency_email(mock_brief()))
    Subject: Artwork revision brief – Dancing Fish Berry Crunch Granola (12 changes)
    ...
"""
from __future__ import annotations

import textwrap

from ..schemas import Brief, BriefRow, Question
from .common import active_rows, current_value_text, needs_input, pin_label, product_title

WIDTH = 92


def _wrap(label: str, text: str, wrap: bool = True) -> list[str]:
    """Labelled, indented field. Exact values (wrap=False) stay on one line for copy-paste."""
    pad = " " * 6
    flat = " ".join(str(text).split())
    body = (textwrap.wrap(flat, WIDTH - len(pad) - 10) if wrap else [flat]) or [""]
    first = f"{pad}{label:<10} {body[0]}"
    return [first] + [f"{pad}{'':<10} {b}" for b in body[1:]]


def _row_block(n: str, r: BriefRow) -> list[str]:
    pending = "" if r.status in ("accepted", "edited") else "  (not yet approved by the brand team)"
    lines = [f"{n:>2}. [{r.id}] {r.element}{pending}"]
    lines += _wrap("Where:", r.location_text or "see annotated artwork")
    if r.element_type == "image":
        lines += _wrap("Now:", current_value_text(r), wrap=False)
    elif r.current_value is None:
        lines += _wrap("Now:", "(new element – not on the current artwork)")
    else:
        lines += _wrap("Now:", f'"{r.current_value}"', wrap=False)
    if needs_input(r):
        lines += _wrap("Change:", "TO BE CONFIRMED – we will send the final value. Please do not "
                                  "finalise this element yet.")
    elif r.new_value == "":
        lines += _wrap("Change:", "Remove this text.")
    else:
        lines += _wrap("Change to:", f'"{r.new_value}"' if r.element_type != "image" else r.new_value, wrap=False)
    lines += _wrap("Why:", r.reason)
    if r.user_note:
        lines += _wrap("Note:", r.user_note)
    return lines


def _decisions(brief: Brief) -> list[Question]:
    """Answered questions whose answer is only a note (BUG-06), e.g. "Same carton" or
    "Same position": no row's new_value came from them, so they would otherwise only live
    on the PDF Q&A page / XLSX sheet. Skip a question whose answer already became a row's
    new_value – that is already visible under CHANGES above."""
    filled_by = {r.source_ref for r in brief.rows if r.source_type == "user_answer" and r.source_ref}
    return [q for q in brief.questions if q.answer and f"{q.id} answer" not in filled_by]


def render_agency_email(brief: Brief) -> str:
    """Plain text: subject line, greeting, numbered changes, open points, do-not-change, sign-off."""
    rows = active_rows(brief)
    name = product_title(brief)
    tbc = [r for r in rows if needs_input(r)]
    draft = not brief.finalized
    out = [f"Subject: Artwork revision brief – {name} ({len(rows)} change{'s' if len(rows) != 1 else ''})", "",
           "Hi team,", ""]
    if draft:
        out += ["DRAFT – this brief is not finalized yet; items marked 'not yet approved' may still change.", ""]
    out += textwrap.wrap(f"Please update the {name} artwork as listed below. The numbers match the pins "
                         "on the attached annotated artwork PDF; the full brief is attached as PDF and "
                         "Excel.", WIDTH) + [""]
    out += ["CHANGES", "-------"]
    if not rows:
        out += ["No changes are requested at this time.", ""]
    for i, r in enumerate(rows):
        out += _row_block(pin_label(r, i), r) + [""]
    if tbc:
        out += ["STILL TO BE CONFIRMED (please leave space, do not guess)", "-" * 55]
        out += [f"- [{r.id}] {r.element}" for r in tbc] + [""]
    decisions = _decisions(brief)
    if decisions:
        out += ["DECISIONS (for your reference, these do not change the measurements above)", "-" * 65]
        for q in decisions:
            out += textwrap.wrap(f"- {q.text} -> {q.answer}", WIDTH) + [""]
    open_qs = [q for q in brief.questions if q.answer is None and q.blocking]
    if open_qs:
        out += ["OPEN QUESTIONS ON OUR SIDE (we will come back to you)", "-" * 53]
        out += [f"- {q.text}" for q in open_qs] + [""]
    if brief.do_not_change:
        out += ["DO NOT CHANGE (keep exactly as on the current artwork)", "-" * 54]
        out += [f"- {d.element} ({d.location_text}): \"{d.current_value}\"" for d in brief.do_not_change] + [""]
    agency_warnings = [w for w in brief.warnings if not w.lower().startswith("spec sheet")]
    if agency_warnings:
        out += ["IMPORTANT", "---------"] + [f"- {w}" for w in agency_warnings] + [""]
    out += ["Please send back a revised PDF proof. We will check every change above against this brief",
            "before approval.", "", "Thanks,", "[Your name]", "Brand team"]
    return "\n".join(out) + "\n"
