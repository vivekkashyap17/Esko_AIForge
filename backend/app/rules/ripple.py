"""Deterministic ripple rules (no LLM). FEATURES.md §3. Generic: driven by element types
and artwork text patterns, never by product names.

Rules:
- net weight change → every weight occurrence (mirrored format) + servings per container
  + 'per container' values + barcode/GTIN check when the email says nothing about it;
- ingredient change → Nutrition Facts values row (needs_input) + front-of-pack energy icons;
- copy replace/remove → one row per occurrence with a text-fit note;
- barcode leave_empty → placeholder row (keeps size + quiet zone; not print-ready).

Unknown values are never guessed: new_value=None + needs_input=True, with the
candidate calculations as evidence so the question can offer them.

Example:
    >>> rows = apply_ripple_rules(changes, artwork, spec=None)
    >>> [(r.element, r.new_value) for r in rows][:1]
    [('Net weight statement (back panel)', '600g')]
"""
from __future__ import annotations

import logging
import re

from ..parsing.panels import describe_location
from ..parsing.regions import cluster_near, region_below, union_bbox as _union
from ..parsing.search import block_ids, find_occurrences, normalize
from ..schemas import ArtworkModel, BBox, BriefRow, ChangeRequest, Evidence, SpecSheet, TextBlock
from .servings import (parse_serving_size_g, parse_servings_count, replace_servings_count,
                       servings_per_container, unitless_serving_size)
from .text_fit import fit_check
from .units import describe_conversion, format_like, format_us_net_weight, parse_net_weight_g

log = logging.getLogger(__name__)
COPY_TYPES = {"tagline", "marketing_copy", "claim", "product_name", "flavor_name",
              "storage_instructions", "website_social", "other"}
LABELS = {"tagline": "Tagline", "marketing_copy": "Marketing copy", "claim": "Claim",
          "product_name": "Product name", "flavor_name": "Flavour name", "other": "Text",
          "storage_instructions": "Storage instructions", "website_social": "Website / social"}
PLACEHOLDER = "[EMPTY PLACEHOLDER] barcode pending – keep size and quiet zone"
_UPC = re.compile(r"^\d(?:[\s-]?\d){10,13}$")
_ENERGY = re.compile(r"\d\s*(kcal|kj)\b")


def _g(v: float) -> str:
    return f"{v:g}"


class _Rows:
    def __init__(self, art: ArtworkModel):
        self.art, self.rows = art, []
        page = art.pages[0] if art.pages else None
        self.wh = (page.width, page.height) if page else (None, None)

    def loc(self, box: BBox | None) -> str:
        return describe_location(box, self.art.panels, *self.wh) if box else "Not found on artwork"

    def where(self, box: BBox) -> str:
        return self.loc(box).split(",")[0].lower()

    def add(self, **kw) -> BriefRow:
        kw.setdefault("location_text", self.loc(kw["bboxes"][0] if kw.get("bboxes") else None))
        if kw.get("new_value") is None:
            kw["needs_input"] = True
        row = BriefRow(id=f"R{len(self.rows) + 1}", **kw)
        self.rows.append(row)
        return row


def _email_ev(ch: ChangeRequest) -> Evidence:
    return Evidence(kind="email", text=ch.email_quote, ref=f"email line {ch.email_line}")


def _art_ev(b: TextBlock) -> Evidence:
    return Evidence(kind="artwork", text=b.text, ref=b.id, bbox=b.bbox)


def _rule(text: str, ref: str) -> Evidence:
    return Evidence(kind="rule", text=text, ref=f"rule:{ref}")


# ---------- net weight ----------
def _weight_hits(ch: ChangeRequest, art: ArtworkModel, old_g: float | None) -> list[TextBlock]:
    queries = [q for q in (ch.old_value, ch.target_hint) if q]
    if old_g:
        queries += [f"{_g(old_g)} g", f"{round(old_g / 28.349523125, 1)} oz"]
    hits: dict[str, TextBlock] = {}
    for q in queries:
        for h in find_occurrences(art, q):
            if parse_net_weight_g(h.text) is not None and not set(block_ids(h)) & {i for k in hits for i in k.split("+")}:
                hits[h.id] = h
    return sorted(hits.values(), key=lambda b: (b.bbox.page, b.bbox.y0, b.bbox.x0))


