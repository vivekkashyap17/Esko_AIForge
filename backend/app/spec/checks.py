"""Cross-checks for the spec sheet (owner: Narayan, P4). Deterministic, no LLM.

- `spec_vs_artwork(spec, artwork)`: where the spec sheet and the printed artwork disagree
  (net weight, servings, ingredients, nutrition values, tagline, allergens, storage …).
- `spec_vs_changes(spec, changes)`: spec values the email is changing, so the spec sheet must be
  updated too (FEATURES W7, e.g. "spec still says 480g / honey").

Both return human-readable strings for `brief.warnings`. A field we can't find on the
artwork at all (e.g. the barcode is a graphic) is skipped, never guessed.

Example:
    >>> spec_vs_artwork(SpecSheet(fields={"net_weight": "500 g"}), art)
    ["Spec sheet says net weight '500 g', but the artwork shows '480g' ..."]
"""
from __future__ import annotations

import re

from ..config import get_settings
from ..parsing.search import find_occurrences, normalize
from ..rules.units import parse_net_weight_g
from ..schemas import ArtworkModel, ChangeRequest, SpecSheet

TEXT_FIELDS = {"tagline": "tagline", "allergens": "allergen statement",
               "storage_instructions": "storage instructions"}
NAME_FIELDS = {"product_name": "product name", "brand": "brand"}
_NUM = re.compile(r"\d+(?:[.,]\d+)?")
_FIX = "Check which one is right and update the spec sheet or the brief."
CHANGE_FIELDS = {"net_weight": ("net_weight",), "ingredients": ("ingredients", "nutritive_sweetener"),
                 "tagline": ("tagline",), "marketing_copy": ("tagline",), "barcode": ("upc",),
                 "servings": ("servings_per_container",), "allergen_statement": ("allergens",),
                 "product_name": ("product_name",), "claim": ("claims",)}


def split_items(text: str) -> list[str]:
    """Split an ingredient list on top-level commas / full stops (not inside brackets).
    'INGREDIENTS: Oats (79%), Honey (1%). Salt.' → ['Oats (79%)', 'Honey (1%)', 'Salt']"""
    text = re.sub(r"^\s*ingredients?\s*:\s*", "", text, flags=re.I)
    items, buf, depth = [], "", 0
    for i, ch in enumerate(text):
        depth += ch in "([{"
        depth -= ch in ")]}" and depth > 0
        nxt = text[i + 1] if i + 1 < len(text) else " "
        is_stop = ch == "." and nxt.isspace() or (ch == "." and i == len(text) - 1)
        if depth == 0 and (ch in ",;" or is_stop):
            items.append(buf)
            buf = ""
        else:
            buf += ch
    items.append(buf)
    return [s.strip() for s in items if s.strip()]


def _num(text: str) -> str | None:
    """First number, normalised: '15.0g' → '15', '2,5' → '2.5', none → None."""
    m = _NUM.search(text or "")
    return f"{float(m.group().replace(',', '.')):g}" if m else None


def _found(art: ArtworkModel, text: str) -> bool:
    return bool(find_occurrences(art, text, get_settings().fuzzy_threshold))


def _art_words(art: ArtworkModel) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", normalize(" ".join(b.text for b in art.blocks))))


def _check_net_weight(spec_val: str, art: ArtworkModel) -> str | None:
    g = parse_net_weight_g(spec_val)
    if g is None:
        return None
    printed = [b.text for b in art.blocks if re.search(r"\d\s*(g|kg|oz|lb)\b", b.text, re.I)
               and re.search(r"net|^\s*\d+(\.\d+)?\s*(g|kg)\s*$", b.text, re.I)]
    if any(abs((parse_net_weight_g(t) or -1) - g) < 0.5 for t in printed):
        return None
    if not printed:
        return None
    return f"Spec sheet says net weight '{spec_val}', but the artwork shows '{printed[0]}'. {_FIX}"


def _check_servings(spec_val: str, art: ArtworkModel) -> str | None:
    n = _num(spec_val)
    printed = [b.text for b in art.blocks if "servings per container" in normalize(b.text)
               or "servings per package" in normalize(b.text)]
    if not n or not printed or any(_num(t) == n for t in printed):
        return None
    return f"Spec sheet says {spec_val} servings per container, but the artwork shows '{printed[0]}'. {_FIX}"


