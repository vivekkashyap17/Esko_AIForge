"""ChangeRequest → the artwork elements it touches (F2), ALL occurrences.

1) `search.find_occurrences` of old_value / target_hint (fuzzy, multi-line)
2) if no text hit and the type is one-per-pack (barcode, ingredients, allergen …):
   elements of the same element_type (e.g. the barcode graphic)
3) if still nothing: LLM picks element ids from the list (MOCK_AI=1 → nothing)

A text hit inside a bigger element comes back with that element's id/type/label but the
text, block_ids and bbox of the matched lines only (e.g. "Seeds, Sunflower Seeds, Honey"
inside the ingredients list), so the brief can point at the exact lines.

Example:
    >>> [e.text for e in locate(weight_change, sample_artwork)]
    ['480g']
"""
from __future__ import annotations

import logging

from ..config import get_settings
from ..parsing.search import block_ids, find_occurrences
from ..rules.units import parse_net_weight_g
from ..schemas import ArtworkElement, ArtworkModel, ChangeRequest, TextBlock
from .element_labeler import label_elements
from .llm_client import LLMError, call_json, load_prompt
from .llm_models import ElementPick

log = logging.getLogger(__name__)
# Types a change can name as a whole ("leave the barcode empty"). Copy, claims and
# taglines are NOT here: a specific text that is not found must not match every claim.
WHOLE_ELEMENT_TYPES = {"barcode", "net_weight", "ingredients", "allergen_statement", "nutrition_facts", "servings",
                       "manufacturer_address", "storage_instructions", "brand_logo", "website_social"}


def elements_of(artwork: ArtworkModel) -> list[ArtworkElement]:
    """The artwork's labelled elements (labels them if the parser left only graphics)."""
    has_text_elements = any(e.block_ids for e in artwork.elements)
    return artwork.elements if has_text_elements else label_elements(artwork)


def _parent(hit_ids: set[str], elements: list[ArtworkElement]) -> ArtworkElement | None:
    return max((e for e in elements if hit_ids & set(e.block_ids)),
               key=lambda e: len(hit_ids & set(e.block_ids)), default=None)


def _from_hit(hit: TextBlock, ch: ChangeRequest, elements: list[ArtworkElement], n: int) -> ArtworkElement:
    parent = _parent(set(block_ids(hit)), elements)
    return ArtworkElement(
        id=parent.id if parent else f"L{n}",
        element_type=parent.element_type if parent else ch.element_type,
        label=parent.label if parent else ch.element_type.replace("_", " ").capitalize(),
        text=hit.text, block_ids=block_ids(hit), bbox=hit.bbox,
        panel=hit.panel or (parent.panel if parent else None))


def _text_hits(ch: ChangeRequest, artwork: ArtworkModel) -> list[TextBlock]:
    hits: dict[str, TextBlock] = {}
    taken: set[str] = set()
    for q in dict.fromkeys(q for q in (ch.old_value, ch.target_hint) if q and q.strip()):
        for h in find_occurrences(artwork, q, get_settings().fuzzy_threshold):
            ids = set(block_ids(h))
            if ids & taken:
                continue
            if ch.element_type == "net_weight" and parse_net_weight_g(h.text) is None:
                continue
            taken |= ids
            hits[h.id] = h
    return sorted(hits.values(), key=lambda b: (b.bbox.page, b.bbox.y0, b.bbox.x0))


def _llm_pick(ch: ChangeRequest, elements: list[ArtworkElement]) -> list[ArtworkElement]:
    if get_settings().mock_ai or not elements:
        return []
    listing = "\n".join(f"{e.id} | {e.element_type} | {e.panel or '-'} | {e.text or e.label}" for e in elements)
    user = (f"CHANGE: type={ch.element_type} action={ch.action} target={ch.target_hint!r} "
            f"old={ch.old_value!r} new={ch.new_value!r}\nQUOTE: {ch.email_quote}\n\nELEMENTS:\n{listing}")
    try:
        pick = call_json(load_prompt("locator"), user, ElementPick)
    except LLMError as exc:
        log.warning("locator LLM fallback unavailable for %s: %s", ch.id, exc)
        return []
    by_id = {e.id: e for e in elements}
    return [by_id[i] for i in dict.fromkeys(pick.element_ids) if i in by_id]   # ids from the list only


def locate(change: ChangeRequest, artwork: ArtworkModel) -> list[ArtworkElement]:
    """Every element affected by `change` (front + back …), in reading order; [] if none."""
    if not isinstance(change, ChangeRequest) or not isinstance(artwork, ArtworkModel):
        raise TypeError("locate(change: ChangeRequest, artwork: ArtworkModel)")
    elements = elements_of(artwork)
    hits = _text_hits(change, artwork)
    if hits:
        return [_from_hit(h, change, elements, i) for i, h in enumerate(hits, 1)]
    if change.element_type in WHOLE_ELEMENT_TYPES:          # e.g. "the barcode", "the allergen statement"
        same_type = [e for e in elements if e.element_type == change.element_type]
        if same_type:
            return same_type
    return _llm_pick(change, elements)