def _weight_rows(ch, art, rows: _Rows) -> tuple[float | None, float | None]:
    new_g = parse_net_weight_g(ch.new_value)
    old_g = parse_net_weight_g(ch.old_value) or parse_net_weight_g(ch.target_hint)
    hits = _weight_hits(ch, art, old_g)
    if old_g is None and hits:
        old_g = parse_net_weight_g(hits[0].text)
    ref = f"Rule from {ch.id} ({_g(old_g) + ' g' if old_g else '?'} → {_g(new_g) + ' g' if new_g else '?'})"
    for h in hits:
        new_text = format_like(new_g, h.text, old_g) if new_g else None
        if new_text == h.text:
            continue
        ev = [_email_ev(ch), _art_ev(h)]
        if new_g:
            ev.append(_rule(f"{describe_conversion(new_g)}; current format mirrored", "net_weight_mirror"))
            if not re.search(r"\b(oz|lb)", h.text, re.I):
                ev.append(_rule("US labels normally declare net quantity in metric and US units "
                                f"(21 CFR 101.105). Dual form: {format_us_net_weight(new_g, h.text)}",
                                "net_weight_us_dual"))
        rows.add(element=f"Net weight statement ({rows.where(h.bbox)})", element_type="net_weight",
                 current_value=h.text, new_value=new_text, bboxes=[h.bbox],
                 reason=(f"Pack size changes ({ch.id}); every weight statement must show the new weight"
                         if new_g else f"Pack size changes ({ch.id}) but the new weight is not given"),
                 source_type="inferred", source_ref=ref, evidence=ev, confidence=0.95 if new_g else 0.6,
                 related_change_id=ch.id)
    return old_g, new_g


def _near(blocks: list[TextBlock], anchor: TextBlock, pred) -> TextBlock | None:
    cands = [b for b in blocks if b.id != anchor.id and b.bbox.page == anchor.bbox.page
             and b.panel == anchor.panel and pred(b)]
    return min(cands, key=lambda b: abs(b.bbox.y0 - anchor.bbox.y0) + abs(b.bbox.x0 - anchor.bbox.x0), default=None)


def _servings_rows(ch, art, rows: _Rows, old_g, new_g, spec: SpecSheet | None) -> None:
    for blk in art.blocks:
        count = parse_servings_count(blk.text)
        if count is None:
            continue
        size_blk = _near(art.blocks, blk, lambda b: "serving size" in normalize(b.text))
        size_text = size_blk.text if size_blk else ""
        serving_g = parse_serving_size_g(size_text)
        ev = [_art_ev(blk)] + ([_art_ev(size_blk)] if size_blk else [])
        if serving_g is None and spec and spec.fields.get("serving_size"):
            serving_g = parse_serving_size_g("serving size " + spec.fields["serving_size"])
            if serving_g:
                ev.append(Evidence(kind="spec", text=spec.fields["serving_size"], ref="spec:serving_size"))
        new_text, conf = None, 0.6
        if serving_g:
            s = servings_per_container(new_g, serving_g)
            new_text, conf = replace_servings_count(blk.text, s), 0.9
            ev.append(_rule(f"{_g(new_g)} g ÷ {_g(serving_g)} g = {new_g / serving_g:.1f} → FDA rounding '{s}'",
                            "servings_fda_rounding"))
            reason = "Servings per container change with the new net weight"
        else:
            opts = []
            unitless = unitless_serving_size(size_text)
            if unitless:
                opts.append(f"if the serving size '{_g(unitless)}' is grams: {_g(new_g)} ÷ {_g(unitless)} = "
                            f"{new_g / unitless:.1f} → '{servings_per_container(new_g, unitless)}'")
            if old_g:
                opts.append(f"if the serving size stays the same: {_g(count)} × {_g(new_g)}/{_g(old_g)} = "
                            f"{count * new_g / old_g:.1f} → '{servings_per_container(new_g, old_g / count)}'")
            if opts:
                ev.append(_rule("Possible values (confirm): " + "; ".join(opts), "servings_candidates"))
            reason = ("Servings per container change with the new net weight, but the serving size on the "
                      "artwork has no gram value, so the number cannot be computed safely")
        rows.add(element="Servings per container (Nutrition Facts)", element_type="servings",
                 current_value=blk.text, new_value=new_text, bboxes=[blk.bbox], reason=reason,
                 source_type="inferred", source_ref=f"Rule from {ch.id} (net weight change)", evidence=ev,
                 confidence=conf, related_change_id=ch.id)
    for blk in art.blocks:
        t = normalize(blk.text)
        if re.search(r"\bper (container|package|pack)\b", t) and parse_servings_count(blk.text) is None:
            rows.add(element="'Per container' values (Nutrition Facts)", element_type="nutrition_facts",
                     current_value=blk.text, new_value=None, bboxes=[blk.bbox],
                     reason="Per-container amounts scale with the pack size; new values must come from R&D",
                     source_type="inferred", source_ref=f"Rule from {ch.id} (net weight change)",
                     evidence=[_art_ev(blk)], confidence=0.8, related_change_id=ch.id)


