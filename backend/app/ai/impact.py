"""AI impact inference (F3): other elements that must change because of the requested
changes (claims / copy mentioning a replaced ingredient, 'no added sugar' when a syrup
comes in …). One LLM call with element IDS; code builds the rows:
current_value = the element's real text, new_value only if it holds no invented number,
`source_type="inferred"`, reason explains the chain. Elements already covered by
`existing_rows` (overlapping bbox / same text) are skipped. MOCK_AI=1 → `mocks.mock_impacts`.

Example:
    >>> [r.current_value for r in infer_impacts(changes, art, ripple_rows)]
    ['NO ADDED SUGAR']
"""
from __future__ import annotations

from ..config import get_settings
from ..parsing.panels import describe_location
from ..parsing.search import normalize
from ..schemas import ArtworkElement, ArtworkModel, BriefRow, ChangeRequest, Evidence
from . import mocks
from .llm_client import call_json, load_prompt
from .llm_models import ImpactItem
from .locator import elements_of
from .textutil import overlaps, unknown_numbers

SKIP_TYPES = {"net_weight", "servings", "nutrition_facts", "barcode", "ingredients", "image"}


def _covered(el: ArtworkElement, rows: list[BriefRow]) -> bool:
    for r in rows:
        if r.current_value and normalize(r.current_value) == normalize(el.text):
            return True
        refs = {i for e in r.evidence if e.kind == "artwork" and e.ref for i in e.ref.split("+")}
        if refs & set(el.block_ids):
            return True
        if any(overlaps(b, el.bbox) for b in r.bboxes) and r.element_type == el.element_type:
            return True
    return False


def _ask_llm(changes: list[ChangeRequest], cands: list[ArtworkElement], covered: list[str]) -> list[ImpactItem]:
    ch_list = "\n".join(f"{c.id} | {c.element_type} | {c.action} | {c.old_value or c.target_hint} -> "
                        f"{c.new_value} | {c.email_quote}" for c in changes)
    el_list = "\n".join(f"{e.id} | {e.element_type} | {e.panel or '-'} | {e.text}" for e in cands)
    user = f"CHANGES:\n{ch_list}\n\nELEMENTS:\n{el_list}\n\nALREADY COVERED: {', '.join(covered) or 'none'}"
    return call_json(load_prompt("impact"), user, list[ImpactItem])


def infer_impacts(changes: list[ChangeRequest], artwork: ArtworkModel,
                  existing_rows: list[BriefRow]) -> list[BriefRow]:
    """Extra inferred rows (ids continue after existing_rows; the pipeline renumbers)."""
    if not changes:
        return []
    elements = [e for e in elements_of(artwork) if e.text.strip()]
    covered = [e.id for e in elements if _covered(e, existing_rows)]
    cands = [e for e in elements if e.id not in covered and e.element_type not in SKIP_TYPES]
    if not cands:
        return []
    # Deterministic checks (claims that mention a removed ingredient, 'no added sugar' + a syrup) run in both
    # modes; a live LLM only adds to them (BUG-22: Flash-Lite missed the 'NO ADDED SUGAR' claim every time).
    items = mocks.mock_impacts(changes, cands)
    if not get_settings().mock_ai:
        items += _ask_llm(changes, cands, covered)
    by_el = {e.id: e for e in cands}
    by_ch = {c.id: c for c in changes}
    page = artwork.pages[0] if artwork.pages else None
    rows, seen = [], set()
    for it in items:
        el, ch = by_el.get(it.element_id), by_ch.get(it.change_id)
        if el is None or ch is None or el.id in seen:          # unknown ids are ignored, never trusted
            continue
        seen.add(el.id)
        new = it.new_value if it.new_value and not unknown_numbers(it.new_value, [ch.email_quote, el.text]) else None
        rows.append(BriefRow(
            id=f"R{len(existing_rows) + len(rows) + 1}", element=el.label, element_type=el.element_type,
            current_value=el.text, new_value=new,
            location_text=describe_location(el.bbox, artwork.panels, page.width if page else None,
                                            page.height if page else None),
            bboxes=[el.bbox], reason=it.reason.strip() or f"Affected by {ch.id}", source_type="inferred",
            source_ref=f"Inferred from {ch.id} ({ch.old_value or ch.target_hint} → {ch.new_value or '?'})",
            evidence=[Evidence(kind="email", text=ch.email_quote, ref=f"email line {ch.email_line}"),
                      Evidence(kind="artwork", text=el.text, ref="+".join(el.block_ids) or el.id, bbox=el.bbox)],
            confidence=min(it.confidence, 0.85), needs_input=new is None, related_change_id=ch.id))
    return rows
