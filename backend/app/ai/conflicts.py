"""Conflicts + missing information → Questions (F4, F5, W9). FEATURES.md §4 templates are
deterministic; the LLM may add up to 3 more (MOCK_AI=1 → none). Every needs_input row
ends up linked to a question: questions get `related_row_ids`, and the rows passed in get
the question ids appended to `row.question_ids` (in place).

Example:
    >>> [q.text[:40] for q in find_conflicts_and_gaps(changes, rows, art, None)][:1]
    ['Please provide the updated Nutrition Fac']
"""
from __future__ import annotations

import logging
import re

from rapidfuzz import fuzz

from ..config import get_settings
from ..parsing.search import find_occurrences, normalize
from ..rules.units import parse_net_weight_g
from ..schemas import ArtworkModel, BriefRow, ChangeRequest, Evidence, Question, SpecSheet
from .llm_client import LLMError, call_json, load_prompt
from .llm_models import ExtraQuestion
from .textutil import WEIGHT, has_word

log = logging.getLogger(__name__)

# option strings shared with answers.py (it maps answers back to row updates)
OPT_ENTER_VALUES = "Upload/enter values"
OPT_KEEP_VALUES = "Keep current values — R&D confirmed no change"
OPT_TBD = "Leave as TBD placeholder"
OPT_SAME_POSITION = "Same position"
OPT_NEW_ORDER = "Enter new order"
OPT_SAME_CARTON, OPT_NEW_CARTON, OPT_NOT_SURE = "Same carton", "New carton (dieline to follow)", "Not sure yet"
OPT_NO, OPT_ADD_VEGAN, OPT_ASK_REG = "No", "Yes – add claim", "Ask regulatory"
OPT_KEEP_CLAIM, OPT_REMOVE_CLAIM = "Keep the claim", "Remove the claim"
OPT_YES, OPT_WAIT_GS1 = "Yes", "Wait for GS1"
OPT_IGNORE, OPT_ADD_NEW, OPT_SHOW_ME = "Ignore", "Add as new element", "Show me where"
OPT_SAME_PCT_PREFIX = "Same as before"
OPT_NO_PCT = "Remove the percentage"
TBD_VALUE = "[TBD – value pending]"
NO_CHANGE_VALUE = "[NO CHANGE] keep as is"      # an answer said: this element stays exactly as it is

ANIMAL = ("honey", "milk", "egg", "eggs", "gelatin", "gelatine", "butter", "cream", "whey", "casein", "lactose",
          "beeswax", "fish", "meat", "lard", "yogurt", "yoghurt", "cheese", "carmine", "anchovy")
SUGARY = re.compile(r"\b(syrup|sugar|honey|nectar|molasses|dextrose|glucose|fructose)\b", re.I)
_END_PUNCT = re.compile(r"[.!?…]\s*$")


class _Qs:
    def __init__(self, rows: list[BriefRow]):
        self.rows, self.items = rows, []

    def add(self, kind, text, why, options, rows, blocking=True) -> Question:
        q = Question(id=f"Q{len(self.items) + 1}", kind=kind, text=text, why=why, options=list(options),
                     blocking=blocking, related_row_ids=list(dict.fromkeys(r.id for r in rows)))
        self.items.append(q)
        return q

    def of(self, pred) -> list[BriefRow]:
        return [r for r in self.rows if pred(r)]


def _for(ch: ChangeRequest):
    return lambda r: r.related_change_id == ch.id