# ---------- recipe → nutrition ----------
def _nutrition_rows(recipe: list[ChangeRequest], art, rows: _Rows) -> None:
    ids = ", ".join(c.id for c in recipe)
    ref = f"Rule from {ids} (recipe change)"
    covered: set[str] = set()
    for head in art.blocks:
        if not normalize(head.text).startswith("nutrition facts"):
            continue
        region = region_below(head, art.blocks)
        covered |= {b.id for b in region}
        cal = next((b for b in region if re.search(r"calories|energy", b.text, re.I)), head)
        rows.add(element="Nutrition Facts values (calories, fat, sugars …)", element_type="nutrition_facts",
                 current_value=cal.text, new_value=None, bboxes=[_union([b.bbox for b in region])],
                 reason=(f"Recipe change ({ids}) changes nutrient values. New values must come from "
                         "R&D / lab analysis; they are never estimated"),
                 source_type="inferred", source_ref=ref, evidence=[_art_ev(head), _art_ev(cal)],
                 confidence=0.9, related_change_id=recipe[0].id)
    for seed in art.blocks:
        if seed.id in covered or not _ENERGY.search(normalize(seed.text)):
            continue
        group = cluster_near(seed, [b for b in art.blocks if b.id not in covered])
        covered |= {b.id for b in group}
        rows.add(element="Front-of-pack nutrition icons", element_type="nutrition_facts",
                 current_value=seed.text, new_value=None, bboxes=[_union([b.bbox for b in group])],
                 reason=f"Energy / nutrient icons repeat the nutrition values, which change with the recipe ({ids})",
                 source_type="inferred", source_ref=ref, evidence=[_art_ev(seed)], confidence=0.8,
                 related_change_id=recipe[0].id)


# ---------- copy ----------
def _copy_rows(ch: ChangeRequest, art, rows: _Rows) -> None:
    query = ch.old_value or ch.target_hint
    new = ch.new_value if ch.new_value else ("[REMOVE]" if ch.action == "remove" else None)
    for h in find_occurrences(art, query):
        ev = [_email_ev(ch), _art_ev(h)]
        if new and new != "[REMOVE]":
            ev.append(_rule(fit_check(h.text, new, h.bbox, h.size or 10)["note"], "text_fit"))
        rows.add(element=f"{LABELS.get(ch.element_type, 'Text')} ({rows.where(h.bbox)})",
                 element_type=ch.element_type, current_value=h.text, new_value=new, bboxes=[h.bbox],
                 reason=f"Email asks to {'remove' if ch.action == 'remove' else 'replace'} this text ({ch.id})",
                 source_type="inferred", source_ref=f"Rule from {ch.id} (text {ch.action})", evidence=ev,
                 confidence=0.9, related_change_id=ch.id)


