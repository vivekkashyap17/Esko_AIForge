"""Read the carton structure from a page: fold (crease) lines, guide labels and
graphic-only elements (barcode layers). Generic: relies on common packaging layer
names (Crease / Fold, Dimensions, UPC / EAN / Barcode), never on sample content.

Example:
    >>> dl = read_dieline(page)
    >>> dl.v_folds, dl.h_folds
    ([45.9, 442.7, 669.5, 1066.3], [400.6, 854.1])
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

FOLD_LAYER = re.compile(r"crease|fold", re.I)
BARCODE_LAYER = re.compile(r"\bupc\b|\bean\b|barcode|gtin|\bqr\b", re.I)


@dataclass
class Dieline:
    width: float
    height: float
    v_folds: list[float] = field(default_factory=list)   # x of vertical fold lines
    h_folds: list[float] = field(default_factory=list)   # y of horizontal fold lines
    labels: list[tuple[str, float, float]] = field(default_factory=list)  # guide text + centre
    graphics: list[tuple[str, tuple[float, float, float, float], str]] = field(default_factory=list)
    # (kind, bbox, layer name), e.g. ("barcode", (76, 791, 167, 834), "UPC A")


def _cluster(values: list[tuple[float, float]], total: float, min_share: float, tol: float = 1.5) -> list[float]:
    """values = (position, segment length). Keep positions whose summed length ≥ share of total."""
    groups: list[list[tuple[float, float]]] = []
    for pos, length in sorted(values):
        if groups and pos - groups[-1][-1][0] <= tol:
            groups[-1].append((pos, length))
        else:
            groups.append([(pos, length)])
    out = []
    for g in groups:
        if sum(l for _, l in g) >= min_share * total:
            out.append(round(sum(p for p, _ in g) / len(g), 1))
    return out


def read_dieline(page, technical_lines=None) -> Dieline:
    """technical_lines: guide text runs from textlines.build_lines (optional)."""
    w, h = page.rect.width, page.rect.height
    vs, hs, graphics = [], [], {}
    for d in page.get_drawings():
        layer = d.get("layer") or ""
        if FOLD_LAYER.search(layer):
            for it in d["items"]:
                if it[0] != "l":
                    continue
                a, b = it[1], it[2]
                if abs(a.x - b.x) < 0.5 and abs(a.y - b.y) > 5:
                    vs.append((a.x, abs(a.y - b.y)))
                elif abs(a.y - b.y) < 0.5 and abs(a.x - b.x) > 5:
                    hs.append((a.y, abs(a.x - b.x)))
        elif BARCODE_LAYER.search(layer):
            r = d["rect"]
            box = graphics.get(layer)
            graphics[layer] = (r.x0, r.y0, r.x1, r.y1) if box is None else (
                min(box[0], r.x0), min(box[1], r.y0), max(box[2], r.x1), max(box[3], r.y1))
    labels = [(ln.text, *ln.center) for ln in (technical_lines or [])]
    return Dieline(width=w, height=h,
                   v_folds=_cluster(vs, h, 0.3), h_folds=_cluster(hs, w, 0.5), labels=labels,
                   graphics=[("barcode", box, layer) for layer, box in graphics.items()
                             if box[2] > box[0] and box[3] > box[1]])