def _recipe_qs(qs: _Qs, recipe: list[ChangeRequest], artwork: ArtworkModel) -> None:
    desc = ", ".join(f"{c.old_value or c.target_hint} → {c.new_value or '?'}" for c in recipe)
    nut = qs.of(lambda r: r.element_type == "nutrition_facts" and r.needs_input)
    qs.add("missing_info", f"Please provide the updated Nutrition Facts values for the new recipe ({desc}).",
           "Recipe changes change calories, fat and sugars. We never estimate nutrition values.",
           [OPT_ENTER_VALUES, OPT_KEEP_VALUES, OPT_TBD], nut)
    replaced = [c for c in recipe if c.new_value]
    if replaced:
        ing = qs.of(lambda r: r.element_type == "ingredients" and r.related_change_id in {c.id for c in replaced})
        what = " and ".join(f"replacing {c.old_value} with {c.new_value}" if c.old_value else
                            f"changing {c.target_hint} to {c.new_value}" for c in replaced)
        qs.add("missing_info", f"Does the ingredient order change after {what}?",
               "Ingredients are listed by weight; the email does not say where the new ingredients go.",
               [OPT_SAME_POSITION, OPT_NEW_ORDER], ing)
    for r in qs.of(lambda r: r.element_type == "ingredients" and r.current_value):
        m = re.search(r"\(\s*(\d+(?:[.,]\d+)?\s*%)\s*\)", r.current_value)
        ch = next((c for c in recipe if c.id == r.related_change_id), None)
        if m and ch and ch.new_value:
            qs.add("missing_info", f"What percentage of {ch.new_value} should be declared? "
                                   f"('{r.current_value}' was declared as {m.group(1)})",
                   "The old ingredient had a declared percentage; the new one's is not given.",
                   [f"{OPT_SAME_PCT_PREFIX} ({m.group(1)})", OPT_NO_PCT], [r])
    for c in recipe:
        old = (c.old_value or "") if c.action in ("replace", "remove") else ""
        if old and any(has_word(old, a) for a in ANIMAL):
            claims = qs.of(lambda r: "vegan" in normalize(r.current_value or ""))
            has_claim = any("vegan" in normalize(b.text) for b in artwork.blocks)
            text = (f"The artwork already says the product is vegan, but it contained {old}. With {old} removed, "
                    "keep the vegan claim?" if has_claim else
                    f"Product may now qualify as vegan (no {old}). Add a vegan claim?")
            opts = [OPT_KEEP_CLAIM, OPT_REMOVE_CLAIM, OPT_ASK_REG] if has_claim else [OPT_NO, OPT_ADD_VEGAN, OPT_ASK_REG]
            qs.add("confirm_inference", text, f"{old.capitalize()} is an animal product; check other ingredients too.",
                   opts, claims, blocking=False)
        if c.new_value and SUGARY.search(c.new_value):
            hits = find_occurrences(artwork, "no added sugar") + find_occurrences(artwork, "0g added sugars")
            if hits:
                rel = qs.of(lambda r: re.search(r"added sugar", r.current_value or "", re.I) is not None)
                shown = " / ".join(dict.fromkeys(f"'{h.text}'" for h in hits))
                qs.add("conflict", f"{c.new_value.capitalize()} counts as an added sugar. Keep {shown} on the artwork?",
                       "US rules treat syrups as added sugars; the claim may become false.",
                       [OPT_REMOVE_CLAIM, OPT_KEEP_CLAIM, OPT_ASK_REG], rel)


def _weight_qs(qs: _Qs, ch: ChangeRequest, email: str) -> None:
    rows = qs.of(lambda r: r.element_type == "net_weight")
    new = ch.new_value or "the new weight"
    qs.add("missing_info", f"Will the carton size/dieline change for {new}?",
           "More product usually needs a bigger carton, which changes the whole layout.",
           [OPT_SAME_CARTON, OPT_NEW_CARTON, OPT_NOT_SURE], rows)
    old_g = parse_net_weight_g(ch.old_value)
    seen: dict[float, str] = {}
    for m in WEIGHT.finditer(email):
        g = parse_net_weight_g(m.group(0))
        if g and g != old_g:
            seen.setdefault(g, m.group(0))
    if len(seen) > 1:
        vals = list(seen.values())
        q = qs.add("conflict", f"The email gives different new weights: {', '.join(vals)}. Which is correct?",
                   "Two different values for the same thing; we will not pick one.", vals, rows)
        for r in rows:          # BUG-07: don't show one of the conflicting values as a fact
            if r.new_value is not None:
                r.evidence.append(Evidence(kind="rule", ref="rule:conflict",
                                           text=f"Value '{r.new_value}' removed: the email gives conflicting "
                                                f"weights ({', '.join(vals)}). See {q.id}."))
            r.new_value, r.needs_input, r.confidence = None, True, min(r.confidence, 0.5)
    for r in qs.of(lambda r: r.element_type == "servings" and r.needs_input):
        cands = [m for e in r.evidence if e.ref == "rule:servings_candidates" for m in re.findall(r"→ '([^']+)'", e.text)]
        cands = list(dict.fromkeys(cands))
        qs.add("missing_info", f"Servings per container for {new}? The serving size on the artwork "
                               f"('{_serving_text(r)}') cannot be used safely.",
               "Servings = net weight ÷ serving size; the serving size has no unit or does not match.",
               cands[-2:] + ["Enter value"], [r])


