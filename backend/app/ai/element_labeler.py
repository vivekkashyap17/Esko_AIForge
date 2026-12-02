"""Artwork text blocks → semantic ArtworkElements.

Rules first (generic regex + layout): Nutrition Facts panel, servings, INGREDIENTS,
ALLERGEN / CONTAINS, dietary/claim badges, storage, manufacturer, website, net weight,
front-of-pack energy icons. The LLM labels what is left (only with block ids from the
list); MOCK_AI=1 or no LLM → layout heuristics from `mocks.mock_block_labels`.
Graphic elements the parser already found (e.g. barcode `G1`) are kept unchanged.

Example:
    >>> els = label_elements(sample_artwork)
    >>> next(e for e in els if e.element_type == "ingredients").text[:20]
    'INGREDIENTS: Organic'
"""
from __future__ import annotations

import logging
import re

from ..config import get_settings
from ..parsing.regions import cluster_near, region_below, union_bbox
from ..schemas import ArtworkElement, ArtworkModel, TextBlock
from . import mocks
from .llm_client import LLMError, call_json, load_prompt
from .llm_models import BlockLabel

log = logging.getLogger(__name__)

_HEADS = {
    "nutrition_facts": re.compile(r"^\s*nutrition\s+facts\b", re.I),
    "ingredients": re.compile(r"^\s*ingredients?\s*[:\-]", re.I),
    "allergen_statement": re.compile(r"^\s*(allergen|allergy|contains\s*:|may\s+contain)", re.I),
    "storage_instructions": re.compile(r"^\s*(store\b|keep\s+in|once\s+opened|best\s+before)", re.I),
    "manufacturer_address": re.compile(r"^\s*(produced|manufactured|distributed|packed|made)\s+(by|for)\b", re.I),
    "claim": re.compile(r"^\s*(dietary\s+information|all\s+our\s+products|suitable\s+for)\b", re.I),
}
_ANY_HEAD = re.compile("|".join(r.pattern for r in _HEADS.values()), re.I)
_SERVING = re.compile(r"\bservings?\s+per\b|\bserving\s+size\b", re.I)
_WEIGHT = re.compile(r"^\s*(net\s*(wt|weight|contents?)\.?\s*:?\s*)?\d+(?:[.,]\d+)?\s*(g|kg|oz|lbs?)\b"
                     r"|\bnet\s*(wt|weight)\b", re.I)
_ENERGY = re.compile(r"\d\s*(kcal|kj)\b", re.I)
_WEB = re.compile(r"(www\.|https?://|\.com\b|\.co\.\w+|@\w{3,})", re.I)
_CLAIM = re.compile(r"\b(no\s+added|added|free|organic|vegan|vegetarian|baked|high[- ]?\w+|packed\s+with|natural|"
                    r"whole\s*grain|gluten|gmo|certified|kosher|halal|sugar|protein|fibre|fiber)\b", re.I)
LABELS = {"nutrition_facts": "Nutrition Facts", "servings": "Servings / serving size",
          "ingredients": "Ingredients list", "allergen_statement": "Allergen statement",
          "storage_instructions": "Storage instructions", "manufacturer_address": "Manufacturer statement",
          "claim": "Claim", "net_weight": "Net weight", "website_social": "Website / social",
          "product_name": "Product name", "tagline": "Tagline", "marketing_copy": "Marketing copy", "other": "Text"}


def _paragraph(head: TextBlock, pool: list[TextBlock]) -> list[TextBlock]:
    """Head + lines under it, stopping at the next heading or a change of type size."""
    out = [head]
    for b in region_below(head, pool)[1:]:
        if _ANY_HEAD.search(b.text) or abs(b.size - head.size) > 0.3 * max(head.size, 1):
            break
        out.append(b)
    return out