# ---------- barcode ----------
def _barcode_targets(art: ArtworkModel) -> list[tuple[str, BBox, Evidence]]:
    graphics = [("[barcode graphic]", e.bbox, Evidence(kind="artwork", text=e.label, ref=e.id, bbox=e.bbox))
                for e in art.elements if e.element_type == "barcode"]

    def inside_graphic(b: BBox) -> bool:      # human-readable digits printed in the barcode
        return any(g.x0 - 5 <= b.x0 and b.x1 <= g.x1 + 5 and g.y0 - 5 <= b.y0 and b.y1 <= g.y1 + 5
                   for _, g, _ in graphics)

    texts = [(b.text, b.bbox, _art_ev(b)) for b in art.blocks
             if _UPC.match(b.text.strip()) and not inside_graphic(b.bbox)]
    return graphics + texts


def _barcode_rows(bc: ChangeRequest | None, weight: ChangeRequest | None, art, rows: _Rows) -> None:
    targets = _barcode_targets(art) or [(None, None, None)]
    for cur, box, ev in targets:
        evidence = [e for e in ((_email_ev(bc) if bc else None), ev) if e]
        if bc:
            new = bc.new_value if (bc.action != "leave_empty" and bc.new_value) else PLACEHOLDER
            rows.add(element="Barcode / UPC", element_type="barcode", current_value=cur, new_value=new,
                     bboxes=[box] if box else [], verified_on_artwork=box is not None,
                     reason=(f"Email: barcode to be {'left empty' if new == PLACEHOLDER else 'replaced'} ({bc.id}). "
                             "Artwork is NOT print-ready until the final barcode is supplied"),
                     source_type="inferred", source_ref=f"Rule from {bc.id} (barcode)", evidence=evidence,
                     confidence=0.95 if box else 0.5, related_change_id=bc.id)
        elif weight and box is not None:
            rows.add(element="Barcode / UPC", element_type="barcode", current_value=cur, new_value=None,
                     bboxes=[box], reason=("A new pack size normally needs a new GTIN / barcode; "
                                           "the email does not say. Confirm with GS1 owner"),
                     source_type="inferred", source_ref=f"Rule from {weight.id} (net weight change)",
                     evidence=evidence, confidence=0.6, related_change_id=weight.id)


def apply_ripple_rules(changes: list[ChangeRequest], artwork: ArtworkModel,
                       spec: SpecSheet | None) -> list[BriefRow]:
    """Deterministic rows for every change (ids R1…; pipeline.merge_rows renumbers)."""
    rows = _Rows(artwork)
    weight = next((c for c in changes if c.element_type == "net_weight"), None)
    for ch in changes:
        try:
            if ch.element_type == "net_weight":
                old_g, new_g = _weight_rows(ch, artwork, rows)
                if new_g:
                    _servings_rows(ch, artwork, rows, old_g, new_g, spec)
            elif ch.element_type in COPY_TYPES and ch.action in ("replace", "update", "remove") \
                    and (ch.old_value or ch.target_hint):
                _copy_rows(ch, artwork, rows)
        except Exception as exc:  # one bad change must not kill the others
            log.exception("ripple rule failed for %s: %s", ch.id, exc)
    recipe = [c for c in changes if c.element_type == "ingredients"]
    bc = next((c for c in changes if c.element_type == "barcode"), None)
    for name, run in (("nutrition", lambda: _nutrition_rows(recipe, artwork, rows) if recipe else None),
                      ("barcode", lambda: _barcode_rows(bc, weight, artwork, rows) if (bc or weight) else None)):
        try:
            run()
        except Exception as exc:
            log.exception("ripple rule '%s' failed: %s", name, exc)
    return rows.rows
