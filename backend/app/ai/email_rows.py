"""Explicit brief rows for what the email asks (pipeline step 2: email → BriefRow).

Not in ARCHITECTURE §6 (extra helper for Rahul's pipeline). One row per located occurrence,
`source_type="email"`. Values come only from the email, the artwork and rules/ maths:
- net weight → current format mirrored with `rules.units.format_like`
- ingredients → the exact list item ("Vegetable Oil (Rapeseed and Sunflower in varying
  proportions)", "Honey (1%)") → the new ingredient in the same casing. A declared % is
  NOT carried over (it is asked instead).
- copy → new copy, "[REMOVE]", or None (needs input) + text-fit note
- barcode leave_empty → empty placeholder; add → current text + the new text
Unlocated changes give a row with current_value=None (the question generator asks).

Example:
    >>> [(r.current_value, r.new_value) for r in build_email_rows(changes, art)][:2]
    [('480g', '600g'), ('Vegetable Oil (Rapeseed and Sunflower in varying proportions)', 'Sunflower Oil')]
"""
from __future__ import annotations

import re

from ..parsing.panels import describe_location
from ..parsing.search import find_occurrences, normalize
from ..rules.text_fit import fit_check
from ..rules.units import format_like, parse_net_weight_g
from ..schemas import ArtworkElement, ArtworkModel, BriefRow, ChangeRequest, Evidence
from .locator import elements_of, locate
from .textutil import has_word

PLACEHOLDER = "[EMPTY PLACEHOLDER] barcode pending – keep size and quiet zone"
_PCT = re.compile(r"\(\s*\d+(?:[.,]\d+)?\s*%\s*\)")


def split_items(text: str) -> list[str]:
    """Top-level comma/period separated items of an ingredients list (keeps (…) together)."""
    body = re.sub(r"^\s*ingredients?\s*[:\-]\s*", "", text, flags=re.I)
    items, depth, cur = [], 0, ""
    for ch in body:
        depth += ch in "([" and 1 or (-1 if ch in ")]" else 0)
        if ch in ",." and depth <= 0 and not re.search(r"\d$", cur):
            items.append(cur.strip())
            cur = ""
        else:
            cur += ch
    items.append(cur.strip())
    return [i for i in items if i]


def _same_case(new: str, like: str) -> str:
    letters = re.sub(r"[^A-Za-z]", "", like)
    if letters.isupper():
        return new.upper()
    if letters[:1].isupper():
        return " ".join(w[:1].upper() + w[1:] for w in new.split())
    return new


def _ingredient_item(ch: ChangeRequest, art: ArtworkModel, el: ArtworkElement) -> ArtworkElement | None:
    """The single ingredient item that mentions the target word, with its own bbox."""
    full = next((e for e in elements_of(art) if e.id == el.id and e.element_type == "ingredients"), None)
    word = ch.old_value or ch.target_hint
    for item in split_items(full.text if full else el.text):
        if has_word(item, word):
            hit = next(iter(find_occurrences(art, item)), None)
            box = hit.bbox if hit else el.bbox
            ids = hit.id.split("+") if hit else el.block_ids
            return el.model_copy(update={"text": item, "bbox": box, "block_ids": ids})
    return None


def _new_ingredient(ch: ChangeRequest, item: str) -> str | None:
    if not ch.new_value:
        return None
    base = _PCT.sub("", item).strip()
    return _same_case(ch.new_value.strip(), base)


def _row(ch: ChangeRequest, art: ArtworkModel, n: int, el: ArtworkElement | None, new: str | None,
         reason: str, extra: list[Evidence] | None = None, current: str | None = None) -> BriefRow:
    page = art.pages[0] if art.pages else None
    loc = (describe_location(el.bbox, art.panels, page.width if page else None, page.height if page else None)
           if el else "Not found on artwork")
    ev = [Evidence(kind="email", text=ch.email_quote, ref=f"email line {ch.email_line}")]
    if el:
        ev.append(Evidence(kind="artwork", text=el.text or el.label, ref="+".join(el.block_ids) or el.id, bbox=el.bbox))
    label = (el.label if el else ch.element_type.replace("_", " ").capitalize())
    return BriefRow(id=f"R{n}", element=label, element_type=el.element_type if el else ch.element_type,
                    current_value=current if current is not None else (el.text if el else None),
                    new_value=new, location_text=loc, bboxes=[el.bbox] if el else [], reason=reason,
                    source_type="email", source_ref=f"Email line {ch.email_line}", evidence=ev + (extra or []),
                    confidence=0.95 if el else 0.5, verified_on_artwork=el is not None,
                    needs_input=new is None, related_change_id=ch.id)


def _rows_for(ch: ChangeRequest, art: ArtworkModel, start: int) -> list[BriefRow]:
    found = locate(ch, art)
    rows: list[BriefRow] = []
    if not found:
        return [_row(ch, art, start, None, ch.new_value, f"Email asks for this ({ch.id}), but it was not "
                                                          "found on the artwork")]
    for el in found:
        n = start + len(rows)
        if ch.element_type == "net_weight":
            new_g, old_g = parse_net_weight_g(ch.new_value), parse_net_weight_g(ch.old_value)
            new = format_like(new_g, el.text, old_g) if new_g else None
            rows.append(_row(ch, art, n, el, new, f"Email: net weight changes ({ch.id}); current format mirrored"))
        elif ch.element_type == "ingredients":
            item = _ingredient_item(ch, art, el)
            if item is None:
                continue
            new = _new_ingredient(ch, item.text)
            note = (" The declared percentage must be confirmed." if _PCT.search(item.text) else "")
            rows.append(_row(ch, art, n, item, new, f"Email: recipe change ({ch.id}).{note}"))
        elif ch.element_type == "barcode":
            new = ch.new_value if ch.action != "leave_empty" and ch.new_value else PLACEHOLDER
            cur = el.text or "[barcode graphic]"
            rows.append(_row(ch, art, n, el, new, f"Email: barcode to be {'left empty' if new == PLACEHOLDER else 'replaced'}"
                             f" ({ch.id}). Not print-ready until the final barcode is supplied", current=cur))
        elif ch.action == "add":
            el = next((e for e in elements_of(art) if e.id == el.id), el)      # the whole element
            new =f"{el.text.rstrip()} {ch.new_value.strip()}" if ch.new_value else None
            rows.append(_row(ch, art, n, el, new, f"Email asks to add text here ({ch.id})"))
        else:
            new = ch.new_value or ("[REMOVE]" if ch.action == "remove" else None)
            extra = []
            if new and new != "[REMOVE]":
                size = next((b.size for b in art.blocks if b.id in el.block_ids), 10) or 10
                extra.append(Evidence(kind="rule", text=fit_check(el.text, new, el.bbox, size)["note"], ref="rule:text_fit"))
            why = "new copy not given yet" if new is None else ""
            rows.append(_row(ch, art, n, el, new, f"Email asks to {ch.action} this text ({ch.id})"
                             + (f"; {why}" if why else ""), extra))
    return rows


def build_email_rows(changes: list[ChangeRequest], artwork: ArtworkModel) -> list[BriefRow]:
    """Explicit rows for every change (ids R1…; pipeline.merge_rows renumbers)."""
    rows: list[BriefRow] = []
    for ch in changes:
        rows += _rows_for(ch, artwork, len(rows) + 1)
    seen, out = set(), []
    for r in rows:                                  # one row per (change, current text)
        key = (r.related_change_id, normalize(r.current_value or ""))
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out
