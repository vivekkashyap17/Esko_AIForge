# P3 — All AI features — Suchismita
Status: DONE
Gate: PASSED (offline). The real-LLM gate tests (`-m llm`) were SKIPPED: no API key on this machine (allowed by CLAUDE.md §11; run them once a key is in `.env`)
Date/time: Dec 3 2026 (IST)

## What was built (all in `backend/app/ai/`)
- `llm_client.py`: `call_json()`, `call_vision_json()` with the exact §6 signatures. Provider from env (Anthropic | Gemini), JSON-only reply + Pydantic validation (TypeAdapter, so `list[Model]` works), re-asks with the validation error (max_retries), disk cache `<DATA_DIR>/llm_cache/<sha256>.json`, logs tokens + latency. `MOCK_AI=1` → never calls a provider (raises `LLMUnavailable`). `LLM_NO_CACHE=1` bypasses the cache. Images are shrunk to ≤ 1568 px. Also `load_prompt()` and `extract_json()`.
- `prompts/*.md`: email_extractor, element_labeler, locator, impact, vision, conflicts. Each has a role, the input, the output schema, 1 example, and "If unknown, return null. Never invent numbers." (checked by a test).
- `mocks.py`: offline fixtures. Generic pattern-based email extraction ("from 480 g to 600 g", "the X is now Y", "replacing the X with Y", remove the line "…", barcode … leave empty, add "…" to the allergen statement), layout labels for leftover blocks, impact heuristic, no image hits.
- `llm_models.py`: the LLM reply models (RawChange, BlockLabel, ElementPick, ImpactItem, ImageHit, ExtraQuestion). `textutil.py`: sentence split, number check, small helpers.
- `email_extractor.py`: `extract_changes(email_text)`. Numbered sentences → LLM → code checks: the quote must be a verbatim substring (else it is repaired to the sentence or the change is dropped), numbers in old/new values must be in the email (else null), duplicates removed, ids C1…
- `element_labeler.py`: `label_elements(artwork)`. Regex/layout rules first (Nutrition Facts, servings, INGREDIENTS, ALLERGEN/CONTAINS, storage, PRODUCED BY, dietary/claim badges, net weight, front-of-pack kcal icons, website), then the LLM for the rest (block ids from the list only; anything it skips → `other`). Parser graphics (`G1` barcode) kept. Each block is in at most 1 element.
- `locator.py`: `locate(change, artwork)`. 1) `find_occurrences` (all occurrences, multi-line) 2) same element_type, only for one-per-pack types (barcode, ingredients, allergen …) 3) LLM picks element ids. Also `elements_of(artwork)`.
- `email_rows.py` (**extra, not in §6**): `build_email_rows(changes, artwork)` = pipeline step 2 (email → BriefRow, `source_type="email"`). Net weight mirrored with `rules.units.format_like`. For ingredients it uses the exact list item (`Vegetable Oil (Rapeseed and Sunflower in varying proportions)` → `Sunflower Oil`, `Honey (1%)` → `Date Syrup`; the % is not carried over, it is asked). Copy rows get a text-fit note. Barcode → empty placeholder. These rows cover K6/K8, which ripple does not make.
- `impact.py`: `infer_impacts(changes, artwork, existing_rows)`. 1 LLM call with element IDS. Code builds the rows (current_value = the element's real text; new_value only without invented numbers; covered elements skipped).
- `vision.py`: `detect_imagery(page_images, keywords)`. The vision LLM returns boxes as fractions → points (72/RENDER_DPI). Also `imagery_keywords(changes)` and `image_rows(images, changes, artwork)`.
- `guard.py`: `verify_rows(rows, artwork)`. current_value fuzzy < FUZZY_THRESHOLD → `verified_on_artwork=False`, confidence ×0.5, warning evidence (only once, so it is safe to re-run after answers). new_value None → needs_input. Inferred rows: a number that is in no source → new_value None. Skips `[barcode graphic]` / image rows. Returns copies.
- `conflicts.py`: `find_conflicts_and_gaps(changes, rows, artwork, spec, email_text="")`. FEATURES §4 templates: nutrition values, ingredient order, % of the new ingredient, carton/dieline, servings (options come from the ripple `rule:servings_candidates`), exact copy text, missing copy, vegan (already claimed on the artwork → keep/remove), added sugar vs "NO ADDED SUGAR", barcode confirm, value not found, spec ≠ email, conflicting weights in the email. Plus ≤ 3 LLM extras. **Every needs_input row gets a question**; it links `related_row_ids` and appends to `row.question_ids` (in place). Also `print_readiness_warnings(rows, questions)` for `brief.warnings` (W13).
- `answers.py`: `apply_answers(brief, answers)` → new Brief. Value answers fill linked rows (`source_type="user_answer"`, `source_ref="Q3 answer"`, user_answer evidence). Weights/servings go through rules/. Confirmation answers only add evidence. "Ignore" rejects the rows. "Yes – add claim" adds a vegan claim row. An unknown question id or an empty answer → ValueError.
- `do_not_change.py`: `build_do_not_change(artwork, rows)`. Elements that no row touches (block refs or ≥ 30% bbox overlap), with template reasons (no LLM call).
- Tests: `test_ai_llm_client.py`, `test_ai_email_extractor.py`, `test_ai_labeler_locator.py`, `test_ai_guard.py`, `test_ai_conflicts.py`, `test_ai_answers.py`, `test_ai_flow.py`.

## How to run / use it
```bash
cd backend
pytest -q tests/test_ai_*.py          # offline (MOCK_AI=1 from conftest)
pytest -q -m llm                      # real LLM (needs ANTHROPIC_API_KEY or GEMINI_API_KEY in ../.env)
```
Pipeline order (for Rahul, P5):
```python
from app.ai.element_labeler import label_elements
from app.ai.email_extractor import extract_changes
from app.ai.email_rows import build_email_rows
from app.ai.impact import infer_impacts
from app.ai.vision import detect_imagery, image_rows, imagery_keywords
from app.ai.guard import verify_rows
from app.ai.conflicts import find_conflicts_and_gaps, print_readiness_warnings
from app.ai.do_not_change import build_do_not_change
from app.ai.answers import apply_answers

art.elements = label_elements(art)                      # once, after extract_artwork
changes = extract_changes(email)
rows = merge_rows(build_email_rows(changes, art), apply_ripple_rules(changes, art, spec))
rows = merge_rows(rows, infer_impacts(changes, art, rows))
imgs = detect_imagery(page_pngs, imagery_keywords(changes)); rows = merge_rows(rows, image_rows(imgs, changes, art))
rows = verify_rows(rows, art)
questions = find_conflicts_and_gaps(changes, rows, art, spec, email)   # call AFTER the final renumbering
dnc = build_do_not_change(art, rows)
warnings = print_readiness_warnings(rows, questions) + spec_vs_artwork(...)
# POST /answers: brief = apply_answers(brief, items); brief.rows = verify_rows(brief.rows, art)
```

## Test results
- Unit tests: `cd backend && pytest -q` → **209 passed, 4 skipped, 0 failed** (whole suite; the 4 skipped are the `@pytest.mark.llm` tests, no key). AI only: 87 passed, 4 skipped.
- Phase gate (TEST.md §4 P3):
  - Offline (`MOCK_AI=1`): every ai function returns schema-valid output → pass (`test_every_ai_function_is_schema_valid_offline`)
  - llm_client: retry after invalid JSON; cache hit does not call the provider → pass
  - guard: "Contains peanuts" → `verified_on_artwork=False`, confidence 0.8 → 0.4; `new_value=None` → `needs_input=True` → pass
  - conflicts: recipe → nutrition question; weight → carton question; unpunctuated copy → exact-text question → pass
  - answers: linked rows get `source_type="user_answer"` → pass
  - Real LLM: sample email → exactly 5 verbatim changes, stable over 3 runs (cache off); conflict.txt → conflict question; irrelevant.txt → 0 changes → **SKIPPED (no API key)**. The same checks pass offline with the mock extractor.
  - No inferred row has a number that is not in the email/artwork/spec/rules/user answer (sample + 4 variants) → pass
  - `pytest -q` green → pass
- Eval (mock mode, mini pipeline = email rows + ripple + impact + guard + questions + DNC; scored with `eval/run_eval.evaluate`): **recall 100% (7/7), value accuracy 100%, 0 false rows, 0 duplicates**, bonus K14 + K15, changes 5/5 verbatim, questions 9/9 key topics (KQ1–KQ9), do-not-change KD1/2/3/4/6/7, required warnings found.

## Known issues / limits
- Real-LLM paths were tested with a fake provider only (no key). Please run `pytest -q -m llm` once with a key. Note: current Claude models reject the `temperature` parameter, so it is not sent to Anthropic (it is sent to Gemini). Repeatability comes from the strict prompt + the response cache.
- Server-side refusal fallbacks (Anthropic beta `fallbacks`) are not used, to keep the call simple; a refusal raises `LLMError`.
- Labeller / locator / conflicts extras fall back to deterministic results if the LLM fails (with a log warning). `extract_changes`, `infer_impacts` and `detect_imagery` raise `LLMUnavailable`/`LLMError` when MOCK_AI=0 and the LLM fails → the pipeline should catch them and add a warning (§8).
- The mock email extractor is pattern-based: good for the sample and the variants, not for any email.
- `find_conflicts_and_gaps` has an extra optional `email_text` parameter (used to find conflicting weights). Without it, only the change quotes are scanned.
- `schemas.py` `datetime.utcnow` DeprecationWarning (known, P0).

## Notes for the next phase
- **Rahul (P5):** use `build_email_rows` for step 2 (it gives the ingredient rows K6/K8). Run `find_conflicts_and_gaps` on the FINAL row ids (it writes `row.question_ids`). `apply_answers` returns a new Brief; run `verify_rows` again after it (idempotent). The barcode row from ripple and from email_rows overlap (G1 bbox), so merge_rows should keep one. LLM cache lives in `<DATA_DIR>/llm_cache/` (git-ignored).
- **Vivek (P6b):** question options are fixed strings (see `OPT_*` in `ai/conflicts.py`). Send the option text back as the answer. Free text is allowed.
- **Narayan:** `brief.warnings` from `print_readiness_warnings` start with "Not print-ready: …".