def _serving_text(r: BriefRow) -> str:
    return next((e.text for e in r.evidence if e.kind == "artwork" and "serving size" in e.text.lower()),
                r.current_value or "")


def _copy_qs(qs: _Qs, ch: ChangeRequest) -> None:
    rows = qs.of(_for(ch))
    old = ch.old_value or ch.target_hint
    if ch.new_value is None and ch.action != "remove":
        qs.add("missing_info", f"What is the exact new text replacing \"{old}\"?",
               "The email says new copy is coming but does not give it.", [OPT_TBD], rows)
    elif ch.new_value and not _END_PUNCT.search(ch.new_value):
        n = ch.new_value.strip()
        end = f" (the old line ended with '{old.strip()[-1]}')" if old and _END_PUNCT.search(old) else ""
        qs.add("missing_info", f"Exact text for the new line?{end}",
               "The email gives the new copy without final punctuation; casing/punctuation must be exact.",
               [n, f"{n}!", f"{n}."], rows)


def _spec_qs(qs: _Qs, changes: list[ChangeRequest], spec: SpecSheet) -> None:
    f = {k.lower(): str(v) for k, v in spec.fields.items()}
    for ch in changes:
        if ch.element_type == "net_weight" and f.get("net_weight") and ch.new_value:
            sg, ng = parse_net_weight_g(f["net_weight"]), parse_net_weight_g(ch.new_value)
            if sg and ng and sg != ng:
                qs.add("conflict", f"Spec sheet says {f['net_weight']}, email says {ch.new_value}. Which is correct?",
                       "The spec sheet and the email disagree; the spec sheet may need an update.",
                       [ch.new_value, f["net_weight"]],      # only the weight rows (BUG-01: never servings)
                       qs.of(lambda r, c=ch: r.related_change_id == c.id and r.element_type == "net_weight"))
        old = ch.old_value if ch.element_type == "ingredients" else None
        if old and f.get("ingredients") and has_word(f["ingredients"], old) and ch.new_value:
            qs.add("conflict", f"Spec sheet ingredients still list {old}, email says {ch.new_value}. Which is correct?",
                   "The spec sheet and the email disagree; the spec sheet may need an update.",
                   [f"Email ({ch.new_value})", f"Spec sheet ({old})"],
                   qs.of(lambda r, c=ch: r.related_change_id == c.id and r.element_type == "ingredients"))


def _not_found_qs(qs: _Qs, changes: list[ChangeRequest], artwork: ArtworkModel) -> None:
    for ch in changes:
        if ch.action == "add" or ch.element_type == "barcode":
            continue
        ok = any(r.current_value and r.verified_on_artwork for r in qs.of(_for(ch)))
        if not ok and not find_occurrences(artwork, ch.old_value or ch.target_hint, get_settings().fuzzy_threshold):
            what = ch.old_value or ch.target_hint
            qs.add("missing_info", f"Email mentions \"{what}\" but we can't find it on the artwork. What should we do?",
                   "We only list changes we can point to on the artwork.", [OPT_IGNORE, OPT_ADD_NEW, OPT_SHOW_ME],
                   qs.of(_for(ch)))


