"""Geometry helpers that group text blocks into regions (used by the rules).

Example:
    >>> head = next(b for b in art.blocks if b.text == "Nutrition Facts")
    >>> [b.text for b in region_below(head, art.blocks)][:3]
    ['Nutrition Facts', '8 servings per container', 'Serving size 85']
"""
from __future__ import annotations

from ..schemas import BBox, TextBlock


def union_bbox(boxes: list[BBox]) -> BBox:
    return BBox(page=boxes[0].page, x0=min(b.x0 for b in boxes), y0=min(b.y0 for b in boxes),
                x1=max(b.x1 for b in boxes), y1=max(b.y1 for b in boxes))


def region_below(head: TextBlock, blocks: list[TextBlock], max_gap: float = 2.5) -> list[TextBlock]:
    """The heading plus the blocks under it in the same panel/column, until a vertical
    gap larger than `max_gap` × font size (e.g. a whole Nutrition Facts panel)."""
    cands = [b for b in blocks if b.bbox.page == head.bbox.page and b.panel == head.panel
             and b.bbox.y0 >= head.bbox.y0 - 1
             and min(b.bbox.x1, head.bbox.x1) - max(b.bbox.x0, head.bbox.x0) >= 0.5 * (b.bbox.x1 - b.bbox.x0)]
    cands.sort(key=lambda b: b.bbox.y0)
    region, bottom = [], head.bbox.y1
    for b in cands:
        if region and b.bbox.y0 - bottom > max_gap * max(b.size, 4):
            break
        region.append(b)
        bottom = max(bottom, b.bbox.y1)
    return region


def cluster_near(seed: TextBlock, blocks: list[TextBlock], gap: float = 12,
                 max_chars: int = 15) -> list[TextBlock]:
    """Seed plus every short block reachable through gaps ≤ `gap` pt (e.g. a row of
    front-of-pack nutrition icons)."""
    group = [seed]
    changed = True
    while changed:
        changed = False
        for b in blocks:
            if b in group or b.bbox.page != seed.bbox.page or len(b.text) > max_chars or b.size > 1.8 * seed.size:
                continue
            if any(b.bbox.x0 - g.bbox.x1 <= gap and g.bbox.x0 - b.bbox.x1 <= gap and
                   b.bbox.y0 - g.bbox.y1 <= gap and g.bbox.y0 - b.bbox.y1 <= gap for g in group):
                group.append(b)
                changed = True
    return group
