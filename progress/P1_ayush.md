# P1 — Sample data, answer key, eval script, test harness — Ayush
Status: DONE
Gate: PASSED
Date/time: Dec 2 2026, 18:30 IST

## What was built
- `samples/artwork_480g.pdf`, `samples/spec_sheet.xlsx`: from the HackerEarth page.
- `samples/email.txt`: the change email, byte-exact copy of the CLAUDE.md block (459 bytes, no trailing newline; equals `dev_mocks.MOCK_EMAIL`).
- `samples/email_variants/`: `missing_info.txt` (new tagline not given), `conflict.txt` (500 g in one sentence, 600 g in another), `extra_change.txt` (adds "May contain sesame" allergen change), `irrelevant.txt` (no packaging changes).
- `eval/answer_key.json` (v2, **checked by hand against the PDF**: text dump + rendered page): 5 expected changes; 15 key rows → 7 required, 3 optional bonus, 5 marked `on_artwork: false` (rows for them = hallucinations); 9 questions (4 required); 3 warnings; 7 do-not-change items; 4 acceptable extras; `artwork_layout` notes. Covers FEATURES.md §3 items 1–20 (test-checked).
- `eval/run_eval.py`: `--brief file.json` or `--demo [--mock]`; recall, value accuracy, false/duplicate/bonus rows, requested changes (+ non-verbatim email quotes), questions, warnings, do-not-change, missing items; `--min-recall`, `--json-out`. Library: `evaluate(brief_dict, key)`, `fake_brief_from_key(key)`.
- `eval/dump_artwork_text.py`: prints every PDF text line with bbox/size, flags answer-key keyword hits.
- `backend/tests/conftest.py`: fixtures `sample_pdf`, `sample_spec`, `sample_email`, `email_variants`, `answer_key`, `client`, `mock_ai`, `sample_artwork`, `repo_root`; MOCK_AI=1 for all tests, MOCK_AI=0 for `@pytest.mark.llm`; llm tests skipped without a key; sample fixtures skip if a file is missing.
- `backend/tests/test_eval_tool.py` (25 tests), `backend/tests/test_eval_samples.py` (9 tests).
- `README.md`: skeleton (setup, run, tests, eval; TODOs for P9).

## How to run / use it
```bash
cd backend && pytest -q
cd .. && python eval/run_eval.py --demo --mock               # score the in-process demo
python eval/run_eval.py --demo --min-recall 0.8               # P5 gate
python eval/run_eval.py --brief brief.json --with-spec        # score a saved brief
python eval/dump_artwork_text.py --hits-only
```

## Test results
- Unit tests: `cd backend && pytest -q` → 59 passed, 0 skipped, 0 failed (Python 3.14 venv).
- Phase gate (TEST.md §4 P1):
  - `samples/artwork_480g.pdf`, `spec_sheet.xlsx`, `email.txt` (byte-exact) exist → pass
  - 4 email variants → pass
  - answer key covers every FEATURES §3 item that exists on the artwork, checked by hand → pass (`test_answer_key_verified_against_pdf`)
  - `test_eval_tool.py`: perfect = 100%, empty = 0%, false rows counted → pass
  - `pytest -q` green → pass
- Eval on the P0 **mock** brief (`--demo --mock`): recall 100% (7/7), value accuracy 86% (K3 "About 11" wrong), **4 false rows** (R7 honey claim, R8 honey copy, R9 honey image, R12 — none exist on the real artwork), changes 5/5, 5 questions, spec warning missing.

## What the real artwork looks like (read this, P2/P3/P4)
- One page 1292 × 1081 pt, dieline with panels (x ranges in pt): back 45–440, right 443–668 (empty purple), front/PDP 670–1065, left 1068–1292 (US Nutrition Facts). Top flaps y < ~395, bottom flaps y > ~855.
- **Back panel has almost all copy**: logo, BERRY CRUNCH, tagline (3 lines, bbox ≈ 72,520–219,575), front-of-pack nutrition icons (46kcal, Sugars 2.4g…), ingredients, allergens, "DIETARY INFORMATION: Suitable for Vegans.", barcode, **480g (only occurrence, grams only, bbox ≈ 180,779–210,800)**, storage, USDA Organic, "PRODUCED BY DANCING FISH GRANOLA CO.".
- Front panel has NO net weight (no US oz units anywhere).
- Ingredients: "Vegetable Oil (Rapeseed and Sunflower in varying proportions)" and "Honey (1%)". Spec sheet says "Honey (9%)" and a different ingredient list → spec conflict.
- Nutrition Facts: "8 servings per container", "Serving size 85" (no unit!) → 480/85 ≠ 8. Key accepts asking, "About 7" or "10".
- Barcode "1 20000 00003 6" is outlined vector art (layer "UPC A"), **not text** → guard can't fuzzy-match it; bbox ≈ 76,791–167,834.
- Vegan claims already printed (with honey). No honey marketing copy and no honey imagery exist.
- Parsing traps: dieline guide text in the text layer ("Art orientation", "Orientation", "Front panel", "Copy free", "gl1 …", on "Dimensions and text" layers) — not artwork; arc text extracted one char per line and duplicated 4–5×; letter-spaced text ("p e r 1 0 0 g"); a hidden UK "per 100g" nutrition table under the US panel.

## Known issues / limits
- Matching is keyword-based (element_type + keyword + optional panel). A row can cover two key items only inside a `share_group` (ingredients oil + honey).
- Rows that match a key pattern with no free slot count as "duplicates", not false rows.
- Tested on Python 3.14 (spec says 3.11; nothing 3.12+ specific used).

## Notes for the next phase
- **Rahul (P2):** `sample_pdf` / `client` / `sample_artwork` fixtures are ready. Strings `find_occurrences` must find are the `current_text` values in `answer_key.json` (K1 `480g`, K12 tagline split over 3 lines, K6, K8). Please filter dieline guide text and de-duplicate repeated spans. Panel detection: the "Back panel / Front panel / Left panel / Right panel" guide labels give the x ranges above.
- **Rahul (P5):** `python eval/run_eval.py --demo --min-recall 0.8` is the eval gate. The mock brief's honey-claim rows will show as false rows on the real artwork.
- **Suchismita (P3):** barcode current value is not in the text layer; the honey→date syrup change has no honey copy/imagery to flag; "NO ADDED SUGAR" + date syrup (added sugar) is a good optional question.
- P1 DONE. Rahul can start P2.
