"""Do-NOT-change list (F7): every labelled artwork element that no brief row touches.
Deterministic; the reasons are short templates (no LLM call needed, saves budget).

An element is "touched" when a row points at one of its blocks (artwork evidence ref) or a
row bbox covers a real part of it. Graphic-only elements (no text) are listed by label.

Example:
    >>> [d.current_value for d in build_do_not_change(sample_artwork, rows)][:2]
    ['ALLERGEN INFORMATION: May Contain Almonds, …', 'Store in a cool, dry place. …']
"""
from __future__ import annotations

from ..parsing.panels import describe_location
from ..schemas import ArtworkElement, ArtworkModel, BBox, BriefRow, DoNotChange
from .locator import elements_of

REASONS = {
    "allergen_statement": ("No requested change mentions an allergen – keep exactly as is. The recipe changed, "
                           "so QA should confirm the new ingredients bring no new allergen."),
    "brand_logo": "Brand identity – not affected by any requested change.",
    "product_name": "Product name – not affected by any requested change.",
    "manufacturer_address": "Manufacturer details – not affected by any requested change.",
    "storage_instructions": "Storage instructions – not affected by any requested change.",
    "claim": "Claim still correct after the requested changes – keep as is.",
    "certification_logo": "Certification mark – keep; confirm new ingredients keep the certification.",
}
DEFAULT_REASON = "Not affected by any requested change."


def _area(b: BBox) -> float:
    return max(0.0, b.x1 - b.x0) * max(0.0, b.y1 - b.y0)


def _covered_share(el: BBox, box: BBox) -> float:
    if el.page != box.page:
        return 0.0
    w = min(el.x1, box.x1) - max(el.x0, box.x0)
    h = min(el.y1, box.y1) - max(el.y0, box.y0)
    return (w * h) / _area(el) if w > 0 and h > 0 and _area(el) > 0 else 0.0


def _touched(el: ArtworkElement, rows: list[BriefRow]) -> bool:
    ids = set(el.block_ids) | {el.id}
    for r in rows:
        if r.status == "rejected":
            continue
        refs = {i for e in r.evidence if e.kind in ("artwork", "vision") and e.ref for i in e.ref.split("+")}
        if refs & ids:
            return True
        if any(_covered_share(el.bbox, b) >= 0.3 for b in r.bboxes):
            return True
    return False


def build_do_not_change(artwork: ArtworkModel, rows: list[BriefRow]) -> list[DoNotChange]:
    """D1… for untouched elements, in element order. Elements of type 'other' are skipped
    when they are tiny fragments (≤ 3 characters)."""
    if not isinstance(artwork, ArtworkModel):
        raise TypeError("artwork must be an ArtworkModel")
    page = artwork.pages[0] if artwork.pages else None
    recipe_changed = any(r.element_type == "ingredients" for r in rows)
    out: list[DoNotChange] = []
    for el in elements_of(artwork):
        text = el.text.strip()
        if _touched(el, rows) or (el.element_type == "other" and len(text) <= 3):
            continue
        reason = REASONS.get(el.element_type, DEFAULT_REASON)
        if el.element_type == "allergen_statement" and not recipe_changed:
            reason = DEFAULT_REASON
        out.append(DoNotChange(
            id=f"D{len(out) + 1}", element=el.label, current_value=text or f"[{el.label}]",
            location_text=describe_location(el.bbox, artwork.panels, page.width if page else None,
                                            page.height if page else None),
            bbox=el.bbox, reason=reason))
    return out
