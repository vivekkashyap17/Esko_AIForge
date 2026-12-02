"""Vision imagery check (W8): pictures related to removed ingredients (honey drip, dipper,
bee …). One vision LLM call over the page PNGs; the model returns boxes as fractions of
the image, converted here to PDF points (72 / RENDER_DPI). MOCK_AI=1 → no hits.

- `imagery_keywords(changes)`   words to look for (removed / replaced ingredients)
- `detect_imagery(paths, kw)`   → ArtworkElement(element_type="image") list, ids V1…
- `image_rows(images, changes, artwork)` → inferred BriefRows (new_value None → ask)

Example:
    >>> detect_imagery(["data/jobs/x/pages/0.png"], ["honey"])
    []
"""
from __future__ import annotations

import re
from pathlib import Path

from ..config import get_settings
from ..parsing.panels import describe_location
from ..schemas import ArtworkElement, ArtworkModel, BBox, BriefRow, ChangeRequest, Evidence
from . import mocks
from .llm_client import call_vision_json, load_prompt
from .llm_models import ImageHit


def imagery_keywords(changes: list[ChangeRequest]) -> list[str]:
    """Removed / replaced ingredient words, e.g. ['honey']."""
    out = []
    for c in changes:
        if c.element_type == "ingredients" and c.action in ("replace", "remove") and (c.old_value or c.target_hint):
            out.append((c.old_value or c.target_hint).strip().lower())
    return list(dict.fromkeys(out))


def _page_of(path: str, index: int) -> int:
    m = re.fullmatch(r"(\d+)", Path(path).stem)
    return int(m.group(1)) if m else index


def detect_imagery(page_images: list[str], keywords: list[str]) -> list[ArtworkElement]:
    if not page_images or not [k for k in keywords if k and k.strip()]:
        return []
    paths = [str(p) for p in page_images]
    for p in paths:
        if not Path(p).exists():
            raise FileNotFoundError(f"page image not found: {p}")
    if get_settings().mock_ai:
        hits = mocks.mock_image_hits(keywords)
    else:
        user = f"KEYWORDS: {', '.join(keywords)}\nImages are pages 0..{len(paths) - 1} in order."
        hits = call_vision_json(load_prompt("vision"), user, paths, list[ImageHit])
    from PIL import Image

    pt_per_px = 72 / (get_settings().render_dpi or 150)
    out = []
    for h in hits:
        if not (0 <= h.page < len(paths)) or h.x1 <= h.x0 or h.y1 <= h.y0:
            continue                                           # invalid box → ignored
        with Image.open(paths[h.page]) as im:
            w, ht = im.size
        box = BBox(page=_page_of(paths[h.page], h.page), x0=h.x0 * w * pt_per_px, y0=h.y0 * ht * pt_per_px,
                   x1=h.x1 * w * pt_per_px, y1=h.y1 * ht * pt_per_px)
        out.append(ArtworkElement(id=f"V{len(out) + 1}", element_type="image",
                                  label=f"{h.label} (image, '{h.keyword}')", text="", bbox=box))
    return out


def image_rows(images: list[ArtworkElement], changes: list[ChangeRequest], artwork: ArtworkModel) -> list[BriefRow]:
    """One inferred row per image hit, linked to the change whose keyword it shows."""
    page = artwork.pages[0] if artwork.pages else None
    rows = []
    for im in images:
        ch = next((c for c in changes if (c.old_value or c.target_hint or "").lower() in im.label.lower()),
                  changes[0] if changes else None)
        if ch is None:
            continue
        rows.append(BriefRow(
            id=f"V{len(rows) + 1}", element=im.label, element_type="image", current_value=f"[image] {im.label}",
            new_value=None, location_text=describe_location(im.bbox, artwork.panels, page.width if page else None,
                                                            page.height if page else None),
            bboxes=[im.bbox], reason=f"Imagery shows an ingredient that {ch.id} removes; replace or remove it",
            source_type="inferred", source_ref=f"Vision check for {ch.id}",
            evidence=[Evidence(kind="vision", text=im.label, ref=im.id, bbox=im.bbox),
                      Evidence(kind="email", text=ch.email_quote, ref=f"email line {ch.email_line}")],
            confidence=0.6, needs_input=True, related_change_id=ch.id))
    return rows
