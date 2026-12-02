"""Anti-hallucination guard (golden rule 4, W3). Deterministic, no LLM.

For every row:
- `current_value` (real text) must be fuzzy-found on the artwork (score ≥ FUZZY_THRESHOLD).
  If not: verified_on_artwork=False, confidence × 0.5, warning evidence. Done once per row
  (the guard runs again after answers and must not halve twice).
- Placeholders like "[barcode graphic]" and image rows are not text and are skipped.
- `new_value` None → needs_input=True.
- AI-inferred rows: a number in new_value that is in no source (email, artwork, spec, rule
  evidence, user answer) is dropped → new_value None + needs_input (never invent numbers).

Example:
    >>> r = verify_rows([row_with("Contains peanuts")], sample_artwork)[0]
    >>> r.verified_on_artwork, r.confidence
    (False, 0.4)
"""
from __future__ import annotations

from ..config import get_settings
from ..parsing.search import best_match
from ..schemas import ArtworkModel, BriefRow, Evidence
from .textutil import unknown_numbers

GUARD_REF = "rule:guard"
NUMBER_REF = "rule:guard_numbers"


def _is_placeholder(text: str) -> bool:
    return text.strip().startswith("[")


def _check_text(row: BriefRow, artwork: ArtworkModel, threshold: int) -> None:
    cur = row.current_value
    if not cur or not cur.strip() or _is_placeholder(cur) or row.element_type == "image":
        return
    hit, score = best_match(artwork, cur)
    if score >= threshold:
        if not any(e.ref == GUARD_REF for e in row.evidence):
            row.verified_on_artwork = True
        return
    if any(e.ref == GUARD_REF for e in row.evidence):
        return                                        # already flagged and penalised
    row.verified_on_artwork = False
    row.confidence = round(row.confidence * 0.5, 3)
    near = f" Closest text: '{hit.text}' ({score}%)." if hit is not None and score > 0 else ""
    row.evidence.append(Evidence(kind="rule", ref=GUARD_REF,
                                 text=f"⚠ Not found on artwork: '{cur}' (match {score}% < {threshold}%).{near}"))


def _check_numbers(row: BriefRow) -> None:
    if row.source_type != "inferred" or not row.new_value or _is_placeholder(row.new_value):
        return
    sources = [row.current_value, row.user_note] + [e.text for e in row.evidence]
    bad = unknown_numbers(row.new_value, sources)
    if bad:
        row.evidence.append(Evidence(kind="rule", ref=NUMBER_REF,
                                     text=f"⚠ AI value '{row.new_value}' removed: number(s) {', '.join(bad)} "
                                          "not found in the email, artwork, spec or rules"))
        row.new_value = None


def verify_rows(rows: list[BriefRow], artwork: ArtworkModel) -> list[BriefRow]:
    """Checked copies of the rows (inputs are not modified), same order."""
    if not isinstance(artwork, ArtworkModel):
        raise TypeError("artwork must be an ArtworkModel")
    threshold = get_settings().fuzzy_threshold
    out = []
    for r in rows:
        row = BriefRow.model_validate(r).model_copy(deep=True)
        _check_text(row, artwork, threshold)
        _check_numbers(row)
        if row.new_value is None:
            row.needs_input = True
        out.append(row)
    return out
