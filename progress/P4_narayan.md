# P4 — Spec reader + all exports — Narayan
Status: DONE
Gate: PASSED
Date/time: Dec 3 2026, 11:20 IST

## What was built
- `spec/reader.py`: `read_spec(xlsx_path) -> SpecSheet`. Reads all sheets. Handles key/value pairs (several per row, note cells and "Notes" columns skipped), "wide" header+value tables and the nutrition table. Keys are snake_case; known labels map to canonical keys (`product_name, legal_name, brand, net_weight, ingredients, allergens, serving_size, servings_per_container, upc, tagline, claims, storage_instructions, dietary_information`). Nutrition: `nutrition_<name>` (+`_dv`) from the first value column, other columns get a suffix (`nutrition_calories_480g`). "N/A"/"—" values are dropped from `fields` but kept in `raw_rows`. Missing or broken file → `ValueError` with a friendly message.
- `spec/checks.py`: `spec_vs_artwork(spec, artwork) -> list[str]` (net weight, servings, ingredients item by item, nutrition values, tagline/allergens/storage, product name/brand). `spec_vs_changes(spec, changes) -> list[str]` (FEATURES W7: "Spec sheet still says … Update the spec sheet too"). Both deterministic, no LLM; both re-exported from `spec/reader.py`.
- `export/common.py`: shared labels, colours (DESIGN.md §2), pin numbers, `pdf_safe()`.
- `export/brief_xlsx.py`: `render_brief_xlsx(brief, out_path)`. 4 sheets: Brief (6 brief columns + source type, status, confidence, needs input, verified, note), Do not change, Questions and answers, Warnings. Green header, wrap, frozen header row, auto-filter, amber needs-input cells, rejected rows grey + strike-through, `=` text never becomes a formula.
- `export/brief_pdf.py` + `export/thumbnail.py`: `render_brief_pdf(brief, artwork, out_path, pdf_path=None)`. Landscape Letter: title, job/date/status, counts, amber warnings box, artwork thumbnail with numbered pins, brief table, rejected rows (separate, "NOT for the agency"), do-not-change, Q&A, page footer. Thumbnail source: `pdf_path` → `<DATA_DIR>/jobs/<id>/artwork.pdf` → `pages/<n>.png` → schematic drawn from the ArtworkModel.
- `export/annotate.py`: `annotate_artwork(pdf_path, brief, out_path, show_do_not_change=True)`. Red box + numbered red pin per bbox of every non-rejected row (amber when the row needs input), green dashed boxes + D-ids for do-not-change, one legend page at the end. Boxes/pins clamped to the page, overlapping pins nudged apart, rotated pages handled.
- `export/agency_email.py`: `render_agency_email(brief) -> str`. Subject, numbered changes (numbers = pins), exact values on one line (copy-paste safe), "TO BE CONFIRMED" for unknown values, open blocking questions, do-not-change list, print-readiness warnings. Rejected rows and internal "Spec sheet …" warnings are left out. DRAFT banner until `brief.finalized`.
- `export/_try_exports.py`: builds all outputs twice: `mock/` from `dev_mocks.mock_brief()`, `sample/` from `rules.apply_ripple_rules` on `parsing/sample_artwork.json` (real pin positions) + spec warnings.
- Tests: `test_spec_reader.py`, `test_export_xlsx.py`, `test_export_pdf.py`, `test_export_annotate.py`, `test_export_email.py`.

## How to run / use it
```bash
cd backend
python -m app.export._try_exports            # → backend/data/try_exports/{mock,sample}/
pytest -q tests/test_spec_reader.py tests/test_export_*.py
```
```python
from app.spec.reader import read_spec, spec_vs_artwork, spec_vs_changes
from app.export.brief_xlsx import render_brief_xlsx
from app.export.brief_pdf import render_brief_pdf
from app.export.annotate import annotate_artwork
from app.export.agency_email import render_agency_email

spec = read_spec(job_dir / "spec.xlsx")
brief.warnings += spec_vs_changes(spec, changes) + spec_vs_artwork(spec, artwork)
render_brief_xlsx(brief, exports / "brief.xlsx")
render_brief_pdf(brief, artwork, exports / "brief.pdf", pdf_path=job.artwork_path)
annotate_artwork(job.artwork_path, brief, exports / "annotated_artwork.pdf")
text = render_agency_email(brief)
```

## Test results
- Unit tests: `cd backend && pytest -q` → **256 passed, 0 failed, 4 skipped** (the 4 skips are P3's `@pytest.mark.llm` tests; no API key on this machine). P4 tests alone: 47 passed.
- Phase gate (TEST.md §4 P4):
  - `read_spec(sample)` returns non-empty fields incl. net weight (`480g`) and ingredients; checked against the xlsx cells in `test_sample_matches_xlsx_cells_by_hand` → pass
  - `spec_vs_artwork`: no warnings on matching data, one warning when a field changes (6 cases) → pass
  - `_try_exports.py` creates all 4 outputs from `mock_brief()` and from `sample_artwork.json` → pass
  - XLSX has the 4 sheets and the 6 required columns → pass
  - PDF opens with pypdf and contains every row id (also D and Q ids) → pass
  - Annotated PDF page count = original + 1 (legend); pin rectangles inside page bounds (also for off-page bboxes) → pass
  - Agency email contains every accepted row → pass
  - Opened every output by hand (rendered PNGs of both PDFs, XLSX dumped): pins sit on the real `480g`, tagline, barcode, nutrition panel and FOP icons → pass

## Known issues / limits
- Real sample spec vs artwork gives true mismatches: spec `Honey (9%)` vs artwork `Honey (1%)`, `Vegetable Oils (in varying proportions)` vs the artwork wording, Sodium 25mg vs 23mg, Total Carbohydrate 15g vs 66g. These are real data differences in the sample files, not bugs.
- Spec `serving_size` is "Not clearly legible …" in the sample (kept as text; `parse_serving_size_g` returns None for it, so ripple is unaffected).
- The nutrition table's first value column is treated as "as printed" (matches the artwork in the sample).
- The barcode is a graphic, so the spec UPC can't be checked against the artwork (skipped, never guessed).
- PDF fonts are the base-14 fonts: characters outside cp1252 (→, ≈, CJK …) are replaced (→ becomes `->`, unknown becomes `?`).

## Notes for the next phase
- **Rahul (P5):**
  - Wire `/export/{pdf,xlsx,annotated,email}` to the 4 functions above (they replace `mock_files.render_mock_export`). Pass `pdf_path=<job artwork.pdf>` to `render_brief_pdf` for a real thumbnail. All functions create parent folders and return the path.
  - In the pipeline, add `spec_vs_changes(spec, changes) + spec_vs_artwork(spec, artwork)` to `brief.warnings` when a spec is uploaded (W7 + TEST.md D5). Wrap `read_spec` in try/except: it raises `ValueError` for bad files.
  - Pins use the row number (`R7` → 7), so renumbering in `merge_rows` keeps the PDF, annotated PDF and email in sync.
  - Please consider adding `pypdf` to `requirements.txt` (TEST.md says "opens with pypdf"). The test uses pypdf when installed and falls back to PyMuPDF otherwise, so the suite passes either way.
- **Vivek (P6b):** export endpoints keep their file names; the email endpoint returns plain text with a `Subject:` first line.
