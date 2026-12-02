"""Offline fixtures used when MOCK_AI=1 (and as a safe fallback in tests). No LLM calls.

They are deterministic and generic: text patterns and layout, never product names.
- `mock_changes(email)`      pattern-based change extraction ("from 480 g to 600 g",
                             "the X is now Y", "replacing the X with Y", remove the line "…",
                             barcode … leave empty, add "…" to the allergen statement)
- `mock_block_labels(blocks)` layout heuristics for blocks the regex rules did not label
- `mock_impacts`, `mock_image_hits`, `mock_element_pick`, `mock_extra_questions`

Example:
    >>> [c.element_type for c in mock_changes(open("samples/email.txt").read())]
    ['net_weight', 'ingredients', 'ingredients', 'tagline', 'barcode']
"""
from __future__ import annotations

import re

from ..parsing.regions import cluster_near
from ..schemas import ArtworkElement, ChangeRequest, TextBlock
from .llm_models import BlockLabel, ElementPick, ExtraQuestion, ImageHit, ImpactItem, RawChange
from .textutil import has_word, split_sentences

_Q = "[\"“”]"
_W = r"\d+(?:[.,]\d+)?\s*(?:kg|g|oz|lbs?)\b"
_WEIGHT_MOVE = re.compile(rf"\bfrom\s+({_W})\s+to\s+({_W})", re.I)
_IS_NOW = re.compile(r"\bthe\s+([a-z][a-z ]{0,30}?)\s+is\s+now\s+([a-z][a-z ]{0,40}?)(?:\s+only)?"
                     r"(?=\s*(?:[,.;:]|$|\band\b))", re.I)
_REPLACING = re.compile(r"\breplac(?:e|es|ing)\s+(?:the\s+)?([a-z][a-z ]{0,30}?)\s+with\s+([a-z][a-z ]{0,40}?)"
                        r"(?=\s*(?:[,.;:]|$|\band\b))", re.I)
_REMOVE_LINE = re.compile(rf"\bremove\s+(?:the\s+)?(line|text|copy|claim|tagline|sentence)\s+{_Q}([^\"“”]+){_Q}", re.I)
_NEW_COPY = re.compile(rf"\b(?:with|by)\s+(?:a\s+|the\s+)?(?:new\s+)?(?:copy|line|text|tagline)?\s*{_Q}([^\"“”]+){_Q}", re.I)
_ADD_ALLERGEN = re.compile(rf"\badd\s+{_Q}([^\"“”]+){_Q}\s+to\s+the\s+allergen", re.I)
_RECIPE = re.compile(r"\b(recipe|ingredient|formula|formulation)", re.I)
_BARCODE = re.compile(r"\b(barcode|upc|gtin|ean)\b", re.I)
_EMPTY = re.compile(r"\b(leave|keep)\b.*\b(empty|blank)\b|\b(empty|blank)\b\s+for now", re.I)
_DIGITS = re.compile(r"\b\d(?:[\s-]?\d){10,13}\b")


def _sentence_changes(sent: str, line: int) -> list[RawChange]:
    out: list[RawChange] = []
    m = _WEIGHT_MOVE.search(sent)
    if m:
        out.append(RawChange(element_type="net_weight", action="replace", target_hint=m.group(1),
                             old_value=m.group(1), new_value=m.group(2), email_quote=m.group(0), email_line=line))
    if _RECIPE.search(sent):
        for rx, action in ((_IS_NOW, "update"), (_REPLACING, "replace")):
            for m in rx.finditer(sent):
                old, new = m.group(1).strip(), m.group(2).strip()
                if old.lower() in ("it", "this", "that", "recipe"):
                    continue
                out.append(RawChange(element_type="ingredients", action=action, target_hint=old,
                                     old_value=old if action == "replace" else None, new_value=new,
                                     email_quote=m.group(0), email_line=line))
    m = _REMOVE_LINE.search(sent)
    if m:
        new = _NEW_COPY.search(sent, m.end())
        replacing = bool(re.search(r"\breplac", sent[m.end():], re.I))
        out.append(RawChange(element_type="marketing_copy" if m.group(1).lower() in ("copy", "text") else
                             ("claim" if m.group(1).lower() == "claim" else "tagline"),
                             action="replace" if (new or replacing) else "remove", target_hint=m.group(2),
                             old_value=m.group(2), new_value=new.group(1) if new else None,
                             email_quote=sent, email_line=line))
    m = _ADD_ALLERGEN.search(sent)
    if m:
        out.append(RawChange(element_type="allergen_statement", action="add", target_hint="allergen",
                             new_value=m.group(1), email_quote=sent, email_line=line))
    if _BARCODE.search(sent):
        digits = _DIGITS.search(sent)
        if _EMPTY.search(sent):
            out.append(RawChange(element_type="barcode", action="leave_empty", target_hint="barcode",
                                 email_quote=sent, email_line=line))
        elif digits:
            out.append(RawChange(element_type="barcode", action="replace", target_hint="barcode",
                                 new_value=digits.group(0), email_quote=sent, email_line=line))
    if len(out) == 1:                      # one change → quote the whole sentence
        out[0].email_quote = sent
    return out


