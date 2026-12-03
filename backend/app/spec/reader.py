"""Read a product content / spec sheet (XLSX) into a `SpecSheet` (owner: Narayan, P4).

Layouts handled (any sheet, any position):
- key/value pairs in a row, several pairs per row allowed: `Key | Value | (Note) | Key | Value …`
  A "note" cell after a value (long sentence) is skipped, as are columns headed "Notes".
- a "wide" table: first row = known field names, second row = their values.
- a nutrition table: a row starting with "Nutrient…" followed by column headers (e.g. 250g,
  480g); each next row is `Nutrient | value | %DV | value | %DV …`. The first value column
  becomes `nutrition_<name>` (+ `nutrition_<name>_dv`); other columns get a `_<header>` suffix.

Keys are snake_case; well-known labels map to canonical keys (see `_ALIASES`): product_name,
net_weight, ingredients, allergens, serving_size, servings_per_container, upc, tagline,
claims, storage_instructions … Values like "N/A" or "—" are dropped from `fields` (still in
`raw_rows`). The first occurrence of a key wins.

Example:
    >>> spec = read_spec("samples/spec_sheet.xlsx")
    >>> spec.fields["net_weight"], spec.fields["nutrition_calories"]
    ('480g', '166')
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

from openpyxl import load_workbook

from ..schemas import SpecSheet
from .checks import spec_vs_artwork, spec_vs_changes  # noqa: F401  (re-exported, ARCHITECTURE §6)

__all__ = ["read_spec", "spec_vs_artwork", "spec_vs_changes", "canonical_key", "snake"]
log = logging.getLogger(__name__)

_ALIASES: dict[str, tuple[str, ...]] = {
    "product_name": ("product_name", "product", "product_title", "item_name"),
    "legal_name": ("legal_name_statement_of_identity", "legal_name", "statement_of_identity"),
    "brand": ("brand", "brand_name"),
    "net_weight": ("package_size_net_weight", "net_weight", "net_wt", "net_contents",
                   "net_quantity", "package_size", "pack_size", "net_weight_g"),
    "ingredients": ("ingredient_list", "ingredients", "ingredient_statement", "ingredients_list"),
    "allergens": ("allergen_information", "allergens", "allergen_statement", "allergen", "contains"),
    "serving_size": ("serving_size", "portion_size"),
    "servings_per_container": ("number_of_servings_per_package", "servings_per_container",
                               "servings_per_package", "number_of_servings", "servings"),
    "upc": ("upc_barcode", "upc", "barcode", "gtin", "ean", "upc_code", "gtin_barcode"),
    "tagline": ("marketing_copy", "tagline", "slogan", "marketing_line"),
    "claims": ("front_back_panel_claims_certifications", "claims", "claims_certifications",
               "on_pack_claims", "certifications"),
    "storage_instructions": ("storage_instructions", "storage"),
    "dietary_information": ("dietary_information", "dietary_info"),
}
_CANON = {alias: key for key, aliases in _ALIASES.items() for alias in aliases}
_EMPTY = {"", "n/a", "na", "none", "-", "—", "–", "tbd", "null"}
_HEADER_KEYS = {"field", "key", "attribute", "item", "parameter", "name", "property"}
_NOTE_HEADERS = {"notes", "note", "comments", "comment", "remarks"}


def snake(label: str) -> str:
    """'Package Size / Net Weight' → 'package_size_net_weight'."""
    return re.sub(r"[^a-z0-9]+", "_", str(label).lower()).strip("_")


def canonical_key(label: str) -> str:
    s = snake(label)
    return _CANON.get(s, s)


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def _clean(v: str) -> str:
    return re.sub(r"\s+", " ", v).strip()


def _is_empty(v: str) -> bool:
    return _clean(v).lower() in _EMPTY


def _is_key(v: str) -> bool:
    """A label cell: short text, not a number, not a sentence (notes end with '.')."""
    t = _clean(v)
    if not t or len(t) > 60 or t.endswith(".") or not re.search(r"[A-Za-z]", t):
        return False
    return not re.fullmatch(r"[\d\s.,%gmkcalozlb()*/-]+", t.lower())


class _Fields:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    def put(self, label: str, value: str) -> None:
        key, val = canonical_key(label), _clean(value)
        if key and not _is_empty(val) and key not in self.data:
            self.data[key] = val


def _is_nutrition_header(row: list[str]) -> bool:
    first = snake(row[0]) if row else ""
    return first.startswith("nutrient") and sum(1 for c in row[1:] if c) >= 1


def _read_nutrition(rows: list[list[str]], start: int, out: _Fields) -> int:
    """Parse the nutrition table whose header is rows[start]; return the next row index."""
    head = rows[start]
    cols = [j for j in range(1, len(head)) if head[j]]
    i = start + 1
    while i < len(rows):
        row = rows[i]
        filled = [c for c in row if c]
        if not row or not row[0] or len(filled) < 2 or _is_nutrition_header(row):
            break
        name = snake(row[0])
        for n, j in enumerate(cols):
            suffix = "" if n == 0 else "_" + snake(head[j])
            val = row[j] if j < len(row) else ""
            out.put(f"nutrition_{name}{suffix}", val)
            dv_col = j + 1
            if dv_col < len(row) and dv_col < len(head) and not head[dv_col] and dv_col not in cols:
                out.put(f"nutrition_{name}{suffix}_dv", row[dv_col])
        i += 1
    out.put("nutrition_columns", ", ".join(head[j] for j in cols))
    return i


def _read_pairs(row: list[str], note_cols: set[int], out: _Fields) -> None:
    j = 0
    while j < len(row) - 1:
        if j in note_cols or not _is_key(row[j]):
            j += 1
            continue
        k = j + 1
        if k in note_cols or not row[k]:
            j += 1
            continue
        out.put(row[j], row[k])
        j = k + 1


def _is_wide_header(row: list[str]) -> bool:
    keys = [c for c in row if c]
    known = [c for c in keys if snake(c) in _CANON]
    return len(keys) >= 3 and len(known) >= 3 and len(known) >= len(keys) // 2


def _read_sheet(rows: list[list[str]], out: _Fields) -> None:
    note_cols: set[int] = set()
    i = 0
    while i < len(rows):
        row = rows[i]
        if not any(row):
            i += 1
            continue
        lowered = {snake(c) for c in row if c}
        if lowered & _NOTE_HEADERS and snake(row[0]) in _HEADER_KEYS:
            note_cols = {j for j, c in enumerate(row) if snake(c) in _NOTE_HEADERS}
            i += 1
            continue
        if _is_nutrition_header(row):
            i = _read_nutrition(rows, i, out)
            continue
        if _is_wide_header(row) and i + 1 < len(rows) and any(rows[i + 1]):
            for label, val in zip(row, rows[i + 1]):
                if label:
                    out.put(label, val)
            i += 2
            continue
        if snake(row[0]) not in _HEADER_KEYS:
            _read_pairs(row, note_cols, out)
        i += 1


def read_spec(xlsx_path: str) -> SpecSheet:
    """Read every sheet of the workbook. Raises ValueError for a missing or unreadable file."""
    path = Path(xlsx_path)
    if not path.exists():
        raise ValueError(f"Spec sheet not found: {path.name}")
    try:
        wb = load_workbook(path, data_only=True, read_only=True)
    except Exception as exc:  # zipfile.BadZipFile, InvalidFileException, KeyError …
        raise ValueError(f"Could not read spec sheet {path.name}: not a valid .xlsx file") from exc
    out, raw = _Fields(), []
    try:
        for ws in wb.worksheets:
            rows = [[_cell(v) for v in r] for r in ws.iter_rows(values_only=True)]
            while rows and not any(rows[-1]):
                rows.pop()
            raw.extend(r for r in rows if any(r))
            _read_sheet(rows, out)
    finally:
        wb.close()
    fields = out.data
    if "net_weight" not in fields and fields.get("portions_selected"):
        fields["net_weight"] = fields["portions_selected"]
    log.info("spec %s: %d fields from %d rows", path.name, len(fields), len(raw))
    return SpecSheet(fields=fields, raw_rows=raw, source_file=path.name)
