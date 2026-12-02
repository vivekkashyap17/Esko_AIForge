"""Fuzzy text search over artwork blocks, including matches that wrap over lines.

Normalisation: case, curly/straight quotes, dashes, '&' == 'and', '480 g' == '480g',
whitespace. Numbers must match exactly ("480 g" never matches "180g").
A match spanning several lines comes back as ONE merged TextBlock whose id joins
the line ids with '+' (e.g. "B0_17+B0_19+B0_21"); `block_ids(tb)` splits it.

Example:
    >>> [b.text for b in find_occurrences(art, "480 G")]
    ['480g']
    >>> find_occurrences(art, "Start tapping, swishing & shaking your tail fins")[0].id
    'B0_17+B0_19+B0_21'
"""
from __future__ import annotations

import re
import unicodedata

from rapidfuzz import fuzz

from ..schemas import ArtworkModel, BBox, TextBlock

MAX_LINES = 8
_QUOTES = str.maketrans({"‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'", "`": "'",
                         "“": '"', "”": '"', "„": '"', "‟": '"', "″": '"',
                         "–": "-", "—": "-", "‐": "-", "‑": "-", " ": " "})
_UNIT_GAP = re.compile(r"(\d)\s+(?=(?:kg|mg|g|oz|lbs?|ml|cl|l|kcal|kj|mcg)\b|%)")
_NUM = re.compile(r"\d+(?:[.,]\d+)?")


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "").translate(_QUOTES).lower()
    t = re.sub(r"\s*&\s*", " and ", t)
    t = _UNIT_GAP.sub(r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def _numbers(t: str) -> list[str]:
    return [n.replace(",", ".") for n in _NUM.findall(t)]


def score(query: str, candidate: str) -> int:
    """0–100 similarity of a normalised query inside a normalised candidate."""
    if not query or not candidate:
        return 0
    cand_nums = _numbers(candidate)
    if any(n not in cand_nums for n in _numbers(query)):
        return 0
    if len(query) <= 4 and re.fullmatch(r"[a-z]+", query):        # short words: whole-word only
        return 100 if re.search(rf"\b{re.escape(query)}\b", candidate) else 0
    if len(candidate) >= len(query):
        return int(round(fuzz.partial_ratio(query, candidate)))
    return int(round(fuzz.ratio(query, candidate)))


def _next_lines(blocks: list[TextBlock]) -> dict[str, TextBlock]:
    """For each block, the line directly below it in the same paragraph (if any)."""
    nxt = {}
    for b in blocks:
        bc = (b.bbox.y0 + b.bbox.y1) / 2
        best, best_d = None, None
        for c in blocks:
            if c is b or c.bbox.page != b.bbox.page or (b.panel and c.panel and b.panel != c.panel):
                continue
            size = max(b.size, c.size) or 10
            if not (0.6 <= (c.size or 1) / (b.size or 1) <= 1.67):
                continue
            d = (c.bbox.y0 + c.bbox.y1) / 2 - bc
            overlap = min(b.bbox.x1, c.bbox.x1) - max(b.bbox.x0, c.bbox.x0)
            narrow = min(b.bbox.x1 - b.bbox.x0, c.bbox.x1 - c.bbox.x0)
            if 0.3 * size < d <= 1.9 * size and overlap >= 0.3 * narrow and (best_d is None or d < best_d):
                best, best_d = c, d
        if best is not None:
            nxt[b.id] = best
    return nxt


def merge_blocks(blocks: list[TextBlock]) -> TextBlock:
    if len(blocks) == 1:
        return blocks[0]
    f = blocks[0]
    return TextBlock(id="+".join(b.id for b in blocks), text=" ".join(b.text for b in blocks),
                     bbox=BBox(page=f.bbox.page, x0=min(b.bbox.x0 for b in blocks),
                               y0=min(b.bbox.y0 for b in blocks), x1=max(b.bbox.x1 for b in blocks),
                               y1=max(b.bbox.y1 for b in blocks)),
                     font=f.font, size=max(b.size for b in blocks), color=f.color, panel=f.panel)


def block_ids(block: TextBlock) -> list[str]:
    return block.id.split("+")


def _candidates(artwork: ArtworkModel, qlen: int):
    """Yield (list_of_blocks) windows: every line, plus the lines that follow it."""
    nxt = _next_lines(artwork.blocks)
    for b in artwork.blocks:
        window, length = [b], len(normalize(b.text))
        need = qlen + length          # the match may start at the very end of the first line
        yield list(window)
        while length < need and len(window) < MAX_LINES and window[-1].id in nxt:
            n = nxt[window[-1].id]
            if n in window:
                break
            window.append(n)
            length += len(normalize(n.text)) + 1
            yield list(window)


def _scored(artwork: ArtworkModel, query: str):
    q = normalize(query)
    for window in _candidates(artwork, len(q)):
        yield score(q, normalize(" ".join(b.text for b in window))), window


def find_occurrences(artwork: ArtworkModel, query: str, threshold: int = 88) -> list[TextBlock]:
    """Every place the query appears (fuzzy, case-insensitive), best first. Overlapping
    windows are collapsed to the shortest best one. Empty query → []."""
    if not isinstance(query, str):
        raise TypeError("query must be a string")
    if not normalize(query):
        return []
    hits = [(s, w) for s, w in _scored(artwork, query) if s >= threshold]
    hits.sort(key=lambda h: (-h[0], len(h[1]), h[1][0].bbox.page, h[1][0].bbox.y0, h[1][0].bbox.x0))
    taken: set[str] = set()
    out = []
    for _, window in hits:
        ids = {b.id for b in window}
        if ids & taken:
            continue
        taken |= ids
        out.append(merge_blocks(window))
    return out


def best_match(artwork: ArtworkModel, text: str) -> tuple[TextBlock | None, int]:
    """Best-scoring block/window for `text`, with its score (0 if nothing at all)."""
    if not isinstance(text, str) or not normalize(text):
        return None, 0
    best, best_s = None, 0
    for s, window in _scored(artwork, text):
        if s > best_s or (s == best_s and best is not None and len(window) < len(block_ids(best))):
            best, best_s = merge_blocks(window), s
    return best, best_s