def mock_changes(email_text: str) -> list[ChangeRequest]:
    raws = [rc for i, s in enumerate(split_sentences(email_text), 1) for rc in _sentence_changes(s, i)]
    return [ChangeRequest(id=f"C{i}", **rc.model_dump()) for i, rc in enumerate(raws, 1)]


# ---------- labels for blocks the regex rules did not cover ----------
def mock_block_labels(blocks: list[TextBlock]) -> list[BlockLabel]:
    """Group leftover blocks by proximity; big type → product name, a sentence-like group
    in mid-size type → tagline/marketing copy, the rest → other."""
    left, out = list(blocks), []
    while left:
        seed = left.pop(0)
        group = [b for b in cluster_near(seed, left + [seed], gap=6, max_chars=40)
                 if abs(b.size - seed.size) <= 0.25 * max(seed.size, 1)]
        if seed not in group:
            group.append(seed)
        left = [b for b in left if b not in group]
        group.sort(key=lambda b: (b.bbox.y0, b.bbox.x0))
        text = " ".join(b.text for b in group)
        size = max(b.size for b in group)
        if size >= 14 and len(text) <= 40:
            etype, label = "product_name", "Product name"
        elif len(group) > 1 and len(text.split()) >= 4 and 9 <= size < 20:
            etype, label = ("tagline", "Tagline") if text.rstrip().endswith(("!", ".")) else ("marketing_copy", "Marketing copy")
        else:
            etype, label = "other", "Text"
        out.append(BlockLabel(block_ids=[b.id for b in group], element_type=etype, label=label))
    return out


# ---------- other fixtures ----------
_SUGARY = re.compile(r"\b(syrup|sugar|honey|nectar|molasses|dextrose|glucose)\b", re.I)


def mock_impacts(changes: list[ChangeRequest], elements: list[ArtworkElement]) -> list[ImpactItem]:
    """Elements (claims / copy / images) that mention a replaced ingredient, and
    'no added sugar' style claims when a sugary ingredient comes in."""
    out = []
    for ch in changes:
        if ch.element_type != "ingredients":
            continue
        old = ch.old_value or ch.target_hint
        for el in elements:
            if el.element_type in ("ingredients", "nutrition_facts", "servings", "barcode"):
                continue
            if old and has_word(el.text or el.label, old):
                out.append(ImpactItem(element_id=el.id, change_id=ch.id, confidence=0.7,
                                      reason=f"Mentions '{old}', which {ch.id} removes from the recipe"))
            elif ch.new_value and _SUGARY.search(ch.new_value) and re.search(r"no added sugar", el.text, re.I):
                out.append(ImpactItem(element_id=el.id, change_id=ch.id, confidence=0.6,
                                      reason=f"{ch.id} adds '{ch.new_value}', which counts as an added sugar; "
                                             "this claim may no longer be allowed"))
    return out


def mock_image_hits(keywords: list[str]) -> list[ImageHit]:
    return []


def mock_element_pick() -> ElementPick:
    return ElementPick(element_ids=[])


def mock_extra_questions() -> list[ExtraQuestion]:
    return []