def _check_ingredients(spec_val: str, art: ArtworkModel) -> str | None:
    missing = [it for it in split_items(spec_val) if not _found(art, it)]
    if not missing:
        return None
    shown = ", ".join(f"'{m}'" for m in missing[:6]) + (" …" if len(missing) > 6 else "")
    return (f"Spec sheet ingredients differ from the artwork: {shown} "
            f"{'is' if len(missing) == 1 else 'are'} in the spec sheet but not on the artwork. {_FIX}")


def _nutrition_keys(spec: SpecSheet) -> list[str]:
    cols = [c.strip() for c in spec.fields.get("nutrition_columns", "").split(",") if c.strip()]
    suffixes = tuple("_" + re.sub(r"[^a-z0-9]+", "_", c.lower()).strip("_") for c in cols[1:])
    return [k for k in spec.fields if k.startswith("nutrition_") and k != "nutrition_columns"
            and not k.endswith("_dv") and not (suffixes and k.endswith(suffixes))
            and not k.startswith(("nutrition_panel", "nutrition_values"))]


def _check_nutrient(key: str, spec_val: str, art: ArtworkModel) -> str | None:
    want = _num(spec_val)
    words = key[len("nutrition_"):].split("_")
    if not want or not words:
        return None
    pat = re.compile(r"^" + r"\W+".join(map(re.escape, words)) + r"\W*(\d+(?:[.,]\d+)?)")
    printed = [(b.text, _num(m.group(1))) for b in art.blocks if (m := pat.search(normalize(b.text)))]
    if not printed or any(n == want for _, n in printed):
        return None
    label = " ".join(words).capitalize()
    return (f"Spec sheet says {label} {spec_val}, but the artwork Nutrition Facts shows "
            f"'{printed[0][0]}'. {_FIX}")


def spec_vs_artwork(spec: SpecSheet, artwork: ArtworkModel) -> list[str]:
    """Human-readable mismatch warnings between spec sheet and artwork (for brief.warnings)."""
    f, out = spec.fields, []
    if not artwork.blocks:
        return out
    if f.get("net_weight"):
        out.append(_check_net_weight(f["net_weight"], artwork))
    if f.get("servings_per_container"):
        out.append(_check_servings(f["servings_per_container"], artwork))
    if f.get("ingredients"):
        out.append(_check_ingredients(f["ingredients"], artwork))
    for key, label in TEXT_FIELDS.items():
        if f.get(key) and not _found(artwork, f[key]):
            out.append(f"Spec sheet {label} '{f[key][:80]}' was not found on the artwork. {_FIX}")
    words = _art_words(artwork)
    for key, label in NAME_FIELDS.items():
        missing = [w for w in re.findall(r"[a-z0-9]+", normalize(f.get(key, ""))) if len(w) > 2 and w not in words]
        if missing:
            out.append(f"Spec sheet {label} '{f[key]}' does not match the artwork "
                       f"(not printed: {', '.join(missing)}). {_FIX}")
    for key in _nutrition_keys(spec):
        out.append(_check_nutrient(key, f[key], artwork))
    return [w for w in out if w]


def _has(field: str, needle: str) -> bool:
    n = normalize(needle)
    return bool(n) and re.search(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])", normalize(field)) is not None


def spec_vs_changes(spec: SpecSheet, changes: list[ChangeRequest]) -> list[str]:
    """Spec values that the email changes → 'update the spec sheet too' warnings (W7)."""
    out: list[str] = []
    for ch in changes:
        for key in CHANGE_FIELDS.get(ch.element_type, ()):
            val = spec.fields.get(key)
            if not val:
                continue
            new = f"'{ch.new_value}'" if ch.new_value else "a new value"
            if key == "net_weight":
                old_g, new_g = parse_net_weight_g(val), parse_net_weight_g(ch.new_value)
                stale = old_g is not None and new_g is not None and abs(old_g - new_g) >= 0.5
            elif ch.action == "leave_empty":
                stale, new = True, "an empty placeholder (new value pending)"
            else:
                old = ch.old_value or ch.target_hint
                stale = bool(old) and _has(val, old) and not (ch.new_value and _has(val, ch.new_value))
            if stale:
                old = ch.old_value or ch.target_hint
                hit = [it for it in split_items(val) if old and _has(it, old)] if len(val) > 80 else []
                snippet = hit[0] if hit else (val if len(val) <= 80 else val[:77] + "…")
                out.append(f"Spec sheet still says {key.replace('_', ' ')} '{snippet}', but the email "
                           f"({ch.id}) changes it to {new}. Update the spec sheet too.")
                break
    return out
