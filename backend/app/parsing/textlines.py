"""Turn PyMuPDF text-trace spans into clean, line-level text runs.

Handles the traps of real packaging PDFs (all generic, nothing sample-specific):
- text on technical layers (dieline dimensions, cut/crease, guides) is dropped;
- text fully covered by a later opaque rectangle (hidden tables) is dropped;
- invisible text (render mode 3) is dropped;
- stroke/fill duplicates and repeated copies are de-duplicated;
- one span holding several visual lines is split at baseline jumps;
- justified words on one baseline are joined into one line;
- arc text (one glyph per span along a curve) is chained back into words.

Example:
    >>> lines = build_lines(page)          # page: pymupdf.Page
    >>> lines[0].text, lines[0].bbox
    ('HIGH-GRAIN', (900.2, 186.8, 1050.2, 203.8))
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from statistics import median

TECHNICAL_LAYER = re.compile(
    r"dimension|die[\s_-]?line|\bdie\b|\bcut\b|crease|fold|glue|bleed|guide|technical|"
    r"3d assist|registration|\bslug\b|measure", re.I)


def is_technical_layer(name: str | None) -> bool:
    return bool(name) and bool(TECHNICAL_LAYER.search(name))


@dataclass
class Run:
    text: str
    bbox: tuple[float, float, float, float]
    size: float
    font: str
    color: str
    order: int                      # position in the content stream (for arc chaining)
    dir: tuple[float, float] = (1.0, 0.0)
    layer: str | None = None
    parts: list["Run"] = field(default_factory=list, repr=False)

    @property
    def center(self) -> tuple[float, float]:
        return ((self.bbox[0] + self.bbox[2]) / 2, (self.bbox[1] + self.bbox[3]) / 2)

    @property
    def baseline(self) -> float:    # coordinate perpendicular to the writing direction
        dx, dy = self.dir
        cx, cy = self.center
        return -dy * cx + dx * cy

    @property
    def along(self) -> float:
        dx, dy = self.dir
        return self.bbox[0] * dx + self.bbox[1] * dy if dx >= 0 else self.bbox[2] * dx + self.bbox[1] * dy


def color_hex(color, colorspace: int | None = None) -> str:
    """Trace colour (gray / RGB / CMYK tuple in 0..1) → '#RRGGBB'."""
    c = tuple(color or ())
    if len(c) == 1:
        rgb = (c[0],) * 3
    elif len(c) == 3:
        rgb = c
    elif len(c) == 4:
        k = c[3]
        rgb = tuple((1 - v) * (1 - k) for v in c[:3])
    else:
        rgb = (0, 0, 0)
    return "#" + "".join(f"{max(0, min(255, round(v * 255))):02X}" for v in rgb)


def _union(boxes) -> tuple[float, float, float, float]:
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def _covers(outer, inner, pad: float = 0.5) -> bool:
    return (outer[0] - pad <= inner[0] and outer[1] - pad <= inner[1]
            and outer[2] + pad >= inner[2] and outer[3] + pad >= inner[3])


def opaque_covers(page) -> list[tuple[int, tuple]]:
    """(seqno, rect) of every opaque filled rectangle, used to find hidden text."""
    out = []
    for d in page.get_drawings():
        items = d.get("items") or []
        if d.get("fill") is None or (d.get("fill_opacity") or 0) < 0.99:
            continue
        if len(items) == 1 and items[0][0] in ("re", "qu") and not is_technical_layer(d.get("layer")):
            r = d["rect"]
            out.append((d["seqno"], (r.x0, r.y0, r.x1, r.y1)))
    return out


def _split_span(span: dict, order: int) -> list[Run]:
    """One trace span → runs; a new run starts at a baseline jump or a big gap."""
    size = float(span["size"]) or 1.0
    dx, dy = span.get("dir", (1.0, 0.0))
    color = color_hex(span.get("color"))
    font = span.get("font", "")
    runs, cur, prev = [], [], None
    for ch in span["chars"]:
        uni, _, origin, bbox = ch[0], ch[1], ch[2], ch[3]
        b = -dy * origin[0] + dx * origin[1]
        a = dx * origin[0] + dy * origin[1]
        if prev is not None:
            pb, pa, pw = prev
            if abs(b - pb) > 0.35 * size or a < pa - 0.5 * size or a - (pa + pw) > 6 * size:
                runs.append(cur)
                cur = []
        w = abs((bbox[2] - bbox[0]) * dx) + abs((bbox[3] - bbox[1]) * dy)
        cur.append((chr(uni), bbox))
        prev = (b, a, w)
    if cur:
        runs.append(cur)
    out = []
    for chars in runs:
        text = re.sub(r"\s+", " ", "".join(c for c, _ in chars)).strip()
        boxes = [bb for c, bb in chars if not c.isspace() and bb[2] > bb[0]]
        if not text or not boxes:
            continue
        out.append(Run(text=text, bbox=_union(boxes), size=size, font=font, color=color, order=order,
                       dir=(round(dx, 3), round(dy, 3)), layer=span.get("layer")))
    return out


def collect_runs(page) -> tuple[list[Run], list[Run]]:
    """Return (artwork_runs, technical_runs). Technical runs are dieline guide text."""
    covers = opaque_covers(page)
    art, tech, seen = [], [], set()
    for i, span in enumerate(page.get_texttrace()):
        if span.get("type") == 3 or (span.get("opacity") or 0) <= 0.01 or not span.get("chars"):
            continue
        sb = span["bbox"]
        if any(seq > span["seqno"] and _covers(rect, sb) for seq, rect in covers):
            continue                                        # hidden under a later opaque box
        for run in _split_span(span, i):
            key = (run.text, *(round(v) for v in run.bbox))
            if key in seen:                                 # stroke/fill duplicates & copies
                continue
            seen.add(key)
            (tech if is_technical_layer(run.layer) else art).append(run)
    return art, tech


def _merge(group: list[Run]) -> Run:
    group = sorted(group, key=lambda r: r.along)
    text = group[0].text
    for prev, nxt in zip(group, group[1:]):
        gap = nxt.along - (prev.along + abs((prev.bbox[2] - prev.bbox[0]) * prev.dir[0])
                           + abs((prev.bbox[3] - prev.bbox[1]) * prev.dir[1]))
        text += ("" if gap < 0.12 * max(prev.size, nxt.size) else " ") + nxt.text
    first = group[0]
    return Run(text=text, bbox=_union([r.bbox for r in group]), size=max(r.size for r in group),
               font=first.font, color=first.color, order=min(r.order for r in group),
               dir=first.dir, layer=first.layer, parts=group)


def join_lines(runs: list[Run], v_folds: list[float] | None = None, max_gap: float = 6.0) -> list[Run]:
    """Join runs on the same baseline (same direction) into lines.
    Never joins across a vertical fold line (panel edge)."""
    folds = sorted(v_folds or [])
    buckets: dict[tuple, list[Run]] = {}
    for r in runs:
        buckets.setdefault(r.dir, []).append(r)
    out: list[Run] = []
    for direction, items in buckets.items():
        items.sort(key=lambda r: r.baseline)
        clusters: list[list[Run]] = []
        for r in items:                       # same baseline (relative to the cluster's first run)
            if clusters and r.baseline - clusters[-1][0].baseline <= 0.45 * min(r.size, clusters[-1][0].size):
                clusters[-1].append(r)
            else:
                clusters.append([r])
        for cl in clusters:
            cl.sort(key=lambda r: r.along)
            group = [cl[0]]
            for s in cl[1:]:
                last = group[-1]
                lo, hi = sorted((s.size, last.size))
                same_size = hi - lo <= 0.25 * hi
                ok = same_size or hi <= 1.6 * lo          # mixed sizes ("46" + "kcal") only if close
                if ok and direction == (1.0, 0.0):
                    gap = s.bbox[0] - last.bbox[2]
                    limit = max_gap * hi if same_size else 1.5 * lo
                    ok = (-0.5 * lo <= gap <= limit
                          and not any(last.bbox[2] <= f <= s.bbox[0] for f in folds))
                elif ok:
                    ok = math.dist(last.center, s.center) <= max_gap * max(s.size, last.size)
                if ok:
                    group.append(s)
                else:
                    out.append(_merge(group) if len(group) > 1 else group[0])
                    group = [s]
            out.append(_merge(group) if len(group) > 1 else group[0])
    return out


def chain_arcs(lines: list[Run], max_step: float = 2.2) -> list[Run]:
    """Chain consecutive 1–2 glyph runs (arc text) back into words, in stream order."""
    lines = sorted(lines, key=lambda r: (r.order, r.along))
    out, chain = [], []

    def flush():
        if len(chain) >= 3:
            steps = [math.dist(a.center, b.center) for a, b in zip(chain, chain[1:])]
            med = median(steps)
            text = chain[0].text
            for st, nxt in zip(steps, chain[1:]):
                text += (" " if st > 1.45 * med else "") + nxt.text
            out.append(Run(text=text, bbox=_union([c.bbox for c in chain]), size=max(c.size for c in chain),
                           font=chain[0].font, color=chain[0].color, order=chain[0].order,
                           dir=chain[0].dir, layer=chain[0].layer, parts=list(chain)))
        else:
            out.extend(chain)
        chain.clear()

    for ln in lines:
        short = len(ln.text.replace(" ", "")) <= 2
        if short and chain:
            last = chain[-1]
            if (ln.font == last.font and abs(ln.size - last.size) < 0.1 * last.size
                    and math.dist(ln.center, last.center) < max_step * last.size):
                chain.append(ln)
                continue
        flush()
        if short:
            chain.append(ln)
        else:
            out.append(ln)
    flush()
    return out


def build_lines(page, v_folds: list[float] | None = None) -> tuple[list[Run], list[Run]]:
    """Full pipeline for one page → (artwork lines, technical lines)."""
    art, tech = collect_runs(page)
    lines = chain_arcs(join_lines(art, v_folds))
    seen, uniq = set(), []
    for ln in lines:
        key = (ln.text, *(round(v) for v in ln.bbox))
        if key not in seen:
            seen.add(key)
            uniq.append(ln)
    return uniq, join_lines(tech)
