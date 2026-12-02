"""Panel detection for carton dielines.

Fold lines split the page into columns (vertical folds) and bands (horizontal folds).
The tallest band is the carton body; bands above/below are top/bottom flaps.
Columns are named from guide labels ("Back panel", "Principal Display Panel" …).
Unlabelled columns become "panel_<n>", very narrow ones "glue_flap".
No fold lines → {} (panel=None is allowed; we never guess names).

Example:
    >>> detect_panels(blocks, pages, {0: read_dieline(page)})
    {'back': BBox(page=0, x0=45.9, ...), 'front': ..., 'top_back': ..., ...}
"""
from __future__ import annotations

import re
from statistics import median
from typing import Optional

from ..schemas import BBox, PageInfo, TextBlock
from .dieline import Dieline

_NAMES = [(re.compile(r"principal display|\bpdp\b|\bfront\b", re.I), "front"),
          (re.compile(r"\bback\b|\brear\b", re.I), "back"),
          (re.compile(r"\bleft\b", re.I), "side_left"),
          (re.compile(r"\bright\b", re.I), "side_right"),
          (re.compile(r"\bbottom\b|\bbase\b", re.I), "bottom"),
          (re.compile(r"\btop\b|\blid\b", re.I), "top")]
PANEL_LABELS = {"front": "Front panel", "back": "Back panel", "side_left": "Left side panel",
                "side_right": "Right side panel", "glue_flap": "Glue flap", "top": "Top flap",
                "bottom": "Bottom flap"}


def _label_name(text: str) -> Optional[str]:
    if "panel" not in text.lower() and "pdp" not in text.lower():
        return None
    for rx, name in _NAMES:
        if rx.search(text):
            return name
    return None


def _inside(x: float, y: float, box: tuple) -> bool:
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def _page_panels(page: int, dl: Dieline) -> dict[str, BBox]:
    if not dl.v_folds and not dl.h_folds:
        return {}
    xs = [0.0] + [x for x in dl.v_folds if 0 < x < dl.width] + [dl.width]
    ys = [0.0] + [y for y in dl.h_folds if 0 < y < dl.height] + [dl.height]
    bands = list(zip(ys, ys[1:]))
    body = max(bands, key=lambda b: b[1] - b[0])
    cols = list(zip(xs, xs[1:]))
    med_w = median(b - a for a, b in cols)
    named = [(t, cx, cy, _label_name(t)) for t, cx, cy in dl.labels]
    out: dict[str, BBox] = {}
    col_names: list[Optional[str]] = []
    for i, (x0, x1) in enumerate(cols, 1):
        hits = [n for _, cx, cy, n in named if n and _inside(cx, cy, (x0, body[0], x1, body[1]))]
        name = hits[0] if hits else ("glue_flap" if (x1 - x0) < 0.35 * med_w else f"panel_{i}")
        if name in out:
            name = f"{name}_{i}"
        out[name] = BBox(page=page, x0=x0, y0=body[0], x1=x1, y1=body[1])
        col_names.append(name)
    for y0, y1 in bands:
        if (y0, y1) == body:
            continue
        flap = "top" if y1 <= body[0] else "bottom"
        for (x0, x1), cname in zip(cols, col_names):
            if cname == "glue_flap":
                continue
            key = f"{flap}_{cname}"
            if key in out:                              # several flap bands on one side
                prev = out[key]
                out[key] = BBox(page=page, x0=x0, y0=min(prev.y0, y0), x1=x1, y1=max(prev.y1, y1))
            else:
                out[key] = BBox(page=page, x0=x0, y0=y0, x1=x1, y1=y1)
    return out


def detect_panels(blocks: list[TextBlock], pages: list[PageInfo],
                  dielines: dict[int, Dieline] | None = None) -> dict[str, BBox]:
    """Heuristic panel map. `dielines` (page → Dieline) comes from parsing/dieline.py.
    Pages after the first get a "p<n>_" prefix so names stay unique."""
    out: dict[str, BBox] = {}
    for info in pages:
        dl = (dielines or {}).get(info.page)
        if dl is None:
            continue
        for name, box in _page_panels(info.page, dl).items():
            out[name if info.page == 0 else f"p{info.page}_{name}"] = box
    return out


def panel_of(bbox: BBox, panels: dict[str, BBox]) -> Optional[str]:
    """Name of the panel that contains the bbox centre (None if none)."""
    cx, cy = (bbox.x0 + bbox.x1) / 2, (bbox.y0 + bbox.y1) / 2
    for name, p in panels.items():
        if p.page == bbox.page and p.x0 <= cx <= p.x1 and p.y0 <= cy <= p.y1:
            return name
    return None


def describe_location(bbox: BBox, panels: dict[str, BBox], page_w: float | None = None,
                      page_h: float | None = None) -> str:
    """Human location, e.g. 'Back panel, bottom-left'."""
    name = panel_of(bbox, panels)
    if name:
        p = panels[name]
        base = name.split("_", 1)
        if base[0] in ("top", "bottom") and len(base) == 2:
            label = f"{PANEL_LABELS[base[0]]} ({PANEL_LABELS.get(base[1], base[1]).lower()})"
        else:
            label = PANEL_LABELS.get(name, name.replace("_", " ").capitalize())
        box = (p.x0, p.y0, p.x1, p.y1)
    else:
        label = f"Page {bbox.page + 1}"
        box = (0, 0, page_w or bbox.x1, page_h or bbox.y1)
    cx, cy = (bbox.x0 + bbox.x1) / 2, (bbox.y0 + bbox.y1) / 2
    fx = (cx - box[0]) / max(1e-6, box[2] - box[0])
    fy = (cy - box[1]) / max(1e-6, box[3] - box[1])
    v = "top" if fy < 1 / 3 else ("middle" if fy < 2 / 3 else "bottom")
    h = "left" if fx < 1 / 3 else ("centre" if fx < 2 / 3 else "right")
    pos = "centre" if (v, h) == ("middle", "centre") else (v if h == "centre" else f"{v}-{h}")
    return f"{label}, {pos}"
