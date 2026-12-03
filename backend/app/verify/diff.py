"""Closed loop (stretch S1): check the agency's revised artwork against the brief.
Deterministic text comparison; no LLM.

For each accepted / edited row:
- new value found on the revised artwork            → applied
- old value still there, new value not              → not_applied
- new value found AND old value still there         → partially_applied (e.g. 1 of 2 places)
- placeholder / unknown new value or a graphic row   → cannot_verify
Do-not-change items whose text is gone → unexpected_changes.

Example:
    >>> rep = verify_revision(brief, old_artwork, revised_artwork)
    >>> [(r.row_id, r.status) for r in rep.results][:2]
    [('R1', 'applied'), ('R2', 'not_applied')]
"""
from __future__ import annotations

from ..config import get_settings
from ..parsing.search import best_match, find_occurrences
from ..schemas import ArtworkModel, Brief, BriefRow, VerifyReport, VerifyResult


def _checkable(value: str | None) -> bool:
    return bool(value and value.strip()) and not value.strip().startswith("[")


def _check_row(row: BriefRow, new: ArtworkModel, th: int) -> VerifyResult:
    if not _checkable(row.new_value):
        return VerifyResult(row_id=row.id, status="cannot_verify",
                            note="No final text value to check (placeholder, image or pending input)")
    hit, score = best_match(new, row.new_value)
    found_new = score >= th
    old_still = bool(_checkable(row.current_value) and row.current_value.strip() != row.new_value.strip()
                     and find_occurrences(new, row.current_value, th))
    if found_new and not old_still:
        return VerifyResult(row_id=row.id, status="applied", found_text=hit.text, bbox=hit.bbox,
                            note=f"New value found (match {score})")
    if found_new:
        return VerifyResult(row_id=row.id, status="partially_applied", found_text=hit.text, bbox=hit.bbox,
                            note="New value found, but the old value is still on the artwork too")
    if old_still:
        old = find_occurrences(new, row.current_value, th)[0]
        return VerifyResult(row_id=row.id, status="not_applied", found_text=old.text, bbox=old.bbox,
                            note="Old value is still on the artwork")
    return VerifyResult(row_id=row.id, status="not_applied",
                        found_text=hit.text if hit else None, bbox=hit.bbox if hit else None,
                        note=f"New value not found (best match {score})")


def verify_revision(brief: Brief, old: ArtworkModel, new: ArtworkModel) -> VerifyReport:
    th = get_settings().fuzzy_threshold
    results = [_check_row(r, new, th) for r in brief.rows if r.status in ("accepted", "edited")]
    unexpected = []
    for d in brief.do_not_change:
        if not d.current_value.strip():
            continue
        was_there = best_match(old, d.current_value)[1] >= th
        if was_there and best_match(new, d.current_value)[1] < th:
            unexpected.append(f"{d.id} {d.element}: '{d.current_value}' changed or is missing")
    return VerifyReport(job_id=brief.job_id, results=results, unexpected_changes=unexpected)