def _llm_extra(qs: _Qs, email: str, changes, rows) -> None:
    if get_settings().mock_ai:
        return
    user = ("EMAIL:\n" + email + "\n\nCHANGES:\n" + "\n".join(f"{c.id}: {c.action} {c.element_type} "
            f"{c.old_value or c.target_hint} -> {c.new_value}" for c in changes) + "\n\nROWS:\n" +
            "\n".join(f"{r.id} | {r.element} | {r.current_value} -> {r.new_value}" for r in rows) +
            "\n\nALREADY ASKED:\n" + "\n".join(q.text for q in qs.items))
    try:
        extra = call_json(load_prompt("conflicts"), user, list[ExtraQuestion])
    except LLMError as exc:
        log.warning("conflicts LLM unavailable: %s", exc)
        return
    ids = {r.id: r for r in rows}
    for e in extra[:3]:
        if any(fuzz.token_set_ratio(e.text, q.text) >= 70 for q in qs.items):
            continue
        kind = e.kind if e.kind in ("missing_info", "conflict", "confirm_inference") else "missing_info"
        qs.add(kind, e.text, e.why, e.options[:4], [ids[i] for i in e.related_row_ids if i in ids], e.blocking)


def find_conflicts_and_gaps(changes: list[ChangeRequest], rows: list[BriefRow], artwork: ArtworkModel,
                            spec: SpecSheet | None, email_text: str = "") -> list[Question]:
    """Questions Q1… for every gap / conflict; links rows ↔ questions (see module doc)."""
    qs = _Qs(rows)
    email = email_text or " ".join(c.email_quote for c in changes)
    recipe = [c for c in changes if c.element_type == "ingredients"]
    if recipe:
        _recipe_qs(qs, recipe, artwork)
    for ch in changes:
        if ch.element_type == "net_weight":
            _weight_qs(qs, ch, email)
        elif ch.element_type in ("tagline", "marketing_copy", "claim", "product_name", "flavor_name", "other") \
                and ch.action in ("replace", "update", "remove"):
            _copy_qs(qs, ch)
        elif ch.element_type == "barcode" and ch.action == "leave_empty":
            qs.add("confirm_inference", "Confirm: send artwork to designer with empty barcode placeholder "
                                        "(not print-ready)?", "The new barcode comes later; the artwork cannot go to print "
                                                              "without it.", [OPT_YES, OPT_WAIT_GS1],
                   qs.of(lambda r: r.element_type == "barcode"), blocking=False)
    if spec is not None:
        _spec_qs(qs, changes, spec)
    _not_found_qs(qs, changes, artwork)
    _llm_extra(qs, email, changes, rows)
    linked = {i for q in qs.items for i in q.related_row_ids}
    for r in rows:                         # golden rule 1: every unknown value gets a question
        if r.needs_input and r.id not in linked:
            qs.add("missing_info", f"Please provide the new value for {r.element}"
                                   + (f" (currently '{r.current_value}')." if r.current_value else "."),
                   r.reason, [OPT_TBD], [r])
    for q in qs.items:
        for r in rows:
            if r.id in q.related_row_ids and q.id not in r.question_ids:
                r.question_ids.append(q.id)
    return qs.items


def print_readiness_warnings(rows: list[BriefRow], questions: list[Question] | None = None) -> list[str]:
    """W13 'do not send to print' warnings for brief.warnings."""
    out = []
    if any(r.element_type == "barcode" and (r.new_value is None or str(r.new_value).startswith("[")) for r in rows):
        out.append("Not print-ready: barcode / UPC is pending (empty placeholder until GS1 supplies it).")
    if any(r.element_type == "nutrition_facts" and r.needs_input for r in rows):
        out.append("Not print-ready: Nutrition Facts values are pending from R&D.")
    pending = [r for r in rows if r.needs_input and r.element_type not in ("barcode", "nutrition_facts")]
    if pending:
        out.append(f"{len(pending)} row(s) still need input before the brief is complete.")
    if questions and any(q.blocking and not q.answer for q in questions):
        out.append("Blocking questions are unanswered; the brief cannot be finalised yet.")
    if any(not r.verified_on_artwork and r.current_value for r in rows):
        out.append("Some current values were not found on the artwork; check the rows marked 'not found'.")
    return out