class _Builder:
    def __init__(self, art: ArtworkModel):
        self.art = art
        self.free: dict[str, TextBlock] = {b.id: b for b in art.blocks}
        self.elements: list[ArtworkElement] = list(art.elements)
        self.n = 0

    def pool(self) -> list[TextBlock]:
        return list(self.free.values())

    def add(self, blocks: list[TextBlock], etype: str, label: str | None = None) -> None:
        blocks = [b for b in blocks if b.id in self.free]
        if not blocks:
            return
        blocks.sort(key=lambda b: (b.bbox.page, round(b.bbox.y0), b.bbox.x0))
        for b in blocks:
            self.free.pop(b.id, None)
        self.n += 1
        panels = [b.panel for b in blocks if b.panel]
        panel = max(set(panels), key=panels.count) if panels else None
        name = label or LABELS.get(etype, etype.replace("_", " ").capitalize())
        where = f" ({panel.replace('_', ' ')})" if panel else ""
        self.elements.append(ArtworkElement(
            id=f"E{self.n}", element_type=etype, label=f"{name}{where}",
            text=" ".join(b.text for b in blocks), block_ids=[b.id for b in blocks],
            bbox=union_bbox([b.bbox for b in blocks]), panel=panel))


def _rules(bld: _Builder) -> None:
    for head in [b for b in bld.pool() if _HEADS["nutrition_facts"].search(b.text)]:
        region = [b for b in region_below(head, bld.pool()) if b.id in bld.free]
        bld.add([b for b in region if _SERVING.search(b.text)], "servings")
        bld.add([b for b in region if b.id in bld.free], "nutrition_facts")
    for etype in ("ingredients", "allergen_statement", "storage_instructions", "manufacturer_address", "claim"):
        for head in [b for b in bld.pool() if _HEADS[etype].search(b.text)]:
            if head.id in bld.free:
                bld.add(_paragraph(head, bld.pool()), etype)
    for seed in bld.pool():
        if seed.id in bld.free and _ENERGY.search(seed.text):
            bld.add(cluster_near(seed, bld.pool()), "nutrition_facts", "Front-of-pack nutrition icons")
    for b in bld.pool():
        if b.id in bld.free and len(b.text) <= 40 and _WEIGHT.search(b.text) and "%" not in b.text:
            bld.add([b], "net_weight")
    for b in bld.pool():
        if b.id in bld.free and _WEB.search(b.text):
            bld.add([b], "website_social")
    for seed in bld.pool():
        if seed.id not in bld.free or not _CLAIM.search(seed.text):
            continue
        group = cluster_near(seed, bld.pool(), gap=6) if len(seed.text) <= 15 else [seed]
        bld.add([b for b in group if abs(b.size - seed.size) <= 0.25 * max(seed.size, 1)] or [seed], "claim")


def _llm_labels(blocks: list[TextBlock]) -> list[BlockLabel]:
    if get_settings().mock_ai:
        return mocks.mock_block_labels(blocks)
    listing = "\n".join(f"{b.id} | {b.panel or '-'} | {b.size:g} | {b.text}" for b in blocks)
    try:
        return call_json(load_prompt("element_labeler"), f"BLOCKS:\n{listing}", list[BlockLabel])
    except LLMError as exc:
        log.warning("element labeller LLM unavailable (%s); using layout heuristics", exc)
        return mocks.mock_block_labels(blocks)


def label_elements(artwork: ArtworkModel) -> list[ArtworkElement]:
    """Group blocks into semantic elements; every element keeps its block_ids.
    Each block belongs to at most one element. Empty artwork → existing graphic elements."""
    if not isinstance(artwork, ArtworkModel):
        raise TypeError("artwork must be an ArtworkModel")
    bld = _Builder(artwork)
    _rules(bld)
    rest = sorted(bld.pool(), key=lambda b: (b.bbox.page, b.bbox.y0, b.bbox.x0))
    if rest:
        for lab in _llm_labels(rest):
            blocks = [bld.free[i] for i in lab.block_ids if i in bld.free]
            if blocks:
                bld.add(blocks, lab.element_type, LABELS.get(lab.element_type) or lab.label)
        for b in bld.pool():                         # anything the LLM skipped
            bld.add([b], "other")
    return bld.elements
