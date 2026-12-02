# P2 — PDF parsing + search + deterministic rules — Rahul
Status: DONE
Gate: PASSED
Date/time: Dec 2 2026, 20:40 IST

## What was built
- `parsing/pdf_extract.py`: `extract_artwork(pdf, job_id, job_dir)` → line-level TextBlocks (bbox, font, size, colour, panel), rendered pages, panels, graphic elements. CLI regenerates the sample JSON.
- `parsing/textlines.py`: text-trace → clean lines. Drops technical-layer text (Dimensions / Cut / Crease / Glue / Bleed …), text hidden under a later opaque box, invisible text; de-duplicates stroke/fill copies; splits multi-line spans; joins justified words and mixed-size values ("46" + "kcal"); rebuilds arc text ("PACKED WITH GOODNESS").
- `parsing/dieline.py`: fold lines (Crease/Fold layers), guide labels, barcode graphics (UPC/EAN/Barcode layers).
- `parsing/panels.py`: `detect_panels()` (fold grid + guide labels → front/back/side_left/side_right/glue_flap + top_*/bottom_* flaps), `panel_of()`, `describe_location()` ("Back panel, bottom-left").
- `parsing/render.py`: `render_pages()` PNG per page, `open_pdf()` with friendly ValueErrors.
- `parsing/search.py`: `normalize()`, `find_occurrences()`, `best_match()`, `score()`, `block_ids()`. Multi-line matches.
- `parsing/regions.py`: `region_below()`, `cluster_near()`, `union_bbox()`.
- `parsing/sample_artwork.json`: real parse of `samples/artwork_480g.pdf` (92 blocks, 13 panels, 1 graphic).
- `rules/units.py`: `grams_to_oz`, `format_us_net_weight`, `format_like` (pure mirror), `parse_net_weight_g`, `lb_oz`, `describe_conversion`.
- `rules/servings.py`: `parse_serving_size_g`, `servings_per_container` (FDA rounding), `parse_servings_count`, `replace_servings_count`, `unitless_serving_size`.
- `rules/text_fit.py`: `fit_check` (Helvetica width ratio, not just char count).
- `rules/ripple.py`: `apply_ripple_rules`. See "Ripple rules" below.
- Tests: `test_parsing_extract.py`, `test_parsing_search.py`, `test_parsing_panels.py`, `test_rules_units.py`, `test_rules_servings.py`, `test_rules_textfit.py`, `test_rules_ripple.py`.

## How to run / use it
```bash
cd backend
python -m app.parsing.pdf_extract ../samples/artwork_480g.pdf   # rewrites sample_artwork.json + data/jobs/sample/pages/0.png
pytest -q
```
```python
from app.parsing.pdf_extract import extract_artwork
from app.parsing.search import find_occurrences, best_match, block_ids
from app.rules.ripple import apply_ripple_rules
art = extract_artwork("../samples/artwork_480g.pdf", job_id, job_dir)
find_occurrences(art, "480 G")            # [TextBlock id='B0_83' text='480g']
hit = find_occurrences(art, "Start tapping, swishing & shaking your tail fins")[0]
hit.id, block_ids(hit)                    # 'B0_17+B0_19+B0_21', ['B0_17','B0_19','B0_21']
rows = apply_ripple_rules(changes, art, spec)
```

## Ripple rules (all rows `source_type="inferred"`, ids R1…; P5 merge renumbers)
- Net weight → one row per weight occurrence, format mirrored (`480g` → `600g`); US dual form in a rule evidence when the artwork has no oz.
- Net weight → servings per container: computed when serving size has grams; otherwise `new_value=None`, `needs_input=True`, candidate values as rule evidence.
- Net weight → any "per container" value row (needs_input); barcode/GTIN row (needs_input) if the email says nothing about the barcode.
- Ingredient change → Nutrition Facts values row (`new_value=None`, needs_input, bbox = whole panel) + front-of-pack energy icons row.
- Copy replace/remove → one row per occurrence + text-fit note.
- Barcode leave_empty → placeholder row; reason says NOT print-ready.

## Test results
- Unit tests: `cd backend && pytest -q` → **122 passed, 0 failed, 0 skipped** (whole suite incl. P0 + P1 tests).
- Phase gate (TEST.md §4 P2):
  - `extract_artwork(sample)`: non-empty text, bboxes inside page, sizes > 0, page PNG exists → pass
  - `find_occurrences(art, "480 g")` finds K1 (the only occurrence); `"480g"`/`"480 G"` identical → pass
  - tagline found (3 lines; curly/straight quote + `&` normalisation) → pass
  - `grams_to_oz(600) ≈ 21.16`; `format_us_net_weight(600, "NET WT 16.9 OZ (1 LB 0.9 OZ) 480g")` → `NET WT 21.2 OZ (1 LB 5.2 OZ) 600g` → pass
  - `servings_per_container(600, 55) == "About 11"`; None → None; 0 → ValueError → pass
  - `apply_ripple_rules`: weight rows, servings row, nutrition-values row (None + needs_input), barcode placeholder row → pass
  - `parsing/sample_artwork.json` committed (test checks it matches a fresh parse) → pass
  - `pytest -q` green → pass
- Eval of ripple rows alone (hand-made changes): 5/7 required rows, value accuracy 100%, **0 false rows**, +1 bonus (K14). Missing K6/K8 are the ingredient edits; those come from the email rows (P3 locator / P5).

## Known issues / limits / contract notes
- **Net weight format:** the real artwork shows `480g` only (no oz). The ripple row mirrors it (`600g`, matches the answer key K1); the US dual statement `NET WT 21.2 OZ (1 LB 5.2 OZ) 600g` is in the row's rule evidence. `format_us_net_weight(600, "480g")` returns that dual statement (TEST.md gate).
- **Servings:** artwork says "Serving size 85" with no unit and "8 servings per container" (480/85 ≠ 8), so the row is needs_input. Evidence offers "About 7" (if 85 g) and "10" (same serving size).
- Small additions to ARCHITECTURE §6 signatures (all optional / backwards compatible):
  - `detect_panels(..., dielines=None)`.
  - `render_pages(..., job_id=None)`.
  - `parse_serving_size_g(..., assume_grams=False)`.
  - `fit_check` returns extra keys `width_ratio`, `suggested_font_size`.
- `extract_artwork` fills `elements` with **graphic-only** items found by layer name (`G1` = barcode, vector art, no text). The labeller should keep them.
- Multi-line search hits are merged TextBlocks with ids joined by `+` (use `block_ids()`); they are not in `artwork.blocks`.
- No OCR fallback (scanned PDFs → 0 blocks + log warning).
- Page PNGs live in `backend/data/` (git-ignored); regenerate with the CLI above.

## Notes for the next phase
- **Suchismita (P3):** use `find_occurrences` / `best_match` for locator + guard (threshold 88 from config). Barcode is element `G1`, not text; the guard should not fuzzy-check `[barcode graphic]`. Ripple gives evidence the question generator can reuse: servings candidates (`rule:servings_candidates`), text-fit note (`rule:text_fit`), US dual form (`rule:net_weight_us_dual`). `find_occurrences(art, "NO ADDED SUGAR")` works for the optional date-syrup/added-sugar question.
- **Narayan (P4):** `sample_artwork.json` is now the real parse (page 1292×1081 pt, one page). Annotate with bboxes in PDF points, origin top-left (same as PyMuPDF page coords).
- **Rahul (P5):** pipeline should call `extract_artwork` in `/api/jobs` and `/api/demo` (replaces mock artwork + `mock_files.render_mock_page`).
